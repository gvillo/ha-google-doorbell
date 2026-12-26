"""Read homes, doorbells and cameras from Google Home's Foyer API.

Google sends each protobuf message as a JSON list, where the first item is
field 1. Field numbers follow the community Foyer schema used by
homebridge-nest-accfactory and ha-nest-protect.
"""

from __future__ import annotations

import json
import logging
import uuid
from dataclasses import dataclass
from http import HTTPStatus
from typing import TYPE_CHECKING, Any

from .auth import (
    AccessToken,
    FoyerAuthError,
    FoyerRefusedError,
    FoyerResponseError,
    post,
    refresh_access_token,
)

if TYPE_CHECKING:
    from collections.abc import Iterable

    from aiohttp import ClientSession

_LOGGER = logging.getLogger(__name__)

FOYER_URL = (
    "https://googlehomefoyer-pa.googleapis.com/$rpc/google.internal.home.foyer.v1."
)
_CONTENT_TYPE = "application/json+protobuf"

DOORBELL_TYPE = "action.devices.types.DOORBELL"
CAMERA_TYPE = "action.devices.types.CAMERA"
_VIDEO_TYPES = frozenset({DOORBELL_TYPE, CAMERA_TYPE})
_NEST_ID_PREFIX = "DEVICE_"


@dataclass(frozen=True, slots=True)
class VideoDevice:
    """A doorbell or camera discovered in the Google Home graph."""

    id: str
    name: str
    room: str | None
    model: str | None
    software_version: str | None
    device_type: str
    nest_id: str | None
    manufacturer: str | None
    stream_device_id: str

    @property
    def is_doorbell(self) -> bool:
        """Return whether this device is a doorbell."""
        return self.device_type == DOORBELL_TYPE

    @classmethod
    def from_reply(cls, device: list[Any], room: str | None) -> VideoDevice:
        """Read a device from a GetHomeGraph reply."""
        ids = [_get(other, 2) for other in _items(device, 39, 1)]
        raw_ids = [
            str(other)
            for other in (*ids, _get(device, 1, 2, 2))
            if other
        ]
        nest_ids = [
            other.removeprefix(_NEST_ID_PREFIX)
            for other in raw_ids
            if other.startswith(_NEST_ID_PREFIX)
        ]
        google_id = _get(device, 1, 1)
        stream_device_id = next(
            (other for other in raw_ids if other.startswith(_NEST_ID_PREFIX)),
            google_id,
        )
        third_party = _get(device, 1, 2, 1) or ""
        manufacturer = None
        if isinstance(third_party, str) and third_party:
            manufacturer = third_party.split(".", 1)[0]
        return cls(
            id=google_id,
            name=_get(device, 4) or "",
            room=room,
            model=_get(device, 17, 2) or None,
            software_version=_get(device, 17, 4) or None,
            device_type=_get(device, 6) or "",
            nest_id=nest_ids[0] if nest_ids else None,
            manufacturer=manufacturer,
            stream_device_id=stream_device_id or google_id,
        )


@dataclass(frozen=True, slots=True)
class Home:
    """A home and the video devices in it."""

    id: str
    name: str
    devices: tuple[VideoDevice, ...]


@dataclass(frozen=True, slots=True)
class DeviceState:
    """Live traits Google Home currently reports for a device."""

    online: bool | None
    raw: dict[str, Any]


def _get(message: Any, *path: int) -> Any:
    """Return the field at a path of field numbers, or None if Google left it out."""
    for number in path:
        if not isinstance(message, list) or len(message) < number:
            return None
        message = message[number - 1]
    return message


def _items(message: Any, *path: int) -> list[Any]:
    """Return a repeated field, which Google leaves out when it's empty."""
    return _get(message, *path) or []


def _is_video_device(device: list[Any]) -> bool:
    """Return whether a home-graph device is a doorbell or camera."""
    return _get(device, 6) in _VIDEO_TYPES


def _devices(home: list[Any]) -> tuple[VideoDevice, ...]:
    """Return the doorbells and cameras of a home."""
    in_rooms = [
        (device, _get(room, 3))
        for room in _items(home, 6)
        for device in _items(room, 5)
    ]
    rooms = {_get(device, 1, 1): room for device, room in in_rooms}

    found: dict[str, VideoDevice] = {}
    for device in (*_items(home, 7), *(device for device, _ in in_rooms)):
        if not _is_video_device(device):
            continue
        if not (device_id := _get(device, 1, 1)):
            raise FoyerResponseError("Google listed a camera or doorbell without an ID")
        found.setdefault(device_id, VideoDevice.from_reply(device, rooms.get(device_id)))
    return tuple(found.values())


class FoyerClient:
    """Talk to Google Home's Foyer API as the Google Home app."""

    def __init__(
        self, session: ClientSession, refresh_token: str, device_id: str
    ) -> None:
        """Initialize with the refresh token and device ID from signing in."""
        self._session = session
        self._refresh_token = refresh_token
        self._device_id = device_id
        self._access_token: AccessToken | None = None
        self.access_tokens_issued = 0

    async def get_homes(self) -> list[Home]:
        """Return every home on the account, with its doorbells and cameras."""
        reply = await self._call(
            "StructuresService/GetHomeGraph",
            [None, None, str(uuid.uuid4())],
        )
        return [
            Home(_get(home, 1), _get(home, 2) or "", _devices(home))
            for home in _items(reply, 2)
        ]

    async def get_states(self, homes: Iterable[Home]) -> dict[str, DeviceState]:
        """Return the current traits of each video device, keyed by ID."""
        wanted = sorted({device.id for home in homes for device in home.devices})
        if not wanted:
            return {}
        reply = await self._call(
            "HomeControlService/GetTraits", [[[device_id] for device_id in wanted]]
        )
        states: dict[str, DeviceState] = {}
        for state in _items(reply, 1):
            device_id = _get(state, 1, 1)
            if device_id not in wanted:
                continue
            raw = _flatten_traits(state)
            online = raw.get("deviceStatus.online")
            states[device_id] = DeviceState(
                online=online if isinstance(online, bool) else None,
                raw=raw,
            )
        return states

    async def send_camera_view_intent(self, google_device_id: str) -> None:
        """Wake the camera before joining a live stream."""
        await self._call(
            "CameraService/SendCameraViewIntent",
            [[[google_device_id], 1]],
        )

    async def join_stream(
        self,
        device_id: str,
        offer_sdp: str,
        *,
        resolution: int = 2,
    ) -> dict[str, Any]:
        """Send a WebRTC offer and return the Foyer answer.

        Command names follow homebridge-nest-accfactory: offer, extend, end.
        """
        reply = await self._call(
            "CameraService/JoinStream",
            [
                offer_sdp,
                device_id,
                "offer",
                None,
                False,
                1,
                None,
                resolution,
            ],
        )
        answer = _get(reply, 1)
        stream_id = _get(reply, 3)
        if not isinstance(answer, str) or not answer:
            raise FoyerResponseError("JoinStream returned no SDP answer")
        if not isinstance(stream_id, str) or not stream_id:
            raise FoyerResponseError("JoinStream returned no stream ID")
        return {
            "sdp": answer,
            "response_type": _get(reply, 2),
            "stream_id": stream_id,
        }

    async def extend_stream(self, device_id: str, stream_id: str) -> bool:
        """Ask Foyer to keep a cloud live stream alive."""
        reply = await self._call(
            "CameraService/JoinStream",
            [None, device_id, "extend", stream_id],
        )
        # STATUS_STREAM_EXTENDED = 1
        return _get(reply, 5) in (1, "STATUS_STREAM_EXTENDED")

    async def end_stream(self, device_id: str, stream_id: str) -> None:
        """End a live stream session."""
        await self._call(
            "CameraService/JoinStream",
            [None, device_id, "end", stream_id, None, None, 2],
        )

    async def send_talkback(
        self, google_device_id: str, stream_id: str, *, start: bool
    ) -> None:
        """Ask Foyer to start or stop talkback on an active stream."""
        await self._call(
            "CameraService/SendTalkback",
            [[google_device_id], stream_id, 1 if start else 2],
        )

    async def _call(self, method: str, request: list[Any]) -> Any:
        """Call a Foyer method."""
        status, content = await self._post(method, request)
        if status == HTTPStatus.UNAUTHORIZED:
            self._access_token = None
            status, content = await self._post(method, request)

        if status != HTTPStatus.OK:
            reason = f"HTTP {status} {_get(content, 2) or ''}".strip()
            if status == HTTPStatus.UNAUTHORIZED:
                raise FoyerAuthError(f"{method} rejected the sign-in: {reason}")
            raise FoyerRefusedError(f"{method} was refused: {reason}")
        if content is None:
            raise FoyerResponseError(f"{method} sent an unreadable reply")
        return content

    async def _post(self, method: str, request: list[Any]) -> tuple[int, Any]:
        """Send a request with a valid access token."""
        if self._access_token is None or not self._access_token.is_usable:
            self._access_token = await refresh_access_token(
                self._session, self._refresh_token, self._device_id
            )
            self.access_tokens_issued += 1
        return await post(
            self._session,
            FOYER_URL + method,
            json.dumps(request),
            {
                "Authorization": f"Bearer {self._access_token.value}",
                "Content-Type": _CONTENT_TYPE,
            },
        )


def _flatten_traits(state: list[Any]) -> dict[str, Any]:
    """Flatten a GetTraits device reply into dotted names."""
    raw: dict[str, Any] = {}
    for category in _items(state, 2):
        category_name = _get(category, 1) or "unknown"
        for trait in _items(category, 2):
            name = f"{category_name}.{_get(trait, 1)}"
            raw.update(_flatten_value(name, _get(trait, 2)))
    return raw


def _flatten_value(name: str, value: Any) -> dict[str, Any]:
    """Turn a nested trait value into plain ones."""
    flat: dict[str, Any] = {}
    if (number := _get(value, 2)) is not None:
        flat[name] = float(number)
    elif (text := _get(value, 3)) is not None:
        flat[name] = text
    elif (boolean := _get(value, 4)) is not None:
        flat[name] = bool(boolean)
    for item in _items(value, 5, 1):
        flat.update(_flatten_value(f"{name}.{_get(item, 1)}", _get(item, 2)))
    return flat
