const CARD_TAG = "google-doorbell-panel";

class GoogleDoorbellPanel extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._config = {};
    this._hass = null;
    this._open = false;
    this._talking = false;
    this._unsub = null;
  }

  setConfig(config) {
    if (!config.camera_entity) {
      throw new Error("camera_entity is required");
    }
    this._config = config;
    this._render();
  }

  set hass(hass) {
    this._hass = hass;
    if (!this._unsub) {
      this._unsub = hass.connection.subscribeEvents((event) => {
        this._onBusEvent(event);
      }, "google_doorbell_ring");
      hass.connection.subscribeEvents((event) => {
        this._onBusEvent(event);
      }, "google_doorbell_show");
    }
    this._render();
  }

  getCardSize() {
    return this._open ? 8 : 3;
  }

  disconnectedCallback() {
    this._unsub = null;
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
    this._render();
  }

  _closePanel() {
    this._open = false;
    this._talking = false;
    this._stopTalkback();
    this._render();
  }

  async _startTalkback() {
    if (!this._hass) return;
    await this._hass.callService("google_doorbell", "start_talkback", {
      camera_entity_id: this._config.camera_entity,
    });
    this._talking = true;
    this._render();
    this.dispatchEvent(
      new CustomEvent("hass-more-info", {
        detail: { entityId: this._config.camera_entity },
        bubbles: true,
        composed: true,
      })
    );
  }

  async _stopTalkback() {
    if (!this._hass) return;
    await this._hass.callService("google_doorbell", "stop_talkback", {
      camera_entity_id: this._config.camera_entity,
    });
    this._talking = false;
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
        .idle p { margin: 0; color: var(--secondary-text-color); }
        .overlay {
          position: fixed;
          inset: 0;
          z-index: 9;
          background: #000;
          display: flex;
          flex-direction: column;
        }
        .stage { flex: 1; min-height: 0; background: #000; }
        .stage ha-camera-stream, .stage img { width: 100%; height: 100%; object-fit: contain; }
        .bar {
          display: flex;
          gap: 12px;
          padding: 16px;
          background: #111;
        }
        button {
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
              <div class="hint">Talk starts doorbell talkback, then opens the camera dialog so you can press Start talking and use the microphone.</div>
              <div class="bar">
                <button class="talk" id="talk">${this._talking ? "Talking…" : "Talk"}</button>
                <button class="hang" id="hang">Dismiss</button>
              </div>
            </div>`
          : `<ha-card>
              <div class="idle">
                <h2>${title}</h2>
                <p>${state ? state.state : "Waiting for the camera"} · opens fullscreen when the doorbell rings</p>
              </div>
            </ha-card>`
      }
    `;

    if (!this._open) return;
    const stage = this.shadowRoot.getElementById("stage");
    if (stage && this._hass && state) {
      const stream = document.createElement("ha-camera-stream");
      stream.hass = this._hass;
      stream.stateObj = state;
      stream.muted = false;
      stream.controls = true;
      stage.appendChild(stream);
    }
    this.shadowRoot.getElementById("talk")?.addEventListener("click", () => {
      this._startTalkback();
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
