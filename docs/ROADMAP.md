# Roadmap

Google Smart Home starts with the Nest video devices already in this repo. The target catalog is the Google Store connected-home lineup, using the product names from that store:

https://store.google.com/us/category/connected_home?hl=en-US

The integration signs in as the Google Home app and talks to Foyer. Official SDM, Home APIs, Nest cookies, and `home.nest.com` are out of scope.

The Home Assistant domain stays `google_doorbell` until a migration can move existing config entries without a re-login.

## Now

| Store product | Status |
| --- | --- |
| Nest Doorbell (battery) | Discovered. Live view, talkback, and ring events are implemented and still need a full live pass. |
| Nest Doorbell (wired, 3rd gen) | Same doorbell path. |
| Nest Cam Indoor (wired, 3rd gen) | Discovered as a camera. Same live-view path as the doorbells. No doorbell event. |
| Nest Cam Outdoor (wired, 2nd gen) | Same camera path. |
| Nest Cam (battery) | Same camera path. |
| Nest Cam with floodlight | Same camera path. |
| Nest Hub Max | Built-in Nest Cam uses the camera path. Display playback is later. |

## Next

1. Finish live view, talk, ring, snapshots, and camera events such as person, motion, package, and vehicle on the Nest Doorbell and Nest Cam products above.
2. Nest Learning Thermostat (4th gen), Nest Thermostat, and Nest Temperature Sensor (2nd gen). Climate, humidity, eco, and sensor entities from Foyer traits.
3. First Alert SC5 Smart Smoke & Carbon Monoxide Alarm, Battery and Wired. Nest Protect is discontinued on the Google Store; keep reading Nest Protect when the account still has one. Alarm, battery, and online state. This overlaps [ha-nest-protect](https://github.com/gvillo/ha-nest-protect); reuse that Foyer mapping instead of inventing a second one.
4. Yale Smart Lock with Matter, and Nest x Yale Lock when Foyer still exposes lock and unlock.

## Later

| Store product | HA shape | Notes |
| --- | --- | --- |
| Google Home Speaker | `media_player` | Playback, volume, and grouping if Foyer exposes Cast state. |
| Nest Hub (2nd gen) | `media_player` | Same Cast path as Google Home Speaker. Thread / Matter hub diagnostic. |
| Nest Hub Max | `media_player` plus the built-in Nest Cam | Camera is already in **Now**. |
| Google TV Streamer (4K) | `media_player` | Cast / Android TV control. Thread / Matter hub diagnostic. |
| Nest Wifi Pro | device tracker or sensor | Online and mesh state. Thread / Matter hub diagnostic. Do not reimplement Matter. |

## Out of scope

- Google Home Premium subscription features
- Gemini conversation features
- Iframes of Google Home for web
- Official Nest Device Access as the media or control path

## Order

Ship one store product family at a time. Keep discovery generic: if Foyer lists a new `action.devices.types.*` device, add a platform for it instead of a second integration.
