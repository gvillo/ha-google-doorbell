# Research: answering a Google doorbell from Home Assistant

Date: 2026-12-26

Goal: sign in the same way as [ha-nest-protect#1](https://github.com/gvillo/ha-nest-protect/pull/1), connect to Google Home, put Google / Nest doorbells in Home Assistant, and **answer the doorbell and talk**.

Short answer: **talkback is possible on the device and in Google’s own apps, including [home.google.com](https://home.google.com). It is not available on any public Google API that a Home Assistant custom integration can call today.** The only path that could deliver native answer-and-talk inside HA is the unofficial Foyer `CameraService` used by the Google Home app. Official APIs stop at listen-only live view. An iframe of Google Home is blocked by the browser.

## What “answer and talk” requires

1. A doorbell press event in HA.
2. Live video of the visitor.
3. Hear the visitor.
4. Send microphone audio back to the doorbell speaker.

Google Nest doorbells already do 1–4 in the Google Home mobile app and in Google Home for web. The question is whether a third-party client can do the same.

## Official Google developer surfaces

### 1. Nest Device Access / Smart Device Management (SDM) API

Docs: [CameraLiveStream](https://developers.google.com/nest/device-access/traits/device/camera-live-stream), [battery doorbell](https://developers.google.com/nest/device-access/api/doorbell-battery), [wired doorbell](https://developers.google.com/nest/device-access/api/doorbell-wired), [legacy doorbell](https://developers.google.com/nest/device-access/api/doorbell), [supported devices](https://developers.google.com/nest/device-access/supported-devices).

This is what the official [Home Assistant Nest integration](https://www.home-assistant.io/integrations/nest/) uses.

What it can do:

- List cameras and doorbells.
- Doorbell `Chime`, `CameraMotion`, `CameraPerson` events over Cloud Pub/Sub.
- Live WebRTC (or RTSP on unmigrated legacy devices until the Nest app retires on **2027-01-25**).
- Clip preview on newer doorbells.

What it cannot do:

- Two-way audio. `GenerateWebRtcStream` **requires** the SDP audio line to be `a=recvonly`. `a=sendrecv` is rejected. There is no talkback command.

Other constraints:

- One-time **US$5** Device Access registration.
- Consumer Google account only. Workspace and Advanced Protection are unsupported.
- Google-hosted Pub/Sub topics stop after **2026-11-30**; projects must use a self-hosted topic.
- Battery doorbell streams last about five minutes and cannot be extended.

**Verdict:** usable for ring events + listen-only live view. It cannot answer and talk. HA already covers this path. Rebuilding it here would not meet the goal.

### 2. Google Home APIs (Android / iOS)

Docs: [Home APIs](https://developers.home.google.com/apis), [Android doorbell](https://developers.home.google.com/apis/android/device/doorbell), [iOS doorbell](https://developers.home.google.com/apis/ios/device/doorbell), [permissions](https://developers.home.google.com/apis/android/permissions).

This is the first official surface that actually documents talkback:

- `WebRtcLiveView.startLiveView(offerSdp)`
- `extendLiveView(mediaSessionId)`
- **`startTalkback(mediaSessionId)` / `stopTalkback(mediaSessionId)`**
- `PresetMessage.playPresetMessage` for canned doorbell replies

Google marks the camera and doorbell device types and these traits as **restricted and not available for general use**. `home.platform.v2` needs partner approval. The Home APIs are **mobile SDKs**, not a REST API a Python HA integration can call. The Google Home Developer Console is still not open for self-serve registration. Community reports from November 2026 say individual / personal apps are not allowlisted for camera talkback.

**Verdict:** technically the right official API, legally and practically closed to this project unless Google grants partner access.

### 3. Device Access commercial program

[Apply for Commercial Development](https://developers.google.com/nest/device-access/project/apply): **“We are not accepting new applications at this time.”** Personal sandbox use of SDM remains listen-only.

### 4. Cloud-to-cloud CameraStream

[CameraStream](https://developers.home.google.com/cloud-to-cloud/traits/camerastream) is for **device makers** exposing *their* cameras to Google. It is not a way to pull a Nest doorbell into HA. Google’s own notes describe WebRTC there as low-latency **one-way** talk toward displays.

### 5. Matter

Home Assistant 2026.11 can show Matter 1.5 cameras and has a Labs talk button. Nest doorbells are certified as **Matter bridges**, not Matter cameras. Pairing a Nest doorbell to HA over Matter does not expose its video or talkback.

## Google Home for web (the only official talk path a browser can use today)

[Google Home for web](https://support.google.com/googlehome/answer/9241220) at `https://home.google.com` supports:

- Camera / doorbell live view
- **2-way talk**, after the browser grants microphone permission
- History and clips on supported models

This is the practical fallback when native HA talkback is not ready: open Google Home for web, press the microphone, talk.

It is a first-party Google page, not an API.

## iframe and embed options (last resort)

Checked live on 2026-12-26:

| URL | Framing headers |
| --- | --- |
| `https://home.google.com/` | `X-Frame-Options: SAMEORIGIN` |
| `https://home.nest.com/` | `X-Frame-Options: DENY` and CSP `frame-ancestors 'none'` |
| `https://nest.google.com/` | Redirects to Google Home |

Home Assistant’s [webpage / iframe card](https://www.home-assistant.io/dashboards/iframe) cannot embed those origins. The browser enforces the headers.

Older `https://video.nest.com/embedded/live/...` public shares worked for some 1st-gen Nest cameras. Second-generation and Google Home-migrated devices lost public livestream sharing. Those embeds were also listen-oriented and exposed the camera to anyone with the URL.

A reverse proxy that strips `X-Frame-Options` would be a clickjacking hole around a Google login page, would break Google’s CSP / cookie rules, and is not a viable product path.

**iframe verdict:** not viable. Last resort that *does* work: a dashboard button or device `configuration_url` that opens `https://home.google.com` in a new tab, where 2-way talk already exists.

## Unofficial Google Home / Foyer path

[ha-nest-protect#1](https://github.com/gvillo/ha-nest-protect/pull/1) signs in as the **Google Home / Chromecast iOS client**, answers Google’s iOSGuard challenge, captures the `com.google.sso.…:/authCallback` redirect, and calls Foyer:

`https://googlehomefoyer-pa.googleapis.com/$rpc/google.internal.home.foyer.v1.*`

That is the same backend the Google Home app and Google Home for web use. Protects were read-only there. Cameras are different.

Community Foyer schema (`CameraService`):

| RPC | Role |
| --- | --- |
| `JoinStream` | SDP offer/answer for WebRTC live view |
| `SendTalkback` | `COMMAND_START` / `COMMAND_STOP` on an active `streamId` |
| `SendCameraViewIntent` | Wake / view intent |

Projects that already use this for cameras:

- [homebridge-nest-accfactory](https://github.com/n0rt0nthec4t/homebridge-nest-accfactory) — live view **and two-way audio** for Nest cameras/doorbells in HomeKit, including migrated Google Home devices.
- [nalditopr/nest-rtsp](https://github.com/nalditopr/nest-rtsp) — Foyer `JoinStream` to RTSP (listen path).
- [kapji/ghome-foyer-api](https://github.com/kapji/ghome-foyer-api) — generated Foyer stubs.

This is the only investigated path that can plausibly put **answer + talk** inside Home Assistant without a Google partner contract, because it is the same talkback control plane Google’s own clients use.

Risks:

- Unofficial. Google can change or block the client, the iOSGuard check, or Foyer at any time. The nest-protect PR already documents that.
- The Google Home refresh token is a high-value secret. It lives in HA config and backups.
- WebRTC in HA needs a browser offer, Opus, a data channel, and a talk button. HA already has this pattern for Nest SDM cameras and Matter cameras.
- `JoinStream` / `SendTalkback` JSON field encoding is **not live-verified** in this repo yet. The client methods exist so the next step can probe a real doorbell.
- Ring events on Foyer are not mapped yet. SDM Pub/Sub remains the official event path; Foyer `GetTraits` may expose a chime trait after a live dump.

## Options ranked for this repo

| Rank | Option | Ring | Live view | Talk | HA-native | Status |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Unofficial Foyer `CameraService` after Google Home sign-in | Likely, after trait mapping | Yes, if `JoinStream` works with this token | Yes, if `SendTalkback` works | Yes | **Chosen implementation path.** Auth + discovery scaffolded. Stream/talk next. |
| 2 | Official SDM / core Nest integration | Yes | Yes, listen-only | No | Yes | Use today for events/video. Cannot talk. |
| 3 | Google Home APIs `startTalkback` | Yes, if granted | Yes | Yes | No (mobile SDK + partner gate) | Closed to this project. |
| 4 | Open Google Home for web in a new tab | In Google’s UI | Yes | Yes | No | **Working fallback today.** |
| 5 | iframe `home.google.com` | — | — | — | Attempted embed | **Blocked** by `X-Frame-Options: SAMEORIGIN`. |
| 6 | Legacy `video.nest.com` embed | No | Sometimes, old devices | Weak / public | iframe | Dead for current doorbells. |
| 7 | Matter camera | No | No for Nest doorbells | No | Yes for other brands | Nest doorbells are bridges, not cameras. |

## Recommended product shape

1. Keep the Google Home sign-in from ha-nest-protect#1. Do not bring back Nest cookies or `home.nest.com`.
2. Discover `action.devices.types.DOORBELL` and `CAMERA` from Foyer `GetHomeGraph`.
3. Implement live view with `CameraService.JoinStream` and HA’s WebRTC camera path.
4. Implement talk with a sendrecv (or separate send) audio track plus `SendTalkback`.
5. Map doorbell press traits and fire HA `event` entities.
6. Until 3–4 work, keep a one-click fallback to Google Home for web so a visitor can still be answered.
7. Do not spend time on SDM talkback or iframes.

## Sources

- https://github.com/gvillo/ha-nest-protect/pull/1
- https://developers.google.com/nest/device-access/traits/device/camera-live-stream
- https://developers.google.com/nest/device-access/api/doorbell-battery
- https://developers.google.com/nest/device-access/api/doorbell-wired
- https://developers.google.com/nest/device-access/api/doorbell
- https://developers.google.com/nest/device-access/supported-devices
- https://developers.google.com/nest/device-access/registration
- https://developers.google.com/nest/device-access/project/apply
- https://developers.google.com/nest/device-access/subscribe-to-events
- https://developers.home.google.com/apis
- https://developers.home.google.com/apis/android/device/doorbell
- https://developers.home.google.com/apis/ios/device/doorbell
- https://developers.home.google.com/apis/android/permissions
- https://developers.home.google.com/cloud-to-cloud/traits/camerastream
- https://www.home-assistant.io/integrations/nest/
- https://www.home-assistant.io/integrations/matter/
- https://www.home-assistant.io/dashboards/iframe
- https://support.google.com/googlehome/answer/9241220
- https://support.google.com/googlehome/answer/9219455
- https://support.google.com/googlehome/thread/477893846
