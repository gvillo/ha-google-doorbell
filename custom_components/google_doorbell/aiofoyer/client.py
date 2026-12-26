"""Read homes, doorbells and cameras from Google Home's Foyer API.

Google sends each protobuf message as a JSON list, where the first item is
field 1. Field numbers follow the community Foyer schema used by
homebridge-nest-accfactory and ha-nest-protect.
"""

from __future__ import annotations

import json
import logging
import time
import uuid
from dataclasses import dataclass
from http import HTTPStatus
from typing import TYPE_CHECKING, Any

from .auth import (
    AccessToken,
    FoyerAuthError,
    FoyerError,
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
    stream_ids: tuple[str, ...] = ()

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
        stream_ids = _stream_ids(raw_ids, google_id)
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
            stream_device_id=stream_ids[0],
            stream_ids=stream_ids,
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

    async def send_camera_view_intent(
        self, device_ids: str | Iterable[str]
    ) -> None:
        """Wake the camera before joining a live stream.

        Live Foyer parses this RPC as repeated metadata entries. Each entry
        needs a DeviceId message, not a bare UUID string. The previous body
        ``[[[uuid], 1]]`` made Google read ``metadata[0].device_id`` as that
        string and ``metadata[1]`` as the integer command.
        """
        ids = (device_ids,) if isinstance(device_ids, str) else tuple(device_ids)
        last_error: FoyerError | None = None
        seen: set[str] = set()
        for device_id in ids:
            if not device_id or device_id in seen:
                continue
            seen.add(device_id)
            for request in camera_view_intent_requests(device_id):
                try:
                    await self._call("CameraService/SendCameraViewIntent", request)
                    return
                except FoyerAuthError:
                    raise
                except FoyerError as err:
                    last_error = err
                    _LOGGER.debug(
                        "SendCameraViewIntent failed for %s with %s: %s",
                        device_id,
                        request,
                        err,
                    )
        if last_error is not None:
            raise last_error
        raise FoyerResponseError("SendCameraViewIntent has no device ID to try")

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
                1,
            ],
        )
        answer = _get(reply, 1)
        stream_id = _get(reply, 3)
        response_type = _get(reply, 2)
        join_status = _get(reply, 8)
        if join_status not in (None, 0, "0"):
            raise FoyerRefusedError(
                f"JoinStream rejected the offer for {device_id}: status {join_status}"
            )
        if response_type not in (None, "answer"):
            raise FoyerResponseError(
                f"JoinStream returned {response_type!r} instead of an answer"
            )
        if not isinstance(answer, str) or not answer:
            raise FoyerResponseError("JoinStream returned no SDP answer")
        if not isinstance(stream_id, str) or not stream_id:
            raise FoyerResponseError("JoinStream returned no stream ID")
        return {
            "sdp": answer,
            "response_type": response_type,
            "stream_id": stream_id,
            "device_id": device_id,
        }

    async def join_stream_with_fallback(
        self,
        device_ids: Iterable[str],
        offer_sdp: str,
    ) -> dict[str, Any]:
        """Try each stream ID and resolution until Foyer accepts the offer."""
        last_error: FoyerError | None = None
        seen: set[str] = set()
        for device_id in device_ids:
            if not device_id or device_id in seen:
                continue
            seen.add(device_id)
            for resolution in (2, 3, 1):
                try:
                    return await self.join_stream(
                        device_id, offer_sdp, resolution=resolution
                    )
                except FoyerAuthError:
                    raise
                except FoyerError as err:
                    last_error = err
                    _LOGGER.debug(
                        "JoinStream failed for %s at resolution %s: %s",
                        device_id,
                        resolution,
                        err,
                    )
        if last_error is not None:
            raise last_error
        raise FoyerResponseError("JoinStream has no device ID to try")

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
        self,
        google_device_id: str | Iterable[str],
        stream_id: str,
        *,
        start: bool,
    ) -> None:
        """Ask Foyer to start or stop talkback on an active stream."""
        ids = (
            (google_device_id,)
            if isinstance(google_device_id, str)
            else tuple(google_device_id)
        )
        last_error: FoyerError | None = None
        seen: set[str] = set()
        command = 1 if start else 2
        for device_id in ids:
            if not device_id or device_id in seen:
                continue
            seen.add(device_id)
            for request in talkback_requests(device_id, stream_id, command):
                try:
                    await self._call("CameraService/SendTalkback", request)
                    return
                except FoyerAuthError:
                    raise
                except FoyerError as err:
                    last_error = err
                    _LOGGER.debug(
                        "SendTalkback failed for %s with %s: %s",
                        device_id,
                        request,
                        err,
                    )
        if last_error is not None:
            raise last_error
        raise FoyerResponseError("SendTalkback has no device ID to try")

    async def list_doorbell_events(
        self, device_ids: Iterable[str], *, lookback_seconds: int = 90
    ) -> list[dict[str, Any]]:
        """Return recent doorbell presses from the camera timeline."""
        now = int(time.time())
        last_error: FoyerError | None = None
        seen: set[str] = set()
        for device_id in device_ids:
            if not device_id or device_id in seen:
                continue
            seen.add(device_id)
            try:
                reply = await self._call(
                    "CameraService/ListTimelinePeriods",
                    timeline_request(device_id, now - lookback_seconds, now),
                )
            except FoyerAuthError:
                raise
            except FoyerError as err:
                last_error = err
                continue
            events = doorbell_events_from_timeline(reply)
            if events:
                return events
        if last_error is not None:
            _LOGGER.debug("ListTimelinePeriods failed: %s", last_error)
        return []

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


_DOORBELL_EVENT_TYPES = {8, "8", "EVENT_TYPE_DOORBELL", "doorbell"}


def camera_view_intent_requests(device_id: str) -> tuple[list[Any], ...]:
    """Return SendCameraViewIntent bodies, most likely encoding first.

    DeviceId is a message. googleUuid / id is field 1, so the JSON+protobuf
    form is ``[device_id]``. The outer list is the repeated metadata field.
    """
    return (
        [[[[device_id], 1]]],
        [[[[device_id], [1]]]],
    )


def talkback_requests(
    device_id: str, stream_id: str, command: int
) -> tuple[list[Any], ...]:
    """Return SendTalkback bodies for StringValue and DeviceId encodings."""
    return (
        [[device_id], stream_id, command],
        [[[device_id]], stream_id, command],
        [[device_id], stream_id, [command]],
    )


def timeline_request(device_id: str, start_seconds: int, end_seconds: int) -> list[Any]:
    """Return a ListTimelinePeriods body."""
    return [
        [device_id, [start_seconds, 0], [end_seconds, 0]],
        1,
        True,
    ]


def _stream_ids(raw_ids: list[str], google_id: str) -> tuple[str, ...]:
    """Prefer PHX DEVICE_ IDs, then the Google UUID."""
    ordered: list[str] = []
    for candidate in (
        *(other for other in raw_ids if other.startswith(_NEST_ID_PREFIX)),
        google_id,
        *raw_ids,
    ):
        if candidate and candidate not in ordered:
            ordered.append(candidate)
    return tuple(ordered)


def doorbell_events_from_timeline(reply: Any) -> list[dict[str, Any]]:
    """Extract doorbell presses from a ListTimelinePeriods reply."""
    events: list[dict[str, Any]] = []
    for period in _items(reply, 2):
        session = (
            _get(period, 3, 1)
            or _get(period, 4, 4)
            or _get(period, 5, 4)
            or _get(period, 4, 1)
            or _get(period, 5, 1)
            or period
        )
        tracks = _items(session, 6)
        session_types = _event_types(_get(session, 7))
        if not tracks and _is_doorbell_event(session_types):
            start_ms = _timestamp_ms(_get(session, 4) or _get(period, 1))
            events.append(
                {
                    "track_id": _get(session, 1) or "session",
                    "start_ms": start_ms,
                    "types": session_types,
                }
            )
            continue
        for track in tracks:
            types = _event_types(_get(track, 4))
            if not _is_doorbell_event(types):
                continue
            events.append(
                {
                    "track_id": _get(track, 1) or "track",
                    "start_ms": _timestamp_ms(_get(track, 2)),
                    "types": types,
                }
            )
    events.sort(key=lambda event: event["start_ms"] or 0)
    return events


def _event_types(value: Any) -> list[Any]:
    """Normalize a repeated CameraEventType field."""
    if value is None:
        return []
    if isinstance(value, list):
        return value
    return [value]


def _is_doorbell_event(types: list[Any]) -> bool:
    """Return whether any event type is a doorbell press."""
    return any(item in _DOORBELL_EVENT_TYPES for item in types)


def _timestamp_ms(value: Any) -> int:
    """Convert a protobuf timestamp to Unix milliseconds."""
    if isinstance(value, list) and value:
        seconds = value[0] or 0
        nanos = value[1] if len(value) > 1 and value[1] else 0
        try:
            return int(seconds) * 1000 + int(nanos) // 1_000_000
        except (TypeError, ValueError):
            return 0
    if isinstance(value, (int, float)):
        number = int(value)
        return number if number > 10_000_000_000 else number * 1000
    return 0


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
