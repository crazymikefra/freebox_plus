"""Freebox Plus : réglages de la box et accès générique à l'API."""

from __future__ import annotations

from datetime import timedelta
import logging

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, Platform
from homeassistant.core import (
    HomeAssistant,
    ServiceCall,
    ServiceResponse,
    SupportsResponse,
)
from homeassistant.exceptions import (
    ConfigEntryAuthFailed,
    HomeAssistantError,
)

from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.service import async_register_admin_service
from homeassistant.helpers.typing import ConfigType
from homeassistant.helpers.update_coordinator import (
    DataUpdateCoordinator,
    UpdateFailed,
)

from .actions import async_register_actions
from .api import FreeboxClient, FreeboxError
from .appels import nouveaux_appels
from .const import CONF_APP_TOKEN, DOMAIN
from .modules import fetch_all
from .nettoyage import async_remove_trackers

_LOGGER = logging.getLogger(__name__)
PLATFORMS = [
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.COVER,
    Platform.MEDIA_PLAYER,
    Platform.NUMBER,
    Platform.SELECT,
    Platform.SENSOR,
    Platform.SWITCH,
]
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

CALL_API_SCHEMA = vol.Schema(
    {
        vol.Required("method"): vol.In(["GET", "POST", "PUT", "DELETE"]),
        vol.Required("path"): cv.string,
        vol.Optional("body"): vol.Any(dict, list),
    }
)


class FreeboxCoordinator(DataUpdateCoordinator[dict[str, dict]]):
    def __init__(
        self, hass: HomeAssistant, entry: ConfigEntry, client: FreeboxClient
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=timedelta(seconds=30),
        )
        self.client = client
        self._failed: set[str] = set()

    async def _async_update_data(self) -> dict[str, dict]:
        try:
            return await fetch_all(self.client, self._failed, self.data)
        except FreeboxError as err:
            if err.code == "invalid_token":
                # Accès révoqué sur la box : HA propose de refaire l'appairage
                raise ConfigEntryAuthFailed(str(err)) from err
            raise UpdateFailed(str(err)) from err



async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    async def call_api(call: ServiceCall) -> ServiceResponse:
        entries = hass.config_entries.async_loaded_entries(DOMAIN)
        if not entries:
            raise HomeAssistantError("Freebox Plus n'est pas configurée")

        path = call.data["path"].lstrip("/")
        if ".." in path or "://" in path or path.startswith("login"):
            raise HomeAssistantError("Chemin non autorisé")

        coordinator: FreeboxCoordinator = entries[0].runtime_data
        try:
            result = await coordinator.client.call(
                call.data["method"], path, call.data.get("body")
            )
        except FreeboxError as err:
            raise HomeAssistantError(f"{err} ({err.code})") from err

        if call.data["method"] != "GET":
            await coordinator.async_request_refresh()
        return {"result": result}

    async_register_admin_service(
        hass,
        DOMAIN,
        "call_api",
        call_api,
        schema=CALL_API_SCHEMA,
        supports_response=SupportsResponse.OPTIONAL,
    )
    async_register_actions(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    client = FreeboxClient(
        async_get_clientsession(hass),
        entry.data[CONF_HOST],
        entry.data[CONF_APP_TOKEN],
    )
    coordinator = FreeboxCoordinator(hass, entry, client)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    # L'appareil principal doit exister avant les sous-appareils
    dr.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(DOMAIN, entry.unique_id)},
        name="Freebox Plus",
        manufacturer="Free",
    )
    async_remove_trackers(hass, entry)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    _suivre_appels(hass, entry, client)
    # Une option modifiée met à jour les attributs sans recharger l'intégration
    entry.async_on_unload(entry.add_update_listener(_options_modifiees))
    return True


async def _options_modifiees(hass: HomeAssistant, entry: ConfigEntry) -> None:
    entry.runtime_data.async_update_listeners()


def _suivre_appels(
    hass: HomeAssistant, entry: ConfigEntry, client: FreeboxClient
) -> None:
    """Sonde le journal d'appels toutes les 5 s et signale les nouveaux appels.

    Une entrée apparaît dès la sonnerie (type « missed », durée 0).
    """
    dernier: int | None = None
    en_cours = False

    async def sonder(_now) -> None:
        nonlocal dernier, en_cours
        if en_cours:
            return
        en_cours = True
        try:
            log = await client.call("GET", "call/log/") or []
            neufs, dernier = nouveaux_appels(log, dernier)
            for appel in neufs:
                hass.bus.async_fire(
                    f"{DOMAIN}_call",
                    {
                        key: appel.get(key)
                        for key in (
                            "id", "type", "number", "name", "datetime", "duration"
                        )
                    },
                )
        except FreeboxError as err:
            _LOGGER.debug("Journal d'appels illisible : %s", err.code)
        finally:
            en_cours = False

    entry.async_on_unload(
        async_track_time_interval(hass, sonder, timedelta(seconds=5))
    )


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
