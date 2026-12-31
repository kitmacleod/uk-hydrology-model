import type { Catchment, Flows, Member, Meta, Model, Period } from "./data";
import { MODELS, loadFlows } from "./data";
import { DurationCurve, Hydrograph } from "./charts";
import { $, html, render } from "./dom";
import { type Live, longDate, offBy } from "./live";
import { MODEL_NAMES, PERIOD_NAMES } from "./measures";
import { catchmentCard } from "./scorecard";
import { onThemeChange } from "./theme";

const PARAMETERS: Record<string, string> = {
  tt: "Snow threshold (°C)", cfmax: "Melt factor (mm/°C/day)", cfr: "Refreezing", cwh: "Water held in snow",
  fc: "Soil storage (mm)", lp: "Evaporation threshold", beta: "Recharge shape", perc: "Percolation (mm/day)",
  uzl: "Quick flow threshold (mm)", k0: "Quick flow rate (per day)", k1: "Interflow rate (per day)", k2: "Baseflow rate (per day)",
  srmax: "Root zone storage (mm)", m: "Drainage decline (mm)", qsat: "Drainage when saturated (mm/day)",
  td: "Unsaturated delay (days per 100 mm)", leak: "Share lost to groundwater",
  maxbas: "Routing time (days)", gw_loss: "Groundwater loss (mm/day per 100 mm)",
};
const LOG_SCALED = ["fc", "k0", "k1", "k2", "srmax", "m", "qsat", "td"];

// Kept between catchments, so that they can be compared like for like.
let year: number | null = 2000;
let log = false;
let hydrograph: Hydrograph | null = null;
let curve: DurationCurve | null = null;
let recent: Hydrograph | null = null;
let drawn: Live | null | undefined; // what the recent chart shows
let redraw: () => void = () => {};
onThemeChange(() => redraw());

export function closeCatchment(): void {
  hydrograph?.destroy();
  curve?.destroy();
  recent?.destroy();
  hydrograph = curve = recent = null;
  redraw = () => {};
}

const depth = (v: number | null) => (v == null ? "no data" : `${v >= 10 ? v.toFixed(1) : v.toFixed(2)} mm`);
const whole = (v: number | null, unit: string) => (v == null ? "–" : `${Math.round(v).toLocaleString("en-GB")}${unit}`);

function position(name: string, v: number, [lo, hi]: [number, number]): number {
  const f = LOG_SCALED.includes(name) ? Math.log : (x: number) => x;
  return Math.min(100, Math.max(0, (100 * (f(v) - f(lo))) / (f(hi) - f(lo))));
}

const keys = (o: string, s: string, r?: string) =>
  html`<span><i class="key obs"></i>Observed <b>${o}</b></span><span><i class="key sim"></i>Simulated <b>${s}</b></span>${r == null ? "" : html`<span><i class="key rain"></i>Rain <b>${r}</b></span>`}`;
const HINT = "Touch or point at the chart to read a day";
const ARROWS = "Use the left and right arrow keys to read each day.";

/** mm a day over the catchment, as m³/s. */
const volume = (mm: number, area: number) => {
  const v = (mm * area) / 86.4;
  return `${v >= 100 ? Math.round(v).toLocaleString("en-GB") : Number(v.toPrecision(2))}\u00a0m³/s`;
};

/** The last weeks of the daily run. `live` is null while it loads, and undefined if it failed. */
export function showRecent(panel: HTMLElement, c: Catchment, live: Live | null | undefined): void {
  const box = panel.querySelector<HTMLElement>("#recent");
  if (!box) return;
  drawn = live;
  recent?.destroy();
  recent = null;
  const flows = live?.flows(c.id);
  if (!live || !flows) {
    render(box, html`<p class="note">${live === null ? "Loading the latest flows." : live ? "The daily run does not cover this catchment." : "The latest flows are not available at the moment."}</p>`);
    return;
  }
  const now = flows.simulated.at(-1)!, at = flows.observed.findLastIndex((v) => v != null);
  const error = live.volumeError(c.id), gauge = live.hasGauge(c.id);
  render(box, html`
    <p>${live.isLate() ? "The daily run is behind. Its last day was " : "On "}${longDate(live.last)}, simulated flow was <b>${volume(now, c.area)}</b>.
      ${at < 0 ? "" : html`The gauge last reported <b>${volume(flows.observed[at]!, c.area)}</b>, for ${longDate(new Date(flows.days[at] * 1000))}, when simulated flow was ${volume(flows.simulated[at]!, c.area)}.`}</p>
    <p class="readout" id="when" aria-live="off"></p>
    <div id="recent-chart" class="chart" tabindex="0" role="img" aria-label="Rain and daily flow over recent weeks, in mm a day. ${ARROWS}"></div>
    <p class="note">${error == null ? "" : `Over these weeks, simulated volume is ${offBy(error, "low", "high")} here. `}${
      gauge ? "Gauge readings are provisional and can arrive days late. " : "There are no live gauge readings here to check it against. "}Simulated by HBV from Met Office forecast weather, which makes it less accurate than the results for past years below. Rain is as forecast, before we correct it. <a href="#methods">How the live run works</a></p>`);
  const when = $("#when", box);
  const rest = () => render(when, html`<span class="when">${HINT}</span>${keys("", "", "")}`);
  rest();
  recent = new Hydrograph($("#recent-chart", box), false, (d) =>
    render(when, html`<span class="when">${d.date}</span>${keys(depth(d.observed), depth(d.simulated), depth(d.rain))}`));
  recent.show(flows, "recent", false);
}

const parameters = (m: Meta, c: Catchment, x: Member) => html`<h3>${MODEL_NAMES[x]}</h3>
  <table class="params"><tbody>${Object.entries(c.params![x]).map(([k, v]) => html`<tr>
    <th scope="row">${PARAMETERS[k] ?? k}</th><td class="num">${v}</td>
    <td><span class="range"><i style="left:${position(k, v, m.ranges[x][k]).toFixed(1)}%"></i></span></td>
    <td>${c.at_limit![x].includes(k) ? "at limit" : ""}</td></tr>`)}</tbody></table>`;

export async function showCatchment(panel: HTMLElement, m: Meta, c: Catchment, model: Model, period: Period,
  live: Live | null | undefined): Promise<void> {
  closeCatchment();
  const facts = [["Area", whole(c.area, " km²")], ["Mean height", whole(c.elev, " m")], ["Rainfall", whole(c.rain, " mm a year")],
    ["Baseflow index (UKCEH)", c.bfi?.toFixed(2) ?? "–"], ["Urban", whole(c.urban, "%")], ["Reservoirs", whole(c.reservoirs, "")]];
  const head = html`<a class="back" href="#map">All catchments</a>
    <h1>${c.name}</h1>
    <p class="note">Gauge ${c.id}. ${c.natural ? "Near-natural: in the UK Benchmark Network, where people alter flow little." : "Not in the UK Benchmark Network of near-natural catchments, so abstractions, discharges or reservoirs may affect its flow."}</p>
    <dl class="facts">${facts.map(([k, v]) => html`<div><dt>${k}</dt><dd>${v}</dd></div>`)}</dl>`;
  if (!c.scores) {
    render(panel, html`${head}<p>The models were not fitted here. The gauge has flow on fewer than 80% of days in the training period, 1988 to 1997.</p>`);
    return;
  }

  const [first, last] = m.periods.test.map((d) => Number(d.slice(0, 4)));
  const years = Array.from({ length: last - first + 1 }, (_, i) => first + i);
  const members: Member[] = model === "mean" ? ["hbv", "topmodel"] : [model];
  render(panel, html`${head}
    <h2>Latest flows</h2>
    <div id="recent"></div>

    <h2>Daily flow, ${first} to ${last}</h2>
    <div class="row">
      <div><label for="model3">Model</label><select id="model3" data-model>${MODELS.map((x) => html`<option value="${x}">${MODEL_NAMES[x]}</option>`)}</select></div>
      <div class="stepper">
        <button type="button" id="before" aria-label="Year before">‹</button>
        <label class="hide" for="year">Year</label>
        <select id="year"><option value="">All years</option>${years.map((y) => html`<option>${y}</option>`)}</select>
        <button type="button" id="after" aria-label="Year after">›</button>
      </div>
      <label class="check"><input type="checkbox" id="log"> Log scale</label>
    </div>
    <p class="readout" id="day" aria-live="off"></p>
    <div id="hydrograph" class="chart" tabindex="0" role="img" aria-label="Rain and daily flow in mm a day. ${ARROWS}"></div>
    <p class="note">Rain hangs from the top. All values are in mm a day over the catchment.</p>

    <h2>Scorecard, ${PERIOD_NAMES[period].replace(/^\w/, (x) => x.toLowerCase())}</h2>
    ${catchmentCard(c, m.catchments, model, period)}
    <p class="note"><span class="rank">On each strip, right is a perfect match. The dot is this catchment, the bar is the middle half of all catchments and the line is their median. </span>The models were fitted on the training years only, so judge them by the test years, 1998 to 2008. A dash means there is too little observed flow to score. <a href="#methods">What each measure means</a></p>

    <h2>How often each flow is exceeded</h2>
    <p class="readout" id="share"></p>
    <div id="curve" class="chart" role="img" aria-label="Flow duration curve for observed and simulated flow, 1998 to 2008"></div>
    <p class="note">Share of days in 1998 to 2008 with at least this flow, in mm a day on a log scale.</p>

    <details><summary>Calibrated parameters</summary>
      <p class="note">The dot shows where each value sits in the range allowed. Values marked “at limit” may be poorly determined.</p>
      ${members.map((x) => parameters(m, c, x))}
    </details>`);

  $<HTMLSelectElement>("#model3", panel).value = model;
  showRecent(panel, c, live);

  const select = $<HTMLSelectElement>("#year", panel), check = $<HTMLInputElement>("#log", panel);
  const day = $("#day", panel), share = $("#share", panel), box = $("#hydrograph", panel);
  const rest = () => {
    render(day, html`<span class="when">${HINT}</span>${keys("", "", "")}`);
    render(share, html`<span class="when">Touch or point at the chart to read a flow</span>${keys("", "")}`);
  };
  rest();

  let flows: Flows;
  try {
    box.classList.add("busy");
    flows = await loadFlows(m, c, model);
  } catch {
    if (!box.isConnected) return;
    render(box, html`<p>The daily flows did not load. <button type="button">Try again</button></p>`);
    $("button", box).onclick = () => showCatchment(panel, m, c, model, period, live);
    return;
  } finally {
    box.classList.remove("busy");
  }
  if (!box.isConnected) return; // another catchment was opened meanwhile

  hydrograph = new Hydrograph(box, log, (d) =>
    render(day, html`<span class="when">${d.date}</span>${keys(depth(d.observed), depth(d.simulated), depth(d.rain))}`));
  curve = new DurationCurve($("#curve", panel));
  const draw = () => {
    select.value = year == null ? "" : String(year);
    check.checked = log;
    $<HTMLButtonElement>("#before", panel).disabled = year === first;
    $<HTMLButtonElement>("#after", panel).disabled = year === last;
    hydrograph?.show(flows, year ?? "all", log);
  };
  const redrawPast = () => {
    draw();
    curve?.show(flows, (p, o, s) =>
      render(share, html`<span class="when">${p}% of days</span>${keys(depth(o), depth(s))}`));
    rest();
  };
  redraw = () => { redrawPast(); showRecent(panel, c, drawn); };
  redrawPast();
  select.onchange = () => { year = select.value ? Number(select.value) : null; draw(); };
  check.onchange = () => { log = check.checked; draw(); };
  $("#before", panel).onclick = () => { year = year == null ? last : year - 1; draw(); };
  $("#after", panel).onclick = () => { year = year == null ? first : year + 1; draw(); };
}
