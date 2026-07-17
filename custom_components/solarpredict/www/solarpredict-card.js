/**
 * SolarPredict forecast card.
 *
 * Single required config: `entity` — the SolarPredict "forecast" sensor,
 * whose `forecast` attribute carries the hourly [{time, expected_kw, min_kw,
 * max_kw}, ...] curve for today+tomorrow. Everything else (current power,
 * today/tomorrow totals) is derived client-side from that one array, so
 * setup is a single entity, not four.
 */

// Reference palette (dataviz skill): single-series sequential blue. Only one
// hue is needed — min/max is an uncertainty band around one quantity, not a
// second identity, so no categorical/legend treatment applies.
const ACCENT_LIGHT = "#2a78d6";
const ACCENT_DARK = "#3987e5";

const SVG_NS = "http://www.w3.org/2000/svg";

class SolarPredictCard extends HTMLElement {
  setConfig(config) {
    if (!config.entity) {
      throw new Error("solarpredict-card: 'entity' ist erforderlich (SolarPredict Prognose-Sensor)");
    }
    this._config = config;
    this._showTable = false;
    if (!this.shadowRoot) {
      this.attachShadow({ mode: "open" });
    }
    this._render();
  }

  set hass(hass) {
    this._hass = hass;
    const state = hass.states[this._config.entity];
    const forecast = state?.attributes?.forecast;
    if (!state || !Array.isArray(forecast)) {
      this._forecast = null;
      this._entityTitle = this._config.entity;
    } else {
      this._forecast = forecast
        .map((p) => ({
          time: new Date(p.time),
          expected: p.expected_kw,
          min: p.min_kw,
          max: p.max_kw,
        }))
        .sort((a, b) => a.time - b.time);
      this._entityTitle =
        this._config.title ?? state.attributes.friendly_name ?? "SolarPredict";
    }
    this._render();
  }

  getCardSize() {
    return 5;
  }

  static getConfigElement() {
    return null;
  }

  static getStubConfig() {
    return { entity: "" };
  }

  connectedCallback() {
    this._resizeObserver?.disconnect();
    this._resizeObserver = new ResizeObserver(() => this._renderChart());
    this._resizeObserver.observe(this);
  }

  disconnectedCallback() {
    this._resizeObserver?.disconnect();
  }

  _dailyTotals(day) {
    const points = (this._forecast ?? []).filter(
      (p) => p.time.toDateString() === day.toDateString()
    );
    if (points.length < 2) return { expected: 0, min: 0, max: 0 };
    const integrate = (key) => {
      let sum = 0;
      for (let i = 0; i < points.length - 1; i++) {
        const a = points[i];
        const b = points[i + 1];
        const hours = (b.time - a.time) / 3_600_000;
        sum += (hours * (a[key] + b[key])) / 2;
      }
      return sum;
    };
    return { expected: integrate("expected"), min: integrate("min"), max: integrate("max") };
  }

  _currentPower() {
    const points = this._forecast ?? [];
    const now = Date.now();
    for (let i = 0; i < points.length - 1; i++) {
      const a = points[i];
      const b = points[i + 1];
      if (a.time.getTime() <= now && now <= b.time.getTime()) {
        const t = (now - a.time.getTime()) / (b.time.getTime() - a.time.getTime());
        return {
          expected: a.expected + t * (b.expected - a.expected),
          min: a.min + t * (b.min - a.min),
          max: a.max + t * (b.max - a.max),
        };
      }
    }
    return null;
  }

  _render() {
    if (!this.shadowRoot) return;

    const root = this.shadowRoot;
    root.innerHTML = "";

    const style = document.createElement("style");
    style.textContent = CARD_CSS;
    root.appendChild(style);

    const card = document.createElement("ha-card");
    card.header = this._entityTitle ?? "SolarPredict";
    root.appendChild(card);

    const content = document.createElement("div");
    content.className = "content";
    card.appendChild(content);

    if (!this._forecast || this._forecast.length < 2) {
      const empty = document.createElement("div");
      empty.className = "empty";
      empty.textContent = this._hass
        ? "Keine Prognosedaten verfügbar."
        : "Lade …";
      content.appendChild(empty);
      return;
    }

    content.appendChild(this._buildStatTiles());

    const chartWrap = document.createElement("div");
    chartWrap.className = "chart-wrap";
    content.appendChild(chartWrap);
    this._chartWrap = chartWrap;
    this._renderChart();

    content.appendChild(this._buildCaption());
    content.appendChild(this._buildTableToggle());
    if (this._showTable) {
      content.appendChild(this._buildTable());
    }
  }

  _buildStatTiles() {
    const now = this._currentPower();
    const today = this._dailyTotals(new Date());
    const tomorrow = this._dailyTotals(new Date(Date.now() + 86_400_000));

    const row = document.createElement("div");
    row.className = "stat-row";
    row.appendChild(this._statTile("Aktuell", now?.expected, "kW", now));
    row.appendChild(this._statTile("Heute", today.expected, "kWh", today));
    row.appendChild(this._statTile("Morgen", tomorrow.expected, "kWh", tomorrow));
    return row;
  }

  _statTile(label, value, unit, range) {
    const tile = document.createElement("div");
    tile.className = "stat-tile";

    const labelEl = document.createElement("div");
    labelEl.className = "stat-label";
    labelEl.textContent = label;
    tile.appendChild(labelEl);

    const valueEl = document.createElement("div");
    valueEl.className = "stat-value";
    valueEl.textContent = value == null ? "–" : `${value.toFixed(1)} ${unit}`;
    tile.appendChild(valueEl);

    if (range) {
      const rangeEl = document.createElement("div");
      rangeEl.className = "stat-range";
      rangeEl.textContent = `${range.min.toFixed(1)}–${range.max.toFixed(1)} ${unit}`;
      tile.appendChild(rangeEl);
    }
    return tile;
  }

  _buildCaption() {
    const caption = document.createElement("div");
    caption.className = "caption";
    caption.textContent = "Schattierung = Prognosespanne (Min–Max über mehrere Wettermodelle)";
    return caption;
  }

  _buildTableToggle() {
    const button = document.createElement("button");
    button.className = "table-toggle";
    button.type = "button";
    button.textContent = this._showTable ? "Tabelle ausblenden" : "Als Tabelle anzeigen";
    button.addEventListener("click", () => {
      this._showTable = !this._showTable;
      this._render();
    });
    return button;
  }

  _buildTable() {
    const table = document.createElement("table");
    table.className = "data-table";

    const thead = document.createElement("thead");
    const headRow = document.createElement("tr");
    for (const label of ["Zeit", "Erwartet (kW)", "Min (kW)", "Max (kW)"]) {
      const th = document.createElement("th");
      th.textContent = label;
      headRow.appendChild(th);
    }
    thead.appendChild(headRow);
    table.appendChild(thead);

    const tbody = document.createElement("tbody");
    for (const point of this._forecast) {
      const row = document.createElement("tr");
      const cells = [
        point.time.toLocaleString(undefined, {
          weekday: "short",
          hour: "2-digit",
          minute: "2-digit",
        }),
        point.expected.toFixed(2),
        point.min.toFixed(2),
        point.max.toFixed(2),
      ];
      for (const text of cells) {
        const td = document.createElement("td");
        td.textContent = text;
        row.appendChild(td);
      }
      tbody.appendChild(row);
    }
    table.appendChild(tbody);
    return table;
  }

  _renderChart() {
    if (!this._chartWrap || !this._forecast) return;

    const width = Math.max(this._chartWrap.clientWidth || 300, 200);
    const height = 200;
    const margin = { top: 12, right: 12, bottom: 24, left: 36 };
    const innerW = width - margin.left - margin.right;
    const innerH = height - margin.top - margin.bottom;

    const points = this._forecast;
    const t0 = points[0].time.getTime();
    const t1 = points[points.length - 1].time.getTime();
    const maxY = Math.max(0.1, ...points.map((p) => p.max));

    const x = (t) => margin.left + ((t - t0) / (t1 - t0)) * innerW;
    const y = (v) => margin.top + innerH - (v / maxY) * innerH;

    this._chartWrap.innerHTML = "";
    const svg = document.createElementNS(SVG_NS, "svg");
    svg.setAttribute("viewBox", `0 0 ${width} ${height}`);
    svg.setAttribute("width", "100%");
    svg.setAttribute("height", height);
    svg.classList.add("chart-svg");

    // Gridlines (recessive, hairline) at 0/50/100% of maxY.
    for (const frac of [0, 0.5, 1]) {
      const gy = margin.top + innerH - frac * innerH;
      const line = document.createElementNS(SVG_NS, "line");
      line.setAttribute("x1", margin.left);
      line.setAttribute("x2", width - margin.right);
      line.setAttribute("y1", gy);
      line.setAttribute("y2", gy);
      line.setAttribute("class", "gridline");
      svg.appendChild(line);

      const label = document.createElementNS(SVG_NS, "text");
      label.setAttribute("x", margin.left - 6);
      label.setAttribute("y", gy + 3);
      label.setAttribute("text-anchor", "end");
      label.setAttribute("class", "axis-label");
      label.textContent = (frac * maxY).toFixed(1);
      svg.appendChild(label);
    }

    // Day boundary + hour ticks (every 4h).
    for (const p of points) {
      if (p.time.getHours() % 4 === 0) {
        const label = document.createElementNS(SVG_NS, "text");
        label.setAttribute("x", x(p.time.getTime()));
        label.setAttribute("y", height - 6);
        label.setAttribute("text-anchor", "middle");
        label.setAttribute("class", "axis-label");
        label.textContent = p.time.getHours() + "h";
        svg.appendChild(label);
      }
    }

    // Min/max band.
    const bandPath = [
      ...points.map((p) => `${x(p.time.getTime())},${y(p.max)}`),
      ...[...points].reverse().map((p) => `${x(p.time.getTime())},${y(p.min)}`),
    ].join(" ");
    const band = document.createElementNS(SVG_NS, "polygon");
    band.setAttribute("points", bandPath);
    band.setAttribute("class", "band");
    svg.appendChild(band);

    // Expected line.
    const linePath = points
      .map((p, i) => `${i === 0 ? "M" : "L"}${x(p.time.getTime())},${y(p.expected)}`)
      .join(" ");
    const line = document.createElementNS(SVG_NS, "path");
    line.setAttribute("d", linePath);
    line.setAttribute("class", "expected-line");
    svg.appendChild(line);

    // "Now" marker.
    const now = Date.now();
    if (now >= t0 && now <= t1) {
      const nowLine = document.createElementNS(SVG_NS, "line");
      nowLine.setAttribute("x1", x(now));
      nowLine.setAttribute("x2", x(now));
      nowLine.setAttribute("y1", margin.top);
      nowLine.setAttribute("y2", margin.top + innerH);
      nowLine.setAttribute("class", "now-line");
      svg.appendChild(nowLine);

      const nowLabel = document.createElementNS(SVG_NS, "text");
      nowLabel.setAttribute("x", x(now));
      nowLabel.setAttribute("y", margin.top - 2);
      nowLabel.setAttribute("text-anchor", "middle");
      nowLabel.setAttribute("class", "now-label");
      nowLabel.textContent = "jetzt";
      svg.appendChild(nowLabel);
    }

    // Hover crosshair + tooltip.
    const crosshair = document.createElementNS(SVG_NS, "line");
    crosshair.setAttribute("y1", margin.top);
    crosshair.setAttribute("y2", margin.top + innerH);
    crosshair.setAttribute("class", "crosshair");
    crosshair.style.display = "none";
    svg.appendChild(crosshair);

    const tooltip = document.createElement("div");
    tooltip.className = "tooltip";
    tooltip.style.display = "none";

    const hitArea = document.createElementNS(SVG_NS, "rect");
    hitArea.setAttribute("x", margin.left);
    hitArea.setAttribute("y", margin.top);
    hitArea.setAttribute("width", innerW);
    hitArea.setAttribute("height", innerH);
    hitArea.setAttribute("fill", "transparent");
    hitArea.addEventListener("pointermove", (event) => {
      const rect = svg.getBoundingClientRect();
      const scale = width / rect.width;
      const px = (event.clientX - rect.left) * scale;
      const targetT = t0 + ((px - margin.left) / innerW) * (t1 - t0);
      let nearest = points[0];
      let bestDelta = Infinity;
      for (const p of points) {
        const delta = Math.abs(p.time.getTime() - targetT);
        if (delta < bestDelta) {
          bestDelta = delta;
          nearest = p;
        }
      }
      crosshair.style.display = "";
      crosshair.setAttribute("x1", x(nearest.time.getTime()));
      crosshair.setAttribute("x2", x(nearest.time.getTime()));

      tooltip.style.display = "";
      tooltip.style.left = `${x(nearest.time.getTime())}px`;
      tooltip.innerHTML = "";
      const timeEl = document.createElement("div");
      timeEl.className = "tooltip-time";
      timeEl.textContent = nearest.time.toLocaleString(undefined, {
        weekday: "short",
        hour: "2-digit",
        minute: "2-digit",
      });
      tooltip.appendChild(timeEl);
      for (const [key, label] of [
        ["expected", "Erwartet"],
        ["min", "Min"],
        ["max", "Max"],
      ]) {
        const row = document.createElement("div");
        row.className = "tooltip-row";
        const strong = document.createElement("strong");
        strong.textContent = `${nearest[key].toFixed(2)} kW`;
        const span = document.createElement("span");
        span.textContent = label;
        row.appendChild(strong);
        row.appendChild(span);
        tooltip.appendChild(row);
      }
    });
    hitArea.addEventListener("pointerleave", () => {
      crosshair.style.display = "none";
      tooltip.style.display = "none";
    });
    svg.appendChild(hitArea);

    this._chartWrap.appendChild(svg);
    this._chartWrap.appendChild(tooltip);
  }
}

const CARD_CSS = `
  :host {
    --sp-accent: ${ACCENT_LIGHT};
  }
  @media (prefers-color-scheme: dark) {
    :host { --sp-accent: ${ACCENT_DARK}; }
  }
  ha-card[data-theme="dark"], :host-context([data-theme="dark"]) {
    --sp-accent: ${ACCENT_DARK};
  }
  .content { padding: 0 16px 16px; }
  .empty { padding: 16px 0; color: var(--secondary-text-color); }
  .stat-row {
    display: flex;
    gap: 16px;
    padding: 8px 0 16px;
    flex-wrap: wrap;
  }
  .stat-tile { flex: 1 1 80px; min-width: 80px; }
  .stat-label {
    font-size: 0.8em;
    color: var(--secondary-text-color);
  }
  .stat-value {
    font-size: 1.4em;
    font-weight: 600;
    color: var(--primary-text-color);
  }
  .stat-range {
    font-size: 0.75em;
    color: var(--secondary-text-color);
  }
  .chart-wrap { position: relative; width: 100%; }
  .chart-svg { display: block; overflow: visible; }
  .gridline { stroke: var(--divider-color, #e1e0d9); stroke-width: 1; }
  .axis-label { fill: var(--secondary-text-color); font-size: 9px; }
  .band { fill: var(--sp-accent); opacity: 0.12; stroke: none; }
  .expected-line {
    fill: none;
    stroke: var(--sp-accent);
    stroke-width: 2;
    stroke-linejoin: round;
    stroke-linecap: round;
  }
  .now-line {
    stroke: var(--secondary-text-color);
    stroke-width: 1;
    stroke-dasharray: 3 3;
  }
  .now-label { fill: var(--secondary-text-color); font-size: 9px; }
  .crosshair {
    stroke: var(--primary-text-color);
    stroke-width: 1;
    opacity: 0.4;
  }
  .tooltip {
    position: absolute;
    top: 8px;
    transform: translateX(-50%);
    background: var(--card-background-color, #fff);
    border: 1px solid var(--divider-color, #e1e0d9);
    border-radius: 6px;
    padding: 6px 8px;
    font-size: 0.8em;
    pointer-events: none;
    box-shadow: 0 2px 6px rgba(0, 0, 0, 0.15);
    white-space: nowrap;
    z-index: 1;
  }
  .tooltip-time {
    font-weight: 600;
    margin-bottom: 4px;
    color: var(--primary-text-color);
  }
  .tooltip-row {
    display: flex;
    justify-content: space-between;
    gap: 12px;
    color: var(--secondary-text-color);
  }
  .tooltip-row strong { color: var(--primary-text-color); }
  .caption {
    font-size: 0.75em;
    color: var(--secondary-text-color);
    margin-top: 8px;
  }
  .table-toggle {
    margin-top: 8px;
    background: none;
    border: none;
    color: var(--sp-accent);
    font-size: 0.8em;
    cursor: pointer;
    padding: 0;
  }
  .data-table {
    width: 100%;
    border-collapse: collapse;
    margin-top: 8px;
    font-size: 0.8em;
  }
  .data-table th, .data-table td {
    text-align: right;
    padding: 2px 6px;
    border-bottom: 1px solid var(--divider-color, #e1e0d9);
  }
  .data-table th:first-child, .data-table td:first-child { text-align: left; }
`;

customElements.define("solarpredict-card", SolarPredictCard);

window.customCards = window.customCards || [];
window.customCards.push({
  type: "solarpredict-card",
  name: "SolarPredict Prognose",
  description: "Solar-Ertragsprognose mit Min/Max-Band für heute und morgen.",
});
