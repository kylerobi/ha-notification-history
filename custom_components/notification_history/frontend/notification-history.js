// Notification History: the sidebar page and the dashboard card.
const PAGE = 50;
const REASONS = {
  dismissed: ["mdi:bell-check-outline", "Dismissed"],
  replaced: ["mdi:bell-cog-outline", "Replaced by an update"],
  restart: ["mdi:bell-off-outline", "Cleared by a restart"],
};

const STYLE = `
  :host { display: block; container-type: inline-size; color: var(--primary-text-color); }
  * { box-sizing: border-box; }
  button { font: inherit; color: inherit; background: none; border: 0; padding: 0; cursor: pointer; }
  button:focus-visible, input:focus-visible { outline: 2px solid var(--primary-color); outline-offset: 2px; }
  [hidden] { display: none !important; }
  .tools { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
  .search { flex: 1 1 100%; display: flex; align-items: center; gap: 8px; height: 44px; padding: 0 14px;
    border-radius: 22px; background: var(--nh-fill); }
  .search input { flex: 1; min-width: 0; font: inherit; font-size: 16px; color: inherit; background: none; border: 0; outline: 0; }
  .search input::placeholder { color: var(--secondary-text-color); }
  .search:focus-within { outline: 2px solid var(--primary-color); }
  ha-icon { --mdc-icon-size: 20px; color: var(--secondary-text-color); flex: none; }
  .chip { min-height: 36px; padding: 0 14px; border-radius: 18px; background: var(--nh-fill); font-size: 14px; }
  .chip[aria-pressed="true"] { background: var(--primary-color); color: var(--text-primary-color, #fff); }
  .bulk { display: flex; gap: 8px; margin-left: auto; }
  @container (max-width: 440px) {
    .tools, .bulk { gap: 6px; }
    .tools .chip { padding: 0 9px; white-space: nowrap; }
  }
  .danger { color: var(--error-color, #f44336); }
  .day { margin: 20px 4px 8px; font-size: 14px; font-weight: 500; color: var(--secondary-text-color); }
  .entry { border-radius: 18px; background: var(--nh-fill); margin-bottom: 8px; overflow: hidden; }
  .row { display: flex; gap: 12px; width: 100%; padding: 12px 14px; text-align: left; align-items: flex-start; }
  .active .row > ha-icon { color: var(--primary-color); }
  .body { flex: 1; min-width: 0; }
  .top { display: flex; gap: 8px; align-items: baseline; }
  .title { flex: 1; min-width: 0; font-weight: 500; overflow-wrap: anywhere; }
  .time { font-size: 12px; color: var(--secondary-text-color); white-space: nowrap; }
  .preview { margin-top: 2px; font-size: 14px; line-height: 1.4; color: var(--secondary-text-color); overflow-wrap: anywhere;
    display: -webkit-box; -webkit-box-orient: vertical; -webkit-line-clamp: 2; overflow: hidden; }
  .open .preview { display: none; }
  .detail { padding: 0 14px 14px 46px; font-size: 14px; line-height: 1.5; overflow-wrap: anywhere; }
  .plain { white-space: pre-wrap; }
  .meta { margin-top: 10px; font-size: 12px; color: var(--secondary-text-color); }
  .actions { display: flex; gap: 8px; margin-top: 10px; }
  .empty { padding: 32px 8px; text-align: center; color: var(--secondary-text-color); }
  .more { display: block; margin: 12px auto 0; }
`;

const el = (tag, props = {}, ...children) => {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children.filter((child) => child != null));
  return node;
};
const icon = (name) => {
  const node = document.createElement("ha-icon");
  node.setAttribute("icon", name);
  return node;
};

// ha-markdown ships with the dashboard code, so ask for it once
let markdownReady;
const loadMarkdown = () =>
  (markdownReady ??= (async () => {
    if (customElements.get("ha-markdown")) return true;
    if (!window.loadCardHelpers) {
      // Opened straight from the sidebar, before any dashboard was loaded
      const resolver = document.createElement("partial-panel-resolver");
      resolver.hass = { panels: [{ url_path: "tmp", component_name: "lovelace" }] };
      resolver._updateRoutes();
      await resolver.routerOptions.routes.tmp.load();
    }
    const helpers = await window.loadCardHelpers();
    helpers.createCardElement({ type: "markdown", content: "" });
    await Promise.race([
      customElements.whenDefined("ha-markdown"),
      new Promise((resolve) => setTimeout(resolve, 5000)),
    ]);
    return Boolean(customElements.get("ha-markdown"));
  })().catch(() => false));

// Rough plain text for the two-line preview; the opened entry shows real markdown
const plain = (text) =>
  text
    .replace(/!?\[([^\]]*)\]\([^)]*\)/g, "$1")
    .replace(/<[^>]+>/g, "")
    .replace(/^[#>\s]+/gm, "")
    .replace(/[*`]+/g, "")
    .replace(/\s+/g, " ")
    .trim();

class NotificationHistoryList extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._search = "";
    this._active = undefined;
    this._limit = PAGE;
    this._open = new Set();
    this._build();
  }

  set hass(hass) {
    const first = !this._hass;
    const reconnected = this._hass && this._hass.connection !== hass.connection;
    this._hass = hass;
    if ((first || reconnected) && this.isConnected) this._subscribe();
  }

  connectedCallback() {
    loadMarkdown().then((ok) => {
      this._markdown = ok;
      this._renderList();
    });
    if (this._hass) this._subscribe();
  }

  disconnectedCallback() {
    clearTimeout(this._timer);
    this._unsubscribe();
  }

  _build() {
    this._input = el("input", { type: "search", placeholder: "Search notifications" });
    this._input.setAttribute("aria-label", "Search notifications");
    this._input.addEventListener("input", () => {
      clearTimeout(this._timer);
      this._timer = setTimeout(() => {
        this._search = this._input.value.trim();
        this._limit = PAGE;
        this._subscribe();
      }, 250);
    });
    this._chips = [
      ["All", undefined],
      ["Active", true],
      ["Past", false],
    ].map(([label, value]) => {
      const chip = el("button", { className: "chip", textContent: label });
      chip.addEventListener("click", () => {
        this._active = value;
        this._limit = PAGE;
        this._updateChips();
        this._subscribe();
      });
      chip._filter = value;
      return chip;
    });
    // No confirmation: dismissed notifications stay in the history
    this._dismissAll = el("button", { className: "chip", textContent: "Dismiss all" });
    this._dismissAll.addEventListener("click", () =>
      this._hass.callService("persistent_notification", "dismiss_all", {}));
    this._clear = el("button", { className: "chip", textContent: "Clear past" });
    this._clear.addEventListener("click", () => this._clearPast());
    this._list = el("div");
    this.shadowRoot.append(
      el("style", { textContent: STYLE }),
      el("div", { className: "tools" },
        el("label", { className: "search" }, icon("mdi:magnify"), this._input),
        ...this._chips,
        el("div", { className: "bulk" }, this._dismissAll, this._clear)),
      this._list
    );
    this._updateChips();
  }

  _updateChips() {
    for (const chip of this._chips) chip.setAttribute("aria-pressed", String(chip._filter === this._active));
  }

  _unsubscribe() {
    this._generation = (this._generation || 0) + 1;
    this._unsub?.then((unsub) => unsub()).catch(() => {});
    this._unsub = undefined;
  }

  _subscribe() {
    this._unsubscribe();
    const generation = this._generation;
    const message = { type: "notification_history/subscribe", search: this._search, limit: this._limit };
    if (this._active !== undefined) message.active = this._active;
    this._unsub = this._hass.connection.subscribeMessage((data) => {
      if (generation !== this._generation) return;
      this._data = data;
      this._error = undefined;
      this._renderList();
    }, message);
    this._unsub.catch((err) => {
      if (generation !== this._generation) return;
      this._error = err.message || "Couldn't load the history";
      this._renderList();
    });
  }

  // First tap asks, second tap within four seconds clears
  async _clearPast() {
    if (!this._confirming) {
      this._confirming = true;
      this._clear.textContent = "Tap again";
      this._clear.classList.add("danger");
      this._confirmTimer = setTimeout(() => this._resetClear(), 4000);
      return;
    }
    this._resetClear();
    await this._hass.callWS({ type: "notification_history/clear" });
  }

  _resetClear() {
    clearTimeout(this._confirmTimer);
    this._confirming = false;
    this._clear.textContent = "Clear past";
    this._clear.classList.remove("danger");
  }

  _format(iso, options) {
    const locale = this._hass.locale || {};
    if (options.hour && (locale.time_format === "12" || locale.time_format === "24"))
      options = { ...options, hour12: locale.time_format === "12" };
    if (locale.time_zone === "server") options = { ...options, timeZone: this._hass.config.time_zone };
    return new Intl.DateTimeFormat(this._hass.language, options).format(new Date(iso));
  }

  _day(iso) {
    const options = { year: "numeric", month: "long", day: "numeric", weekday: "long" };
    const day = this._format(iso, options);
    if (day === this._format(Date.now(), options)) return "Today";
    if (day === this._format(Date.now() - 86400000, options)) return "Yesterday";
    return day;
  }

  _renderList() {
    if (!this._hass || (!this._data && !this._error)) return;
    if (this._error) {
      this._list.replaceChildren(el("div", { className: "empty", textContent: this._error }));
      return;
    }
    const { entries, matching, total, active } = this._data;
    this._dismissAll.hidden = !active;
    this._clear.hidden = !this._hass.user?.is_admin || total === active;
    const nodes = [];
    let day;
    for (const entry of entries) {
      const entryDay = this._day(entry.created_at);
      if (entryDay !== day) nodes.push(el("div", { className: "day", textContent: (day = entryDay) }));
      nodes.push(this._entry(entry));
    }
    if (!entries.length) {
      const text = total ? "No notifications match." : "Nothing recorded yet. New notifications will show up here.";
      nodes.push(el("div", { className: "empty", textContent: text }));
    }
    if (matching > entries.length) {
      const more = el("button", { className: "chip more", textContent: `Show more (${matching - entries.length} older)` });
      more.addEventListener("click", () => {
        this._limit += PAGE;
        this._subscribe();
      });
      nodes.push(more);
    }
    this._list.replaceChildren(...nodes);
  }

  _entry(entry) {
    const isActive = !entry.ended_at;
    const isOpen = this._open.has(entry.id);
    const [iconName] = isActive ? ["mdi:bell-ring"] : REASONS[entry.reason];
    const time = this._format(entry.created_at, { hour: "numeric", minute: "2-digit" });
    const row = el("button", { className: "row" },
      icon(iconName),
      el("div", { className: "body" },
        el("div", { className: "top" },
          el("span", { className: "title", textContent: entry.title || "Notification" }),
          el("span", { className: "time", textContent: entry.count > 1 ? `${entry.count}× · ${time}` : time })),
        el("div", { className: "preview", textContent: plain(entry.message) })));
    row.setAttribute("aria-expanded", String(isOpen));
    row.addEventListener("click", () => {
      if (!this._open.delete(entry.id)) this._open.add(entry.id);
      this._renderList();
    });
    return el("div", { className: `entry${isActive ? " active" : ""}${isOpen ? " open" : ""}` },
      row, isOpen ? this._detail(entry, isActive) : null);
  }

  _detail(entry, isActive) {
    let message;
    if (this._markdown) {
      message = document.createElement("ha-markdown");
      message.breaks = true;
      message.content = entry.message;
    } else {
      message = el("div", { className: "plain", textContent: entry.message });
    }
    const full = (iso) => this._format(iso, { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" });
    const meta = [
      isActive ? "Still showing" : `${REASONS[entry.reason][1]} ${full(entry.ended_at)}`,
      entry.count > 1 ? `Sent ${entry.count} times, last ${full(entry.last_at)}` : null,
      `ID: ${entry.notification_id}`,
    ].filter(Boolean);
    const actions = el("div", { className: "actions" });
    if (isActive) {
      const dismiss = el("button", { className: "chip", textContent: "Dismiss" });
      dismiss.addEventListener("click", () =>
        this._hass.callService("persistent_notification", "dismiss", { notification_id: entry.notification_id }));
      actions.append(dismiss);
    } else if (this._hass.user?.is_admin) {
      const remove = el("button", { className: "chip danger", textContent: "Delete" });
      remove.addEventListener("click", () =>
        this._hass.callWS({ type: "notification_history/delete", entry_id: entry.id }));
      actions.append(remove);
    }
    return el("div", { className: "detail" }, message,
      ...meta.map((text, index) => el("div", { className: "meta", textContent: text, style: index ? "margin-top:2px" : "" })),
      actions);
  }
}

class NotificationHistoryCard extends HTMLElement {
  static getStubConfig() {
    return {};
  }

  setConfig(config) {
    this._config = config;
    this._render();
  }

  set hass(hass) {
    this._hass = hass;
    if (this._listElement) this._listElement.hass = hass;
  }

  _render() {
    if (!this.shadowRoot) this.attachShadow({ mode: "open" });
    const { title, max_height: maxHeight, transparent } = this._config;
    const card = document.createElement("ha-card");
    if (title) card.header = title;
    if (transparent) card.className = "transparent";
    this._listElement = document.createElement("notification-history-list");
    if (this._hass) this._listElement.hass = this._hass;
    const content = el("div", { className: "content" }, this._listElement);
    if (maxHeight) {
      content.style.maxHeight = typeof maxHeight === "number" ? `${maxHeight}px` : maxHeight;
      content.style.overflowY = "auto";
    }
    card.append(content);
    this.shadowRoot.replaceChildren(
      el("style", { textContent: `
        ha-card { --nh-fill: color-mix(in srgb, var(--primary-text-color) 9%, transparent); }
        ha-card.transparent { background: none; border: 0; box-shadow: none; backdrop-filter: none; -webkit-backdrop-filter: none; }
        ha-card.transparent::before, ha-card.transparent::after { display: none; }
        .content { padding: 16px; }
        .transparent .content { padding: 0; }` }),
      card
    );
  }

  getCardSize() {
    return 8;
  }

  getGridOptions() {
    return { columns: 12, min_columns: 6, rows: "auto" };
  }
}

class NotificationHistoryPanel extends HTMLElement {
  constructor() {
    super();
    this._menu = document.createElement("ha-menu-button");
    this._listElement = document.createElement("notification-history-list");
    this.attachShadow({ mode: "open" }).append(
      el("style", { textContent: `
        :host { display: block; min-height: 100%; background: var(--primary-background-color); color: var(--primary-text-color);
          --nh-fill: color-mix(in srgb, var(--primary-text-color) 9%, transparent); }
        header { position: sticky; top: 0; z-index: 1; display: flex; align-items: center; gap: 8px; height: var(--header-height, 56px);
          padding: 0 12px; font-size: 20px; background: var(--app-header-background-color, var(--primary-background-color));
          color: var(--app-header-text-color, var(--primary-text-color)); border-bottom: var(--app-header-border-bottom, none); }
        main { max-width: 760px; margin: 0 auto; padding: 16px; }` }),
      el("header", {}, this._menu, el("span", { textContent: "Notification History" })),
      el("main", {}, this._listElement)
    );
  }

  set hass(hass) {
    this._menu.hass = hass;
    this._listElement.hass = hass;
  }

  set narrow(narrow) {
    this._menu.narrow = narrow;
  }
}

for (const [name, element] of [
  ["notification-history-list", NotificationHistoryList],
  ["notification-history-card", NotificationHistoryCard],
  ["notification-history-panel", NotificationHistoryPanel],
]) {
  if (!customElements.get(name)) customElements.define(name, element);
}
window.customCards = window.customCards || [];
if (!window.customCards.some((card) => card.type === "notification-history-card")) {
  window.customCards.push({
    type: "notification-history-card",
    name: "Notification History",
    description: "Every persistent notification, including dismissed ones.",
  });
}
