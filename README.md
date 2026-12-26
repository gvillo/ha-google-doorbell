# Google Doorbell for Home Assistant

Home Assistant custom integration for Google / Nest doorbells and cameras, signed in as the **Google Home** app.

The sign-in is the same unofficial Google Home flow as [ha-nest-protect#1](https://github.com/gvillo/ha-nest-protect/pull/1): iOSGuard device check, browser login, callback capture, Foyer API. `home.nest.com` is not used.

**Goal:** answer a doorbell from Home Assistant and talk to the visitor.

**Research conclusion:** official Google APIs cannot do talkback for a third-party HA integration. SDM live view is receive-only. Home APIs `startTalkback` is restricted to approved partners. `home.google.com` can talk, but it cannot be iframed. The path that can work inside HA is unofficial Foyer `CameraService` (`JoinStream` + `SendTalkback`). Details: [docs/RESEARCH.md](docs/RESEARCH.md).

## Status

This repository is the first setup:

- Google Home sign-in (extension or manual callback)
- Discovery of doorbells and cameras from the Google Home graph
- Device, camera, online, and doorbell event entities
- Client methods for Foyer `JoinStream` and `SendTalkback`, not live-verified yet
- Fallback: open [Google Home for web](https://home.google.com), which already supports 2-way talk

This branch adds native WebRTC live view, talkback, doorbell timeline rings, and a wall-panel card. Version 0.3.1 wraps `SendCameraViewIntent` `DeviceId` values as messages and continues to `JoinStream` if wake fails. Version 0.3.2 ships the integration icon and logo in `brand/`.

## Requirements

- Home Assistant 2026.11 or newer
- A Google account with doorbells or cameras in the Google Home app
- Node.js on the Home Assistant host, used only to answer Google’s iOSGuard challenge. Override the binary with `GOOGLE_DOORBELL_NODE`.
- Chrome, Edge, or Firefox if you use the auth helper extension

## Installation

### Manual

Copy `custom_components/google_doorbell` into your Home Assistant `custom_components` folder and restart.

### HACS

Add this repository as a custom repository, install **Google Doorbell**, then restart.

## Authentication

> This signs in as the Google Home app and uses an unofficial Google service. Google can change or block that flow at any time.

The setup form offers:

- **Use the Chrome Extension** — load `chrome_extension/` unpacked, capture the callback, paste it into Home Assistant.
- **Enter the callback manually** — copy the `com.google.sso.…` `Location` value from the browser Network tab.

A normal browser window is enough. If Google rejects the sign-in, try Incognito. On desktop the Google page can stay stuck on loading after sign-in. That is normal: the browser has no handler for the Google Home app callback scheme.

Home Assistant stores a Google Home refresh token in its configuration and backups. Do not share the callback or the token.

## What you get after setup

For each doorbell or camera Google Home returns:

- Camera entity with native WebRTC live view
- Online binary sensor
- Doorbell event entity
- **Show on panel** button
- Device configuration URL pointing at Google Home for web

## Wall panel

Add this card to the wall-panel dashboard:

```yaml
type: custom:google-doorbell-panel
camera_entity: camera.front_door
title: Front door
```

When the doorbell rings, the card opens a fullscreen live view. **Talk** turns on the browser microphone and starts Foyer talkback. Enable **Settings → System → Labs → Two-way audio**. Use HTTPS, or the HA companion app.

To test the overlay without a real ring, press **Open live view** on the card, **Show on panel**, or call `google_doorbell.show_panel`.

## Talk today, without waiting for native HA talkback

1. Open [https://home.google.com](https://home.google.com) in Chrome, Edge, or Firefox.
2. Open the doorbell live view.
3. Allow the microphone.
4. Press the microphone and talk.

An iframe of that page in a Home Assistant dashboard does not work. Google sends `X-Frame-Options: SAMEORIGIN`.

## Official APIs, briefly

| API | Talkback | Notes |
| --- | --- | --- |
| Nest Device Access (SDM) | No. SDP must be `a=recvonly`. | Used by core HA Nest. US$5. Events + listen-only live view. |
| Google Home APIs | Yes, `startTalkback`. | Android/iOS only. Camera traits restricted. Partner approval. |
| Google Home for web | Yes. | First-party UI. Not embeddable. |
| Foyer `CameraService` | Yes, unofficial. | Same backend as the Google Home app. Chosen path. |

## Development

```bash
python3 -m pytest tests
```

The unit tests cover home-graph parsing and callback extraction. They do not call Google.

## Credits

- Google Home sign-in and iOSGuard flow from [gvillo/ha-nest-protect#1](https://github.com/gvillo/ha-nest-protect/pull/1)
- Upstream Nest Protect integration: [iMicknl/ha-nest-protect](https://github.com/iMicknl/ha-nest-protect)
- Foyer camera RPCs documented by community projects such as homebridge-nest-accfactory
