# Roadmap

Google Smart Home starts with cameras and doorbells. The target catalog is the Google Store connected-home lineup:

https://store.google.com/us/category/connected_home?hl=en-US

The integration signs in as the Google Home app and talks to Foyer. Official SDM, Home APIs, Nest cookies, and `home.nest.com` are out of scope.

The Home Assistant domain stays `google_doorbell` until a migration can move existing config entries without a re-login.

## Now

| Device | Store examples | Status |
| --- | --- | --- |
| Doorbells | Nest Doorbell (battery), Nest Doorbell (wired, 3rd gen) | Discovered. Live view, talkback, and ring events are implemented and still need a full live pass. |
| Cameras | Nest Cam Indoor (wired, 3rd gen), Nest Cam Outdoor (wired, 2nd gen), Nest Cam (battery), Nest Cam with floodlight, Nest Hub Max camera | Discovered as cameras. Same live-view path as doorbells. No doorbell event. |

## Next

1. Finish the camera and doorbell path: live view, talk, ring, snapshots, and camera events such as person, motion, package, and vehicle.
2. Nest thermostats: Nest Learning Thermostat (4th gen), Nest Thermostat, Nest Temperature Sensor (2nd gen). Climate, humidity, eco, and sensor entities from Foyer traits.
3. Nest Protect smoke and CO alarms, where the account still has them. Alarm, battery, and online state. This overlaps [ha-nest-protect](https://github.com/gvillo/ha-nest-protect); reuse that Foyer mapping instead of inventing a second one.
4. Nest Hub Max camera as a normal camera, plus display online state.
5. Locks that appear in the Google Home graph, including Nest x Yale where Foyer exposes lock and unlock.

## Later

| Category | Store examples | HA shape | Notes |
| --- | --- | --- | --- |
| Speakers | Google Home Speaker | `media_player` | Playback, volume, and grouping if Foyer exposes Cast state. |
| Displays | Nest Hub (2nd gen), Nest Hub Max | `media_player` plus camera on Hub Max | Same Cast path as speakers. |
| Streaming | Google TV Streamer (4K) | `media_player` | Cast / Android TV control, not a Google Home trait device in the same way as a Nest cam. |
| Wi-Fi | Nest Wifi Pro | device tracker or sensor | Useful for online and mesh state. Not a first control target. |
| Thread / Matter hubs | Nest Hub, Nest Wifi Pro, Google TV Streamer | diagnostic | Report border-router presence. Do not reimplement Matter. |

## Out of scope

- Google Home Premium subscription features
- Gemini conversation features
- Iframes of Google Home for web
- Official Nest Device Access as the media or control path

## Order

Ship one device family at a time. Keep discovery generic: if Foyer lists a new `action.devices.types.*` device, add a platform for it instead of a second integration.
