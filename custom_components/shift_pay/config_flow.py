"""UI setup: pick the calendars and describe each job.

Everything entered here is stored in the config entry's options inside Home
Assistant, in the same shape pay.parse_config reads.
"""

from __future__ import annotations

import copy
from typing import Any

import yaml

try:  # Home Assistant validates flows with probatio; older versions use voluptuous.
    import probatio as vol
except ImportError:  # pragma: no cover
    import voluptuous as vol

from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers import selector

from .const import DOMAIN
from .pay import PRESETS, ConfigError, parse_config

AGREEMENTS = ["handels_detaljhandel", "bensin_garage", "custom"]
TAX_MODES = ["table", "percent"]
# Keys a job may carry (from an earlier version or hand edits) that the form doesn't show.
PRESERVED_KEYS = ("rate_changes", "typical_shift_hours", "include_filter", "break_position")

EXAMPLE_RULES = """- name: OB kväll
  days: [weekday]
  from: "18:00"
  to: "24:00"
  amount: 40
- name: OB helg
  days: [weekend, holiday]
  from: "00:00"
  to: "24:00"
  percent: 100
"""


def _num(minimum: float, maximum: float, step: float, unit: str | None = None) -> selector.NumberSelector:
    # Home Assistant validates selector configs and rejects None values, so only
    # pass optional keys when they have a value.
    config: dict[str, Any] = {"min": minimum, "max": maximum, "step": step, "mode": selector.NumberSelectorMode.BOX}
    if unit:
        config["unit_of_measurement"] = unit
    return selector.NumberSelector(selector.NumberSelectorConfig(**config))


def _select(options: list[str], key: str | None = None, multiple: bool = False) -> selector.SelectSelector:
    config: dict[str, Any] = {"options": options, "multiple": multiple, "mode": selector.SelectSelectorMode.DROPDOWN}
    if key:
        config["translation_key"] = key
    return selector.SelectSelector(selector.SelectSelectorConfig(**config))


def job_schema() -> vol.Schema:
    return vol.Schema(
        {
            vol.Required("name"): selector.TextSelector(),
            vol.Required("calendars"): selector.EntitySelector(
                selector.EntitySelectorConfig(domain="calendar", multiple=True)
            ),
            vol.Required("agreement", default="handels_detaljhandel"): _select(AGREEMENTS, "agreement"),
            vol.Required("hourly_rate"): _num(0, 2000, 0.01, "SEK"),
            vol.Required("tax_mode", default="table"): _select(TAX_MODES, "tax_mode"),
            vol.Required("tax_table", default=34): _num(25, 45, 1),
            vol.Required("tax_percent", default=30): _num(0, 100, 0.5, "%"),
            vol.Required("break_over_hours", default=5): _num(0, 24, 0.25, "h"),
            vol.Required("break_minutes", default=30): _num(0, 240, 5, "min"),
            vol.Required("vacation_pay_paid_monthly", default=True): selector.BooleanSelector(),
            vol.Optional("vacation_pay_percent"): _num(0, 30, 0.1, "%"),
            vol.Optional("exclude_filter"): selector.TextSelector(),
            vol.Required("period_start_day", default=1): _num(1, 28, 1),
            vol.Required("payday", default=25): _num(1, 31, 1),
        }
    )


def bensin_schema() -> vol.Schema:
    amounts = PRESETS["bensin_garage"]["ob_amounts"]
    return vol.Schema(
        {
            vol.Required("ob_enkel", default=amounts["enkel"]): _num(0, 1000, 0.01, "SEK"),
            vol.Required("ob_dubbel", default=amounts["dubbel"]): _num(0, 1000, 0.01, "SEK"),
            vol.Required("ob_storhelg", default=amounts["storhelg"]): _num(0, 1000, 0.01, "SEK"),
        }
    )


def custom_schema(text: str) -> vol.Schema:
    return vol.Schema(
        {vol.Required("ob_rules", default=text): selector.TextSelector(selector.TextSelectorConfig(multiline=True))}
    )


def build_job(form: dict[str, Any], extra: dict[str, Any], keep: dict[str, Any] | None = None) -> dict[str, Any]:
    calendars = form["calendars"]
    job: dict[str, Any] = {k: v for k, v in (keep or {}).items() if k in PRESERVED_KEYS}
    job.update(
        {
            "name": str(form["name"]).strip(),
            "calendar": [calendars] if isinstance(calendars, str) else list(calendars),
            "agreement": form["agreement"],
            "hourly_rate": float(form["hourly_rate"]),
            "tax": {"table": int(form["tax_table"])}
            if form["tax_mode"] == "table"
            else {"percent": float(form["tax_percent"])},
            "breaks": [{"over_hours": float(form["break_over_hours"]), "minutes": float(form["break_minutes"])}]
            if float(form.get("break_minutes") or 0) > 0
            else [],
            "vacation_pay_paid_monthly": bool(form["vacation_pay_paid_monthly"]),
            "period_start_day": int(form["period_start_day"]),
            "payday": int(form.get("payday") or 25),
        }
    )
    if form.get("vacation_pay_percent") is not None:
        job["vacation_pay_percent"] = float(form["vacation_pay_percent"])
    if form.get("exclude_filter"):
        job["exclude_filter"] = str(form["exclude_filter"])
    job.update(extra)
    return job


def form_from_job(job: dict[str, Any]) -> dict[str, Any]:
    """Turn a stored job back into form values, to prefill the edit form."""
    tax = job.get("tax", {})
    brk = (job.get("breaks") or [{}])[0]
    cal = job.get("calendar", [])
    form = {
        "name": job.get("name", ""),
        "calendars": [cal] if isinstance(cal, str) else list(cal),
        "agreement": job.get("agreement", "custom"),
        "hourly_rate": job.get("hourly_rate"),
        "tax_mode": "table" if "table" in tax else "percent",
        "tax_table": tax.get("table", 34),
        "tax_percent": tax.get("percent", 30),
        "break_over_hours": brk.get("over_hours", 5),
        "break_minutes": brk.get("minutes", 0),
        "vacation_pay_paid_monthly": job.get("vacation_pay_paid_monthly", True),
        "period_start_day": job.get("period_start_day", 1),
        "payday": job.get("payday", 25),
    }
    if "vacation_pay_percent" in job:
        form["vacation_pay_percent"] = job["vacation_pay_percent"]
    if job.get("exclude_filter"):
        form["exclude_filter"] = job["exclude_filter"]
    return form


class _JobSteps:
    """The job form and its follow-up steps, shared by setup and options."""

    _form: dict[str, Any]
    _editing: dict[str, Any] | None

    def _other_jobs(self) -> list[dict[str, Any]]:
        raise NotImplementedError

    async def _save_job(self, job: dict[str, Any]):
        raise NotImplementedError

    async def async_step_job(self, user_input: dict[str, Any] | None = None):
        if user_input is not None:
            self._form = user_input
            if user_input["agreement"] == "bensin_garage":
                return await self.async_step_bensin()
            if user_input["agreement"] == "custom":
                return await self.async_step_custom_rules()
            return await self._finish_job({}, "job", self.add_suggested_values_to_schema(job_schema(), user_input))
        schema = job_schema()
        if self._editing:
            schema = self.add_suggested_values_to_schema(schema, form_from_job(self._editing))
        return self.async_show_form(step_id="job", data_schema=schema, description_placeholders={"error": ""})

    async def async_step_bensin(self, user_input: dict[str, Any] | None = None):
        schema = bensin_schema()
        if user_input is not None:
            extra = {
                "ob_amounts": {
                    "enkel": float(user_input["ob_enkel"]),
                    "dubbel": float(user_input["ob_dubbel"]),
                    "storhelg": float(user_input["ob_storhelg"]),
                }
            }
            return await self._finish_job(extra, "bensin", self.add_suggested_values_to_schema(schema, user_input))
        if self._editing and self._editing.get("ob_amounts"):
            amounts = self._editing["ob_amounts"]
            schema = self.add_suggested_values_to_schema(
                schema, {f"ob_{k}": v for k, v in amounts.items() if k in ("enkel", "dubbel", "storhelg")}
            )
        return self.async_show_form(step_id="bensin", data_schema=schema, description_placeholders={"error": ""})

    async def async_step_custom_rules(self, user_input: dict[str, Any] | None = None):
        text = EXAMPLE_RULES
        if self._editing and self._editing.get("ob_rules"):
            text = yaml.safe_dump(self._editing["ob_rules"], allow_unicode=True, sort_keys=False)
        schema = custom_schema(text)
        if user_input is not None:
            shown = self.add_suggested_values_to_schema(schema, user_input)
            try:
                rules = yaml.safe_load(user_input["ob_rules"]) or []
            except yaml.YAMLError as err:
                return self._error("custom_rules", shown, f"YAML: {err}")
            if not isinstance(rules, list):
                return self._error("custom_rules", shown, "the rules must be a YAML list (lines starting with -)")
            return await self._finish_job({"ob_rules": rules}, "custom_rules", shown)
        return self.async_show_form(step_id="custom_rules", data_schema=schema, description_placeholders={"error": ""})

    def _error(self, step_id: str, schema: vol.Schema, message: str):
        return self.async_show_form(
            step_id=step_id, data_schema=schema, errors={"base": "invalid"}, description_placeholders={"error": message}
        )

    async def _finish_job(self, extra: dict[str, Any], step_id: str, schema: vol.Schema):
        job = build_job(self._form, extra, self._editing)
        try:
            parse_config({"jobs": self._other_jobs() + [job]})
        except ConfigError as err:
            return self._error(step_id, schema, str(err))
        return await self._save_job(job)


class ShiftPayConfigFlow(_JobSteps, config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    def __init__(self) -> None:
        self._jobs: list[dict[str, Any]] = []
        self._form = {}
        self._editing = None

    async def async_step_user(self, user_input: dict[str, Any] | None = None):
        await self.async_set_unique_id(DOMAIN)
        self._abort_if_unique_id_configured()
        return await self.async_step_job()

    def _other_jobs(self) -> list[dict[str, Any]]:
        return list(self._jobs)

    async def _save_job(self, job: dict[str, Any]):
        self._jobs.append(job)
        self._form, self._editing = {}, None
        return await self.async_step_more()

    async def async_step_more(self, user_input: dict[str, Any] | None = None):
        # Home Assistant requires a step method for every step id it shows, menus included.
        return self.async_show_menu(step_id="more", menu_options=["job", "finish"])

    async def async_step_finish(self, user_input: dict[str, Any] | None = None):
        return self.async_create_entry(
            title="Shift Pay",
            data={},
            options={"jobs": self._jobs, "goal_net": 0, "scan_interval_minutes": 5},
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: config_entries.ConfigEntry) -> ShiftPayOptionsFlow:
        return ShiftPayOptionsFlow()


class ShiftPayOptionsFlow(_JobSteps, config_entries.OptionsFlow):
    def __init__(self) -> None:
        self._form = {}
        self._editing = None
        self._edit_index: int | None = None

    def _options(self) -> dict[str, Any]:
        return copy.deepcopy(dict(self.config_entry.options))

    def _names(self) -> list[str]:
        return [j["name"] for j in self._options().get("jobs", [])]

    async def async_step_init(self, user_input: dict[str, Any] | None = None):
        return self.async_show_menu(step_id="init", menu_options=["add_job", "edit_job", "remove_job", "settings"])

    async def async_step_add_job(self, user_input: dict[str, Any] | None = None):
        self._editing, self._edit_index = None, None
        return await self.async_step_job()

    async def async_step_edit_job(self, user_input: dict[str, Any] | None = None):
        if user_input is not None:
            self._edit_index = self._names().index(user_input["job"])
            self._editing = self._options()["jobs"][self._edit_index]
            return await self.async_step_job()
        return self.async_show_form(
            step_id="edit_job", data_schema=vol.Schema({vol.Required("job"): _select(self._names())})
        )

    def _other_jobs(self) -> list[dict[str, Any]]:
        jobs = self._options().get("jobs", [])
        if self._edit_index is not None:
            jobs.pop(self._edit_index)
        return jobs

    async def _save_job(self, job: dict[str, Any]):
        options = self._options()
        if self._edit_index is not None:
            options["jobs"][self._edit_index] = job
        else:
            options.setdefault("jobs", []).append(job)
        return self.async_create_entry(title="", data=options)

    async def async_step_remove_job(self, user_input: dict[str, Any] | None = None):
        errors: dict[str, str] = {}
        if user_input is not None:
            options = self._options()
            keep = [j for j in options["jobs"] if j["name"] not in user_input["jobs"]]
            if not keep:
                errors["base"] = "keep_one"
            else:
                options["jobs"] = keep
                return self.async_create_entry(title="", data=options)
        return self.async_show_form(
            step_id="remove_job",
            data_schema=vol.Schema({vol.Required("jobs"): _select(self._names(), multiple=True)}),
            errors=errors,
        )

    async def async_step_settings(self, user_input: dict[str, Any] | None = None):
        options = self._options()
        if user_input is not None:
            options["scan_interval_minutes"] = float(user_input["scan_interval_minutes"])
            return self.async_create_entry(title="", data=options)
        schema = vol.Schema(
            {
                vol.Required("scan_interval_minutes", default=options.get("scan_interval_minutes", 5)): _num(
                    1, 60, 1, "min"
                )
            }
        )
        return self.async_show_form(step_id="settings", data_schema=schema)
