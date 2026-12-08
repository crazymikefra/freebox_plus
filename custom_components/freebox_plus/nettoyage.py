"""Retire les anciens traqueurs de présence et les appareils qu'ils ont créés."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from .const import DOMAIN

@callback
def async_remove_trackers(hass: HomeAssistant, entry: ConfigEntry) -> None:
    entities = er.async_get(hass)
    for item in list(er.async_entries_for_config_entry(entities, entry.entry_id)):
        if item.domain == "device_tracker":
            entities.async_remove(item.entity_id)

    devices = dr.async_get(hass)
    # Home Assistant ne supprime l'appareil que s'il n'appartient à aucune autre intégration
    for device in list(dr.async_entries_for_config_entry(devices, entry.entry_id)):
        if not any(ident[0] == DOMAIN for ident in device.identifiers):
            devices.async_update_device(device.id, remove_config_entry_id=entry.entry_id)
