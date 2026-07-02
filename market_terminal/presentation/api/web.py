"""HTML shell for the web trading terminal."""

# ruff: noqa: E501

from __future__ import annotations


def dashboard_html() -> str:
    return """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>AI Indian Options Terminal</title>
  <style>
    :root {
      color-scheme: dark;
      --bg: #090a10;
      --surface: rgba(21, 26, 36, 0.72);
      --surface-2: rgba(29, 36, 50, 0.66);
      --surface-3: rgba(40, 49, 67, 0.72);
      --glass: rgba(255, 255, 255, 0.075);
      --text: #f7f9fc;
      --muted: #a8b5c7;
      --line: rgba(255, 255, 255, 0.13);
      --line-strong: rgba(255, 255, 255, 0.22);
      --green: #38e7a7;
      --red: #ff6f7d;
      --amber: #ffd166;
      --cyan: #55d5ff;
      --violet: #bba5ff;
      --rose: #ff8ab8;
      --lime: #a6f26d;
      --shadow: 14px 18px 36px rgba(0, 0, 0, 0.34), -8px -8px 20px rgba(255, 255, 255, 0.028);
      --inner: inset 1px 1px 0 rgba(255, 255, 255, 0.08), inset -1px -1px 0 rgba(0, 0, 0, 0.24);
    }
    * { box-sizing: border-box; }
    html { min-height: 100%; }
    body {
      margin: 0;
      font-family: Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      background:
        linear-gradient(135deg, rgba(85, 213, 255, 0.10), transparent 28%),
        linear-gradient(225deg, rgba(255, 138, 184, 0.10), transparent 32%),
        linear-gradient(315deg, rgba(56, 231, 167, 0.08), transparent 26%),
        repeating-linear-gradient(90deg, rgba(255, 255, 255, 0.025) 0 1px, transparent 1px 96px),
        linear-gradient(135deg, #07080d 0%, #10131b 42%, #15121d 100%);
      background-attachment: fixed;
      color: var(--text);
    }
    button, input {
      font: inherit;
    }
    button {
      cursor: pointer;
    }
    .app-shell {
      display: grid;
      grid-template-columns: 304px minmax(0, 1fr);
      min-height: 100vh;
    }
    .sidebar {
      border-right: 1px solid var(--line);
      background: linear-gradient(180deg, rgba(18, 24, 34, 0.92), rgba(13, 16, 23, 0.82));
      backdrop-filter: blur(24px);
      padding: 20px;
      position: sticky;
      top: 0;
      height: 100vh;
      display: flex;
      flex-direction: column;
      gap: 16px;
    }
    .brand {
      display: flex;
      align-items: center;
      gap: 12px;
    }
    .brand-mark {
      width: 42px;
      aspect-ratio: 1;
      border-radius: 8px;
      display: grid;
      place-items: center;
      background: linear-gradient(145deg, rgba(85, 213, 255, 0.24), rgba(187, 165, 255, 0.18));
      color: var(--cyan);
      border: 1px solid rgba(85, 213, 255, 0.34);
      box-shadow: var(--shadow);
      font-weight: 900;
    }
    h1, h2, h3, p { margin: 0; }
    h1 { font-size: 18px; line-height: 1.15; }
    .subtle, .status, .risk {
      color: var(--muted);
      font-size: 13px;
    }
    .nav-tabs {
      display: grid;
      gap: 8px;
    }
    .tab-button, .primary, .secondary, .danger, .close-action {
      min-height: 42px;
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 10px 12px;
      color: var(--text);
      background: linear-gradient(145deg, rgba(255, 255, 255, 0.09), rgba(255, 255, 255, 0.035));
      box-shadow: var(--inner);
      font-weight: 800;
      transition: transform 160ms ease, border-color 160ms ease, background 160ms ease;
    }
    .tab-button:hover, .primary:hover, .secondary:hover, .danger:hover, .close-action:hover {
      transform: translateY(-1px);
      border-color: var(--line-strong);
    }
    .tab-button {
      text-align: left;
      color: var(--muted);
      display: grid;
      grid-template-columns: 8px 1fr;
      gap: 10px;
      align-items: center;
    }
    .tab-button::before {
      content: "";
      width: 8px;
      height: 8px;
      border-radius: 8px;
      background: rgba(255, 255, 255, 0.18);
    }
    .tab-button.active {
      color: var(--text);
      border-color: rgba(85, 213, 255, 0.45);
      background: linear-gradient(145deg, rgba(85, 213, 255, 0.18), rgba(187, 165, 255, 0.10));
    }
    .tab-button.active::before {
      background: var(--cyan);
      box-shadow: 0 0 16px rgba(85, 213, 255, 0.7);
    }
    .control-panel {
      border: 1px solid var(--line);
      border-radius: 8px;
      background: linear-gradient(145deg, rgba(255, 255, 255, 0.085), rgba(255, 255, 255, 0.035));
      backdrop-filter: blur(18px);
      box-shadow: var(--shadow), var(--inner);
      padding: 12px;
      display: grid;
      gap: 10px;
    }
    input {
      width: 100%;
      min-height: 42px;
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 10px 12px;
      color: var(--text);
      background: rgba(7, 10, 16, 0.68);
      box-shadow: var(--inner);
    }
    .primary {
      background: linear-gradient(135deg, var(--cyan), var(--lime));
      color: #061018;
      border-color: rgba(85, 213, 255, 0.65);
    }
    .secondary {
      background: linear-gradient(145deg, rgba(187, 165, 255, 0.18), rgba(255, 255, 255, 0.04));
    }
    .danger, .close-action {
      background: rgba(255, 107, 107, 0.13);
      border-color: rgba(255, 107, 107, 0.45);
      color: #ffd6d6;
    }
    .workspace {
      padding: 22px;
      max-width: 1760px;
      width: 100%;
      margin: 0 auto;
    }
    .topbar {
      display: flex;
      align-items: flex-start;
      justify-content: space-between;
      gap: 16px;
      margin-bottom: 14px;
    }
    .page-title {
      display: grid;
      gap: 4px;
    }
    .page-title h2 {
      font-size: 28px;
      letter-spacing: 0;
    }
    .market-brief {
      display: grid;
      grid-template-columns: 1.45fr repeat(3, minmax(180px, 1fr));
      gap: 12px;
      margin-bottom: 14px;
    }
    .brief-card, .insight-card {
      border: 1px solid var(--line);
      border-radius: 8px;
      background: linear-gradient(145deg, rgba(255, 255, 255, 0.105), rgba(255, 255, 255, 0.04));
      backdrop-filter: blur(22px);
      box-shadow: var(--shadow), var(--inner);
      padding: 14px;
      min-height: 120px;
    }
    .brief-card.hero {
      background:
        linear-gradient(135deg, rgba(85, 213, 255, 0.18), rgba(56, 231, 167, 0.08)),
        linear-gradient(145deg, rgba(255, 255, 255, 0.105), rgba(255, 255, 255, 0.045));
    }
    .brief-kicker {
      color: var(--muted);
      font-size: 11px;
      text-transform: uppercase;
      margin-bottom: 8px;
    }
    .brief-title {
      font-size: 20px;
      font-weight: 900;
      line-height: 1.15;
      margin-bottom: 6px;
    }
    .brief-value {
      font-size: 26px;
      font-weight: 950;
      line-height: 1;
      margin-bottom: 8px;
    }
    .chip-row {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      margin-top: 10px;
    }
    .chip {
      border: 1px solid var(--line);
      border-radius: 8px;
      background: rgba(255, 255, 255, 0.055);
      color: var(--muted);
      padding: 6px 8px;
      font-size: 12px;
      font-weight: 800;
    }
    .health-dot {
      display: inline-block;
      width: 8px;
      height: 8px;
      border-radius: 50%;
      margin-right: 6px;
      background: var(--amber);
    }
    .health-dot.live-dot { background: var(--green); box-shadow: 0 0 14px rgba(56, 231, 167, 0.75); }
    .health-dot.loss-dot { background: var(--red); box-shadow: 0 0 14px rgba(255, 111, 125, 0.65); }
    .session-band, .summary-grid, .sim-grid, .analytics-summary {
      display: grid;
      grid-template-columns: repeat(5, minmax(150px, 1fr));
      gap: 10px;
      margin-bottom: 14px;
    }
    .session-tile, .metric, .panel, .card, .position, .analytics-card, .history-panel {
      border: 1px solid var(--line);
      border-radius: 8px;
      background: linear-gradient(145deg, rgba(255, 255, 255, 0.085), rgba(255, 255, 255, 0.035));
      backdrop-filter: blur(18px);
      box-shadow: var(--shadow), var(--inner);
    }
    .session-tile, .metric {
      min-height: 70px;
      padding: 12px;
    }
    .session-tile strong {
      display: block;
      font-size: 18px;
      margin-bottom: 4px;
    }
    .live { color: var(--green); }
    .closed { color: var(--amber); }
    .loss { color: var(--red); }
    .cyan { color: var(--cyan); }
    .violet { color: var(--violet); }
    .tab-panel {
      display: none;
    }
    .tab-panel.active {
      display: block;
    }
    .grid {
      display: grid;
      grid-template-columns: repeat(4, minmax(280px, 1fr));
      gap: 14px;
    }
    .card, .analytics-card, .position, .history-panel, .panel {
      padding: 14px;
    }
    .card {
      min-height: 455px;
      position: relative;
      overflow: hidden;
    }
    .card::before, .analytics-card::before, .position::before {
      content: "";
      display: block;
      height: 3px;
      margin: -14px -14px 12px;
      background: linear-gradient(90deg, var(--cyan), var(--green), var(--amber), var(--rose));
    }
    .card h3, .analytics-card h3, .position h3 {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      font-size: 18px;
      overflow-wrap: anywhere;
    }
    .pill {
      padding: 4px 8px;
      border-radius: 999px;
      font-size: 12px;
      border: 1px solid var(--line);
      background: rgba(255, 255, 255, 0.06);
      color: var(--muted);
      white-space: nowrap;
    }
    .decision-row {
      display: grid;
      grid-template-columns: 1fr auto auto;
      gap: 10px;
      align-items: center;
      margin: 12px 0;
    }
    .action {
      font-size: clamp(26px, 4vw, 38px);
      line-height: 1;
      font-weight: 900;
    }
    .BUY { color: var(--green); }
    .SELL { color: var(--amber); }
    .NO { color: var(--muted); }
    .metric-grid {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 8px;
      margin: 12px 0;
    }
    .metric {
      background: rgba(255, 255, 255, 0.055);
      box-shadow: var(--inner);
    }
    .label {
      color: var(--muted);
      font-size: 11px;
      text-transform: uppercase;
    }
    .value {
      font-size: 15px;
      font-weight: 800;
      margin-top: 4px;
      overflow-wrap: anywhere;
    }
    .dial {
      width: 68px;
      aspect-ratio: 1;
      border-radius: 50%;
      display: grid;
      place-items: center;
      background:
        radial-gradient(circle at center, rgba(12, 16, 24, 0.94) 0 55%, transparent 56%),
        conic-gradient(var(--dial-color) calc(var(--score) * 1%), rgba(255, 255, 255, 0.08) 0);
      border: 1px solid var(--line);
      box-shadow: var(--inner);
    }
    .dial span {
      font-size: 14px;
      font-weight: 900;
    }
    .dial small {
      display: block;
      color: var(--muted);
      font-size: 9px;
      font-weight: 800;
      text-transform: uppercase;
      text-align: center;
    }
    .insight-list {
      display: grid;
      gap: 8px;
      margin: 10px 0;
    }
    .insight-row {
      display: grid;
      grid-template-columns: 10px 1fr;
      gap: 9px;
      align-items: start;
      color: var(--muted);
      font-size: 13px;
    }
    .insight-row::before {
      content: "";
      width: 8px;
      height: 8px;
      border-radius: 8px;
      margin-top: 5px;
      background: var(--cyan);
    }
    .insight-row.warning::before { background: var(--amber); }
    .insight-row.good::before { background: var(--green); }
    .insight-row.bad::before { background: var(--red); }
    ul {
      padding-left: 18px;
      margin: 8px 0 0;
      color: var(--muted);
    }
    li { margin: 5px 0; }
    .sim-head, .panel-head, .position-head {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      margin-bottom: 10px;
    }
    .position-list {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(320px, 1fr));
      gap: 12px;
    }
    .position {
      background: linear-gradient(145deg, rgba(255, 255, 255, 0.08), rgba(255, 255, 255, 0.035));
    }
    .close-action {
      min-height: 34px;
      padding: 7px 10px;
      white-space: nowrap;
    }
    .analytics-grid {
      display: grid;
      grid-template-columns: repeat(2, minmax(320px, 1fr));
      gap: 14px;
    }
    .analytics-command {
      display: grid;
      grid-template-columns: 1.2fr 1fr;
      gap: 14px;
      margin-bottom: 14px;
    }
    .signal-board {
      display: grid;
      gap: 10px;
    }
    .signal-row {
      display: grid;
      grid-template-columns: 120px 1fr 1fr 120px;
      gap: 10px;
      align-items: center;
      padding: 10px;
      border: 1px solid var(--line);
      border-radius: 8px;
      background: rgba(255, 255, 255, 0.045);
    }
    .bar {
      height: 10px;
      border-radius: 999px;
      background: rgba(6, 9, 14, 0.7);
      overflow: hidden;
      border: 1px solid var(--line);
    }
    .bar-fill {
      height: 100%;
      border-radius: inherit;
      background: var(--cyan);
    }
    .bar-fill.green { background: var(--green); }
    .bar-fill.red { background: var(--red); }
    .bar-fill.amber { background: var(--amber); }
    .bar-fill.violet { background: var(--violet); }
    .stack {
      display: grid;
      gap: 10px;
    }
    .split {
      display: grid;
      grid-template-columns: 1fr auto;
      gap: 10px;
      align-items: center;
    }
    .quality {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      font-size: 12px;
      color: var(--muted);
      font-weight: 800;
    }
    table {
      width: 100%;
      border-collapse: collapse;
    }
    th, td {
      text-align: left;
      padding: 11px 9px;
      border-bottom: 1px solid var(--line);
      font-size: 13px;
      vertical-align: top;
    }
    th {
      color: var(--muted);
      text-transform: uppercase;
      font-size: 11px;
    }
    tr:last-child td {
      border-bottom: 0;
    }
    .empty {
      padding: 28px;
      text-align: center;
      color: var(--muted);
      border: 1px dashed var(--line);
      border-radius: 8px;
      background: rgba(255, 255, 255, 0.015);
    }
    .error {
      border-color: rgba(255, 107, 107, 0.55);
      color: #ffd6d6;
    }
    @media (max-width: 1280px) {
      .app-shell { grid-template-columns: 1fr; }
      .sidebar {
        position: static;
        height: auto;
        border-right: 0;
        border-bottom: 1px solid var(--line);
      }
      .nav-tabs { grid-template-columns: repeat(4, minmax(0, 1fr)); }
      .control-panel { grid-template-columns: repeat(4, minmax(0, 1fr)); align-items: end; }
      .grid { grid-template-columns: repeat(2, minmax(280px, 1fr)); }
      .market-brief, .session-band, .summary-grid, .sim-grid, .analytics-summary, .analytics-command { grid-template-columns: repeat(2, minmax(150px, 1fr)); }
    }
    @media (max-width: 720px) {
      .workspace, .sidebar { padding: 12px; }
      .topbar, .sim-head, .panel-head { flex-direction: column; align-items: stretch; }
      .nav-tabs, .control-panel, .grid, .analytics-grid, .market-brief, .analytics-command, .session-band, .summary-grid, .sim-grid, .analytics-summary { grid-template-columns: 1fr; }
      .metric-grid { grid-template-columns: 1fr; }
      .position-list { grid-template-columns: 1fr; }
      .tab-button, .primary, .secondary, .danger { width: 100%; }
      .decision-row { grid-template-columns: 1fr 68px 68px; }
      .signal-row { grid-template-columns: 1fr; }
    }
  </style>
</head>
<body>
  <div class="app-shell">
    <aside class="sidebar">
      <div class="brand">
        <div class="brand-mark">AI</div>
        <div>
          <h1>Indian Options Terminal</h1>
          <div class="subtle">NSE/BSE recommendation cockpit</div>
        </div>
      </div>
      <nav class="nav-tabs" aria-label="Workspace">
        <button class="tab-button active" data-tab="recommendations">Recommendations</button>
        <button class="tab-button" data-tab="simulator">Simulator</button>
        <button class="tab-button" data-tab="analytics">Analytics</button>
        <button class="tab-button" data-tab="history">History</button>
      </nav>
      <section class="control-panel">
        <div>
          <div class="label">Paper Capital</div>
          <input id="capital" type="number" min="1000" step="500" value="1000000" aria-label="Paper capital" />
        </div>
        <button id="refresh" class="primary">Refresh</button>
        <button id="resetGame" class="secondary">Reset Simulation</button>
        <button id="closeAll" class="danger">Close All</button>
      </section>
      <div class="status" id="clock">Waiting for first refresh</div>
    </aside>
    <main class="workspace">
      <section class="topbar">
        <div class="page-title">
          <h2 id="pageTitle">Recommendations</h2>
          <div class="status" id="pageSubtitle">NIFTY, SENSEX, BANKNIFTY, BANKEX</div>
        </div>
        <div class="status" id="dataHealth">Data health pending</div>
      </section>
      <section class="session-band" id="session"></section>
      <section class="market-brief" id="marketBrief"></section>
      <section class="tab-panel active" id="tab-recommendations">
        <section class="grid" id="cards"></section>
      </section>
      <section class="tab-panel" id="tab-simulator">
        <section class="panel">
          <div class="sim-head">
            <h2>Paper Trading Simulator</h2>
            <div class="status">Live mark-to-market</div>
          </div>
          <div id="simulation"></div>
        </section>
      </section>
      <section class="tab-panel" id="tab-analytics">
        <section id="analyticsPage"></section>
      </section>
      <section class="tab-panel" id="tab-history">
        <section class="history-panel">
          <div class="panel-head">
            <h2>Trade History</h2>
            <div class="status" id="historyCount">0 closed positions</div>
          </div>
          <div id="historyTable"></div>
        </section>
      </section>
    </main>
  </div>
  <script>
    const cards = document.getElementById("cards");
    const clock = document.getElementById("clock");
    const capital = document.getElementById("capital");
    const refresh = document.getElementById("refresh");
    const resetGame = document.getElementById("resetGame");
    const closeAll = document.getElementById("closeAll");
    const sessionBand = document.getElementById("session");
    const marketBrief = document.getElementById("marketBrief");
    const simulation = document.getElementById("simulation");
    const analyticsPage = document.getElementById("analyticsPage");
    const historyTable = document.getElementById("historyTable");
    const historyCount = document.getElementById("historyCount");
    const pageTitle = document.getElementById("pageTitle");
    const pageSubtitle = document.getElementById("pageSubtitle");
    const dataHealth = document.getElementById("dataHealth");
    const tabButtons = document.querySelectorAll("[data-tab]");
    const appState = { dashboard: null, simulation: null, activeTab: "recommendations" };
    let refreshTimer = null;

    function escapeHtml(value) {
      return String(value ?? "").replace(/[&<>"']/g, (char) => ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#39;",
      }[char]));
    }

    function actionClass(action) {
      if ((action || "").startsWith("BUY")) return "BUY";
      if ((action || "").startsWith("SELL")) return "SELL";
      return "NO";
    }

    function metric(label, value) {
      return `<div class="metric"><div class="label">${escapeHtml(label)}</div><div class="value">${value ?? "-"}</div></div>`;
    }

    function rupee(value) {
      if (value === null || value === undefined) return "-";
      const number = Number(value);
      return Number.isFinite(number) ? `₹${number.toFixed(2)}` : escapeHtml(value);
    }

    function pct(value) {
      const number = Number(value);
      return Number.isFinite(number) ? `${number.toFixed(2)}%` : "-";
    }

    function rawNumber(value) {
      const number = Number(value);
      return Number.isFinite(number) ? number : 0;
    }

    function clamp(value, min, max) {
      return Math.min(Math.max(Number(value) || 0, min), max);
    }

    function bar(value, className = "cyan") {
      return `<div class="bar"><div class="bar-fill ${className}" style="width:${clamp(value, 0, 100)}%"></div></div>`;
    }

    function dial(value, label, color = "var(--cyan)") {
      const score = clamp(value, 0, 100);
      return `<div class="dial" style="--score:${score}; --dial-color:${color}">
        <div><span>${score.toFixed(0)}%</span><small>${escapeHtml(label)}</small></div>
      </div>`;
    }

    function ageLabel(seconds) {
      const value = Number(seconds || 0);
      if (value < 60) return `${value}s`;
      if (value < 3600) return `${Math.floor(value / 60)}m`;
      return `${Math.floor(value / 3600)}h ${Math.floor((value % 3600) / 60)}m`;
    }

    function tradeLevel(primary, fallback) {
      return escapeHtml(primary ?? fallback ?? "-");
    }

    function formatDateTime(value) {
      return value ? new Date(value).toLocaleString() : "-";
    }

    function recommendationStats(payload) {
      const recommendations = payload.recommendations || [];
      const liveCount = recommendations.filter((bundle) => (bundle.data_status || {}).state === "LIVE").length;
      const tradable = recommendations.filter((bundle) => bundle.recommendation.action !== "NO TRADE").length;
      const riskBlocked = recommendations.filter((bundle) => bundle.recommendation.action === "NO TRADE" && bundle.selected_contract).length;
      const avgConfidence = recommendations.length
        ? recommendations.reduce((sum, bundle) => sum + rawNumber(bundle.recommendation.confidence_pct), 0) / recommendations.length
        : 0;
      const avgProbability = recommendations.length
        ? recommendations.reduce((sum, bundle) => sum + rawNumber(bundle.recommendation.probability_of_success_pct), 0) / recommendations.length
        : 0;
      const sorted = [...recommendations].sort((left, right) => rawNumber(right.recommendation.confidence_pct) - rawNumber(left.recommendation.confidence_pct));
      const best = sorted[0] || null;
      return { recommendations, liveCount, tradable, riskBlocked, avgConfidence, avgProbability, best };
    }

    function qualityLabel(bundle) {
      if (!bundle) return "Waiting";
      const rec = bundle.recommendation;
      const risk = bundle.risk;
      if (rec.action !== "NO TRADE" && risk.approved) return "Tradable";
      if (bundle.selected_contract) return "Risk blocked";
      if (rawNumber(rec.confidence_pct) < 55) return "Low edge";
      return "Watching";
    }

    function riskPressure(bundle) {
      const risk = bundle?.risk || {};
      const allowed = rawNumber(risk.max_risk_allowed);
      const lotRisk = rawNumber(risk.risk_per_lot);
      if (!allowed || !lotRisk) return 0;
      return Math.min((lotRisk / allowed) * 100, 100);
    }

    function renderMarketBrief(payload) {
      const stats = recommendationStats(payload);
      const best = stats.best;
      const session = payload.session || {};
      const bestAction = best ? best.recommendation.action : "-";
      const bestSymbol = best ? best.symbol : "-";
      const dataClass = stats.liveCount === stats.recommendations.length ? "live-dot" : stats.liveCount ? "" : "loss-dot";
      const stance = stats.tradable > 0 ? "Actionable setup present" : stats.riskBlocked > 0 ? "Setup exists, risk gate active" : "Watchlist mode";
      marketBrief.innerHTML = `
        <article class="brief-card hero">
          <div class="brief-kicker">Market Brief</div>
          <div class="brief-title">${escapeHtml(stance)}</div>
          <div class="status">${escapeHtml(session.message || "")}</div>
          <div class="chip-row">
            <span class="chip">${escapeHtml(session.phase || "-")}</span>
            <span class="chip">${stats.liveCount}/${stats.recommendations.length} live feeds</span>
            <span class="chip">${stats.riskBlocked} risk blocked</span>
          </div>
        </article>
        <article class="brief-card">
          <div class="brief-kicker">Best Watch</div>
          <div class="brief-value ${actionClass(bestAction)}">${escapeHtml(bestSymbol)}</div>
          <div class="status">${escapeHtml(bestAction)} · ${qualityLabel(best)}</div>
          <div class="chip-row">
            <span class="chip">Confidence ${pct(best?.recommendation?.confidence_pct)}</span>
            <span class="chip">Probability ${pct(best?.recommendation?.probability_of_success_pct)}</span>
          </div>
        </article>
        <article class="brief-card">
          <div class="brief-kicker">Decision Quality</div>
          <div class="brief-value">${pct(stats.avgConfidence)}</div>
          <div class="status">Avg success ${pct(stats.avgProbability)}</div>
          ${bar(stats.avgConfidence, stats.avgConfidence >= 60 ? "green" : "amber")}
        </article>
        <article class="brief-card">
          <div class="brief-kicker">Data Health</div>
          <div class="brief-value"><span class="health-dot ${dataClass}"></span>${stats.liveCount}/${stats.recommendations.length}</div>
          <div class="status">${stats.liveCount === stats.recommendations.length ? "All feeds fresh" : "Some feeds need attention"}</div>
          ${bar(stats.recommendations.length ? stats.liveCount / stats.recommendations.length * 100 : 0, stats.liveCount === stats.recommendations.length ? "green" : "amber")}
        </article>`;
    }

    function setActiveTab(tab) {
      appState.activeTab = tab;
      document.querySelectorAll(".tab-panel").forEach((panel) => panel.classList.remove("active"));
      document.getElementById(`tab-${tab}`).classList.add("active");
      tabButtons.forEach((button) => button.classList.toggle("active", button.dataset.tab === tab));
      const titles = {
        recommendations: ["Recommendations", "Actionable setups with risk gates"],
        simulator: ["Simulator", "Open paper positions and close controls"],
        analytics: ["Analytics", "Market structure, risk, and data quality"],
        history: ["History", "Closed paper trades and outcomes"],
      };
      pageTitle.textContent = titles[tab][0];
      pageSubtitle.textContent = titles[tab][1];
    }

    function renderSession(session, refreshSeconds) {
      const stateClass = session.is_live ? "live" : "closed";
      sessionBand.innerHTML = `
        <div class="session-tile">
          <strong class="${stateClass}">${escapeHtml(session.phase.replace("_", " "))}</strong>
          <div class="status">${escapeHtml(session.message)}</div>
        </div>
        <div class="session-tile"><div class="label">Market Open</div><div class="value">${new Date(session.market_open).toLocaleTimeString()}</div></div>
        <div class="session-tile"><div class="label">Market Close</div><div class="value">${new Date(session.market_close).toLocaleTimeString()}</div></div>
        <div class="session-tile"><div class="label">Next Event</div><div class="value">${escapeHtml(session.next_event)}</div></div>
        <div class="session-tile"><div class="label">Refresh</div><div class="value">${refreshSeconds}s</div></div>`;
    }

    function renderBundle(bundle) {
      const rec = bundle.recommendation;
      const analytics = bundle.analytics;
      const risk = bundle.risk;
      const candidate = bundle.candidate_trade || {};
      const dataStatus = bundle.data_status || {};
      const reasons = (rec.key_reasons || []).slice(0, 4).map((reason) => `<li>${escapeHtml(reason)}</li>`).join("");
      const invalidations = (rec.trade_invalidation_conditions || []).slice(0, 3).map((reason) => `<li>${escapeHtml(reason)}</li>`).join("");
      const contractLine = bundle.selected_contract
        ? `${escapeHtml(bundle.selected_contract)}${rec.action === "NO TRADE" && candidate.action ? ` · candidate ${escapeHtml(candidate.action)} rejected by risk` : ""}`
        : "No candidate contract selected";
      const quality = qualityLabel(bundle);
      const pressure = riskPressure(bundle);
      return `<article class="card">
        <h3>${escapeHtml(bundle.symbol)}<span class="pill">${escapeHtml(analytics.trend)}</span></h3>
        <div class="decision-row">
          <div>
            <div class="action ${actionClass(rec.action)}">${escapeHtml(rec.action)}</div>
            <div class="quality"><span class="health-dot ${quality === "Tradable" ? "live-dot" : quality === "Risk blocked" ? "loss-dot" : ""}"></span>${escapeHtml(quality)}</div>
          </div>
          ${dial(rec.confidence_pct, "Conf", "var(--cyan)")}
          ${dial(rec.probability_of_success_pct, "Prob", "var(--green)")}
        </div>
        <div class="risk">${contractLine}</div>
        <div class="metric-grid">
          ${metric("Source", `${escapeHtml(dataStatus.exchange || bundle.exchange || "-")} · ${escapeHtml(dataStatus.state || "-")}`)}
          ${metric("Tick Age", ageLabel(dataStatus.age_seconds))}
          ${metric("Candidate", escapeHtml(candidate.action || rec.action))}
          ${metric("Entry", tradeLevel(rec.entry_price, candidate.entry_price))}
          ${metric("Stop", tradeLevel(rec.stop_loss, candidate.stop_loss))}
          ${metric("Targets", escapeHtml((rec.targets || candidate.targets || []).join(", ") || "-"))}
          ${metric("PCR OI", escapeHtml(analytics.pcr_oi))}
          ${metric("Max Pain", escapeHtml(analytics.max_pain))}
          ${metric("Risk Allowed", rupee(risk.max_risk_allowed))}
          ${metric("1 Lot Risk", rupee(risk.risk_per_lot))}
        </div>
        <div class="stack">
          <div>
            <div class="split"><span class="label">Risk Pressure</span><strong>${pressure.toFixed(0)}%</strong></div>
            ${bar(pressure, pressure >= 100 ? "red" : pressure >= 70 ? "amber" : "green")}
          </div>
        </div>
        <div class="status">${escapeHtml(dataStatus.message || "")}</div>
        <div class="status">Risk: ${escapeHtml(risk.reason)}</div>
        <div class="label">Key Reasons</div>
        <div class="insight-list">${(rec.key_reasons || []).slice(0, 4).map((reason, index) => `<div class="insight-row ${index === 0 && rec.action === "NO TRADE" ? "warning" : "good"}">${escapeHtml(reason)}</div>`).join("") || reasons}</div>
        <div class="label">Invalidation</div>
        <ul>${invalidations}</ul>
        ${rec.action !== "NO TRADE" ? `<button class="primary" data-trade-symbol="${escapeHtml(bundle.symbol)}">Sim Trade</button>` : ""}
      </article>`;
    }

    function renderRecommendations(payload) {
      const recommendations = payload.recommendations || [];
      cards.innerHTML = recommendations.length
        ? recommendations.map(renderBundle).join("")
        : `<div class="empty">No recommendations available.</div>`;
      document.querySelectorAll("[data-trade-symbol]").forEach((button) => {
        button.addEventListener("click", () => placeSimulationTrade(button.dataset.tradeSymbol));
      });
    }

    function renderSimulation(payload) {
      appState.simulation = payload;
      const positions = payload.positions || [];
      const openPositions = positions.filter((position) => position.status === "OPEN");
      const closedPositions = positions.filter((position) => position.status === "CLOSED");
      const positionHtml = openPositions.length
        ? openPositions.map(renderPosition).join("")
        : `<div class="empty">No open paper positions.</div>`;
      simulation.innerHTML = `
        <div class="sim-grid">
          ${metric("Capital", rupee(payload.capital))}
          ${metric("Equity", rupee(payload.equity))}
          ${metric("Open P&L", `<span class="${Number(payload.unrealized_pnl) >= 0 ? "live" : "loss"}">${rupee(payload.unrealized_pnl)}</span>`)}
          ${metric("Realized P&L", `<span class="${Number(payload.realized_pnl) >= 0 ? "live" : "loss"}">${rupee(payload.realized_pnl)}</span>`)}
          ${metric("Open Positions", escapeHtml(payload.open_positions))}
        </div>
        <div class="position-list">${positionHtml}</div>`;
      historyCount.textContent = `${closedPositions.length} closed positions`;
      renderHistory(payload);
      document.querySelectorAll("[data-close-position]").forEach((button) => {
        button.addEventListener("click", () => closePosition(button.dataset.closePosition));
      });
    }

    function renderPosition(position) {
      const pnlClass = Number(position.pnl) >= 0 ? "live" : "loss";
      return `<article class="position">
        <div class="position-head">
          <h3>${escapeHtml(position.contract)}</h3>
          <button class="close-action" data-close-position="${escapeHtml(position.position_id)}">Close</button>
        </div>
        <div class="pill">${escapeHtml(position.status)} · ${escapeHtml(position.action)}</div>
        <div class="metric-grid">
          ${metric("Entry", escapeHtml(position.entry_price))}
          ${metric("Last", escapeHtml(position.last_price))}
          ${metric("Stop", escapeHtml(position.stop_loss))}
          ${metric("Targets", escapeHtml((position.targets || []).join(", ")))}
          ${metric("P&L", `<span class="${pnlClass}">${rupee(position.pnl)}</span>`)}
          ${metric("P&L %", `<span class="${pnlClass}">${pct(position.pnl_pct)}</span>`)}
        </div>
        <div class="status">${escapeHtml(position.exit_reason || position.timeframe)}</div>
      </article>`;
    }

    function renderHistory(payload) {
      const closed = (payload.positions || [])
        .filter((position) => position.status === "CLOSED")
        .sort((a, b) => new Date(b.closed_at || 0) - new Date(a.closed_at || 0));
      if (!closed.length) {
        historyTable.innerHTML = `<div class="empty">No closed paper trades.</div>`;
        return;
      }
      historyTable.innerHTML = `<table>
        <thead>
          <tr>
            <th>Closed</th>
            <th>Contract</th>
            <th>Action</th>
            <th>Entry</th>
            <th>Exit</th>
            <th>P&L</th>
            <th>Reason</th>
          </tr>
        </thead>
        <tbody>
          ${closed.map((position) => {
            const pnlClass = Number(position.pnl) >= 0 ? "live" : "loss";
            return `<tr>
              <td>${formatDateTime(position.closed_at)}</td>
              <td>${escapeHtml(position.contract)}</td>
              <td>${escapeHtml(position.action)}</td>
              <td>${escapeHtml(position.entry_price)}</td>
              <td>${escapeHtml(position.exit_price)}</td>
              <td class="${pnlClass}">${rupee(position.pnl)}</td>
              <td>${escapeHtml(position.exit_reason || "-")}</td>
            </tr>`;
          }).join("")}
        </tbody>
      </table>`;
    }

    function renderAnalytics(payload) {
      const stats = recommendationStats(payload);
      const recommendations = stats.recommendations;
      if (!recommendations.length) {
        analyticsPage.innerHTML = `<div class="empty">No analytics available.</div>`;
        return;
      }
      dataHealth.textContent = `${stats.liveCount}/${recommendations.length} live feeds · avg confidence ${stats.avgConfidence.toFixed(2)}%`;
      analyticsPage.innerHTML = `
        <section class="analytics-summary">
          ${metric("Symbols", escapeHtml(recommendations.length))}
          ${metric("Tradable", escapeHtml(stats.tradable))}
          ${metric("Risk Blocked", escapeHtml(stats.riskBlocked))}
          ${metric("Avg Confidence", pct(stats.avgConfidence))}
          ${metric("Live Feeds", `${stats.liveCount}/${recommendations.length}`)}
        </section>
        <section class="analytics-command">
          <article class="analytics-card">
            <div class="split">
              <h3>Signal Board</h3>
              <span class="pill">Cross-market</span>
            </div>
            <div class="signal-board">
              ${recommendations.map(renderSignalRow).join("")}
            </div>
          </article>
          <article class="analytics-card">
            <div class="split">
              <h3>Risk Console</h3>
              <span class="pill">${escapeHtml(payload.session.phase)}</span>
            </div>
            <div class="stack">
              <div>
                <div class="split"><span class="label">Average Confidence</span><strong>${pct(stats.avgConfidence)}</strong></div>
                ${bar(stats.avgConfidence, stats.avgConfidence >= 60 ? "green" : "amber")}
              </div>
              <div>
                <div class="split"><span class="label">Average Success Probability</span><strong>${pct(stats.avgProbability)}</strong></div>
                ${bar(stats.avgProbability, stats.avgProbability >= 55 ? "green" : "amber")}
              </div>
              <div>
                <div class="split"><span class="label">Live Data Coverage</span><strong>${stats.liveCount}/${recommendations.length}</strong></div>
                ${bar(stats.liveCount / recommendations.length * 100, stats.liveCount === recommendations.length ? "green" : "amber")}
              </div>
              <div class="insight-list">
                <div class="insight-row ${stats.tradable ? "good" : "warning"}">${stats.tradable ? "At least one recommendation passed the action gate." : "No recommendation has passed all action and risk gates."}</div>
                <div class="insight-row ${stats.riskBlocked ? "warning" : "good"}">${stats.riskBlocked ? `${stats.riskBlocked} setup(s) found but blocked by account risk.` : "No candidate trade is currently blocked by lot risk."}</div>
                <div class="insight-row ${stats.liveCount === recommendations.length ? "good" : "warning"}">${stats.liveCount === recommendations.length ? "All selected exchange feeds are fresh." : "Some selected feeds are delayed or last available."}</div>
              </div>
            </div>
          </article>
        </section>
        <section class="analytics-grid">
          ${recommendations.map(renderAnalyticsCard).join("")}
        </section>`;
    }

    function renderSignalRow(bundle) {
      const rec = bundle.recommendation;
      const analytics = bundle.analytics;
      const status = bundle.data_status || {};
      return `<div class="signal-row">
        <strong>${escapeHtml(bundle.symbol)}</strong>
        <div>
          <div class="split"><span class="label">Bull</span><strong>${escapeHtml(rec.bullish_score)}%</strong></div>
          ${bar(rec.bullish_score, "green")}
        </div>
        <div>
          <div class="split"><span class="label">Bear</span><strong>${escapeHtml(rec.bearish_score)}%</strong></div>
          ${bar(rec.bearish_score, "red")}
        </div>
        <span class="pill">${escapeHtml(analytics.trend)} · ${escapeHtml(status.state || "-")}</span>
      </div>`;
    }

    function renderAnalyticsCard(bundle) {
      const analytics = bundle.analytics;
      const rec = bundle.recommendation;
      const risk = bundle.risk;
      const status = bundle.data_status || {};
      const riskAllowed = Number(risk.max_risk_allowed || 0);
      const lotRisk = Number(risk.risk_per_lot || 0);
      const riskUse = lotRisk > 0 && riskAllowed > 0 ? Math.min((lotRisk / riskAllowed) * 100, 100) : 0;
      const quality = qualityLabel(bundle);
      return `<article class="analytics-card">
        <div class="split">
          <h3>${escapeHtml(bundle.symbol)}</h3>
          <span class="pill">${escapeHtml(quality)}</span>
        </div>
        <div class="metric-grid">
          ${metric("Action", `<span class="${actionClass(rec.action)}">${escapeHtml(rec.action)}</span>`)}
          ${metric("Trend", escapeHtml(analytics.trend))}
          ${metric("Spot", escapeHtml(analytics.spot_price))}
          ${metric("Max Pain", escapeHtml(analytics.max_pain))}
          ${metric("PCR OI", escapeHtml(analytics.pcr_oi))}
          ${metric("PCR Volume", escapeHtml(analytics.pcr_volume))}
          ${metric("IV Rank", escapeHtml(analytics.iv_rank))}
          ${metric("Tick", formatDateTime(status.tick_at))}
        </div>
        <div class="stack">
          <div>
            <div class="split"><span class="label">Bullish Score</span><strong>${escapeHtml(rec.bullish_score)}%</strong></div>
            ${bar(rec.bullish_score, "green")}
          </div>
          <div>
            <div class="split"><span class="label">Bearish Score</span><strong>${escapeHtml(rec.bearish_score)}%</strong></div>
            ${bar(rec.bearish_score, "red")}
          </div>
          <div>
            <div class="split"><span class="label">Risk Pressure</span><strong>${rupee(lotRisk)} / ${rupee(riskAllowed)}</strong></div>
            ${bar(riskUse, riskUse >= 100 ? "red" : "amber")}
          </div>
          <div class="insight-list">
            <div class="insight-row ${status.state === "LIVE" ? "good" : "warning"}">${escapeHtml(status.message || "Data status unavailable.")}</div>
            <div class="insight-row ${risk.approved ? "good" : "warning"}">${escapeHtml(risk.reason)}</div>
          </div>
        </div>
        <div class="metric-grid">
          ${metric("Support", escapeHtml((analytics.support_levels || []).slice(0, 3).join(", ") || "-"))}
          ${metric("Resistance", escapeHtml((analytics.resistance_levels || []).slice(0, 3).join(", ") || "-"))}
        </div>
      </article>`;
    }

    async function load() {
      if (refreshTimer) clearTimeout(refreshTimer);
      refresh.disabled = true;
      refresh.textContent = "Refreshing";
      try {
        const response = await fetch(`/api/dashboard?capital=${encodeURIComponent(capital.value)}`);
        const payload = await response.json();
        if (!response.ok) throw new Error(payload.detail || "Dashboard request failed");
        appState.dashboard = payload;
        renderSession(payload.session, payload.refresh_interval_seconds || 60);
        renderMarketBrief(payload);
        renderRecommendations(payload);
        renderAnalytics(payload);
        await loadSimulation();
        clock.textContent = `Updated ${new Date(payload.generated_at).toLocaleString()}`;
        refreshTimer = setTimeout(load, (payload.refresh_interval_seconds || 60) * 1000);
      } catch (error) {
        cards.innerHTML = `<article class="card error"><h3>Dashboard Error</h3><p>${escapeHtml(error.message)}</p></article>`;
        dataHealth.textContent = "Refresh failed";
        clock.textContent = "Refresh failed";
      } finally {
        refresh.disabled = false;
        refresh.textContent = "Refresh";
      }
    }

    async function loadSimulation() {
      const response = await fetch("/api/simulation");
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.detail || "Simulation request failed");
      renderSimulation(payload);
    }

    async function placeSimulationTrade(symbol) {
      const response = await fetch(`/api/simulation/place/${encodeURIComponent(symbol)}?capital=${encodeURIComponent(capital.value)}`, { method: "POST" });
      const payload = await response.json();
      if (!response.ok) {
        alert(payload.detail || "Simulation trade rejected");
        return;
      }
      renderSimulation(payload.simulation);
      setActiveTab("simulator");
      await load();
    }

    async function closePosition(positionId) {
      const response = await fetch(`/api/simulation/close/${encodeURIComponent(positionId)}`, { method: "POST" });
      const payload = await response.json();
      if (!response.ok) {
        alert(payload.detail || "Could not close position");
        return;
      }
      renderSimulation(payload.simulation);
      setActiveTab("history");
    }

    async function closeAllPositions() {
      const response = await fetch("/api/simulation/close-all", { method: "POST" });
      const payload = await response.json();
      if (!response.ok) {
        alert(payload.detail || "Could not close positions");
        return;
      }
      renderSimulation(payload.simulation);
      setActiveTab("history");
    }

    resetGame.addEventListener("click", async () => {
      const response = await fetch(`/api/simulation/reset?capital=${encodeURIComponent(capital.value)}`, { method: "POST" });
      const payload = await response.json();
      if (!response.ok) {
        alert(payload.detail || "Could not reset simulation");
        return;
      }
      renderSimulation(payload);
    });

    refresh.addEventListener("click", load);
    closeAll.addEventListener("click", closeAllPositions);
    tabButtons.forEach((button) => button.addEventListener("click", () => setActiveTab(button.dataset.tab)));
    load();
  </script>
</body>
</html>"""
