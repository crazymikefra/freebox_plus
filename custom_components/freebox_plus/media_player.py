"""Media Player integration for Freebox."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .api import FreeboxError
from .groupes import device_info

from homeassistant.components.media_player import (
    MediaPlayerEntity,
    MediaPlayerEntityFeature,
    MediaPlayerState,
)

from .medias import player_command, player_volume

MODULE = "player"



async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the media player platform from a config entry."""
    coordinator = entry.runtime_data
    known: set = set()

    @callback
    def add_new_items() -> None:
        new = set(coordinator.data.get(MODULE, {})) - known
        known.update(new)
        if new:
            async_add_entities(
                FreeboxPlayer(coordinator, entry, item_id) for item_id in new
            )

    add_new_items()
    entry.async_on_unload(coordinator.async_add_listener(add_new_items))


class FreeboxPlayer(CoordinatorEntity, MediaPlayerEntity):
    """Representation of a Freebox media player."""

    _attr_has_entity_name = True
    
    _attr_supported_features = (
        MediaPlayerEntityFeature.VOLUME_SET
        | MediaPlayerEntityFeature.VOLUME_MUTE
        | MediaPlayerEntityFeature.PLAY
        | MediaPlayerEntityFeature.PAUSE
        | MediaPlayerEntityFeature.STOP
        | MediaPlayerEntityFeature.NEXT_TRACK
        | MediaPlayerEntityFeature.PREVIOUS_TRACK
    )

    def __init__(self, coordinator, entry, item_id):
        super().__init__(coordinator)
        self._item_id = item_id
        self._attr_unique_id = f"{entry.unique_id}_player_{item_id}"
        self._attr_device_info = device_info(entry, "player")

    @property
    def _item(self):
        return self.coordinator.data.get("player", {}).get(self._item_id)

    @property
    def name(self) -> str | None:
        # Suit le nom donné au Player sur la box
        return self._item["name"] if self._item else None

    @property
    def available(self) -> bool:
        return bool(super().available and self._item and self._item["reachable"])

    @property
    def state(self) -> MediaPlayerState | None:
        if not self._item:
            return None
        if self._item["power_state"] == "standby":
            return MediaPlayerState.STANDBY
        return MediaPlayerState.ON

    @property
    def volume_level(self) -> float | None:
        if self._item and self._item.get("volume") is not None:
            return self._item["volume"] / 100
        return None

    @property
    def is_volume_muted(self) -> bool | None:
        return self._item["mute"] if self._item else None

    async def _run(self, func, arg):
        try:
            await func(
                self.coordinator.client,
                self._item_id,
                self._item["api_version"],
                arg,
            )
        except FreeboxError as err:
            raise HomeAssistantError(f"{err} ({err.code})") from err
        await self.coordinator.async_request_refresh()

    async def async_media_play(self, **kwargs) -> None:
        await self._run(player_command, "play_pause")

    async def async_media_pause(self, **kwargs) -> None:
        await self._run(player_command, "play_pause")

    async def async_media_stop(self, **kwargs) -> None:
        await self._run(player_command, "stop")

    async def async_media_next_track(self, **kwargs) -> None:
        await self._run(player_command, "next")

    async def async_media_previous_track(self, **kwargs) -> None:
        await self._run(player_command, "prev")

    async def async_set_volume_level(self, volume: float, **kwargs) -> None:
        await self._run(player_volume, {"volume": round(volume * 100)})

    async def async_mute_volume(self, mute: bool, **kwargs) -> None:
        await self._run(player_volume, {"mute": mute})
