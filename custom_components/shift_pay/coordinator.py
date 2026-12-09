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
from .report import breakdown_dict, period_dict
from .pay import (
    UTC,
    Adjustment,
    AppConfig,
    ConfigError,
    JobConfig,
    JobResult,
    ManualShift,
    Shift,
    compute_job,
    parse_adjustment,
    parse_manual_shift,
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
        self.manual_shifts: list[ManualShift] = []
        # Ids of manual shifts that now also exist in a work calendar (counted once).
        self.manual_in_calendar: set[str] = set()
        # Last good calendar read per job, so a manual change still shows while a calendar is down.
        self._calendar_cache: dict[str, tuple[tuple[datetime, datetime], list[Shift]]] = {}
        self._store: Store = Store(hass, STORAGE_VERSION, f"{DOMAIN}.adjustments")

    @property
    def jobs(self) -> list[JobConfig]:
        return self.app_config.jobs

    # ---- manual adjustments ------------------------------------------------

    @property
    def tz(self) -> ZoneInfo:
        return ZoneInfo(self.hass.config.time_zone)

    async def async_load_adjustments(self) -> None:
        """Load manual amounts and manual shifts (both live in one store)."""
        stored = await self._store.async_load() or {}
        for item in stored.get("items", []):
            try:
                self.adjustments.append(parse_adjustment(item, self.jobs))
            except ConfigError as err:  # e.g. a job that was renamed or removed
                _LOGGER.warning("shift_pay: skipping stored adjustment %s: %s", item, err)
        for item in stored.get("shifts", []):
            try:
                self.manual_shifts.append(parse_manual_shift(item, self.jobs, self.tz))
            except ConfigError as err:
                _LOGGER.warning("shift_pay: skipping stored manual shift %s: %s", item, err)

    async def _save(self) -> None:
        await self._store.async_save(
            {
                "items": [a.as_dict() for a in self.adjustments],
                "shifts": [m.as_dict() for m in self.manual_shifts],
            }
        )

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

    # ---- manual shifts -----------------------------------------------------

    async def async_add_shift(self, data: dict[str, Any]) -> ManualShift:
        shift = parse_manual_shift(
            data, self.jobs, self.tz, today=dt_util.now().date(), new_id=uuid.uuid4().hex[:8]
        )
        same = next(
            (m for m in self.manual_shifts
             if m.job_key == shift.job_key and m.start == shift.start and m.end == shift.end),
            None,
        )
        if same is not None:
            raise ConfigError("that shift is already added")
        self.manual_shifts.append(shift)
        self.manual_shifts.sort(key=lambda m: m.start)
        await self._save()
        await self.async_refresh()
        return shift

    async def async_remove_shift(self, shift_id: str) -> bool:
        before = len(self.manual_shifts)
        self.manual_shifts = [m for m in self.manual_shifts if m.id != shift_id]
        if len(self.manual_shifts) == before:
            return False
        await self._save()
        await self.async_refresh()
        return True

    def manual_shifts_for(self, job_key: str, start: datetime, end: datetime) -> list[ManualShift]:
        """Manual shifts of a job that start inside [start, end)."""
        return [m for m in self.manual_shifts if m.job_key == job_key and start <= m.start < end]

    def adjustments_for(self, job_key: str, start: datetime, end: datetime) -> list[Adjustment]:
        return [
            a for a in self.adjustments
            if a.job_key == job_key and start.date() <= a.day < end.date()
        ]

    # ---- any pay period, on demand ------------------------------------------

    async def async_period_report(self, offset: int) -> dict[str, Any]:
        """Pay for the period `offset` steps from the current one (-1 = last, 1 = next).

        Reads the calendars for just that period, so it works for any month, and adds
        manual shifts and amounts like the sensors do. Used by the shift_pay.get_period action.
        """
        tz = self.tz
        now = dt_util.now()
        jobs_out: list[dict[str, Any]] = []
        for job in self.jobs:
            period = pay_period(now, job.period_start_day, tz)
            for _ in range(abs(offset)):
                period = (
                    previous_period(period, job.period_start_day, tz)
                    if offset < 0
                    else pay_period(period[1], job.period_start_day, tz)
                )
            events: list[dict[str, Any]] = []
            failed: list[str] = []
            for entity_id in job.calendars:
                try:
                    events.extend(await self._fetch_events(entity_id, period[0], period[1]))
                except Exception as err:  # noqa: BLE001 - report it, keep the rest
                    failed.append(f"{entity_id}: {err}")
            calendar_shifts = [s for s in (shift_from_event(e, tz, job) for e in events) if s]
            seen = {(s.start.astimezone(UTC), s.end.astimezone(UTC)) for s in calendar_shifts}
            mine = [m for m in self.manual_shifts if m.job_key == job.key]
            in_calendar = {m.id for m in mine if (m.start.astimezone(UTC), m.end.astimezone(UTC)) in seen}
            result = compute_job(job, calendar_shifts + [m.to_shift() for m in mine], now, tz, period, self.adjustments)
            jobs_out.append(
                {
                    "name": job.name,
                    "key": job.key,
                    **period_dict(
                        job,
                        result,
                        result.projected,
                        tz=tz,
                        adjustments=self.adjustments_for(job.key, period[0], period[1]),
                        manual=self.manual_shifts_for(job.key, period[0], period[1]),
                        in_calendar=in_calendar,
                        error="; ".join(failed) or None,
                    ),
                    "so_far": breakdown_dict(result.so_far),
                    "projected": breakdown_dict(result.projected),
                }
            )
        return {"offset": offset, "jobs": jobs_out}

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

        in_calendar: set[str] = set()

        for job in self.jobs:
            period = pay_period(now, job.period_start_day, tz)
            prev = previous_period(period, job.period_start_day, tz)
            window = (prev[0], period[1])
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
            if job.calendars and len(failed) == len(job.calendars):
                cached = self._calendar_cache.get(job.key)
                if cached is not None and cached[0] == window:
                    calendar_shifts = cached[1]
                else:
                    old = previous.get(job.key)
                    if old is not None and old.period_start == period[0]:
                        results[job.key] = old
                    continue
            else:
                calendar_shifts = [s for s in (shift_from_event(e, tz, job) for e in events) if s]
                if not failed:
                    self._calendar_cache[job.key] = (window, calendar_shifts)

            # Calendar shifts go first: if a manual shift later shows up in the work
            # calendar with the same start and end, the calendar copy is the one counted.
            seen = {(s.start.astimezone(UTC), s.end.astimezone(UTC)) for s in calendar_shifts}
            manual: list[Shift] = []
            for m in self.manual_shifts:
                if m.job_key != job.key:
                    continue
                if (m.start.astimezone(UTC), m.end.astimezone(UTC)) in seen:
                    in_calendar.add(m.id)
                manual.append(m.to_shift())
            shifts = calendar_shifts + manual
            result = compute_job(job, shifts, now, tz, period, self.adjustments)
            result.previous = compute_job(job, shifts, prev[1], tz, prev, self.adjustments)
            results[job.key] = result

        self.manual_in_calendar = in_calendar
        if not results:
            raise UpdateFailed("; ".join(self.errors.values()) or "no calendars available")
        return results
