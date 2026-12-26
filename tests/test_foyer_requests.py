"""Foyer JSON+protobuf request shapes for camera RPCs."""

from conftest import client


UUID = "34122430-9695-4979-90bc-5009872f41cc"
DEVICE = "DEVICE_4E1D112616A3801B"


def test_view_intent_wraps_device_id_as_a_message() -> None:
    requests = client.camera_view_intent_requests(UUID)
    assert requests[0] == [[[[UUID], 1]]]
    # The broken 0.3.0 body nested one level too few, so Foyer treated the
    # UUID as metadata[0].device_id and 1 as metadata[1].
    assert requests[0] != [[[UUID], 1]]
    assert requests[0][0][0][0] == [UUID]


def test_view_intent_accepts_phx_device_ids() -> None:
    assert client.camera_view_intent_requests(DEVICE)[0] == [[[[DEVICE], 1]]]


def test_talkback_keeps_string_value_encoding_first() -> None:
    requests = client.talkback_requests(UUID, "stream-1", 1)
    assert requests[0] == [[UUID], "stream-1", 1]


def test_timeline_request_uses_seconds_window() -> None:
    assert client.timeline_request(DEVICE, 10, 20) == [
        [DEVICE, [10, 0], [20, 0]],
        1,
        True,
    ]
