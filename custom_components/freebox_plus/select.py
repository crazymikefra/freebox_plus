"""Select platform for Home Assistant integration.

This module implements a select entity that allows the user to choose the
throttling mode for the Freebox. The entity is created dynamically based on
the data received from the coordinator.
"""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .api import FreeboxError
from .groupes import device_info
from homeassistant.components.select import SelectEntity
from .medias import THROTTLING, set_throttling

# Constants used by the setup routine
MODULE = "throttle"


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the select platform for a config entry.

    The platform creates a :class:`ThrottlingSelect` entity for each
    throttling mode reported by the coordinator. New modes are added
    dynamically when the coordinator data changes.
    """
    coordinator = entry.runtime_data
    known: set = set()

    @callback
    def add_new_items() -> None:
        new = set(coordinator.data.get(MODULE, {})) - known
        known.update(new)
        if new:
            async_add_entities(
                ThrottlingSelect(coordinator, entry, item_id) for item_id in new
            )

    add_new_items()
    entry.async_on_unload(coordinator.async_add_listener(add_new_items))


class ThrottlingSelect(CoordinatorEntity, SelectEntity):
    """Select entity representing a throttling mode.

    The entity is not registered by default; it is created only when the
    coordinator reports a new mode.
    """

    _attr_has_entity_name = True
    _attr_name = "Mode des téléchargements"
    _attr_icon = "mdi:speedometer-slow"
    _attr_entity_registry_enabled_default = False
    _attr_options = list(THROTTLING.values())

    def __init__(self, coordinator, entry, item_id):
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.unique_id}_throttling"
        self._attr_device_info = device_info(entry, "throttle")

    @property
    def current_option(self) -> str | None:
        mode = self.coordinator.data.get("throttle", {}).get("throttle", {}).get("mode")
        return THROTTLING.get(mode)

    async def async_select_option(self, option: str) -> None:
        mode = next(k for k, v in THROTTLING.items() if v == option)
        try:
            await set_throttling(self.coordinator.client, mode)
        except FreeboxError as err:
            raise HomeAssistantError(f"{err} ({err.code})") from err
        await self.coordinator.async_request_refresh()

