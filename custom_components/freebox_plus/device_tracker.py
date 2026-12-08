from __future__ import annotations

from homeassistant.components.device_tracker import ScannerEntity, SourceType
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    known: set = set()

    @callback
    def add_new_items() -> None:
        new = set(coordinator.data.get("lanhost", {})) - known
        known.update(new)
        if new:
            async_add_entities(
                FreeboxTracker(coordinator, host_id) for host_id in new
            )

    add_new_items()
    entry.async_on_unload(coordinator.async_add_listener(add_new_items))


class FreeboxTracker(CoordinatorEntity, ScannerEntity):
    def __init__(self, coordinator, host_id):
        super().__init__(coordinator)
        self._host_id = host_id
        item = coordinator.data["lanhost"][host_id]
        self._mac = item["mac"]
        self._attr_name = item["name"]

    @property
    def _item(self):
        return self.coordinator.data.get("lanhost", {}).get(self._host_id)

    @property
    def name(self):
        return self._item["name"] if self._item else self._attr_name

    @property
    def mac_address(self):
        return self._mac

    @property
    def source_type(self):
        return SourceType.ROUTER

    @property
    def is_connected(self):
        return bool(self._item and self._item.get("active"))
