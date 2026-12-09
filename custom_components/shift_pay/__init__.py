"""Shift Pay: monthly earnings from work calendars, with OB, vacation pay and tax."""

from __future__ import annotations

import logging
from pathlib import Path

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, ServiceCall, ServiceResponse, SupportsResponse
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.typing import ConfigType

from .const import CARD_URL, CARD_VERSION, DOMAIN, expected_unique_ids
from .coordinator import ShiftPayCoordinator
from .pay import ConfigError, parse_config

_LOGGER = logging.getLogger(__name__)
PLATFORMS = [Platform.SENSOR, Platform.NUMBER]
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


def _coordinator(hass: HomeAssistant) -> ShiftPayCoordinator:
    coordinators = hass.data.get(DOMAIN, {})
    if not coordinators:
        raise HomeAssistantError("Shift Pay är inte konfigurerad")
    return next(iter(coordinators.values()))


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    async def add_adjustment(call: ServiceCall) -> None:
        try:
            adj = await _coordinator(hass).async_add_adjustment(dict(call.data))
        except ConfigError as err:
            raise HomeAssistantError(f"shift_pay.add_adjustment: {err}") from err
        _LOGGER.info("shift_pay: added adjustment %s", adj.as_dict())

    async def remove_adjustment(call: ServiceCall) -> None:
        adj_id = str(call.data.get("id", "")).strip()
        if not await _coordinator(hass).async_remove_adjustment(adj_id):
            raise HomeAssistantError(f"shift_pay.remove_adjustment: no adjustment with id {adj_id!r}")

    async def add_shift(call: ServiceCall) -> ServiceResponse:
        try:
            shift = await _coordinator(hass).async_add_shift(dict(call.data))
        except ConfigError as err:
            raise HomeAssistantError(f"shift_pay.add_shift: {err}") from err
        _LOGGER.info("shift_pay: added manual shift %s", shift.as_dict())
        return {"id": shift.id, "start": shift.start.isoformat(), "end": shift.end.isoformat()}

    async def remove_shift(call: ServiceCall) -> None:
        shift_id = str(call.data.get("id", "")).strip()
        if not await _coordinator(hass).async_remove_shift(shift_id):
            raise HomeAssistantError(f"shift_pay.remove_shift: no manual shift with id {shift_id!r}")

    hass.services.async_register(DOMAIN, "add_adjustment", add_adjustment)
    hass.services.async_register(DOMAIN, "remove_adjustment", remove_adjustment)
    hass.services.async_register(
        DOMAIN, "add_shift", add_shift, supports_response=SupportsResponse.OPTIONAL
    )
    hass.services.async_register(DOMAIN, "remove_shift", remove_shift)

    async def get_period(call: ServiceCall) -> ServiceResponse:
        try:
            offset = int(call.data.get("offset", 0))
        except (TypeError, ValueError) as err:
            raise HomeAssistantError("shift_pay.get_period: offset must be a whole number") from err
        if not -36 <= offset <= 12:
            raise HomeAssistantError("shift_pay.get_period: offset must be between -36 and 12")
        return await _coordinator(hass).async_period_report(offset)

    hass.services.async_register(DOMAIN, "get_period", get_period, supports_response=SupportsResponse.ONLY)
    await _async_register_card(hass)
    return True


async def _async_register_card(hass: HomeAssistant) -> None:
    """Serve the dashboard card (custom:shift-pay-card) from the integration itself."""
    if getattr(hass, "http", None) is None:  # e.g. in tests
        return
    from homeassistant.components.frontend import add_extra_js_url
    from homeassistant.components.http import StaticPathConfig

    path = Path(__file__).parent / "frontend" / "shift-pay-card.js"
    await hass.http.async_register_static_paths([StaticPathConfig(CARD_URL, str(path), False)])
    add_extra_js_url(hass, f"{CARD_URL}?v={CARD_VERSION}")


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    try:
        app_config = parse_config(dict(entry.options))
    except ConfigError as err:
        _LOGGER.error("Invalid Shift Pay settings: %s", err)
        return False

    for job in app_config.jobs:
        for warning in job.warnings:
            _LOGGER.warning("shift_pay %s: %s", job.name, warning)

    # Remove sensors that belonged to jobs that no longer exist.
    registry = er.async_get(hass)
    valid = expected_unique_ids([j.key for j in app_config.jobs])
    for reg_entry in er.async_entries_for_config_entry(registry, entry.entry_id):
        if reg_entry.unique_id not in valid:
            registry.async_remove(reg_entry.entity_id)

    coordinator = ShiftPayCoordinator(hass, entry, app_config)
    await coordinator.async_load_adjustments()
    # Raises ConfigEntryNotReady if no calendar answers yet; HA then retries on its own.
    await coordinator.async_config_entry_first_refresh()

    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_reload))
    return True


async def _async_reload(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        hass.data.get(DOMAIN, {}).pop(entry.entry_id, None)
    return unloaded
