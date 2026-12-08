from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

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
        new = set(coordinator.data.get("lanhost", {})) - known
        known.update(new)
        if new:
            async_add_entities(
                PresenceSensor(coordinator, entry, host_id)
                for host_id in new
            )

    add_new_items()
    entry.async_on_unload(coordinator.async_add_listener(add_new_items))

class PresenceSensor(CoordinatorEntity, BinarySensorEntity):
    _attr_has_entity_name = True
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_entity_registry_enabled_default = False

    def __init__(self, coordinator, entry, host_id):
        super().__init__(coordinator)
        self._host_id = host_id
        self._attr_unique_id = f"{entry.unique_id}_presence_{host_id}"
        self._attr_name = coordinator.data["lanhost"][host_id]["name"]
        self._attr_device_info = device_info(entry, "presence")

    @property
    def _item(self):
        return self.coordinator.data.get("lanhost", {}).get(self._host_id)

    @property
    def name(self) -> str:
        # Suit le nom donné sur la box
        return self._item["name"] if self._item else self._attr_name

    @property
    def is_on(self) -> bool:
        return bool(self._item and self._item.get("active"))
