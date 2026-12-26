"""Constants for the Google Doorbell integration."""

from __future__ import annotations

import logging
from typing import Final

from homeassistant.const import Platform

LOGGER: logging.Logger = logging.getLogger(__package__)

DOMAIN: Final = "google_doorbell"
ATTRIBUTION: Final = "Data provided by Google Home"

CONF_FOYER_TOKEN: Final = "foyer_token"
CONF_FOYER_DEVICE_ID: Final = "foyer_device_id"
CONF_REDIRECT: Final = "redirect"
CONF_HOMES: Final = "homes"

GOOGLE_HOME_WEB: Final = "https://home.google.com"
SCAN_INTERVAL_SECONDS: Final = 5
EVENT_DOORBELL_RING: Final = "google_doorbell_ring"
EVENT_DOORBELL_SHOW: Final = "google_doorbell_show"
FRONTEND_URL: Final = "/google_doorbell/google-doorbell-panel.js"

PLATFORMS: list[Platform] = [
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.CAMERA,
    Platform.EVENT,
]
