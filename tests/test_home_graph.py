"""Parse doorbells and cameras out of a Foyer GetHomeGraph reply."""

from conftest import client


def _device(
    device_id: str,
    name: str,
    device_type: str,
    *,
    nest_id: str | None = None,
    model: str | None = "Nest Doorbell (battery)",
) -> list:
    """Build a sparse JSON+protobuf device message."""
    third_party = ["nest", nest_id] if nest_id else None
    ident = [device_id, third_party]
    device: list = [None] * 17
    device[0] = ident
    device[3] = name
    device[5] = device_type
    device[16] = [None, model, None, "1.2.3"]
    if nest_id:
        device.extend([None] * 22)
        device[38] = [[["nest", f"DEVICE_{nest_id}"]]]
    return device


def test_discovers_doorbell_and_camera_and_ignores_protect() -> None:
    doorbell = _device("db-1", "Front door", client.DOORBELL_TYPE, nest_id="abc")
    camera = _device(
        "cam-1", "Yard", client.CAMERA_TYPE, model="Nest Cam Indoor (wired, 3rd gen)"
    )
    protect = _device("p-1", "Hall", "action.devices.types.SMOKE_DETECTOR")
    home = [None] * 7
    home[0] = "home-1"
    home[1] = "Casa"
    home[5] = [["room-1", None, "Porch", None, [doorbell]]]
    home[6] = [doorbell, camera, protect]

    devices = client._devices(home)
    by_id = {device.id: device for device in devices}

    assert set(by_id) == {"db-1", "cam-1"}
    assert by_id["db-1"].is_doorbell is True
    assert by_id["db-1"].room == "Porch"
    assert by_id["db-1"].nest_id == "abc"
    assert by_id["db-1"].stream_device_id == "DEVICE_abc"
    assert by_id["db-1"].stream_ids[0] == "DEVICE_abc"
    assert "db-1" in by_id["db-1"].stream_ids
    assert by_id["cam-1"].is_doorbell is False
    assert by_id["cam-1"].model == "Nest Cam Indoor (wired, 3rd gen)"
    assert by_id["cam-1"].stream_device_id == "cam-1"


def test_home_keeps_only_video_devices() -> None:
    home = client.Home("home-1", "Casa", ())
    assert home.devices == ()
    device = client.VideoDevice(
        id="db-1",
        name="Front door",
        room="Porch",
        model=None,
        software_version=None,
        device_type=client.DOORBELL_TYPE,
        nest_id=None,
        manufacturer="nest",
        stream_device_id="db-1",
        stream_ids=("db-1",),
    )
    assert device.is_doorbell
