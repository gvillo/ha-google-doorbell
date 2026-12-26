"""Camera entities for Google Home doorbells and cameras."""

from __future__ import annotations

import asyncio
from typing import Any

from homeassistant.components.camera import (
    Camera,
    CameraEntityCapabilities,
    CameraEntityFeature,
    WebRTCAnswer,
    WebRTCClientConfiguration,
    WebRTCSendMessage,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .aiofoyer import FoyerError
from .const import DOMAIN, LOGGER
from .coordinator import GoogleDoorbellCoordinator
from .entity import GoogleDoorbellEntity
from .sdp import offer_sends_audio

PARALLEL_UPDATES = 0
_EXTEND_SECONDS = 30
_DATA_CHANNEL = "webrtc-datachannel"


async def async_setup_entry(
    hass: HomeAssistant,
    entry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up camera entities from the coordinator."""
    coordinator: GoogleDoorbellCoordinator = entry.runtime_data
    cameras = [
        GoogleDoorbellCamera(coordinator, device)
        for device in coordinator.devices.values()
    ]
    hass.data.setdefault(DOMAIN, {}).setdefault("cameras", {})
    for camera in cameras:
        hass.data[DOMAIN]["cameras"][camera.unique_id] = camera
    async_add_entities(cameras)


class GoogleDoorbellCamera(GoogleDoorbellEntity, Camera):
    """A Google Home camera or doorbell with native WebRTC live view."""

    _attr_name = None
    _attr_supported_features = CameraEntityFeature.STREAM

    def __init__(self, coordinator: GoogleDoorbellCoordinator, device) -> None:
        """Initialize the camera."""
        GoogleDoorbellEntity.__init__(self, coordinator, device)
        Camera.__init__(self)
        self._attr_unique_id = f"{device.id}_camera"
        self._attr_camera_entity_capabilities = CameraEntityCapabilities(
            two_way_audio=True
        )
        self._sessions: dict[str, dict[str, Any]] = {}
        self._last_error: str | None = None
        self._active_stream_id: str | None = None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Expose stream identifiers used by talkback and the panel card."""
        device = self.device
        state = self.coordinator.states.get(device.id)
        return {
            "google_device_id": device.id,
            "stream_device_id": self._active_stream_id or device.stream_device_id,
            "stream_ids": list(device.stream_ids or (device.stream_device_id, device.id)),
            "device_type": device.device_type,
            "is_doorbell": device.is_doorbell,
            "trait_keys": sorted(state.raw) if state else [],
            "last_stream_error": self._last_error,
            "answer_in_google_home": "https://home.google.com",
        }

    async def async_camera_image(
        self, width: int | None = None, height: int | None = None
    ) -> bytes | None:  # noqa: ARG002
        """Return a still image. Snapshots are not implemented yet."""
        return None

    @callback
    def _async_get_webrtc_client_configuration(self) -> WebRTCClientConfiguration:
        """Ask the frontend to open the data channel Foyer expects."""
        return WebRTCClientConfiguration(data_channel=_DATA_CHANNEL)

    async def async_handle_async_webrtc_offer(
        self, offer_sdp: str, session_id: str, send_message: WebRTCSendMessage
    ) -> None:
        """Exchange the browser offer with Foyer JoinStream."""
        device = self.device
        client = self.coordinator.client
        stream_ids = device.stream_ids or (device.stream_device_id, device.id)
        try:
            await client.send_camera_view_intent((device.id, *stream_ids))
        except FoyerError as err:
            LOGGER.warning(
                "Camera wake failed for %s, trying JoinStream anyway: %s",
                device.name,
                err,
            )
        try:
            answer = await client.join_stream_with_fallback(stream_ids, offer_sdp)
        except FoyerError as err:
            self._last_error = str(err)
            LOGGER.error("Google Home live view failed for %s: %s", device.name, err)
            raise HomeAssistantError(f"Google Home live view failed: {err}") from err

        self._last_error = None
        self._active_stream_id = answer["device_id"]
        self._sessions[session_id] = {
            "stream_id": answer["stream_id"],
            "device_id": answer["device_id"],
            "talking": False,
        }
        send_message(WebRTCAnswer(answer["sdp"]))
        self._sessions[session_id]["extend_task"] = self.hass.async_create_task(
            self._extend_loop(session_id)
        )
        if offer_sends_audio(offer_sdp):
            await self.async_start_talkback(session_id)

    async def async_on_webrtc_candidate(self, session_id: str, candidate) -> None:
        """Ignore trickle ICE. Foyer answers with a complete candidate set."""
        return

    @callback
    def close_webrtc_session(self, session_id: str) -> None:
        """Stop talkback and end the Foyer stream."""
        session = self._sessions.pop(session_id, None)
        if session is None:
            return
        task = session.get("extend_task")
        if task is not None:
            task.cancel()
        self.hass.async_create_task(self._async_close_session(session))
        super().close_webrtc_session(session_id)

    async def async_wake(self) -> None:
        """Wake a battery doorbell before the panel opens live view."""
        try:
            device = self.device
            stream_ids = device.stream_ids or (device.stream_device_id, device.id)
            await self.coordinator.client.send_camera_view_intent(
                (device.id, *stream_ids)
            )
        except FoyerError as err:
            LOGGER.debug("Camera wake failed for %s: %s", self.device.name, err)

    async def async_start_talkback(self, session_id: str | None = None) -> None:
        """Tell the doorbell to play uplink audio."""
        session = self._session_for(session_id)
        if session is None:
            raise HomeAssistantError("Open the live view before talking")
        if session["talking"]:
            return
        try:
            await self.coordinator.client.send_talkback(
                self._talkback_ids(), session["stream_id"], start=True
            )
        except FoyerError as err:
            raise HomeAssistantError(f"Talkback failed: {err}") from err
        session["talking"] = True

    async def async_stop_talkback(self, session_id: str | None = None) -> None:
        """Stop doorbell talkback."""
        session = self._session_for(session_id)
        if session is None or not session["talking"]:
            return
        try:
            await self.coordinator.client.send_talkback(
                self._talkback_ids(), session["stream_id"], start=False
            )
        except FoyerError as err:
            LOGGER.debug("Talkback stop failed: %s", err)
        session["talking"] = False

    def _talkback_ids(self) -> tuple[str, ...]:
        """Return Google UUID and stream IDs that talkback can target."""
        device = self.device
        ids = [device.id, *(device.stream_ids or (device.stream_device_id,))]
        return tuple(dict.fromkeys(item for item in ids if item))

    def _session_for(self, session_id: str | None) -> dict[str, Any] | None:
        """Return one session, or the newest active session."""
        if session_id and session_id in self._sessions:
            return self._sessions[session_id]
        if not self._sessions:
            return None
        return next(reversed(self._sessions.values()))

    async def _extend_loop(self, session_id: str) -> None:
        """Keep a cloud stream alive while the viewer stays open."""
        try:
            while session_id in self._sessions:
                await asyncio.sleep(_EXTEND_SECONDS)
                session = self._sessions.get(session_id)
                if session is None:
                    return
                try:
                    extended = await self.coordinator.client.extend_stream(
                        session["device_id"], session["stream_id"]
                    )
                except FoyerError as err:
                    LOGGER.debug("Stream extend failed: %s", err)
                    return
                if not extended:
                    LOGGER.debug("Google did not extend stream %s", session["stream_id"])
                    return
        except asyncio.CancelledError:
            return

    async def _async_close_session(self, session: dict[str, Any]) -> None:
        """Best-effort remote cleanup."""
        client = self.coordinator.client
        stream_id = session["stream_id"]
        if session.get("talking"):
            try:
                await client.send_talkback(
                    self._talkback_ids(), stream_id, start=False
                )
            except FoyerError as err:
                LOGGER.debug("Talkback stop failed: %s", err)
        try:
            await client.end_stream(session["device_id"], stream_id)
        except FoyerError as err:
            LOGGER.debug("Stream end failed: %s", err)
