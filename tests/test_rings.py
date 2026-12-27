"""Doorbell press marker detection."""

from pathlib import Path
import importlib.util

PATH = Path(__file__).resolve().parents[1] / "custom_components" / "google_doorbell" / "rings.py"
SPEC = importlib.util.spec_from_file_location("google_doorbell_rings", PATH)
assert SPEC and SPEC.loader
rings = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(rings)


def test_ring_marker_picks_chime_traits() -> None:
    raw = {
        "deviceStatus.online": True,
        "doorbell.lastPress": 123,
        "camera.motion": False,
    }
    assert rings.ring_marker(raw) == "doorbell.lastPress=123"


def test_new_ring_requires_a_changed_marker() -> None:
    assert rings.is_new_ring(None, "doorbell.lastPress=1") is True
    assert rings.is_new_ring("doorbell.lastPress=1", "doorbell.lastPress=1") is False
    assert rings.is_new_ring("doorbell.lastPress=1", "doorbell.lastPress=2") is True


def test_timeline_marker_counts_as_a_new_ring() -> None:
    assert rings.is_new_ring(
        "timeline:track-1:1000", "timeline:track-2:2000"
    ) is True
