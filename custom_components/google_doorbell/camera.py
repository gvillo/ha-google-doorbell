"""Camera entities for Google Home doorbells and cameras."""

from __future__ import annotations

from homeassistant.components.camera import Camera, CameraEntityFeature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import GoogleDoorbellCoordinator
from .entity import GoogleDoorbellEntity

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up camera entities from the coordinator."""
    coordinator: GoogleDoorbellCoordinator = entry.runtime_data
    async_add_entities(
        GoogleDoorbellCamera(coordinator, device)
        for device in coordinator.devices.values()
    )


class GoogleDoorbellCamera(GoogleDoorbellEntity, Camera):
    """A Google Home camera or doorbell.

    Live WebRTC and talkback are not wired yet. The entity exists so the
    device shows up in Home Assistant after Google Home sign-in. Official
    SDM streams cannot send audio back; talkback has to go through Foyer
    CameraService or Google Home for web.
    """

    _attr_name = None
    _attr_supported_features = CameraEntityFeature(0)
    _attr_is_streaming = False

    def __init__(self, coordinator: GoogleDoorbellCoordinator, device) -> None:
        """Initialize the camera."""
        GoogleDoorbellEntity.__init__(self, coordinator, device)
        Camera.__init__(self)
        self._attr_unique_id = f"{device.id}_camera"

    @property
    def extra_state_attributes(self) -> dict[str, str | bool | None]:
        """Expose research status on the entity."""
        device = self.device
        return {
            "google_device_id": device.id,
            "device_type": device.device_type,
            "is_doorbell": device.is_doorbell,
            "live_stream": "not_implemented",
            "talkback": "foyer_unverified",
            "official_sdm_talkback": False,
            "answer_in_google_home": "https://home.google.com",
        }

    async def async_camera_image(
        self, width: int | None = None, height: int | None = None
    ) -> bytes | None:  # noqa: ARG002
        """Return a still image. Snapshots are not implemented yet."""
        return None
