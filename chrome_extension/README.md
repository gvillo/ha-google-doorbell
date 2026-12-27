# Google Smart Home Auth Helper

Chrome / Edge / Firefox extension that captures the Google Home sign-in callback for the **Google Smart Home** Home Assistant integration.

This is the same capture flow used by [ha-nest-protect#1](https://github.com/gvillo/ha-nest-protect/pull/1).

## Installation

1. Open `chrome://extensions`
2. Enable **Developer mode**
3. Click **Load unpacked** and select this `chrome_extension` folder

## Usage

1. In Home Assistant, choose **Use the Chrome Extension**
2. Click the extension icon → **Capture Google Home callback**
3. Open the Home Assistant sign-in link and finish signing in
4. On desktop the Google page can stay stuck on loading. That is normal.
5. Open the extension again, copy the callback, and paste it into Home Assistant

If you start a capture and do not finish signing in, click **Cancel**.

If Google rejects the sign-in, enable **Allow in Incognito** and try again in an Incognito window.

## Permissions

- **webRequest** / **webNavigation** — see Google's redirect to the Google Home app callback
- **storage** — keep the captured callback until you copy it
- **Host access** — `accounts.google.com` only

The extension does not transmit any data externally.
