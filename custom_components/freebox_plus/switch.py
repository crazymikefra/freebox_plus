"""Un interrupteur par redirection de port."""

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


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    known: set[int] = set()

    @callback
    def add_new_rules() -> None:
        new = set(coordinator.data) - known
        known.update(new)
        if new:
            async_add_entities(
                PortForwardingSwitch(coordinator, entry, rule_id)
                for rule_id in new
            )

    add_new_rules()
    entry.async_on_unload(coordinator.async_add_listener(add_new_rules))


class PortForwardingSwitch(CoordinatorEntity, SwitchEntity):
    _attr_has_entity_name = True
    _attr_icon = "mdi:router-network"
    # Fonction sensible : à activer règle par règle
    _attr_entity_registry_enabled_default = False

    def __init__(self, coordinator, entry: ConfigEntry, rule_id: int) -> None:
        super().__init__(coordinator)
        self._rule_id = rule_id
        rule = coordinator.data[rule_id]
        self._attr_unique_id = f"{entry.unique_id}_redir_{rule_id}"
        self._attr_name = "Redirection " + (
            rule.get("comment")
            or f"{rule.get('ip_proto')} {rule.get('wan_port_start')}"
        )
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.unique_id)},
            name="Freebox Plus",
            manufacturer="Free",
        )

    @property
    def _rule(self) -> dict | None:
        return self.coordinator.data.get(self._rule_id)

    @property
    def available(self) -> bool:
        return super().available and self._rule is not None

    @property
    def is_on(self) -> bool | None:
        return self._rule.get("enabled") if self._rule else None

    @property
    def extra_state_attributes(self) -> dict:
        keys = (
            "id",
            "ip_proto",
            "wan_port_start",
            "wan_port_end",
            "lan_ip",
            "lan_port",
            "src_ip",
        )
        return {k: self._rule.get(k) for k in keys} if self._rule else {}

    async def _set(self, enabled: bool) -> None:
        try:
            await self.coordinator.client.set_port_forwarding(
                self._rule_id, enabled
            )
        except FreeboxError as err:
            raise HomeAssistantError(f"{err} ({err.code})") from err
        await self.coordinator.async_request_refresh()

    async def async_turn_on(self, **kwargs) -> None:
        await self._set(True)

    async def async_turn_off(self, **kwargs) -> None:
        await self._set(False)
