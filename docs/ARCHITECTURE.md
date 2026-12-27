# Architecture

The integration is named Google Smart Home. The Home Assistant domain remains `google_doorbell` until a config-entry migration exists. Current platforms cover Nest Doorbell, Nest Cam, and the Nest Hub Max camera. The rest of the Google Store connected-home products are listed in [ROADMAP.md](ROADMAP.md).

## Sign-in

Same Google Home app flow as [ha-nest-protect#1](https://github.com/gvillo/ha-nest-protect/pull/1):

1. Home Assistant calls Google `authadvice` as the Chromecast / Google Home iOS client.
2. iOSGuard answers the device challenge. Node.js must be on `PATH`, or set `GOOGLE_DOORBELL_NODE`.
3. The user opens the sign-in URL. Google redirects to `com.google.sso.…:/authCallback`.
4. The Chrome extension or the Network tab captures that callback.
5. Home Assistant stores a Google Home refresh token and the minted device ID.

`home.nest.com` is not used.

## Discovery

`StructuresService/GetHomeGraph` lists homes. Devices whose type is `action.devices.types.DOORBELL` or `action.devices.types.CAMERA` become Home Assistant devices.

Each device gets:

- a `camera` entity
- an online `binary_sensor`
- a doorbell `event` entity when the type is doorbell

The camera entity implements native WebRTC. The frontend offer goes to Foyer `JoinStream` (`offer` / `extend` / `end`), trying the PHX `DEVICE_` ID first and then the Google UUID. Talkback uses `SendTalkback`. Doorbell presses come from `ListTimelinePeriods` (`EVENT_TYPE_DOORBELL`) and, if present, GetTraits markers.

## Next media path

```
HA frontend  --SDP offer-->  integration
integration  --JoinStream-->  Foyer CameraService
Foyer        --SDP answer-->  integration
browser      --WebRTC------>  Google / doorbell
user talks   --SendTalkback + uplink audio--> doorbell speaker
```

Official SDM is intentionally not the media path: its WebRTC offer must be `a=recvonly`.

## Fallback

Every device sets `configuration_url` to `https://home.google.com`, where Google already supports 2-way talk. An iframe of that site is blocked.

## Wall panel and phone

Live view and talk use the native camera more-info dialog. A dashboard button can open that dialog with `tap_action: more-info`. A ring automation can wake a Fully Kiosk tablet and load the same more-info URL.
