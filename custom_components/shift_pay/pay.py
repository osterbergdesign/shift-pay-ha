"""Pay calculation engine for Shift Pay.

Pure Python, no Home Assistant imports, so it can be tested on its own.

What it does, per job and pay period:
  * turns calendar events into shifts (all-day events are ignored)
  * removes unpaid breaks (rules in the config, or "rast 30" / "rast 12:00-12:30"
    written in the event title or description)
  * splits every worked minute into OB bands and picks the best-paying band
  * adds semesterersättning (vacation pay) on base + OB
  * withholds tax either by the Skatteverket table formula (column 1, under 66)
    or as a flat percentage (sidoinkomst, usually 30 %)
"""

from __future__ import annotations

import calendar
import functools
import math
import re
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo

UTC = timezone.utc


class ConfigError(ValueError):
    """Raised when the YAML configuration is invalid."""


# ---------------------------------------------------------------------------
# Swedish calendar
# ---------------------------------------------------------------------------

WEEKDAY_TOKENS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
SPECIAL_TOKENS = frozenset(
    {
        "weekday",  # Monday-Friday
        "weekend",  # Saturday-Sunday
        "holiday",  # allmän helgdag (not ordinary Sundays; use "sun" for those)
        "day_before_holiday",
        "day_after_holiday",
        "day_after_storhelg",
        "storhelg",  # påsk (långfredag-annandag), midsommar, jul, nyår incl. aftnar
        "julafton",
        "nyarsafton",
        "midsommarafton",
        "paskafton",
        "trettondagsafton",
        "valborgsmassoafton",
        "allhelgonaafton",
    }
)
ALL_DAY_TOKENS = frozenset(WEEKDAY_TOKENS) | SPECIAL_TOKENS


def easter_sunday(year: int) -> date:
    """Gregorian Easter Sunday (anonymous Gregorian algorithm)."""
    a = year % 19
    b, c = divmod(year, 100)
    d, e = divmod(b, 4)
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month, day = divmod(h + l - 7 * m + 114, 31)
    return date(year, month, day + 1)


def _first_saturday_from(d: date) -> date:
    return d + timedelta(days=(5 - d.weekday()) % 7)


@functools.lru_cache(maxsize=32)
def _year_tags(year: int) -> dict[date, frozenset[str]]:
    easter = easter_sunday(year)
    one = timedelta(days=1)
    midsommardagen = _first_saturday_from(date(year, 6, 20))
    alla_helgons = _first_saturday_from(date(year, 10, 31))

    holidays = {
        date(year, 1, 1),  # nyårsdagen
        date(year, 1, 6),  # trettondedag jul
        easter - 2 * one,  # långfredagen
        easter,  # påskdagen
        easter + one,  # annandag påsk
        date(year, 5, 1),  # första maj
        easter + 39 * one,  # Kristi himmelsfärdsdag
        easter + 49 * one,  # pingstdagen
        date(year, 6, 6),  # nationaldagen
        midsommardagen,
        alla_helgons,
        date(year, 12, 25),  # juldagen
        date(year, 12, 26),  # annandag jul
    }
    storhelg = {
        easter - 2 * one,
        easter - one,
        easter,
        easter + one,
        midsommardagen - one,
        midsommardagen,
        date(year, 12, 24),
        date(year, 12, 25),
        date(year, 12, 26),
        date(year, 12, 31),
        date(year, 1, 1),
    }

    tags: dict[date, set[str]] = defaultdict(set)
    for d in holidays:
        tags[d].add("holiday")
    for d in storhelg:
        tags[d].add("storhelg")
    tags[date(year, 12, 24)].add("julafton")
    tags[date(year, 12, 31)].add("nyarsafton")
    tags[midsommardagen - one].add("midsommarafton")
    tags[easter - one].add("paskafton")
    tags[date(year, 1, 5)].add("trettondagsafton")
    tags[date(year, 4, 30)].add("valborgsmassoafton")
    tags[alla_helgons - one].add("allhelgonaafton")
    return {d: frozenset(t) for d, t in tags.items()}


@functools.lru_cache(maxsize=1024)
def day_tokens(d: date) -> frozenset[str]:
    """All day tokens that apply to a local calendar date."""
    tokens = set(_year_tags(d.year).get(d, ()))
    tokens.add(WEEKDAY_TOKENS[d.weekday()])
    tokens.add("weekday" if d.weekday() < 5 else "weekend")
    nxt = d + timedelta(days=1)
    if "holiday" in _year_tags(nxt.year).get(nxt, ()):
        tokens.add("day_before_holiday")
    prev_tags = _year_tags((d - timedelta(days=1)).year).get(d - timedelta(days=1), ())
    if "holiday" in prev_tags:
        tokens.add("day_after_holiday")
    if "storhelg" in prev_tags:
        tokens.add("day_after_storhelg")
    return frozenset(tokens)


def swedish_holidays(year: int) -> list[date]:
    """Allmänna helgdagar for a year (ordinary Sundays excluded)."""
    return sorted(d for d, t in _year_tags(year).items() if "holiday" in t)


# ---------------------------------------------------------------------------
# Config model
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ObRule:
    """One OB band. end_min <= start_min means it runs past midnight."""

    name: str
    days: frozenset[str]
    start_min: int
    end_min: int
    percent: float | None = None
    amount: float | None = None

    @property
    def wraps(self) -> bool:
        return self.end_min <= self.start_min

    def rate(self, hourly: float) -> float:
        if self.percent is not None:
            return hourly * self.percent / 100.0
        return float(self.amount or 0.0)

    def matches(self, local_dt: datetime) -> bool:
        d = local_dt.date()
        minute = local_dt.hour * 60 + local_dt.minute + local_dt.second / 60.0
        if not self.wraps:
            return self.start_min <= minute < self.end_min and bool(
                self.days & day_tokens(d)
            )
        if minute >= self.start_min and self.days & day_tokens(d):
            return True
        if minute < self.end_min and self.days & day_tokens(d - timedelta(days=1)):
            return True
        return False


@dataclass(frozen=True)
class BreakRule:
    over_minutes: float
    minutes: float


@dataclass(frozen=True)
class RateChange:
    start: date
    hourly_rate: float


@dataclass
class JobConfig:
    name: str
    key: str
    calendars: list[str]
    hourly_rate: float
    ob_rules: list[ObRule]
    vacation_pay_percent: float
    tax_mode: str  # "table" or "percent"
    tax_table: int | None = None
    tax_percent: float | None = None
    breaks: list[BreakRule] = field(default_factory=list)
    break_position: str = "middle"
    period_start_day: int = 1
    payday: int = 25  # day of the month after the period when the pay arrives
    rate_changes: list[RateChange] = field(default_factory=list)
    include_filter: re.Pattern[str] | None = None
    exclude_filter: re.Pattern[str] | None = None
    agreement: str = "custom"
    warnings: list[str] = field(default_factory=list)
    vacation_paid_monthly: bool = True
    typical_shift_hours: float = 6.0

    def hourly_for(self, d: date) -> float:
        rate = self.hourly_rate
        for change in self.rate_changes:  # sorted ascending
            if change.start <= d:
                rate = change.hourly_rate
        return rate


@dataclass(frozen=True)
class Adjustment:
    """A manual kr amount added to a job's pay (bonus, mertid supplement, deduction)."""

    id: str
    job_key: str
    day: date
    amount: float  # gross kr, negative for a deduction
    description: str = ""
    vacation_pay: bool = True  # include in the semesterersättning base

    def as_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "job": self.job_key,
            "date": self.day.isoformat(),
            "amount": self.amount,
            "description": self.description,
            "vacation_pay": self.vacation_pay,
        }


def parse_adjustment(data: dict[str, Any], jobs: list["JobConfig"], new_id: str | None = None) -> Adjustment:
    job_ref = str(data.get("job", "")).strip()
    job = next((j for j in jobs if job_ref.lower() in (j.name.lower(), j.key)), None)
    if job is None:
        raise ConfigError(f"unknown job {job_ref!r}; use one of {[j.name for j in jobs]}")
    if "amount" not in data:
        raise ConfigError("'amount' is required")
    day = _parse_date(data.get("date") or date.today(), "date")
    vacation = data.get("vacation_pay", True)
    if not isinstance(vacation, bool):
        raise ConfigError("'vacation_pay' must be true or false")
    return Adjustment(
        id=str(data.get("id") or new_id or ""),
        job_key=job.key,
        day=day,
        amount=_parse_float(data["amount"], "amount"),
        description=str(data.get("description") or ""),
        vacation_pay=vacation,
    )


@dataclass(frozen=True)
class ManualShift:
    """A shift added by hand because the work calendar missed it."""

    id: str
    job_key: str
    start: datetime  # aware
    end: datetime  # aware
    break_minutes: int | None = None  # None: use the job's break rules
    description: str = ""

    def as_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "job": self.job_key,
            "start": self.start.isoformat(),
            "end": self.end.isoformat(),
            "break": self.break_minutes,
            "description": self.description,
        }

    def to_shift(self) -> "Shift":
        # Only the break goes into the text the break parser reads, so a note
        # like "lunch with Sara" can never change the paid time.
        text = "" if self.break_minutes is None else f"rast {self.break_minutes}"
        return Shift(self.start, self.end, "", text, manual_id=self.id)


def _parse_moment(value: Any, day: date, tz: ZoneInfo, where: str) -> datetime:
    """A shift start or end: "HH:MM" on `day`, or a full ISO date-time."""
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=tz)
    text = str(value or "").strip()
    if "T" in text or (" " in text and "-" in text):
        try:
            moment = datetime.fromisoformat(text.replace("Z", "+00:00"))
        except ValueError as err:
            raise ConfigError(f"{where}: expected 17:00 or 2026-12-04T17:00, got {value!r}") from err
        return moment if moment.tzinfo else moment.replace(tzinfo=tz)
    minutes = _parse_hhmm(text[:5] if len(text) == 8 and text.count(":") == 2 else text, where)
    return datetime.combine(day, time(0, 0), tzinfo=tz) + timedelta(minutes=minutes)


def parse_manual_shift(
    data: dict[str, Any],
    jobs: list["JobConfig"],
    tz: ZoneInfo,
    today: date | None = None,
    new_id: str | None = None,
) -> ManualShift:
    job_ref = str(data.get("job", "")).strip()
    job = next((j for j in jobs if job_ref.lower() in (j.name.lower(), j.key)), None)
    if job is None:
        raise ConfigError(f"unknown job {job_ref!r}; use one of {[j.name for j in jobs]}")
    if not data.get("start") or not data.get("end"):
        raise ConfigError("'start' and 'end' are required, e.g. 17:00 and 22:30")
    day = _parse_date(data.get("date") or today or date.today(), "date")
    start = _parse_moment(data["start"], day, tz, "start")
    end = _parse_moment(data["end"], start.astimezone(tz).date(), tz, "end")
    if end <= start:  # a night shift that ends after midnight
        end += timedelta(days=1)
    if end - start > timedelta(hours=24):
        raise ConfigError("a shift can't be longer than 24 hours")
    raw_break = data.get("break")
    break_minutes: int | None = None
    if raw_break not in (None, "", "auto"):
        value = _parse_float(raw_break, "break")
        if value < 0 or value != int(value):
            raise ConfigError("'break' must be whole minutes, 0 or more")
        break_minutes = int(value)
        if break_minutes >= (end - start).total_seconds() / 60:
            raise ConfigError("the break is as long as the whole shift")
    return ManualShift(
        id=str(data.get("id") or new_id or ""),
        job_key=job.key,
        start=start,
        end=end,
        break_minutes=break_minutes,
        description=str(data.get("description") or "").strip(),
    )


@dataclass
class AppConfig:
    jobs: list[JobConfig]
    scan_interval_minutes: float = 5.0
    goal_net: float = 0.0


PRESETS: dict[str, dict[str, Any]] = {
    # Detaljhandelsavtalet, Svensk Handel - Handels, 1 Apr 2025 - 31 Mar 2027.
    # § 8.1: Mon-Fri 18.15-20.00 50 %, Mon-Fri after 20.00 70 %,
    # Saturdays after 12.00 100 %, Sundays and helgdagar 100 %.
    # Jul-, nyårs- and midsommarafton count as Saturdays.
    # OB is a percentage of timlönen. § 14.6 A: semesterlön 13 %.
    "handels_detaljhandel": {
        "vacation_pay_percent": 13.0,
        "ob_rules": [
            {"name": "OB 50 %", "days": ["weekday"], "from": "18:15", "to": "20:00", "percent": 50},
            {"name": "OB 70 %", "days": ["weekday"], "from": "20:00", "to": "24:00", "percent": 70},
            {
                "name": "OB 100 % lördag",
                "days": ["sat", "julafton", "nyarsafton", "midsommarafton"],
                "from": "12:00",
                "to": "24:00",
                "percent": 100,
            },
            {
                "name": "OB 100 % sön/helgdag",
                "days": ["sun", "holiday"],
                "from": "00:00",
                "to": "24:00",
                "percent": 100,
            },
        ],
    },
    # Bensin- och garageavtalet, Motorbranschens Arbetsgivareförbund - Transport.
    # OB is fixed kr per hour in three tiers:
    #   enkelt:     Mon-Fri 00-07 and 19-24 (not Monday 00-07)
    #   dubbelt:    Monday 00-07, Saturday and Sunday all day
    #   tredubbelt: storhelger and röda dagar all day, plus 00-07 the day after
    # Amounts for 2026/27: enkel 41.98 kr; dubbel and storhelg follow the agreement's
    # 1:2:3 ratio. Override with ob_amounts when they change (usually 1 May).
    "bensin_garage": {
        "vacation_pay_percent": 12.0,
        "ob_amounts": {"enkel": 41.98, "dubbel": 83.96, "storhelg": 125.94},
        "ob_rules": [
            {"name": "OB enkel", "days": ["weekday"], "from": "19:00", "to": "24:00", "tier": "enkel"},
            {"name": "OB enkel", "days": ["weekday"], "from": "00:00", "to": "07:00", "tier": "enkel"},
            {"name": "OB dubbel", "days": ["mon"], "from": "00:00", "to": "07:00", "tier": "dubbel"},
            {"name": "OB dubbel", "days": ["weekend"], "from": "00:00", "to": "24:00", "tier": "dubbel"},
            {"name": "OB storhelg", "days": ["storhelg", "holiday"], "from": "00:00", "to": "24:00", "tier": "storhelg"},
            {
                "name": "OB storhelg",
                "days": ["day_after_holiday", "day_after_storhelg"],
                "from": "00:00",
                "to": "07:00",
                "tier": "storhelg",
            },
        ],
    },
}

_TIME_RE = re.compile(r"^(\d{1,2}):(\d{2})$")


def _parse_hhmm(value: Any, where: str) -> int:
    match = _TIME_RE.match(str(value).strip())
    if not match:
        raise ConfigError(f"{where}: time must look like 18:15, got {value!r}")
    hours, minutes = int(match.group(1)), int(match.group(2))
    if minutes > 59 or hours > 24 or (hours == 24 and minutes):
        raise ConfigError(f"{where}: invalid time {value!r}")
    return hours * 60 + minutes


def _parse_float(value: Any, where: str) -> float:
    try:
        return float(str(value).replace(",", "."))
    except (TypeError, ValueError) as err:
        raise ConfigError(f"{where}: expected a number, got {value!r}") from err


def _parse_date(value: Any, where: str) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value).strip())
    except ValueError as err:
        raise ConfigError(f"{where}: expected a date like 2027-04-01, got {value!r}") from err


def _slug(text: str) -> str:
    table = str.maketrans({"å": "a", "ä": "a", "ö": "o", "Å": "a", "Ä": "a", "Ö": "o"})
    slug = re.sub(r"[^a-z0-9]+", "_", text.translate(table).lower()).strip("_")
    return slug or "job"


def _parse_rule(raw: Any, where: str) -> ObRule:
    if not isinstance(raw, dict):
        raise ConfigError(f"{where}: each OB rule must be a mapping")
    name = str(raw.get("name") or where)
    days_raw = raw.get("days")
    if isinstance(days_raw, str):
        days_raw = [days_raw]
    if not days_raw:
        raise ConfigError(f"{where}: 'days' is required")
    days = frozenset(str(d).strip().lower() for d in days_raw)
    unknown = days - ALL_DAY_TOKENS
    if unknown:
        raise ConfigError(
            f"{where}: unknown day token(s) {sorted(unknown)}; "
            f"valid: {sorted(ALL_DAY_TOKENS)}"
        )
    start = _parse_hhmm(raw.get("from", "00:00"), f"{where}.from")
    end = _parse_hhmm(raw.get("to", "24:00"), f"{where}.to")
    has_pct, has_amt = "percent" in raw, "amount" in raw
    if has_pct == has_amt:
        raise ConfigError(f"{where}: give exactly one of 'percent' or 'amount'")
    if has_pct:
        return ObRule(name, days, start, end, percent=_parse_float(raw["percent"], f"{where}.percent"))
    return ObRule(name, days, start, end, amount=_parse_float(raw["amount"], f"{where}.amount"))


def parse_job(raw: Any, index: int) -> JobConfig:
    where = f"jobs[{index}]"
    if not isinstance(raw, dict):
        raise ConfigError(f"{where}: must be a mapping")
    if not raw.get("name"):
        raise ConfigError(f"{where}: 'name' is required")
    name = str(raw["name"])
    cal_raw = raw.get("calendar", raw.get("calendars"))
    if not cal_raw:
        raise ConfigError(f"{where}: 'calendar' is required")
    calendars = [str(c) for c in (cal_raw if isinstance(cal_raw, list) else [cal_raw])]
    for c in calendars:
        if not c.startswith("calendar."):
            raise ConfigError(f"{where}.calendar: must be calendar entity ids, got {c!r}")

    agreement = str(raw.get("agreement", "custom")).lower()
    if agreement != "custom" and agreement not in PRESETS:
        raise ConfigError(
            f"{where}.agreement: unknown agreement {agreement!r}; "
            f"use one of {sorted(PRESETS)} or 'custom'"
        )
    preset = PRESETS.get(agreement, {})

    if "hourly_rate" not in raw:
        raise ConfigError(f"{where}: 'hourly_rate' is required")
    hourly = _parse_float(raw["hourly_rate"], f"{where}.hourly_rate")

    rules_raw = raw.get("ob_rules", preset.get("ob_rules", []))
    if not isinstance(rules_raw, list):
        raise ConfigError(f"{where}.ob_rules: must be a list")
    amounts = dict(preset.get("ob_amounts", {}))
    if raw.get("ob_amounts") is not None:
        if not isinstance(raw["ob_amounts"], dict):
            raise ConfigError(f"{where}.ob_amounts: must be a mapping like {{enkel: 41.98}}")
        amounts.update({str(k).lower(): v for k, v in raw["ob_amounts"].items()})
    resolved = []
    for i, r in enumerate(rules_raw):
        if isinstance(r, dict) and "tier" in r and "amount" not in r and "percent" not in r:
            tier = str(r["tier"]).lower()
            if tier not in amounts:
                raise ConfigError(f"{where}.ob_rules[{i}]: no amount for tier {tier!r}; add it under ob_amounts")
            r = {k: v for k, v in r.items() if k != "tier"} | {"amount": amounts[tier]}
        elif isinstance(r, dict):
            r = {k: v for k, v in r.items() if k != "tier"}
        resolved.append(r)
    rules = [_parse_rule(r, f"{where}.ob_rules[{i}]") for i, r in enumerate(resolved)]

    vacation = _parse_float(
        raw.get("vacation_pay_percent", preset.get("vacation_pay_percent", 12.0)),
        f"{where}.vacation_pay_percent",
    )

    paid_monthly = raw.get("vacation_pay_paid_monthly", True)
    if not isinstance(paid_monthly, bool):
        raise ConfigError(f"{where}.vacation_pay_paid_monthly: use true or false")

    tax_raw = raw.get("tax")
    if not isinstance(tax_raw, dict) or ("table" in tax_raw) == ("percent" in tax_raw):
        raise ConfigError(f"{where}.tax: use either 'tax: {{table: 34}}' or 'tax: {{percent: 30}}'")
    if "table" in tax_raw:
        table = int(_parse_float(tax_raw["table"], f"{where}.tax.table"))
        if not 25 <= table <= 45:
            raise ConfigError(f"{where}.tax.table: expected a table number like 34, got {table}")
        tax_mode, tax_table, tax_percent = "table", table, None
    else:
        tax_mode, tax_table = "percent", None
        tax_percent = _parse_float(tax_raw["percent"], f"{where}.tax.percent")

    breaks = []
    for i, b in enumerate(raw.get("breaks", []) or []):
        if not isinstance(b, dict) or "over_hours" not in b or "minutes" not in b:
            raise ConfigError(f"{where}.breaks[{i}]: needs 'over_hours' and 'minutes'")
        breaks.append(
            BreakRule(
                over_minutes=_parse_float(b["over_hours"], f"{where}.breaks[{i}].over_hours") * 60,
                minutes=_parse_float(b["minutes"], f"{where}.breaks[{i}].minutes"),
            )
        )
    breaks.sort(key=lambda b: b.over_minutes)

    position = str(raw.get("break_position", "middle")).lower()
    if position not in ("middle", "start", "end"):
        raise ConfigError(f"{where}.break_position: use middle, start or end")

    psd = int(_parse_float(raw.get("period_start_day", 1), f"{where}.period_start_day"))
    if not 1 <= psd <= 28:
        raise ConfigError(f"{where}.period_start_day: must be 1-28")
    payday = int(_parse_float(raw.get("payday", 25), f"{where}.payday"))
    if not 1 <= payday <= 31:
        raise ConfigError(f"{where}.payday: must be 1-31")

    changes = []
    for i, c in enumerate(raw.get("rate_changes", []) or []):
        if not isinstance(c, dict) or "from" not in c or "hourly_rate" not in c:
            raise ConfigError(f"{where}.rate_changes[{i}]: needs 'from' and 'hourly_rate'")
        changes.append(
            RateChange(
                _parse_date(c["from"], f"{where}.rate_changes[{i}].from"),
                _parse_float(c["hourly_rate"], f"{where}.rate_changes[{i}].hourly_rate"),
            )
        )
    changes.sort(key=lambda c: c.start)

    def _regex(key: str) -> re.Pattern[str] | None:
        if not raw.get(key):
            return None
        try:
            return re.compile(str(raw[key]), re.IGNORECASE)
        except re.error as err:
            raise ConfigError(f"{where}.{key}: invalid regex: {err}") from err

    warnings = [
        f"OB rule '{r.name}' has amount 0 kr - fill in the rate from your payslip"
        for r in rules
        if r.amount is not None and r.amount == 0
    ]

    return JobConfig(
        name=name,
        key=_slug(name),
        calendars=calendars,
        hourly_rate=hourly,
        ob_rules=rules,
        vacation_pay_percent=vacation,
        tax_mode=tax_mode,
        tax_table=tax_table,
        tax_percent=tax_percent,
        breaks=breaks,
        break_position=position,
        period_start_day=psd,
        payday=payday,
        rate_changes=changes,
        include_filter=_regex("include_filter"),
        exclude_filter=_regex("exclude_filter"),
        agreement=agreement,
        warnings=warnings,
        vacation_paid_monthly=paid_monthly,
        typical_shift_hours=_parse_float(raw.get("typical_shift_hours", 6), f"{where}.typical_shift_hours"),
    )


def parse_config(raw: Any) -> AppConfig:
    if not isinstance(raw, dict):
        raise ConfigError("shift_pay: configuration must be a mapping")
    jobs_raw = raw.get("jobs")
    if not isinstance(jobs_raw, list) or not jobs_raw:
        raise ConfigError("shift_pay: 'jobs' must be a non-empty list")
    jobs = [parse_job(j, i) for i, j in enumerate(jobs_raw)]
    keys = [j.key for j in jobs]
    if len(set(keys)) != len(keys):
        raise ConfigError("shift_pay: job names must be unique")
    scan = _parse_float(raw.get("scan_interval_minutes", 5), "scan_interval_minutes")
    if scan < 1:
        raise ConfigError("scan_interval_minutes: must be at least 1")
    goal = _parse_float(raw.get("goal_net", 0), "goal_net")
    return AppConfig(jobs=jobs, scan_interval_minutes=scan, goal_net=max(0.0, goal))


# ---------------------------------------------------------------------------
# Shifts
# ---------------------------------------------------------------------------


@dataclass
class Shift:
    start: datetime  # aware
    end: datetime  # aware
    summary: str = ""
    description: str = ""
    manual_id: str = ""  # set for shifts added by hand


_BREAK_WORDS = r"(?:rast|break|lunch|obetald)"
BREAK_RANGE_RE = re.compile(
    _BREAK_WORDS + r"\s*:?\s*(\d{1,2})[:.](\d{2})\s*[-–]\s*(\d{1,2})[:.](\d{2})", re.IGNORECASE
)
BREAK_MINUTES_RE = re.compile(
    _BREAK_WORDS + r"\s*:?\s*(\d{1,3})(?![:.\d])\s*(?:min(?:uter|utes)?|m)?\b", re.IGNORECASE
)


def _to_datetime(value: Any, tz: ZoneInfo) -> datetime | None:
    """Parse a calendar start/end value. Returns None for all-day (date) values."""
    if isinstance(value, datetime):
        dt = value
    elif isinstance(value, date):
        return None
    elif isinstance(value, str):
        text = value.strip()
        if "T" not in text and " " not in text:
            return None  # date only -> all-day event
        try:
            dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
        except ValueError:
            return None
    else:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=tz)
    return dt


def shift_from_event(event: dict[str, Any], tz: ZoneInfo, job: JobConfig | None = None) -> Shift | None:
    start = _to_datetime(event.get("start"), tz)
    end = _to_datetime(event.get("end"), tz)
    if start is None or end is None or end <= start:
        return None
    summary = str(event.get("summary") or "")
    description = str(event.get("description") or "")
    if job is not None:
        text = f"{summary}\n{description}"
        if job.include_filter and not job.include_filter.search(text):
            return None
        if job.exclude_filter and job.exclude_filter.search(text):
            return None
    return Shift(start, end, summary, description)


def break_interval(shift: Shift, job: JobConfig, tz: ZoneInfo) -> tuple[datetime, datetime] | None:
    """The unpaid break inside a shift, as UTC datetimes, or None."""
    start = shift.start.astimezone(UTC)
    end = shift.end.astimezone(UTC)
    text = f"{shift.summary}\n{shift.description}"

    match = BREAK_RANGE_RE.search(text)
    if match:
        h1, m1, h2, m2 = (int(x) for x in match.groups())
        local_start = shift.start.astimezone(tz)
        day = local_start.date()
        b_start = datetime.combine(day, time(h1 % 24, m1), tzinfo=tz)
        if b_start.astimezone(UTC) < start:
            b_start = datetime.combine(day + timedelta(days=1), time(h1 % 24, m1), tzinfo=tz)
        b_end = datetime.combine(b_start.date(), time(h2 % 24, m2), tzinfo=tz)
        if b_end <= b_start:
            b_end = datetime.combine(b_start.date() + timedelta(days=1), time(h2 % 24, m2), tzinfo=tz)
        bs, be = max(start, b_start.astimezone(UTC)), min(end, b_end.astimezone(UTC))
        return (bs, be) if be > bs else None

    minute_matches = BREAK_MINUTES_RE.findall(text)
    duration_min = (end - start).total_seconds() / 60.0
    if minute_matches:
        minutes = float(sum(int(m) for m in minute_matches))
    else:
        minutes = 0.0
        for rule in job.breaks:  # ascending by threshold
            if duration_min > rule.over_minutes:
                minutes = rule.minutes
    minutes = min(minutes, duration_min)
    if minutes <= 0:
        return None
    length = timedelta(minutes=minutes)
    if job.break_position == "start":
        return start, start + length
    if job.break_position == "end":
        return end - length, end
    middle = start + (end - start) / 2
    return middle - length / 2, middle + length / 2


def worked_intervals(shift: Shift, job: JobConfig, tz: ZoneInfo) -> list[tuple[datetime, datetime]]:
    start = shift.start.astimezone(UTC)
    end = shift.end.astimezone(UTC)
    brk = break_interval(shift, job, tz)
    if brk is None:
        return [(start, end)]
    parts = [(start, brk[0]), (brk[1], end)]
    return [(a, b) for a, b in parts if b > a]


def _clip(intervals: list[tuple[datetime, datetime]], lo: datetime, hi: datetime) -> list[tuple[datetime, datetime]]:
    out = []
    for a, b in intervals:
        a2, b2 = max(a, lo), min(b, hi)
        if b2 > a2:
            out.append((a2, b2))
    return out


def _local_boundaries(d: date, job: JobConfig, tz: ZoneInfo) -> list[datetime]:
    """Midnights and OB rule edges for local date d, in UTC."""
    midnight = datetime.combine(d, time(0), tzinfo=tz)
    points = {midnight, datetime.combine(d + timedelta(days=1), time(0), tzinfo=tz)}
    for rule in job.ob_rules:
        points.add(midnight + timedelta(minutes=rule.start_min))
        end_day = d + timedelta(days=1) if rule.wraps else d
        points.add(datetime.combine(end_day, time(0), tzinfo=tz) + timedelta(minutes=rule.end_min))
    return [p.astimezone(UTC) for p in points]


def best_rule(local_dt: datetime, job: JobConfig, hourly: float) -> ObRule | None:
    best: ObRule | None = None
    best_rate = 0.0
    for rule in job.ob_rules:
        if rule.matches(local_dt):
            rate = rule.rate(hourly)
            if best is None or rate > best_rate:
                best, best_rate = rule, rate
    return best


# ---------------------------------------------------------------------------
# Pay
# ---------------------------------------------------------------------------


@dataclass
class PayBreakdown:
    hours: float = 0.0
    base: float = 0.0
    ob: dict[str, list[float]] = field(default_factory=dict)  # name -> [hours, kr]
    shifts: int = 0
    vacation: float = 0.0
    gross: float = 0.0
    tax: float = 0.0
    net: float = 0.0
    vacation_paid: bool = True  # False: earned but not part of this payout
    extras: float = 0.0  # manual adjustments, kr
    extras_vacation_base: float = 0.0

    @property
    def ob_total(self) -> float:
        return sum(v[1] for v in self.ob.values())

    def add_segment(self, hours: float, hourly: float, rule: ObRule | None) -> None:
        self.hours += hours
        self.base += hours * hourly
        if rule is not None:
            entry = self.ob.setdefault(rule.name, [0.0, 0.0])
            entry[0] += hours
            entry[1] += hours * rule.rate(hourly)


@dataclass
class ShiftDetail:
    start: datetime
    end: datetime
    paid_hours: float
    base: float
    ob: float
    done: bool
    manual_id: str = ""


@dataclass
class JobResult:
    job_key: str
    period_start: datetime
    period_end: datetime
    so_far: PayBreakdown
    projected: PayBreakdown
    shifts: list[ShiftDetail]
    tax_year_used: int | None = None
    previous: JobResult | None = None  # the pay period before this one
    payday: date | None = None  # when this period's pay arrives


_BANKS_CLOSED = frozenset({"holiday", "julafton", "nyarsafton", "midsommarafton"})


def payout_date(period_end: datetime, payday: int, tz: ZoneInfo) -> date:
    """When a period's pay arrives: `payday` in the month after the period's last day.

    A payday on a weekend, a public holiday, julafton, nyårsafton or midsommarafton
    moves back to the weekday before, as Swedish employers pay.
    """
    last = (period_end.astimezone(tz) - timedelta(days=1)).date()  # period_end is exclusive
    y, m = (last.year + 1, 1) if last.month == 12 else (last.year, last.month + 1)
    d = date(y, m, min(payday, calendar.monthrange(y, m)[1]))
    while d.weekday() >= 5 or _year_tags(d.year).get(d, frozenset()) & _BANKS_CLOSED:
        d -= timedelta(days=1)
    return d


def previous_period(period: tuple[datetime, datetime], start_day: int, tz: ZoneInfo) -> tuple[datetime, datetime]:
    return pay_period(period[0] - timedelta(days=1), start_day, tz)


def pay_period(now: datetime, start_day: int, tz: ZoneInfo) -> tuple[datetime, datetime]:
    """Local pay period [start, end) containing now."""
    local = now.astimezone(tz)
    y, m = local.year, local.month
    if local.day < start_day:
        m -= 1
        if m == 0:
            y, m = y - 1, 12
    start = datetime(y, m, start_day, tzinfo=tz)
    ny, nm = (y + 1, 1) if m == 12 else (y, m + 1)
    end = datetime(ny, nm, start_day, tzinfo=tz)
    return start, end


def _accumulate(intervals: list[tuple[datetime, datetime]], job: JobConfig, tz: ZoneInfo, into: PayBreakdown) -> tuple[float, float, float]:
    hours_sum = base_sum = ob_sum = 0.0
    for a, b in intervals:
        first = a.astimezone(tz).date() - timedelta(days=1)
        last = b.astimezone(tz).date()
        points = {a, b}
        d = first
        while d <= last:
            points.update(p for p in _local_boundaries(d, job, tz) if a < p < b)
            d += timedelta(days=1)
        ordered = sorted(points)
        for x, y in zip(ordered, ordered[1:]):
            hours = (y - x).total_seconds() / 3600.0
            local_mid = (x + (y - x) / 2).astimezone(tz)
            hourly = job.hourly_for(local_mid.date())
            rule = best_rule(local_mid, job, hourly)
            into.add_segment(hours, hourly, rule)
            hours_sum += hours
            base_sum += hours * hourly
            ob_sum += hours * rule.rate(hourly) if rule else 0.0
    return hours_sum, base_sum, ob_sum


def finalize(bd: PayBreakdown, job: JobConfig, year: int) -> None:
    bd.vacation = (bd.base + bd.ob_total + bd.extras_vacation_base) * job.vacation_pay_percent / 100.0
    bd.vacation_paid = job.vacation_paid_monthly
    bd.gross = bd.base + bd.ob_total + bd.extras + (bd.vacation if bd.vacation_paid else 0.0)
    bd.tax = tax_for(job, bd.gross, year)
    bd.net = bd.gross - bd.tax


def compute_job(
    job: JobConfig,
    shifts: list[Shift],
    now: datetime,
    tz: ZoneInfo,
    period: tuple[datetime, datetime] | None = None,
    adjustments: list[Adjustment] | tuple[Adjustment, ...] = (),
) -> JobResult:
    p_start, p_end = period or pay_period(now, job.period_start_day, tz)
    # The same shift in two calendars (work calendar + manual calendar) counts once.
    unique: dict[tuple[datetime, datetime], Shift] = {}
    for shift in shifts:
        unique.setdefault((shift.start.astimezone(UTC), shift.end.astimezone(UTC)), shift)
    shifts = list(unique.values())
    lo, hi = p_start.astimezone(UTC), p_end.astimezone(UTC)
    now_utc = min(max(now.astimezone(UTC), lo), hi)

    so_far, projected = PayBreakdown(), PayBreakdown()
    details: list[ShiftDetail] = []
    for shift in sorted(shifts, key=lambda s: s.start):
        intervals = _clip(worked_intervals(shift, job, tz), lo, hi)
        if not intervals:
            continue
        hours, base, ob = _accumulate(intervals, job, tz, projected)
        projected.shifts += 1
        done_part = _clip(intervals, lo, now_utc)
        if done_part:
            _accumulate(done_part, job, tz, so_far)
            so_far.shifts += 1
        details.append(
            ShiftDetail(
                start=shift.start.astimezone(tz),
                end=shift.end.astimezone(tz),
                paid_hours=hours,
                base=base,
                ob=ob,
                done=shift.end.astimezone(UTC) <= now.astimezone(UTC),
                manual_id=shift.manual_id,
            )
        )

    today = now.astimezone(tz).date()
    for adj in adjustments:
        if adj.job_key != job.key or not (p_start.date() <= adj.day < p_end.date()):
            continue
        targets = (projected, so_far) if adj.day <= today else (projected,)
        for bd in targets:
            bd.extras += adj.amount
            if adj.vacation_pay:
                bd.extras_vacation_base += adj.amount

    # Tax is withheld when the pay is paid out, so the payday's year picks the tax table:
    # December's shifts are paid in January and taxed with the new year's table.
    payday = payout_date(p_end, job.payday, tz)
    year = payday.year
    finalize(so_far, job, year)
    finalize(projected, job, year)
    used = tax_params_for(year)[0] if job.tax_mode == "table" else None
    return JobResult(job.key, p_start, p_end, so_far, projected, details, used, payday=payday)


# ---------------------------------------------------------------------------
# Swedish preliminary tax (skattetabell, column 1: wages, under 66)
# Source: Skatteverket, Teknisk beskrivning för skattetabeller 2026 (SKV 433, utgåva 36)
# ---------------------------------------------------------------------------

TAX_PARAMS: dict[int, dict[str, float]] = {
    2026: {
        "pbb": 59_200,  # prisbasbelopp
        "ibb": 83_400,  # inkomstbasbelopp
        "skiktgrans": 643_000,  # statlig skatt above this (after grundavdrag)
        "public_service_max": 1_184,
        "fees_pp": 1.16,  # begravnings- + trossamfundsavgift inside the table rate
        "fi_reduction_max": 1_500,  # skattereduktion för förvärvsinkomst
    },
}


def tax_params_for(year: int) -> tuple[int, dict[str, float]]:
    if year in TAX_PARAMS:
        return year, TAX_PARAMS[year]
    known = sorted(TAX_PARAMS)
    pick = max((y for y in known if y <= year), default=known[0])
    return pick, TAX_PARAMS[pick]


def _round_up_100(x: float) -> int:
    return int(math.ceil(x / 100.0 - 1e-9) * 100)


def _round_down_100(x: float) -> int:
    return int(math.floor(x / 100.0 + 1e-9) * 100)


def grundavdrag(ffi: float, pbb: float) -> int:
    if ffi <= 0:
        return 0
    if ffi <= 0.99 * pbb:
        ga = 0.423 * pbb
    elif ffi <= 2.72 * pbb:
        ga = 0.423 * pbb + 0.20 * (ffi - 0.99 * pbb)
    elif ffi <= 3.11 * pbb:
        ga = 0.77 * pbb
    elif ffi <= 7.88 * pbb:
        ga = 0.77 * pbb - 0.10 * (ffi - 3.11 * pbb)
    else:
        ga = 0.293 * pbb
    return int(min(_round_up_100(ga), ffi))


def jobbskatteavdrag(ai: float, ga: float, ki: float, pbb: float) -> int:
    """Skattereduktion för arbetsinkomst (under 66). ki as a fraction."""
    ai = _round_down_100(ai)
    if ai <= 0.91 * pbb:
        base = ai - ga
    elif ai <= 3.24 * pbb:
        base = 0.91 * pbb + 0.3874 * (ai - 0.91 * pbb) - ga
    elif ai <= 8.08 * pbb:
        base = 1.813 * pbb + 0.251 * (ai - 3.24 * pbb) - ga
    else:
        base = 3.027 * pbb - ga
    return max(0, int(math.floor(base * ki)))


def pensionsavgift(income: float, pbb: float, ibb: float) -> int:
    if income < 0.423 * pbb:
        return 0
    fee = 0.07 * min(income, 8.07 * ibb)
    # nearest hundred, an exact 50 rounds down
    return int(math.ceil((fee - 50) / 100.0 - 1e-9) * 100)


def annual_tax(income: float, table: float, year: int) -> int:
    """Annual tax for a yearly wage income, as the tables compute it."""
    _, p = tax_params_for(year)
    pbb, ibb = p["pbb"], p["ibb"]
    income = _round_down_100(income)
    if income <= 0:
        return 0
    ga = grundavdrag(income, pbb)
    bfi = max(0, income - ga)

    rate_ex_fees = (table - p["fees_pp"]) / 100.0
    kommunal = math.floor(bfi * rate_ex_fees)
    fees = math.floor(bfi * p["fees_pp"] / 100.0)
    over = bfi - p["skiktgrans"]
    statlig = math.floor(0.20 * over) if over >= 200 else 0
    pension = pensionsavgift(income, pbb, ibb)
    public_service = min(math.floor(0.01 * bfi), int(p["public_service_max"]))

    available = kommunal + statlig
    red_pension = min(pension, available)
    available -= red_pension
    jsa = jobbskatteavdrag(income, ga, rate_ex_fees, pbb)
    red_jsa = min(jsa, max(0, available - statlig) if statlig else available)
    available -= red_jsa
    if bfi <= 40_000:
        fi = 0
    elif bfi < 240_000:
        fi = math.floor(0.0075 * (bfi - 40_000))
    else:
        fi = int(p["fi_reduction_max"])
    red_fi = min(fi, available)

    total = kommunal + statlig + pension + fees + public_service - red_pension - red_jsa - red_fi
    return max(0, int(total))


def table_bracket_top(monthly: float) -> float:
    """Top of the månadstabell income interval that contains `monthly`."""
    if monthly <= 20_000:
        return math.ceil(monthly / 100.0 - 1e-9) * 100
    if monthly <= 80_000:
        return 20_000 + math.ceil((monthly - 20_000) / 200.0 - 1e-9) * 200
    return monthly


def monthly_table_tax(monthly_gross: float, table: int, year: int) -> int:
    """Skatteavdrag per month from the table formula (column 1)."""
    if monthly_gross <= 0:
        return 0
    yearly = table_bracket_top(monthly_gross) * 12
    return int(math.floor(annual_tax(yearly, table, year) / 12.0))


def tax_for(job: JobConfig, gross: float, year: int) -> float:
    if job.tax_mode == "table":
        return float(monthly_table_tax(gross, job.tax_table or 34, year))
    return float(math.floor(gross * (job.tax_percent or 0.0) / 100.0))


# ---------------------------------------------------------------------------
# Income goal
# ---------------------------------------------------------------------------


@dataclass
class JobGoal:
    shifts_needed: int | None  # None: not reachable within max_shifts
    avg_shift_hours: float
    avg_shift_gross: float
    net_first_extra_shift: float
    based_on: str  # "this and last month's shifts" or "typical_shift_hours"


@dataclass
class GoalPlan:
    goal: float
    projected_net: float
    so_far_net: float
    remaining: float
    progress_percent: float
    jobs: dict[str, JobGoal]


def _typical_shift(job: JobConfig, result: JobResult) -> tuple[float, float, str]:
    """Average paid hours and base+OB per shift, from this and last period."""
    details = list(result.shifts)
    if result.previous is not None:
        details += result.previous.shifts
    details = [d for d in details if d.paid_hours > 0]
    if details:
        hours = sum(d.paid_hours for d in details) / len(details)
        value = sum(d.base + d.ob for d in details) / len(details)
        return hours, value, "this and last month's shifts"
    hours = job.typical_shift_hours
    return hours, hours * job.hourly_for(result.period_start.date()), "typical_shift_hours"


def plan_goal(goal: float, jobs: list[JobConfig], results: dict[str, JobResult], max_shifts: int = 60) -> GoalPlan:
    """How many more shifts, at each job on its own, reach the net goal this period.

    Booked (scheduled) shifts already count. An extra shift is the job's average
    shift, and its net is the real increase in net pay after that job's tax.
    """
    projected = sum(r.projected.net for r in results.values())
    so_far = sum(r.so_far.net for r in results.values())
    remaining = max(0.0, goal - projected)
    plans: dict[str, JobGoal] = {}
    for job in jobs:
        result = results.get(job.key)
        if result is None:
            continue
        hours, value, based_on = _typical_shift(job, result)
        factor = 1 + job.vacation_pay_percent / 100.0 if job.vacation_paid_monthly else 1.0
        per_shift = value * factor
        year = result.payday.year if result.payday else result.period_start.year
        start_gross = result.projected.gross

        def net_at(n: int) -> float:
            g = start_gross + n * per_shift
            return g - tax_for(job, g, year)

        base_net = net_at(0)
        needed: int | None = 0
        if remaining > 0:
            needed = None
            for n in range(1, max_shifts + 1):
                if net_at(n) - base_net >= remaining - 0.005:
                    needed = n
                    break
        plans[job.key] = JobGoal(needed, hours, per_shift, net_at(1) - base_net, based_on)
    progress = 100.0 if goal <= 0 else min(100.0, 100.0 * projected / goal)
    return GoalPlan(goal, projected, so_far, remaining, progress, plans)
