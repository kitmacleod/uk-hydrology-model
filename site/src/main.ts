import "@fontsource-variable/atkinson-hyperlegible-next/wght.css";
import "./styles.css";
import type { Catchment, Meta, Model, Period } from "./data";
import { MODELS, PERIODS, loadMeta } from "./data";
import { closeCatchment, showCatchment, showRecent } from "./catchment";
import { $, html, render } from "./dom";
import { type Live, loadLive, longDate, offBy } from "./live";
import type { CatchmentMap } from "./map";
import { GROUPS, LATEST, MEASURES, MODEL_NAMES, PERIOD_NAMES, badness, className, classOf, endsOf, format, limit, median, setColumns, valueOf } from "./measures";
import { methods } from "./methods";
import { modelCard, values } from "./scorecard";
import { searchBox } from "./search";
import { onThemeChange, ramp } from "./theme";

const VIEWS = ["map", "catchments", "methods"];

let meta: Meta;
let map: CatchmentMap | null = null;
let byId: Map<string, Catchment>;
let measure = MEASURES[0];
let model: Model = "hbv";
let period: Period = "test";
/** Null while it loads, undefined if it failed. */
let live: Live | null | undefined = null;
let only: number | null = null;
let selected: Catchment | null = null;
let words = "";
let sort = { by: "name", down: false };

type Which = "all" | "natural" | "other";
let which: Which = "all";
const shown = () => meta.catchments.filter((c) => which === "all" || c.natural === (which === "natural"));

/** What the map shows for a catchment. */
const current = (c: Catchment) => (measure === LATEST ? live?.level(c) ?? null : valueOf(c, measure, model, period));

const scored = () => shown().flatMap((c) => {
  const v = current(c);
  return v == null ? [] : [{ c, v }];
});

function drawMap(): void {
  const classes = new Map(scored().map(({ c, v }) => [c.id, classOf(v, measure.breaks)]));
  map?.show({ steps: ramp(measure), classes, only, selected: selected?.id ?? null });
  drawLegend();
}

/** The colour scale beside the map: the panel has one too, but on a phone it is far below the map. */
function drawLegend(): void {
  const steps = ramp(measure), [low, high] = endsOf(measure);
  const legend = $("#legend");
  legend.classList.toggle("open", selected != null);
  render(legend, html`<b>${measure.name}${measure.unit === "days" ? ", days" : measure.unit === "percent" ? ", %" : ""}</b>
    <div class="scale" aria-hidden="true">${steps.map((s, i) => html`<i style="background:${s}">${
      i < measure.breaks.length ? html`<span>${limit(measure.breaks[i], measure).replace("%", "")}</span>` : ""}</i>`)}</div>
    <div class="ends"><span>${low}</span><span>${high}</span></div>
    <span class="hide">Class limits: ${measure.breaks.map((b) => limit(b, measure)).join(", ")}.</span>`);
}

/** What the medians say about peaks, volume and low flows, in one sentence. */
function headline(cs: Catchment[]): string {
  const mid = (id: string) => median(values(cs, MEASURES.find((m) => m.id === id)!, model, period));
  const say = (what: string, v: number) => `${what} ${offBy(v, "low", "high")}`;
  return `In a typical catchment, ${say("total flow is", mid("pbias"))}, ${say("yearly peaks", mid("peak_error"))} and ${say("the driest days", mid("low_flow_bias"))}`;
}

const WHICH: Record<Which, string> = { all: "All catchments", natural: "Near-natural", other: "Other" };

const SOURCE: Record<Model, string> = { hbv: "an HBV model", topmodel: "a TOPMODEL-type model", mean: "the average of an HBV and a TOPMODEL-type model" };

/** The top of the panel when the map shows how the models did in past years. */
const pastIntro = () => html`
    <h1>${headline(shown())}</h1>
    <p>Daily river flow from ${SOURCE[model]}, checked against ${values(shown(), MEASURES[0], model, period).length} gauges for ${PERIOD_NAMES[period].replace(/^\w+ /, "")}${
      period === "train" ? ", the years it was fitted on" : period === "validation" ? ", the years used to choose between fits" : ", years it was never fitted on"}.</p>
    ${live ? html`<p>HBV also runs every day on live weather. <button type="button" class="link" data-measure="latest">Show flows for ${longDate(live.last)}</button></p>` : ""}
    <h2>Scorecard${which === "all" ? "" : `, ${WHICH[which].toLowerCase()} catchments`}</h2>
    <p class="note">No single measure shows how a model behaves. Choose a measure to colour the map, or a model to look at.</p>
    ${modelCard(shown(), model, period, measure)}
    <p class="note">To compare near-natural catchments with the rest, use the Catchments list. Near-natural means one of the ${meta.catchments.filter((c) => c.natural && c.scores).length} modelled catchments in the UK Benchmark Network, where people alter flow little. The rest may be affected by abstractions, discharges or reservoirs, which the models do not represent.</p>
    <h2>${measure.name}, ${MODEL_NAMES[model] === "Average of both" ? "average of both models" : MODEL_NAMES[model]}</h2>
    <p class="note">${measure.explain}</p>`;

/** The same when the map shows the live run. */
function liveIntro(l: Live) {
  const typical = median(scored().map(({ v }) => v)), off = l.overall();
  return html`
    <h1>On ${longDate(l.last)}, the typical river was at ${format(typical, LATEST).replace("×", " times")} its average flow</h1>
    <p>Simulated each day by the HBV model from Met Office forecast weather. Choose a catchment to see its last weeks beside its gauge.</p>
    ${l.isLate() ? html`<p><b>The daily run is behind.</b> These flows are older than they should be.</p>` : ""}
    <p class="warn"><b>These flows are approximate.</b> ${off ? `Since ${longDate(new Date(l.days[0] * 1000))}, simulated volume is typically ${offBy(off.error, "low", "high")}, compared with provisional readings from ${off.gauges} gauges. ` : ""}Do not use them to judge flood risk: see <a href="https://www.gov.uk/check-flooding">official flood warnings</a>.</p>
    <p><button type="button" class="link" data-measure="kge">Show how the models did in past years</button></p>
    <h2>${measure.name}${which === "all" ? "" : `, ${WHICH[which].toLowerCase()} catchments`}</h2>
    <p class="note">${measure.explain}</p>`;
}

function drawOverview(): void {
  const all = scored();
  const counts = Array<number>(measure.breaks.length + 1).fill(0);
  for (const { v } of all) counts[classOf(v, measure.breaks)]++;
  const most = Math.max(...counts), steps = ramp(measure);
  const far = measure === LATEST ? (v: number) => v : (v: number) => badness(v, measure);
  const worst = all.filter(({ v }) => only == null || classOf(v, measure.breaks) === only)
    .sort((a, b) => far(b.v) - far(a.v)).slice(0, 6);
  render($("#panel"), html`
    ${measure === LATEST && live ? liveIntro(live) : pastIntro()}
    <div class="classes" role="group" aria-label="Catchments in each class. Choose one to show it alone on the map.">
      ${counts.map((n, i) => html`<button type="button" data-class="${i}" aria-pressed="${only === i}">
        <span>${className(i, measure)}</span>
        <span class="track">${n ? html`<i style="width:${(100 * n / most).toFixed(1)}%;background:${steps[i]}"></i>` : ""}</span>
        <span class="num">${n}</span></button>`).reverse()}
    </div>
    <p class="note">${only == null ? "Choose a class to show it alone on the map." : html`Showing one class. <button type="button" class="link" id="all">Show all</button>`}</p>
    <h2>${measure === LATEST ? "Highest against average" : "Furthest from observed"}${only == null ? "" : " in this class"}</h2>
    <ol class="worst">${worst.map(({ c, v }) => html`<li><a href="#g${c.id}">${c.name}</a><span class="num">${format(v, measure)}</span></li>`)}</ol>`);
}

function drawTable(): void {
  const list = shown().filter((c) => `${c.name} ${c.id}`.toLowerCase().includes(words.toLowerCase()));
  const by = MEASURES.find((m) => m.id === sort.by);
  const key = (c: Catchment): string | number | null => (by ? valueOf(c, by, model, period) : sort.by === "area" ? c.area : c.name);
  list.sort((a, b) => {
    const x = key(a), y = key(b);
    if (x == null || y == null) return x == null ? (y == null ? 0 : 1) : -1; // blanks last
    const d = typeof x === "string" ? x.localeCompare(y as string) : x - (y as number);
    return sort.down ? -d : d;
  });
  const head = (id: string, label: string, num = true) => html`<th scope="col" class="${num ? "num" : ""}"
    aria-sort="${sort.by === id ? (sort.down ? "descending" : "ascending") : "none"}"><button type="button" data-sort="${id}">${label}</button></th>`;
  render($("#rows"), html`<table>
    <thead><tr>${head("name", "Catchment", false)}${head("area", "Area, km²")}${MEASURES.map((m) => head(m.id, m.short))}</tr></thead>
    <tbody>${list.map((c) => html`<tr><th scope="row"><a href="#g${c.id}">${c.name}</a> <small>${c.id}</small></th>
      <td class="num">${Math.round(c.area).toLocaleString("en-GB")}</td>
      ${MEASURES.map((m) => html`<td class="num">${format(valueOf(c, m, model, period), m)}</td>`)}</tr>`)}</tbody></table>`);
  $("#count").textContent = list.length ? `${list.length} catchments` : "No catchment matches. Try a river name or gauge number.";
}

const periodOptions = () => PERIODS.map((p) => html`<option value="${p}">${PERIOD_NAMES[p]}</option>`);

function setWhich(w: Which): void {
  which = w;
  document.querySelectorAll<HTMLSelectElement>("select[data-which]").forEach((s) => { s.value = w; });
  only = null;
  drawMap();
  drawTable();
  if (!selected) drawOverview();
}

const whichOptions = () => Object.entries(WHICH).map(([k, v]) => html`<option value="${k}">${v}</option>`);

const modelOptions = () => MODELS.map((x) => html`<option value="${x}">${MODEL_NAMES[x]}</option>`);

/** Draw the open catchment again without losing the reader's place. */
async function redrawCatchment(): Promise<void> {
  if (!selected) return;
  const panel = $("#panel"), at = panel.scrollTop, y = scrollY;
  const done = showCatchment(panel, meta, selected, model, period, live);
  const back = () => { panel.scrollTop = at; scrollTo(0, y); };
  back();
  await done;
  back();
}

function setModel(x: Model): void {
  model = x;
  document.querySelectorAll<HTMLSelectElement>("select[data-model]").forEach((s) => { s.value = x; });
  only = null;
  drawMap();
  drawTable();
  if (selected) void redrawCatchment();
  else drawOverview();
}

function setMeasure(id: string): void {
  measure = id === LATEST.id ? LATEST : MEASURES.find((m) => m.id === id)!;
  // The live run has one model and one day.
  for (const s of ["#model", "#period"]) $<HTMLSelectElement>(s).disabled = measure === LATEST;
  $<HTMLSelectElement>("#measure").value = id;
  only = null;
  drawMap();
  if (!selected) drawOverview();
}

function setPeriod(p: Period): void {
  period = p;
  document.querySelectorAll<HTMLSelectElement>("select[data-period]").forEach((s) => { s.value = p; });
  only = null;
  drawMap();
  drawTable();
  if (selected) void redrawCatchment();
  else drawOverview();
}

function buildControls(): void {
  render($("#controls"), html`<div id="find"></div>
    <div><label for="measure">Colour by</label><select id="measure"><optgroup label="Live"><option value="latest" disabled>${LATEST.name}</option></optgroup>${GROUPS.map((g) => html`<optgroup label="${g}">${
      MEASURES.filter((m) => m.group === g).map((m) => html`<option value="${m.id}">${m.name}</option>`)}</optgroup>`)}</select></div>
    <div><label for="model">Model</label><select id="model" data-model>${modelOptions()}</select></div>
    <div><label for="period">Years</label><select id="period" data-period>${periodOptions()}</select></div>
    <div><label for="which">Catchments</label><select id="which" data-which>${whichOptions()}</select></div>`);
  searchBox($("#find"), meta.catchments, (id) => { location.hash = `g${id}`; });
  $<HTMLSelectElement>("#measure").onchange = (e) => setMeasure((e.target as HTMLSelectElement).value);

  render($("#view-catchments"), html`<h1>All catchments</h1>
    <div class="row"><div><label for="words">Filter by name or gauge number</label><input id="words" type="search" autocomplete="off"></div>
    <div><label for="model2">Model</label><select id="model2" data-model>${modelOptions()}</select></div>
    <div><label for="period2">Years</label><select id="period2" data-period>${periodOptions()}</select></div>
    <div><label for="which2">Catchments</label><select id="which2" data-which>${whichOptions()}</select></div></div>
    <p class="note" id="count" aria-live="polite"></p><div class="scroll" id="rows"></div>`);
  $<HTMLInputElement>("#words").oninput = (e) => { words = (e.target as HTMLInputElement).value.trim(); drawTable(); };
  $<HTMLSelectElement>("#measure").value = measure.id;
  // Also the list inside a catchment's panel, which is drawn later.
  addEventListener("change", (e) => {
    const el = e.target as HTMLSelectElement;
    if (!el.matches("select[data-model]")) return;
    const id = el.id;
    setModel(el.value as Model);
    $(`#${id}`).focus({ preventScroll: true });
  });
  $("#rows").addEventListener("click", (e) => {
    const id = (e.target as Element).closest<HTMLElement>("[data-sort]")?.dataset.sort;
    if (!id) return;
    // Numbers start with the largest, names with A.
    sort = { by: id, down: sort.by === id ? !sort.down : id !== "name" };
    drawTable();
    $(`[data-sort=${id}]`).focus();
  });
  document.querySelectorAll<HTMLSelectElement>("select[data-period]").forEach((s) => {
    s.onchange = () => setPeriod(s.value as Period);
  });
  document.querySelectorAll<HTMLSelectElement>("select[data-which]").forEach((s) => {
    s.onchange = () => setWhich(s.value as Which);
  });

  $("#panel").addEventListener("click", (e) => {
    const el = e.target as Element;
    const id = el.closest<HTMLElement>("[data-measure]")?.dataset.measure;
    if (id) {
      const to = measure === LATEST || id === LATEST.id;
      setMeasure(id);
      if (to) $("#panel").scrollTop = 0;
      document.querySelector<HTMLElement>(`#panel [data-measure=${id}]`)?.focus({ preventScroll: true });
      return;
    }
    const x = el.closest<HTMLElement>("[data-pick]")?.dataset.pick;
    if (x) {
      setModel(x as Model);
      $(`[data-pick=${x}]`).focus({ preventScroll: true });
      return;
    }
    const k = el.closest<HTMLElement>("[data-class]")?.dataset.class;
    if (k == null && el.id !== "all") return;
    only = k == null || only === Number(k) ? null : Number(k);
    drawMap();
    drawOverview();
    if (k != null) $(`[data-class="${k}"]`).focus();
  });
}

function route(): void {
  const hash = location.hash.slice(1);
  const c = hash.startsWith("g") ? byId.get(hash.slice(1)) : undefined;
  const view = c ? "map" : VIEWS.includes(hash) ? hash : "map";
  for (const v of VIEWS) {
    $(`#view-${v}`).hidden = v !== view;
    const link = $(`nav [data-view=${v}]`);
    if (v === view) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  }
  document.body.dataset.view = view;
  document.title = c ? `${c.name} – UK hydrology model` : "UK hydrology model";
  if (view !== "map") { scrollTo(0, 0); return; }

  const before = selected;
  selected = c ?? null;
  map?.resize();
  drawMap();
  const panel = $("#panel");
  if (c) {
    void showCatchment(panel, meta, c, model, period, live);
    map?.goTo(c.id);
  } else {
    closeCatchment();
    drawOverview();
    if (before) map?.whole();
  }
  panel.scrollTop = 0;
  if (before !== selected) scrollTo(0, 0);
}

async function start(): Promise<void> {
  render($("#view-methods"), methods);
  const shapes = Promise.all([import("./map"), ...["catchment-shapes", "land"].map((n) => fetch(`./data/${n}.json`).then((r) => r.json()))]);
  shapes.catch(() => {}); // handled below, after the results are up
  try {
    meta = await loadMeta();
    setColumns(meta.scores);
    $("#version").textContent = ` Results from version ${meta.version} of the model code.`;
  } catch {
    render($("#panel"), html`<h1>The results did not load</h1><p>Check your connection, then <a href="">reload the page</a>.</p>`);
    return;
  }
  byId = new Map(meta.catchments.map((c) => [c.id, c]));
  buildControls();
  drawTable();
  route();
  addEventListener("hashchange", route);
  void loadLive().then((l) => {
    live = l;
    $<HTMLOptionElement>("#measure option[value=latest]").disabled = false;
  }, (e) => {
    live = undefined;
    console.warn(e);
  }).then(() => {
    if (selected) showRecent($("#panel"), selected, live);
    else if (live && document.body.dataset.view === "map") drawOverview();
  });
  onThemeChange(() => { drawMap(); if (!selected) drawOverview(); });

  const tip = $("#tip");
  try {
    const [{ CatchmentMap }, catchments, land] = await shapes;
    map = new CatchmentMap($("#map"), catchments, land, meta.catchments, {
      pick: (id) => { location.hash = `g${id}`; },
      hover: (id, x, y) => {
        const c = id ? byId.get(id) : undefined;
        tip.hidden = !c;
        if (!c) return;
        const v = current(c);
        render(tip, html`<b>${v == null ? (measure === LATEST ? "Not simulated" : "Not scored") : format(v, measure)}</b> ${c.name}`);
        const right = x > $("#stage").clientWidth - 240;
        tip.style.transform = `translate(${x + (right ? -12 : 12)}px, ${y + 12}px) ${right ? "translateX(-100%)" : ""}`;
      },
    });
    drawMap();
    if (selected) map.goTo(selected.id);
  } catch (e) {
    console.error(e);
    render($("#map"), html`<p class="failed">The map did not load. You can still use the search box and the <a href="#catchments">table</a>.</p>`);
  }
}

// A plain #link would change the view, so move the focus instead.
$("#skip").onclick = (e) => {
  e.preventDefault();
  const el = document.body.dataset.view === "map" ? $("#panel") : $(`#view-${document.body.dataset.view}`);
  el.tabIndex = -1;
  el.focus();
};

void start();
