"""Monthly net income goal, editable from the dashboard."""

from __future__ import annotations

from homeassistant.components.number import NumberMode, RestoreNumber
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .coordinator import ShiftPayCoordinator
from .sensor import device_info


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    async_add_entities([GoalNumber(hass.data[DOMAIN][entry.entry_id])])


class GoalNumber(RestoreNumber):
    _attr_name = "Shift pay monthly net goal"
    _attr_unique_id = f"{DOMAIN}_goal_net"
    _attr_icon = "mdi:target"
    _attr_mode = NumberMode.BOX
    _attr_native_min_value = 0
    _attr_native_max_value = 200_000
    _attr_native_step = 100
    _attr_native_unit_of_measurement = "SEK"
    _attr_should_poll = False

    def __init__(self, coordinator: ShiftPayCoordinator) -> None:
        self._coordinator = coordinator
        self._attr_native_value = coordinator.goal
        self._attr_device_info = device_info(coordinator.config_entry.entry_id)

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        last = await self.async_get_last_number_data()
        if last is not None and last.native_value is not None:
            self._attr_native_value = last.native_value
        self._push()

    async def async_set_native_value(self, value: float) -> None:
        self._attr_native_value = value
        self.async_write_ha_state()
        self._push()

    def _push(self) -> None:
        self._coordinator.goal = float(self._attr_native_value or 0)
        self._coordinator.async_update_listeners()
