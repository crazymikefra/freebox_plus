from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .api import FreeboxError
from .groupes import device_info
from .officiel import ACTIONS, run_action
from .reseau import wake


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    async_add_entities(ActionButton(coordinator, entry, key) for key in ACTIONS)
    known: set = set()

    @callback
    def add_new_items() -> None:
        new = set(coordinator.data.get("lanhost", {})) - known
        known.update(new)
        if new:
            async_add_entities(
                WakeButton(coordinator, entry, host_id) for host_id in new
            )

    add_new_items()
    entry.async_on_unload(coordinator.async_add_listener(add_new_items))


class WakeButton(CoordinatorEntity, ButtonEntity):
    _attr_has_entity_name = True
    _attr_icon = "mdi:power"
    _attr_entity_registry_enabled_default = False

    def __init__(self, coordinator, entry, host_id):
        super().__init__(coordinator)
        self._host_id = host_id
        self._attr_unique_id = f"{entry.unique_id}_wol_{host_id}"
        self._attr_name = f"Réveiller {coordinator.data['lanhost'][host_id]['name']}"
        self._attr_device_info = device_info(entry, "lanhost")

    @property
    def _item(self):
        return self.coordinator.data.get("lanhost", {}).get(self._host_id)

    @property
    def name(self) -> str:
        # Suit le nom donné sur la box
        return f"Réveiller {self._item['name']}" if self._item else self._attr_name

    @property
    def available(self):
        return super().available and self._item is not None

    async def async_press(self) -> None:
        try:
            await wake(self.coordinator.client, self._item["mac"])
        except FreeboxError as err:
            raise HomeAssistantError(f"{err} ({err.code})") from err

class ActionButton(CoordinatorEntity, ButtonEntity):
    _attr_has_entity_name = True
    # Actions sensibles : à activer une par une
    _attr_entity_registry_enabled_default = False

    def __init__(self, coordinator, entry, key):
        super().__init__(coordinator)
        self._key = key
        name, _path, icon, module = ACTIONS[key]
        self._attr_unique_id = f"{entry.unique_id}_action_{key}"
        self._attr_name = name
        self._attr_icon = icon
        self._attr_device_info = device_info(entry, module)

    async def async_press(self) -> None:
        try:
            await run_action(self.coordinator.client, self._key)
        except FreeboxError as err:
            raise HomeAssistantError(f"{err} ({err.code})") from err
