"""Fetches shifts from calendars and runs the pay engine."""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .pay import (
    Adjustment,
    AppConfig,
    ConfigError,
    JobConfig,
    JobResult,
    compute_job,
    parse_adjustment,
    pay_period,
    previous_period,
    shift_from_event,
)

_LOGGER = logging.getLogger(__name__)
STORAGE_VERSION = 1


class ShiftPayCoordinator(DataUpdateCoordinator[dict[str, JobResult]]):
    """Keeps one JobResult per job key."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, app_config: AppConfig) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=timedelta(minutes=app_config.scan_interval_minutes),
        )
        self.app_config = app_config
        self.errors: dict[str, str] = {}
        self.goal: float = app_config.goal_net  # replaced by the number entity once restored
        self.adjustments: list[Adjustment] = []
        self._store: Store = Store(hass, STORAGE_VERSION, f"{DOMAIN}.adjustments")

    @property
    def jobs(self) -> list[JobConfig]:
        return self.app_config.jobs

    # ---- manual adjustments ------------------------------------------------

    async def async_load_adjustments(self) -> None:
        stored = await self._store.async_load() or {}
        for item in stored.get("items", []):
            try:
                self.adjustments.append(parse_adjustment(item, self.jobs))
            except ConfigError as err:  # e.g. a job that was renamed or removed
                _LOGGER.warning("shift_pay: skipping stored adjustment %s: %s", item, err)

    async def _save(self) -> None:
        await self._store.async_save({"items": [a.as_dict() for a in self.adjustments]})

    async def async_add_adjustment(self, data: dict[str, Any]) -> Adjustment:
        adj = parse_adjustment(data, self.jobs, new_id=uuid.uuid4().hex[:8])
        self.adjustments.append(adj)
        await self._save()
        await self.async_refresh()
        return adj

    async def async_remove_adjustment(self, adj_id: str) -> bool:
        before = len(self.adjustments)
        self.adjustments = [a for a in self.adjustments if a.id != adj_id]
        if len(self.adjustments) == before:
            return False
        await self._save()
        await self.async_refresh()
        return True

    def adjustments_for(self, job_key: str, start: datetime, end: datetime) -> list[Adjustment]:
        return [
            a for a in self.adjustments
            if a.job_key == job_key and start.date() <= a.day < end.date()
        ]

    # ---- calendars ---------------------------------------------------------

    async def _fetch_events(self, entity_id: str, start, end) -> list[dict[str, Any]]:
        response = await self.hass.services.async_call(
            "calendar",
            "get_events",
            {"start_date_time": start, "end_date_time": end},
            target={"entity_id": entity_id},
            blocking=True,
            return_response=True,
        )
        if not response or entity_id not in response:
            raise UpdateFailed(f"{entity_id} returned no data (is the entity loaded?)")
        return list(response[entity_id].get("events", []))

    async def _async_update_data(self) -> dict[str, JobResult]:
        tz = ZoneInfo(self.hass.config.time_zone)
        now = dt_util.now()
        previous = self.data or {}
        results: dict[str, JobResult] = {}
        self.errors = {}

        for job in self.jobs:
            period = pay_period(now, job.period_start_day, tz)
            prev = previous_period(period, job.period_start_day, tz)
            events: list[dict[str, Any]] = []
            failed: list[str] = []
            for entity_id in job.calendars:
                try:
                    # One read covers last period (what lands on the next payday) and this one.
                    events.extend(await self._fetch_events(entity_id, prev[0], period[1]))
                except Exception as err:  # noqa: BLE001 - one bad calendar must not break the rest
                    failed.append(f"{entity_id}: {err}")
                    _LOGGER.warning("shift_pay: could not read %s: %s", entity_id, err)
            if failed:
                self.errors[job.key] = "; ".join(failed)
            if len(failed) == len(job.calendars):
                old = previous.get(job.key)
                if old is not None and old.period_start == period[0]:
                    results[job.key] = old
                continue
            shifts = [s for s in (shift_from_event(e, tz, job) for e in events) if s]
            result = compute_job(job, shifts, now, tz, period, self.adjustments)
            result.previous = compute_job(job, shifts, prev[1], tz, prev, self.adjustments)
            results[job.key] = result

        if not results:
            raise UpdateFailed("; ".join(self.errors.values()) or "no calendars available")
        return results
