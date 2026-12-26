"""Parse doorbell presses out of a Foyer camera timeline."""

from conftest import client


def test_reads_doorbell_track_from_recorded_period() -> None:
    reply = [
        None,
        [
            [
                [100, 0],
                [110, 0],
                [
                    [
                        "session-1",
                        None,
                        None,
                        [100, 0],
                        [110, 0],
                        [["track-1", [101, 0], [108, 0], [8]]],
                    ]
                ],
            ]
        ],
    ]
    events = client.doorbell_events_from_timeline(reply)
    assert events == [
        {"track_id": "track-1", "start_ms": 101000, "types": [8]},
    ]


def test_ignores_motion_only_tracks() -> None:
    reply = [
        None,
        [
            [
                None,
                None,
                [
                    [
                        "session-2",
                        None,
                        None,
                        None,
                        None,
                        [["track-2", [50, 0], [55, 0], [1]]],
                    ]
                ],
            ]
        ],
    ]
    assert client.doorbell_events_from_timeline(reply) == []


def test_accepts_named_doorbell_event_type() -> None:
    reply = [
        None,
        [
            [
                None,
                None,
                None,
                None,
                [
                    None,
                    None,
                    None,
                    [
                        "session-3",
                        None,
                        None,
                        [20, 0],
                        [25, 0],
                        [["track-3", [21, 500000000], [24, 0], ["EVENT_TYPE_DOORBELL"]]],
                    ],
                ],
            ]
        ],
    ]
    events = client.doorbell_events_from_timeline(reply)
    assert events[0]["track_id"] == "track-3"
    assert events[0]["start_ms"] == 21500
