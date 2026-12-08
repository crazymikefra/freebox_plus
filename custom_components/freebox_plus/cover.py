from __future__ import annotations

from homeassistant.components.cover import (
    CoverDeviceClass,
    CoverEntity,
    CoverEntityFeature,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .api import FreeboxError
from .domotique import shutter_command
from .groupes import device_info


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    known: set = set()

    @callback
    def add_new_items() -> None:
        new = set(coordinator.data.get("shutter", {})) - known
        known.update(new)
        if new:
            async_add_entities(
                FreeboxShutter(coordinator, entry, node_id) for node_id in new
            )

    add_new_items()
    entry.async_on_unload(coordinator.async_add_listener(add_new_items))


class FreeboxShutter(CoordinatorEntity, CoverEntity):
    _attr_has_entity_name = True
    _attr_device_class = CoverDeviceClass.SHUTTER
    _attr_supported_features = (
        CoverEntityFeature.OPEN
        | CoverEntityFeature.CLOSE
        | CoverEntityFeature.STOP
    )
    _attr_assumed_state = True  # liaison RTS à sens unique, état indicatif

    def __init__(self, coordinator, entry, node_id):
        super().__init__(coordinator)
        self._node_id = node_id
        self._attr_unique_id = f"{entry.unique_id}_shutter_{node_id}"
        self._attr_name = coordinator.data["shutter"][node_id]["name"]
        self._attr_device_info = device_info(entry, "shutter")

    @property
    def _item(self):
        return self.coordinator.data.get("shutter", {}).get(self._node_id)

    @property
    def name(self):
        return self._item["name"] if self._item else self._attr_name

    @property
    def available(self):
        return super().available and self._item is not None

    @property
    def is_closed(self):
        return self._item["closed"] if self._item else None

    async def _send(self, command: str) -> None:
        try:
            await shutter_command(
                self.coordinator.client, self._node_id, self._item[command]
            )
        except FreeboxError as err:
            raise HomeAssistantError(f"{err} ({err.code})") from err
        await self.coordinator.async_request_refresh()

    async def async_open_cover(self, **kwargs):
        await self._send("up")

    async def async_close_cover(self, **kwargs):
        await self._send("down")

    async def async_stop_cover(self, **kwargs):
        await self._send("stop")
