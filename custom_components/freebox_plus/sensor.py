"""Capteurs : connexion, fibre et baux DHCP statiques."""

from __future__ import annotations

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import SIGNAL_STRENGTH_DECIBELS_MILLIWATT
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .modules import optical_power


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    async_add_entities(
        [
            StaticLeaseSensor(coordinator, entry),
            ConnectionSensor(coordinator, entry),
            OpticalPowerSensor(coordinator, entry, "sfp_pwr_rx", "reçue"),
            OpticalPowerSensor(coordinator, entry, "sfp_pwr_tx", "émise"),
        ]
    )


class FreeboxSensor(CoordinatorEntity, SensorEntity):
    _attr_has_entity_name = True
    _module: str

    def __init__(self, coordinator, entry: ConfigEntry, key: str) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.unique_id}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.unique_id)},
            name="Freebox Plus",
            manufacturer="Free",
        )

    @property
    def available(self) -> bool:
        return super().available and self._module in self.coordinator.data

    @property
    def _data(self) -> dict:
        return self.coordinator.data.get(self._module, {})


class StaticLeaseSensor(FreeboxSensor):
    _module = "dhcp"
    _attr_name = "Baux DHCP statiques"
    _attr_icon = "mdi:ip-network"

    def __init__(self, coordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator, entry, "dhcp_static")

    @property
    def native_value(self) -> int:
        return len(self._data)

    @property
    def extra_state_attributes(self) -> dict:
        keys = ("ip", "mac", "hostname", "comment")
        return {
            "baux": [{k: lease.get(k) for k in keys} for lease in self._data.values()]
        }


class ConnectionSensor(FreeboxSensor):
    _module = "connection"
    _attr_name = "Connexion Internet"
    _attr_icon = "mdi:wan"
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = ["going_up", "up", "going_down", "down"]
    _attr_translation_key = "connection_state"

    def __init__(self, coordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator, entry, "connection_state")

    @property
    def native_value(self) -> str | None:
        return self._data.get("connection", {}).get("state")

    @property
    def extra_state_attributes(self) -> dict:
        status = self._data.get("connection", {})
        keys = ("media", "type", "ipv4", "ipv6", "ipv4_port_range")
        attributes = {k: status.get(k) for k in keys}
        attributes["liaison_box"] = "https" if self.coordinator.client.secure else "http"
        return attributes


class OpticalPowerSensor(FreeboxSensor):
    _module = "ftth"
    _attr_icon = "mdi:sine-wave"
    _attr_device_class = SensorDeviceClass.SIGNAL_STRENGTH
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = SIGNAL_STRENGTH_DECIBELS_MILLIWATT

    def __init__(
        self, coordinator, entry: ConfigEntry, key: str, label: str
    ) -> None:
        super().__init__(coordinator, entry, key)
        self._key = key
        self._attr_name = f"Puissance optique {label}"

    @property
    def native_value(self) -> float | None:
        return optical_power(self._data.get("ftth", {}), self._key)
