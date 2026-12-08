from __future__ import annotations

from homeassistant.components.number import NumberEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .api import FreeboxError
from .confort import set_number
from .const import DOMAIN


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    coordinator = entry.runtime_data
    known: set = set()

    @callback
    def add_new_items() -> None:
        new = set(coordinator.data.get("lcd", {})) - known
        known.update(new)
        if new:
            async_add_entities(FreeboxNumber(coordinator, entry, key) for key in new)

    add_new_items()
    entry.async_on_unload(coordinator.async_add_listener(add_new_items))


class FreeboxNumber(CoordinatorEntity, NumberEntity):
    _attr_has_entity_name = True
    _attr_icon = "mdi:brightness-6"
    _attr_entity_registry_enabled_default = False
    _attr_native_min_value = 0
    _attr_native_max_value = 100
    _attr_native_step = 1
    _attr_native_unit_of_measurement = "%"

    def __init__(self, coordinator, entry, key):
        super().__init__(coordinator)
        self._key = key
        self._attr_unique_id = f"{entry.unique_id}_lcd_{key}"
        self._attr_name = coordinator.data["lcd"][key]["label"]
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.unique_id)},
            name="Freebox Plus",
            manufacturer="Free",
        )

    @property
    def _item(self):
        return self.coordinator.data.get("lcd", {}).get(self._key)

    @property
    def available(self):
        return super().available and self._item is not None

    @property
    def native_value(self):
        return self._item["value"] if self._item else None

    async def async_set_native_value(self, value: float) -> None:
        try:
            await set_number(self.coordinator.client, self._key, value)
        except FreeboxError as err:
            raise HomeAssistantError(f"{err} ({err.code})") from err
        await self.coordinator.async_request_refresh()
