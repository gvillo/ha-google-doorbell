"""Best-effort doorbell press detection from Foyer GetTraits values."""

from __future__ import annotations

from typing import Any

_RING_TOKENS = ("doorbell", "chime", "press", "visitor", "ring")


def ring_marker(raw: dict[str, Any]) -> str | None:
    """Return a stable marker for the latest press-like traits, if any."""
    parts = [
        f"{key}={raw[key]}"
        for key in sorted(raw)
        if any(token in key.lower() for token in _RING_TOKENS)
    ]
    return "|".join(parts) or None


def is_new_ring(previous: str | None, current: str | None) -> bool:
    """Return whether the marker changed to a new press."""
    return current is not None and current != previous
