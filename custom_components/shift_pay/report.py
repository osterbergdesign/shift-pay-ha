"""Plain dicts of pay results, shared by the sensors and the get_period action."""

from __future__ import annotations

from typing import Any
from zoneinfo import ZoneInfo

from .pay import Adjustment, JobConfig, JobResult, ManualShift, PayBreakdown


def r2(x: float) -> float:
    return round(x, 2)


def breakdown_dict(b: PayBreakdown) -> dict[str, Any]:
    out = {
        "hours": r2(b.hours),
        "base_pay": r2(b.base),
        "ob_pay": r2(b.ob_total),
        "ob_breakdown": {name: {"hours": r2(h), "kr": r2(kr)} for name, (h, kr) in b.ob.items()},
        "gross": r2(b.gross),
        "tax": r2(b.tax),
        "net": r2(b.net),
        "shifts": b.shifts,
    }
    if b.extras:
        out["adjustments_total"] = r2(b.extras)
    if b.vacation_paid:
        out["vacation_pay"] = r2(b.vacation)
    else:
        out["vacation_pay_accrued_not_paid"] = r2(b.vacation)
    return out


def period_dict(
    job: JobConfig,
    period: JobResult,
    breakdown: PayBreakdown,
    *,
    tz: ZoneInfo,
    adjustments: list[Adjustment],
    manual: list[ManualShift],
    in_calendar: set[str],
    error: str | None = None,
    include_shifts: bool = True,
) -> dict[str, Any]:
    """Everything about one job in one pay period: what the sensors and the card show."""
    out: dict[str, Any] = {
        "period_start": period.period_start.isoformat(),
        "period_end": period.period_end.isoformat(),
        "hourly_rate": job.hourly_for(period.period_start.date()),
        "agreement": job.agreement,
        "vacation_pay_percent": job.vacation_pay_percent,
        "tax_mode": f"table {job.tax_table}" if job.tax_mode == "table" else f"{job.tax_percent:g} %",
    }
    if period.payday:
        out["payday"] = period.payday.isoformat()
    pay_year = period.payday.year if period.payday else period.period_start.year
    if period.tax_year_used and period.tax_year_used != pay_year:
        out["tax_rules_year"] = period.tax_year_used
    out.update(breakdown_dict(breakdown))
    if adjustments:
        out["adjustments"] = [
            {"id": a.id, "date": a.day.isoformat(), "amount": a.amount, "description": a.description}
            for a in adjustments
        ]
    if manual:
        out["manual_shifts"] = [
            {
                "id": m.id,
                "date": m.start.astimezone(tz).date().isoformat(),
                "start": m.start.astimezone(tz).strftime("%H:%M"),
                "end": m.end.astimezone(tz).strftime("%H:%M"),
                "break": m.break_minutes,
                "description": m.description,
                "in_calendar": m.id in in_calendar,
            }
            for m in manual
        ]
    if include_shifts:
        out["shift_list"] = [
            {
                "date": s.start.date().isoformat(),
                "start": s.start.strftime("%H:%M"),
                "end": s.end.strftime("%H:%M"),
                "paid_hours": r2(s.paid_hours),
                "base": r2(s.base),
                "ob": r2(s.ob),
                "done": s.done,
                **({"manual": s.manual_id} if s.manual_id else {}),
            }
            for s in period.shifts
        ]
    warnings = list(job.warnings)
    if error:
        warnings.append(f"calendar read failed: {error}")
    if warnings:
        out["warnings"] = warnings
    return out
