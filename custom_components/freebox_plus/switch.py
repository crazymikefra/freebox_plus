"""Interrupteurs : un par élément commandable de chaque module."""

from __future__ import annotations

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .api import FreeboxError
from .const import DOMAIN
from .modules import SWITCHES


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    known: set[tuple] = set()

    @callback
    def add_new_items() -> None:
        new = {
            (module, item_id)
            for module in SWITCHES
            for item_id in coordinator.data.get(module, {})
        } - known
        known.update(new)
        if new:
            async_add_entities(
                FreeboxSwitch(coordinator, entry, module, item_id)
                for module, item_id in new
            )

    add_new_items()
    entry.async_on_unload(coordinator.async_add_listener(add_new_items))


class FreeboxSwitch(CoordinatorEntity, SwitchEntity):
    _attr_has_entity_name = True
    # Fonctions sensibles : à activer une par une
    _attr_entity_registry_enabled_default = False

    def __init__(self, coordinator, entry: ConfigEntry, module: str, item_id) -> None:
        super().__init__(coordinator)
        self._module = module
        self._item_id = item_id
        self._spec = SWITCHES[module]
        self._attr_unique_id = f"{entry.unique_id}_{module}_{item_id}"
        self._attr_name = self._spec.name(coordinator.data[module][item_id])
        self._attr_icon = self._spec.icon
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.unique_id)},
            name="Freebox Plus",
            manufacturer="Free",
        )

    @property
    def _item(self) -> dict | None:
        return self.coordinator.data.get(self._module, {}).get(self._item_id)

    @property
    def available(self) -> bool:
        return super().available and self._item is not None

    @property
    def is_on(self) -> bool | None:
        return self._spec.is_on(self._item) if self._item else None

    @property
    def extra_state_attributes(self) -> dict:
        if not self._item:
            return {}
        return {k: self._item.get(k) for k in self._spec.attributes}

    async def _set(self, on: bool) -> None:
        try:
            await self._spec.set(self.coordinator.client, self._item_id, on)
        except FreeboxError as err:
            raise HomeAssistantError(f"{err} ({err.code})") from err
        await self.coordinator.async_request_refresh()

    async def async_turn_on(self, **kwargs) -> None:
        await self._set(True)

    async def async_turn_off(self, **kwargs) -> None:
        await self._set(False)
