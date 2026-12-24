// TurnOut - Subtle Cyberpunk helper.
//
// A Home Assistant theme can set colours and fonts, but not cut corners. This script
// adds the parts a theme can't: the 45 degree corner cuts, the 1px edge along them,
// label and value sizes, square switches and inset focus rings.
//
// Every rule is gated on the "sc-on" attribute, which is only set while the
// Subtle Cyberpunk theme is active (it defines --sc-cut-lg). With any other theme
// nothing changes. All colours, sizes and cuts come from the theme file.

const ON = "sc-on";
const FONT_CSS = new URL("./cyberpunk-fonts.css", import.meta.url).href;
const SMALL_TILE_PX = 120;
const IDLE_STATES = new Set(["off", "0", "unknown", "unavailable", "idle", "none", ""]);

const CUT = `
  clip-path: polygon(
    0 0, calc(100% - var(--sc-cut)) 0, 100% var(--sc-cut),
    100% 100%, var(--sc-cut) 100%, 0 calc(100% - var(--sc-cut))
  );
`;

// The 1px edge along the two angled cuts, as in the tested CSS.
// --sc-line lets a button use the accent instead of the neutral edge.
// Cards draw it inside their 1px border; buttons have no outer border, so no inset.
const cutEdge = (inset = "2px") => `
  content: "";
  position: absolute;
  inset: 0;
  pointer-events: none;
  z-index: 9999;
  --d: calc(100% - (var(--sc-cut) - ${inset}) * 0.7071 - 1px);
  background:
    linear-gradient(45deg, transparent var(--d), var(--sc-line, var(--sc-edge)) var(--d)),
    linear-gradient(225deg, transparent var(--d), var(--sc-line, var(--sc-edge)) var(--d));
`;

const STYLES = {
  "ha-card": `
    :host([${ON}]) {
      --sc-cut: var(--sc-cut-lg);
      ${CUT}
      border-color: var(--sc-edge);
      font-family: var(--sc-font);
      transition: none;
    }
    :host([${ON}][sc-small]) { --sc-cut: var(--sc-cut-sm); }
    :host([${ON}])::after { ${cutEdge()} }
    :host([${ON}]) .card-header,
    :host([${ON}]) ::slotted(.card-header) {
      font-weight: var(--sc-weight-value);
      letter-spacing: 0;
    }
    :host([${ON}]:focus-visible) {
      outline: 2px solid var(--sc-accent);
      outline-offset: -3px;
    }
  `,
  "hui-generic-entity-row": `
    :host([${ON}]) .info {
      font-size: var(--sc-label-size);
      font-weight: var(--sc-weight-label);
    }
    :host([${ON}]) .secondary { font-size: var(--sc-small-size); }
    :host([${ON}]) .value,
    :host([${ON}]) ::slotted(:not([slot])) {
      font-size: var(--sc-value-size);
      font-weight: var(--sc-weight-value);
    }
    :host([${ON}]) .row { transition: none; }
    :host([${ON}]) .row:focus-visible {
      background-color: transparent;
      outline: 2px solid var(--sc-accent);
      outline-offset: -2px;
    }
    :host([${ON}][sc-idle]) { opacity: var(--sc-idle-opacity); }
  `,
  "ha-switch": `
    :host([${ON}]) .mdc-switch__track {
      box-sizing: border-box;
      height: 16px;
      margin-top: -1px;
      border: 1px solid var(--sc-edge) !important;
      border-radius: 0;
      background-color: transparent !important;
      opacity: 1;
      transition: none;
    }
    :host([${ON}]) .mdc-switch__thumb {
      box-sizing: border-box;
      width: 12px;
      height: 12px;
      margin: 4px;
      border-width: 6px;
      border-radius: 0;
      box-shadow: none;
    }
    :host([${ON}]) .mdc-switch__thumb-underlay { transition: none; }
    :host([${ON}]) mwc-ripple { display: none; }
    :host([${ON}]:focus-within) .mdc-switch__track {
      outline: 2px solid var(--sc-accent);
      outline-offset: 1px;
    }
  `,
  // Big number tiles: small label, key number, muted unit.
  "hui-entity-card": `
    :host([${ON}]) .name {
      font-size: var(--sc-label-size);
      font-weight: var(--sc-weight-label);
    }
    :host([${ON}]) .value {
      font-size: var(--sc-key-size);
      font-weight: var(--sc-weight-value);
    }
    :host([${ON}]) .measurement {
      font-size: var(--sc-label-size);
      font-weight: var(--sc-weight-label);
    }
    :host([${ON}]) ha-card:focus-visible {
      outline: 2px solid var(--sc-accent);
      outline-offset: -3px;
    }
    :host([${ON}][sc-idle]) ha-card { opacity: var(--sc-idle-opacity); }
  `,
  "hui-tile-card": `
    :host([${ON}][sc-idle]) ha-card { opacity: var(--sc-idle-opacity); }
  `,
  "ha-tile-container": `
    :host([${ON}]) .background { transition: none; }
    :host([${ON}]) .background:focus-visible {
      outline: 2px solid var(--sc-accent);
      outline-offset: -3px;
    }
  `,
  "hui-glance-card": `
    :host([${ON}]) .entity .name {
      font-size: var(--sc-small-size);
      font-weight: var(--sc-weight-label);
    }
    :host([${ON}]) .entity div:not(.name) {
      font-size: var(--sc-value-size);
      font-weight: var(--sc-weight-value);
    }
    :host([${ON}]) .entity:focus-visible {
      background: transparent;
      outline: 2px solid var(--sc-accent);
      outline-offset: -2px;
    }
  `,
  "hui-button-card": `
    :host([${ON}]) ha-card {
      font-size: var(--sc-label-size);
      font-weight: var(--sc-weight-label);
    }
    :host([${ON}]) .state {
      font-size: var(--sc-value-size);
      font-weight: var(--sc-weight-value);
      color: var(--primary-text-color);
    }
    :host([${ON}]) ha-state-icon { transition: none; }
    :host([${ON}]) ha-card:focus-visible {
      box-shadow: none;
      outline: 2px solid var(--sc-accent);
      outline-offset: -3px;
    }
    :host([${ON}][sc-idle]) ha-card { opacity: var(--sc-idle-opacity); }
  `,
  // Buttons: 8px cut, never filled. A primary button gets an accent edge, text stays neutral.
  "ha-button": `
    :host([${ON}]) {
      --sc-cut: var(--sc-cut-btn);
      --sc-line: var(--sc-edge);
      position: relative;
      ${CUT}
    }
    :host([${ON}]:not([variant]):not([appearance])),
    :host([${ON}][variant="brand"]:not([appearance])),
    :host([${ON}][appearance="accent"]:not([variant])),
    :host([${ON}][variant="brand"][appearance="accent"]) { --sc-line: var(--sc-accent); }
    :host([${ON}][variant="danger"]) { --sc-line: var(--sc-red); }
    :host([${ON}][variant="warning"]) { --sc-line: var(--sc-orange); }
    :host([${ON}][variant="success"]) { --sc-line: var(--sc-green); }
    :host([${ON}])::after { ${cutEdge("0px")} }
    :host([${ON}]) .button {
      border: 1px solid var(--sc-line) !important;
      border-radius: 0 !important;
      background: transparent !important;
      color: var(--sc-text) !important;
      box-shadow: none !important;
      font-family: var(--sc-font);
      font-weight: var(--sc-weight-value);
      transition: none;
    }
    :host([${ON}]) .button:focus-visible {
      outline: 2px solid var(--sc-accent);
      outline-offset: -4px;
    }
  `,
  "ha-map": `
    :host([${ON}]) .leaflet-bar,
    :host([${ON}]) .leaflet-bar a {
      border-radius: 0 !important;
      box-shadow: none;
    }
  `,
};

// Per-element extras, run whenever the element is checked.
const HOOKS = {
  "ha-card": (el, on) => {
    if (on) sizes.observe(el);
    else {
      sizes.unobserve(el);
      el.removeAttribute("sc-small");
    }
  },
  "hui-generic-entity-row": (el, on) => markIdle(el, on, el.config?.entity),
  "hui-entity-card": (el, on) => markIdle(el, on, el._config?.entity),
  "hui-tile-card": (el, on) => markIdle(el, on, el._config?.entity),
  "hui-button-card": (el, on) => markIdle(el, on, el._config?.entity),
};

// Idle or empty items (off, zero, unknown) fade back.
function markIdle(el, on, entityId) {
  const state = entityId ? el.hass?.states?.[entityId]?.state : undefined;
  el.toggleAttribute("sc-idle", on && state !== undefined && IDLE_STATES.has(String(state).toLowerCase()));
}

const sizes = new ResizeObserver((entries) => {
  for (const { target } of entries) {
    const h = target.offsetHeight;
    target.toggleAttribute("sc-small", h > 0 && h < SMALL_TILE_PX);
  }
});

let fontAdded = false;
function addFont() {
  if (fontAdded) return;
  fontAdded = true;
  const link = document.createElement("link");
  link.rel = "stylesheet";
  link.href = FONT_CSS;
  document.head.append(link);
}

const tracked = new Set();
const pending = new Set();
let frame = 0;

function check(el) {
  const on = el.isConnected && getComputedStyle(el).getPropertyValue("--sc-cut-lg").trim() !== "";
  el.toggleAttribute(ON, on);
  if (on) addFont();
  HOOKS[el.localName]?.(el, on);
}

function queue(el) {
  pending.add(el);
  frame ||= requestAnimationFrame(() => {
    frame = 0;
    for (const item of pending) check(item);
    pending.clear();
  });
}

function patch(tag, cssText) {
  const sheet = new CSSStyleSheet();
  sheet.replaceSync(cssText);
  const adopt = (el) => {
    const root = el.shadowRoot;
    if (root && !root.adoptedStyleSheets.includes(sheet)) {
      root.adoptedStyleSheets = [...root.adoptedStyleSheets, sheet];
    }
  };
  customElements.whenDefined(tag).then((cls) => {
    const proto = cls.prototype;
    const { connectedCallback, disconnectedCallback, updated } = proto;
    proto.connectedCallback = function () {
      connectedCallback?.call(this);
      adopt(this);
      tracked.add(this);
      queue(this);
    };
    proto.disconnectedCallback = function () {
      disconnectedCallback?.call(this);
      tracked.delete(this);
      if (this.localName === "ha-card") sizes.unobserve(this);
    };
    proto.updated = function (changed) {
      updated?.call(this, changed);
      adopt(this);
      queue(this);
    };
    for (const el of findAll(tag)) {
      adopt(el);
      tracked.add(el);
      queue(el);
    }
  });
}

function findAll(tag, root = document, out = []) {
  for (const el of root.querySelectorAll("*")) {
    if (el.localName === tag) out.push(el);
    if (el.shadowRoot) findAll(tag, el.shadowRoot, out);
  }
  return out;
}

// Re-check everything when a theme is switched (Home Assistant restyles <html>).
new MutationObserver(() => tracked.forEach(queue)).observe(document.documentElement, {
  attributes: true,
  attributeFilter: ["style", "class"],
});
window.addEventListener("settheme", () => tracked.forEach(queue));

// Home Assistant installs its own custom element registry while it starts, so wait
// until the app is defined before hooking in.
function start(tries = 0) {
  if (customElements.get("home-assistant")) {
    for (const [tag, css] of Object.entries(STYLES)) patch(tag, css);
  } else if (tries < 600) {
    setTimeout(() => start(tries + 1), 100);
  }
}
start();
