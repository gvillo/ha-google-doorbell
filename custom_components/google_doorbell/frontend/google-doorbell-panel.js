const CARD_TAG = "google-doorbell-panel";

class GoogleDoorbellPanel extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._config = {};
    this._hass = null;
    this._open = false;
    this._talking = false;
    this._status = "";
    this._unsubs = [];
    this._stream = null;
    this._built = false;
  }

  setConfig(config) {
    if (!config.camera_entity) {
      throw new Error("camera_entity is required");
    }
    this._config = config;
    this._built = false;
    this._render();
  }

  set hass(hass) {
    this._hass = hass;
    this._ensureSubscriptions();
    this._syncIdle();
    if (this._stream && hass) {
      this._stream.hass = hass;
      const state = hass.states[this._config.camera_entity];
      if (state) {
        this._stream.stateObj = state;
      }
    }
  }

  getCardSize() {
    return this._open ? 8 : 3;
  }

  disconnectedCallback() {
    this._unsubs.forEach((unsub) => {
      if (typeof unsub === "function") unsub();
    });
    this._unsubs = [];
    this._stopTalk(false);
  }

  _ensureSubscriptions() {
    if (!this._hass || this._unsubs.length) return;
    const handler = (event) => this._onBusEvent(event);
    this._hass.connection.subscribeEvents(handler, "google_doorbell_ring").then((unsub) => {
      this._unsubs.push(unsub);
    });
    this._hass.connection.subscribeEvents(handler, "google_doorbell_show").then((unsub) => {
      this._unsubs.push(unsub);
    });
  }

  _onBusEvent(event) {
    const camera = event.data?.camera_entity_id;
    if (camera && camera !== this._config.camera_entity) {
      return;
    }
    if (
      !camera &&
      event.data?.device_id &&
      this._hass?.states[this._config.camera_entity]?.attributes?.google_device_id !==
        event.data.device_id
    ) {
      return;
    }
    this._openPanel();
  }

  _openPanel() {
    this._open = true;
    this._status = "Opening live view…";
    this._render();
  }

  async _closePanel() {
    await this._stopTalk(true);
    this._open = false;
    this._stream = null;
    this._status = "";
    this._render();
  }

  async _toggleTalk() {
    if (this._talking) {
      await this._stopTalk(true);
      this._renderTalk();
      return;
    }
    await this._startTalk();
  }

  async _startTalk() {
    if (!this._hass) return;
    this._status = "Starting microphone…";
    this._renderTalk();
    try {
      const stream = this._stream;
      if (stream && typeof stream.toggleMicrophone === "function") {
        await stream.toggleMicrophone();
      } else {
        this.dispatchEvent(
          new CustomEvent("hass-more-info", {
            detail: { entityId: this._config.camera_entity },
            bubbles: true,
            composed: true,
          })
        );
      }
      await this._waitForTalkback();
      this._talking = true;
      this._status = "Talking. The visitor should hear you.";
    } catch (err) {
      this._talking = false;
      this._status = `Talk failed: ${err?.message || err}`;
    }
    this._renderTalk();
  }

  async _waitForTalkback() {
    let lastError = null;
    for (let attempt = 0; attempt < 8; attempt += 1) {
      try {
        await this._hass.callService("google_doorbell", "start_talkback", {
          camera_entity_id: this._config.camera_entity,
        });
        return;
      } catch (err) {
        lastError = err;
        await new Promise((resolve) => setTimeout(resolve, 400));
      }
    }
    if (lastError) {
      throw lastError;
    }
  }

  async _stopTalk(updateUi) {
    if (!this._hass) return;
    const stream = this._stream;
    if (this._talking && stream && typeof stream.toggleMicrophone === "function") {
      try {
        await stream.toggleMicrophone();
      } catch (_err) {
        // The overlay is closing; still stop Foyer talkback.
      }
    }
    try {
      await this._hass.callService("google_doorbell", "stop_talkback", {
        camera_entity_id: this._config.camera_entity,
      });
    } catch (_err) {
      // Live view may already be gone.
    }
    this._talking = false;
    if (updateUi) {
      this._status = "Live view";
    }
  }

  _syncIdle() {
    if (!this._built || this._open) return;
    const state = this._hass?.states[this._config.camera_entity];
    const idle = this.shadowRoot?.getElementById("idle-state");
    if (idle) {
      idle.textContent = `${state ? state.state : "Waiting for the camera"} · opens fullscreen when the doorbell rings`;
    }
  }

  _renderTalk() {
    const talk = this.shadowRoot?.getElementById("talk");
    const hint = this.shadowRoot?.getElementById("hint");
    if (talk) {
      talk.textContent = this._talking ? "Stop talking" : "Talk";
    }
    if (hint) {
      hint.textContent = this._status || "Live view";
    }
  }

  _render() {
    if (!this.shadowRoot) return;
    const camera = this._config.camera_entity || "";
    const title = this._config.title || "Doorbell";
    const state = this._hass?.states[camera];
    this.shadowRoot.innerHTML = `
      <style>
        :host { display: block; }
        ha-card { overflow: hidden; }
        .idle { padding: 16px; }
        .idle h2 { margin: 0 0 8px; font-size: 18px; }
        .idle p { margin: 0 0 12px; color: var(--secondary-text-color); }
        .open {
          border: 0;
          border-radius: 10px;
          padding: 10px 14px;
          background: var(--primary-color);
          color: var(--text-primary-color, #fff);
        }
        .overlay {
          position: fixed;
          inset: 0;
          z-index: 9;
          background: #000;
          display: flex;
          flex-direction: column;
        }
        .stage { flex: 1; min-height: 0; background: #000; }
        .stage ha-camera-stream { width: 100%; height: 100%; }
        .bar {
          display: flex;
          gap: 12px;
          padding: 16px;
          background: #111;
        }
        button.talk, button.hang {
          flex: 1;
          border: 0;
          border-radius: 12px;
          padding: 16px;
          font-size: 18px;
          color: #fff;
        }
        .talk { background: #1e8e3e; }
        .hang { background: #c5221f; }
        .hint { color: #bbb; font-size: 13px; padding: 0 16px 12px; background: #111; }
      </style>
      ${
        this._open
          ? `<div class="overlay">
              <div class="stage" id="stage"></div>
              <div class="hint" id="hint">${this._status || "Live view"}</div>
              <div class="bar">
                <button class="talk" id="talk">${this._talking ? "Stop talking" : "Talk"}</button>
                <button class="hang" id="hang">Dismiss</button>
              </div>
            </div>`
          : `<ha-card>
              <div class="idle">
                <h2>${title}</h2>
                <p id="idle-state">${state ? state.state : "Waiting for the camera"} · opens fullscreen when the doorbell rings</p>
                <button class="open" id="open">Open live view</button>
              </div>
            </ha-card>`
      }
    `;
    this._built = true;

    if (!this._open) {
      this.shadowRoot.getElementById("open")?.addEventListener("click", () => {
        this._openPanel();
      });
      return;
    }

    const stage = this.shadowRoot.getElementById("stage");
    if (stage && this._hass && state) {
      const stream = document.createElement("ha-camera-stream");
      stream.hass = this._hass;
      stream.stateObj = state;
      stream.muted = false;
      stream.controls = true;
      stream.fitMode = "contain";
      stage.appendChild(stream);
      this._stream = stream;
      this._status = "Live view";
      this._renderTalk();
    } else {
      this._status = "Camera entity is not ready";
      this._renderTalk();
    }
    this.shadowRoot.getElementById("talk")?.addEventListener("click", () => {
      this._toggleTalk();
    });
    this.shadowRoot.getElementById("hang")?.addEventListener("click", () => {
      this._closePanel();
    });
  }
}

if (!customElements.get(CARD_TAG)) {
  customElements.define(CARD_TAG, GoogleDoorbellPanel);
}

window.customCards = window.customCards || [];
if (!window.customCards.some((card) => card.type === CARD_TAG)) {
  window.customCards.push({
    type: CARD_TAG,
    name: "Google Doorbell Panel",
    description: "Fullscreen doorbell view for a wall panel",
  });
}
