"""Capteur des baux DHCP statiques."""

from __future__ import annotations

from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    async_add_entities([StaticLeaseSensor(entry.runtime_data, entry)])


class StaticLeaseSensor(CoordinatorEntity, SensorEntity):
    _attr_has_entity_name = True
    _attr_name = "Baux DHCP statiques"
    _attr_icon = "mdi:ip-network"

    def __init__(self, coordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.unique_id}_dhcp_static"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.unique_id)},
            name="Freebox Plus",
            manufacturer="Free",
        )

    @property
    def available(self) -> bool:
        return super().available and "dhcp" in self.coordinator.data

    @property
    def native_value(self) -> int:
        return len(self.coordinator.data.get("dhcp", {}))

    @property
    def extra_state_attributes(self) -> dict:
        keys = ("ip", "mac", "hostname", "comment")
        return {
            "baux": [
                {k: lease.get(k) for k in keys}
                for lease in self.coordinator.data.get("dhcp", {}).values()
            ]
        }
