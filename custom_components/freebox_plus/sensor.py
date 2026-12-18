"""Capteurs : connexion, fibre et baux DHCP statiques."""

from __future__ import annotations

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import SIGNAL_STRENGTH_DECIBELS_MILLIWATT
from homeassistant.core import HomeAssistant, callback

from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import CONF_SHOW_CALLER
from .groupes import device_info
from .modules import optical_power
from .monitoring import SENSORS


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

    known: set[tuple] = set()

    @callback
    def add_new_items() -> None:
        new = {
            (module, item_id)
            for module in SENSORS
            for item_id in coordinator.data.get(module, {})
        } - known
        known.update(new)
        if new:
            async_add_entities(
                FreeboxItemSensor(coordinator, entry, module, item_id)
                for module, item_id in new
            )

    add_new_items()
    entry.async_on_unload(coordinator.async_add_listener(add_new_items))



class FreeboxSensor(CoordinatorEntity, SensorEntity):
    _attr_has_entity_name = True
    _module: str

    def __init__(self, coordinator, entry: ConfigEntry, key: str) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.unique_id}_{key}"
        self._attr_device_info = device_info(entry, getattr(self, "_module", None))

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

class FreeboxItemSensor(FreeboxSensor):
    def __init__(self, coordinator, entry, module: str, item_id):
        super().__init__(coordinator, entry, f"{module}_{item_id}")
        self._module = module
        self._item_id = item_id
        self._spec = SENSORS[module]
        self._entry = entry
        self._attr_device_info = device_info(entry, module, item_id)
        self._attr_name = self._spec.name(coordinator.data[module][item_id])
        self._attr_icon = self._spec.icon
        self._attr_native_unit_of_measurement = self._spec.unit

    @property
    def _item(self):
        return self._data.get(self._item_id)

    @property
    def name(self) -> str:
        # Suit le nom donné sur la box
        return self._spec.name(self._item) if self._item else self._attr_name


    @property
    def available(self) -> bool:
        return super().available and self._item is not None

    @property
    def native_value(self):
        return self._spec.value(self._item) if self._item else None

    @property
    def extra_state_attributes(self):
        if not self._item:
            return {}
        keys = self._spec.attributes
        if self._entry.options.get(CONF_SHOW_CALLER, False):
            keys += self._spec.private
        return {k: self._item.get(k) for k in keys}

