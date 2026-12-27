# Google Smart Home for Home Assistant

Home Assistant custom integration for Google Nest and Google Home devices, signed in as the **Google Home** app.

The Home Assistant domain is still `google_doorbell` so existing installs keep their config entry. The product name is **Google Smart Home**. The long-term scope is the Google Store connected-home catalog: Nest Doorbell, Nest Cam, Nest Hub Max, Nest Learning Thermostat, Nest Thermostat, First Alert SC5, Yale Smart Lock with Matter, Google Home Speaker, Nest Hub, Google TV Streamer, and Nest Wifi Pro. See [docs/ROADMAP.md](docs/ROADMAP.md).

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

Current support is Nest Doorbell (battery), Nest Doorbell (wired, 3rd gen), Nest Cam Indoor (wired, 3rd gen), Nest Cam Outdoor (wired, 2nd gen), Nest Cam (battery), Nest Cam with floodlight, and the Nest Hub Max camera: native WebRTC live view, talkback, and doorbell timeline rings. Version 0.4.0 renames the integration to Google Smart Home and keeps the `google_doorbell` domain. The brand icon is an overlapping collage of Google Store product photos.

## Requirements

- Home Assistant 2026.11 or newer
- A Google account with doorbells or cameras in the Google Home app
- Node.js on the Home Assistant host, used only to answer Google’s iOSGuard challenge. Override the binary with `GOOGLE_DOORBELL_NODE`.
- Chrome, Edge, or Firefox if you use the auth helper extension

## Installation

<!-- ha-marketplace:exclude-start -->
[![Open your Home Assistant instance and open a repository in the Marketplace.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=gvillo&repository=ha-google-smart-home&category=integration)

### Marketplace

Add this repository from the link above, or in the Marketplace with **Add from link**:

- Owner: `gvillo`
- Repository: `ha-google-smart-home`
- Category: Integration

Then install **Google Smart Home**.

### Manual

Copy `custom_components/google_doorbell` into your Home Assistant `custom_components` folder and restart.
<!-- ha-marketplace:exclude-end -->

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
- Device configuration URL pointing at Google Home for web

Open the camera entity to get the native Home Assistant more-info dialog: live view and **Start talking**. Enable **Settings → System → Labs → Two-way audio**.

## Wall panel and phone

Use the Google Smart Home camera entity from **Settings → Devices & services → Google Smart Home**. Do not use an official Nest SDM camera.

Dashboard button that opens the doorbell camera:

```yaml
type: button
name: Doorbell
icon: mdi:doorbell-video
entity: camera.front_door
show_state: false
tap_action:
  action: more-info
  entity: camera.front_door
```

Replace `camera.front_door` with the Google Smart Home camera entity, not an official Nest SDM camera.

When the doorbell rings, open that same more-info on a tablet or phone.

Phone / any browser already showing Home Assistant:

Open this URL, replacing host and entity: `http://homeassistant.local:8123/lovelace/0?more-info-entity-id=camera.front_door`

HTTPS is required for **Start talking** in a browser. The companion app can talk without HTTPS.

Fully Kiosk tablet:

```yaml
alias: Open doorbell camera on ring
mode: single
triggers:
  - trigger: state
    entity_id: event.front_door_doorbell
    not_from: [unknown, unavailable]
actions:
  - action: switch.turn_on
    continue_on_error: true
    target:
      entity_id: switch.kitchen_tablet_screen
  - action: switch.turn_off
    continue_on_error: true
    target:
      entity_id: switch.kitchen_tablet_screensaver
  - action: button.press
    continue_on_error: true
    target:
      entity_id: button.kitchen_tablet_bring_to_foreground
  - action: fully_kiosk.load_url
    target:
      device_id: FULLY_KIOSK_DEVICE_ID
    data:
      url: http://homeassistant.local:8123/lovelace/0?more-info-entity-id=camera.front_door
```

Notes:

- Use the real Google Smart Home camera entity from **Settings → Devices & services → Google Smart Home**.
- Fully Kiosk needs Remote Administration enabled, and the HA Fully Kiosk integration loaded.
- If the tablet is off the network, screen-on and `load_url` cannot work.
- Talk needs HTTPS or the companion app.
- Do not iframe `home.google.com`.
- Do not use SDM, `home.nest.com`, Nest cookies, or a master token.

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
