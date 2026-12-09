"""Sensors for Shift Pay."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, KIND_KEYS, TOTAL_KEY
from .coordinator import ShiftPayCoordinator
from .pay import JobResult, PayBreakdown, monthly_table_tax, plan_goal

CURRENCY = "SEK"

def device_info(entry_id: str) -> DeviceInfo:
    return DeviceInfo(
        identifiers={(DOMAIN, entry_id)},
        name="Shift Pay",
        entry_type=DeviceEntryType.SERVICE,
    )



@dataclass(frozen=True)
class Kind:
    key: str
    label: str
    period: Callable[[JobResult], JobResult | None]  # which pay period
    pick: Callable[[JobResult], PayBreakdown]  # so far or whole period
    value: Callable[[PayBreakdown], float]
    money: bool = True
    icon: str = "mdi:cash"
    running: bool = True  # counts up through the period -> long-term statistics
    detailed: bool = False  # carries the full breakdown in attributes


def _this(r: JobResult) -> JobResult:
    return r


def _last(r: JobResult) -> JobResult | None:
    return r.previous


KINDS = (
    Kind("net", "net pay this month", _this, lambda r: r.so_far, lambda b: b.net, icon="mdi:cash-check", detailed=True),
    Kind("gross", "gross pay this month", _this, lambda r: r.so_far, lambda b: b.gross),
    Kind("hours", "hours this month", _this, lambda r: r.so_far, lambda b: b.hours, money=False, icon="mdi:clock-outline"),
    Kind("net_projected", "net pay projected", _this, lambda r: r.projected, lambda b: b.net,
         icon="mdi:cash-clock", running=False, detailed=True),
    Kind("net_last_month", "net pay last month", _last, lambda r: r.projected, lambda b: b.net,
         icon="mdi:cash-fast", running=False, detailed=True),
)


def _r(x: float) -> float:
    return round(x, 2)


def _breakdown_attrs(b: PayBreakdown) -> dict[str, Any]:
    attrs = {
        "hours": _r(b.hours),
        "base_pay": _r(b.base),
        "ob_pay": _r(b.ob_total),
        "ob_breakdown": {name: {"hours": _r(h), "kr": _r(kr)} for name, (h, kr) in b.ob.items()},
        "gross": _r(b.gross),
        "tax": _r(b.tax),
        "net": _r(b.net),
        "shifts": b.shifts,
    }
    if b.extras:
        attrs["adjustments_total"] = _r(b.extras)
    if b.vacation_paid:
        attrs["vacation_pay"] = _r(b.vacation)
    else:
        attrs["vacation_pay_accrued_not_paid"] = _r(b.vacation)
    return attrs


assert tuple(k.key for k in KINDS) == KIND_KEYS


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator: ShiftPayCoordinator = hass.data[DOMAIN][entry.entry_id]
    entities: list[SensorEntity] = []
    for job in coordinator.jobs:
        entities.extend(JobSensor(coordinator, job.key, job.name, kind) for kind in KINDS)
        entities.append(ShiftsNeededSensor(coordinator, job.key, job.name))
    entities.extend(TotalSensor(coordinator, kind) for kind in KINDS)
    entities.append(GoalRemainingSensor(coordinator))
    async_add_entities(entities)


class _Base(CoordinatorEntity[ShiftPayCoordinator], SensorEntity):
    _unrecorded_attributes = frozenset({"shift_list", "ob_breakdown", "manual_shifts"})

    def __init__(self, coordinator: ShiftPayCoordinator, kind: Kind) -> None:
        super().__init__(coordinator)
        self._kind = kind
        self._attr_icon = kind.icon
        self._attr_device_info = device_info(coordinator.config_entry.entry_id)
        if kind.money:
            self._attr_device_class = SensorDeviceClass.MONETARY
            self._attr_native_unit_of_measurement = CURRENCY
            self._attr_suggested_display_precision = 0
        else:
            self._attr_device_class = SensorDeviceClass.DURATION
            self._attr_native_unit_of_measurement = UnitOfTime.HOURS
            self._attr_suggested_display_precision = 2
        if kind.running:
            self._attr_state_class = SensorStateClass.TOTAL

    def _breakdown(self, result: JobResult | None) -> tuple[JobResult, PayBreakdown] | None:
        if result is None:
            return None
        period = self._kind.period(result)
        if period is None:
            return None
        return period, self._kind.pick(period)


class JobSensor(_Base):
    def __init__(self, coordinator: ShiftPayCoordinator, job_key: str, job_name: str, kind: Kind) -> None:
        super().__init__(coordinator, kind)
        self._job_key = job_key
        self._attr_unique_id = f"{DOMAIN}_{job_key}_{kind.key}"
        self._attr_name = f"{job_name} {kind.label}"

    @property
    def _selected(self) -> tuple[JobResult, PayBreakdown] | None:
        return self._breakdown((self.coordinator.data or {}).get(self._job_key))

    @property
    def available(self) -> bool:
        return self._selected is not None

    @property
    def native_value(self) -> float | None:
        selected = self._selected
        return _r(self._kind.value(selected[1])) if selected else None

    @property
    def last_reset(self):
        selected = self._selected
        return selected[0].period_start if selected and self._kind.running else None

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        selected = self._selected
        if selected is None or not self._kind.detailed:
            return None
        period, breakdown = selected
        job = next(j for j in self.coordinator.jobs if j.key == self._job_key)
        attrs: dict[str, Any] = {
            "period_start": period.period_start.isoformat(),
            "period_end": period.period_end.isoformat(),
            "hourly_rate": job.hourly_for(period.period_start.date()),
            "agreement": job.agreement,
            "vacation_pay_percent": job.vacation_pay_percent,
            "tax_mode": f"table {job.tax_table}" if job.tax_mode == "table" else f"{job.tax_percent:g} %",
        }
        if period.payday:
            attrs["payday"] = period.payday.isoformat()
        pay_year = period.payday.year if period.payday else period.period_start.year
        if period.tax_year_used and period.tax_year_used != pay_year:
            attrs["tax_rules_year"] = period.tax_year_used
        attrs.update(_breakdown_attrs(breakdown))
        adjustments = self.coordinator.adjustments_for(self._job_key, period.period_start, period.period_end)
        if adjustments:
            attrs["adjustments"] = [
                {"id": a.id, "date": a.day.isoformat(), "amount": a.amount, "description": a.description}
                for a in adjustments
            ]
        manual = self.coordinator.manual_shifts_for(self._job_key, period.period_start, period.period_end)
        if manual:
            tz = self.coordinator.tz
            attrs["manual_shifts"] = [
                {
                    "id": m.id,
                    "date": m.start.astimezone(tz).date().isoformat(),
                    "start": m.start.astimezone(tz).strftime("%H:%M"),
                    "end": m.end.astimezone(tz).strftime("%H:%M"),
                    "break": m.break_minutes,
                    "description": m.description,
                    "in_calendar": m.id in self.coordinator.manual_in_calendar,
                }
                for m in manual
            ]
        if self._kind.key != "net":
            attrs["shift_list"] = [
                {
                    "date": s.start.date().isoformat(),
                    "start": s.start.strftime("%H:%M"),
                    "end": s.end.strftime("%H:%M"),
                    "paid_hours": _r(s.paid_hours),
                    "base": _r(s.base),
                    "ob": _r(s.ob),
                    "done": s.done,
                    **({"manual": s.manual_id} if s.manual_id else {}),
                }
                for s in period.shifts
            ]
        warnings = list(job.warnings)
        if self._job_key in self.coordinator.errors:
            warnings.append(f"calendar read failed: {self.coordinator.errors[self._job_key]}")
        if warnings:
            attrs["warnings"] = warnings
        return attrs


class TotalSensor(_Base):
    def __init__(self, coordinator: ShiftPayCoordinator, kind: Kind) -> None:
        super().__init__(coordinator, kind)
        self._attr_unique_id = f"{DOMAIN}_{TOTAL_KEY}_{kind.key}"
        self._attr_name = f"Shift pay total {kind.label}"

    def _all(self) -> dict[str, tuple[JobResult, PayBreakdown]]:
        out = {}
        for key, result in (self.coordinator.data or {}).items():
            selected = self._breakdown(result)
            if selected is not None:
                out[key] = selected
        return out

    @property
    def available(self) -> bool:
        return bool(self._all())

    @property
    def native_value(self) -> float | None:
        selected = self._all()
        if not selected:
            return None
        return _r(sum(self._kind.value(b) for _, b in selected.values()))

    @property
    def last_reset(self):
        selected = self._all()
        if not selected or not self._kind.running:
            return None
        return min(p.period_start for p, _ in selected.values())

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        selected = self._all()
        if not selected or not self._kind.detailed:
            return None
        names = {j.key: j.name for j in self.coordinator.jobs}
        per_job = {}
        totals = {"gross": 0.0, "tax": 0.0, "ob_pay": 0.0, "hours": 0.0,
                  "vacation_pay": 0.0, "vacation_pay_accrued_not_paid": 0.0}
        for key, (_, b) in selected.items():
            per_job[names.get(key, key)] = _r(b.net)
            totals["gross"] += b.gross
            totals["tax"] += b.tax
            totals["ob_pay"] += b.ob_total
            totals["hours"] += b.hours
            totals["vacation_pay" if b.vacation_paid else "vacation_pay_accrued_not_paid"] += b.vacation
        attrs: dict[str, Any] = {k: _r(v) for k, v in totals.items()}
        attrs["net_per_job"] = per_job
        table_jobs = [j for j in self.coordinator.jobs if j.tax_mode == "table" and j.key in selected]
        if len(table_jobs) >= 2:
            # Each employer applies grundavdrag and jobbskatteavdrag on its own share,
            # so together they withhold less than the table would on the combined pay.
            first = next(iter(selected.values()))[0]
            year = first.payday.year if first.payday else first.period_start.year
            combined = monthly_table_tax(totals["gross"], table_jobs[0].tax_table or 34, year)
            attrs["tax_if_one_employer"] = combined
            attrs["possible_underwithholding"] = _r(max(0.0, combined - totals["tax"]))
        missing = [names[k] for k in names if k not in selected]
        if missing:
            attrs["missing_jobs"] = missing
        return attrs


class GoalRemainingSensor(CoordinatorEntity[ShiftPayCoordinator], SensorEntity):
    """Net SEK still missing to reach the goal, after the shifts already booked."""

    _attr_name = "Shift pay goal remaining"
    _attr_unique_id = f"{DOMAIN}_goal_remaining"
    _unrecorded_attributes = frozenset({"jobs", "entities"})
    _attr_icon = "mdi:flag-checkered"
    _attr_device_class = SensorDeviceClass.MONETARY
    _attr_native_unit_of_measurement = CURRENCY
    _attr_suggested_display_precision = 0

    def __init__(self, coordinator: ShiftPayCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_device_info = device_info(coordinator.config_entry.entry_id)

    @property
    def available(self) -> bool:
        return bool(self.coordinator.data)

    @property
    def native_value(self) -> float | None:
        if not self.coordinator.data:
            return None
        return _r(plan_goal(self.coordinator.goal, self.coordinator.jobs, self.coordinator.data).remaining)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        if not self.coordinator.data:
            return None
        plan = plan_goal(self.coordinator.goal, self.coordinator.jobs, self.coordinator.data)
        names = {j.key: j.name for j in self.coordinator.jobs}
        return {
            "goal": _r(plan.goal),
            "net_booked_shifts": _r(plan.projected_net),
            "net_so_far": _r(plan.so_far_net),
            "progress_percent": round(plan.progress_percent, 1),
            "extra_shifts_needed": {names[k]: g.shifts_needed for k, g in plan.jobs.items()},
            # Lets the dashboard card find every Shift Pay entity, whatever they're renamed to.
            "jobs": [
                {"name": j.name, "key": j.key, **self._entity_ids(j.key)} for j in self.coordinator.jobs
            ],
            "entities": {
                **self._entity_ids(TOTAL_KEY),
                "goal": self._lookup("number", f"{DOMAIN}_goal_net"),
            },
        }

    def _lookup(self, platform: str, unique_id: str) -> str | None:
        return er.async_get(self.hass).async_get_entity_id(platform, DOMAIN, unique_id)

    def _entity_ids(self, key: str) -> dict[str, str | None]:
        ids = {kind.key: self._lookup("sensor", f"{DOMAIN}_{key}_{kind.key}") for kind in KINDS}
        if key != TOTAL_KEY:
            ids["shifts_needed"] = self._lookup("sensor", f"{DOMAIN}_{key}_shifts_needed")
        return ids


class ShiftsNeededSensor(CoordinatorEntity[ShiftPayCoordinator], SensorEntity):
    """Extra shifts at this job alone that would reach the goal."""

    _attr_icon = "mdi:calendar-plus"
    _attr_native_unit_of_measurement = "shifts"

    def __init__(self, coordinator: ShiftPayCoordinator, job_key: str, job_name: str) -> None:
        super().__init__(coordinator)
        self._job_key = job_key
        self._attr_device_info = device_info(coordinator.config_entry.entry_id)
        self._attr_unique_id = f"{DOMAIN}_{job_key}_shifts_needed"
        self._attr_name = f"{job_name} shifts needed for goal"

    def _plan(self):
        data = self.coordinator.data or {}
        if self._job_key not in data:
            return None
        return plan_goal(self.coordinator.goal, self.coordinator.jobs, data).jobs.get(self._job_key)

    @property
    def available(self) -> bool:
        return self._plan() is not None

    @property
    def native_value(self) -> int | None:
        plan = self._plan()
        return plan.shifts_needed if plan else None

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        plan = self._plan()
        if plan is None:
            return None
        return {
            "avg_shift_hours": _r(plan.avg_shift_hours),
            "avg_shift_gross": _r(plan.avg_shift_gross),
            "net_per_extra_shift": _r(plan.net_first_extra_shift),
            "based_on": plan.based_on,
        }
