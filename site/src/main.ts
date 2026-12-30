import "@fontsource-variable/atkinson-hyperlegible-next/wght.css";
import "./styles.css";
import type { Catchment, Meta, Period } from "./data";
import { PERIODS, loadMeta } from "./data";
import { closeCatchment, showCatchment } from "./catchment";
import { $, html, render } from "./dom";
import type { CatchmentMap } from "./map";
import { GROUPS, MEASURES, PERIOD_NAMES, badness, className, classOf, format, median, setColumns, valueOf } from "./measures";
import { methods } from "./methods";
import { modelCard, values } from "./scorecard";
import { searchBox } from "./search";
import { onThemeChange, ramp } from "./theme";

const VIEWS = ["map", "catchments", "methods"];

let meta: Meta;
let map: CatchmentMap | null = null;
let byId: Map<string, Catchment>;
let measure = MEASURES[0];
let period: Period = "test";
let only: number | null = null;
let selected: Catchment | null = null;
let words = "";
let sort = { by: "name", down: false };

type Which = "all" | "natural" | "other";
let which: Which = "all";
const shown = () => meta.catchments.filter((c) => which === "all" || c.natural === (which === "natural"));

const scored = () => shown().flatMap((c) => {
  const v = valueOf(c, measure, period);
  return v == null ? [] : [{ c, v }];
});

function drawMap(): void {
  const classes = new Map(scored().map(({ c, v }) => [c.id, classOf(v, measure.breaks)]));
  map?.show({ steps: ramp(measure), classes, only, selected: selected?.id ?? null });
}

/** What the medians say about peaks, volume and low flows, in one sentence. */
function headline(cs: Catchment[]): string {
  const mid = (id: string) => median(values(cs, MEASURES.find((m) => m.id === id)!, period));
  const say = (what: string, v: number) =>
    Math.abs(v) < 5 ? `${what} about right` : `${what} ${Math.abs(v).toFixed(0)}% too ${v < 0 ? "low" : "high"}`;
  return `In a typical catchment, ${say("total flow is", mid("pbias"))}, ${say("yearly peaks", mid("peak_error"))} and ${say("the driest days", mid("low_flow_bias"))}`;
}

const WHICH: Record<Which, string> = { all: "All catchments", natural: "Near-natural", other: "Other" };

function drawOverview(): void {
  const all = scored();
  const counts = Array<number>(measure.breaks.length + 1).fill(0);
  for (const { v } of all) counts[classOf(v, measure.breaks)]++;
  const most = Math.max(...counts), steps = ramp(measure);
  const worst = all.filter(({ v }) => only == null || classOf(v, measure.breaks) === only)
    .sort((a, b) => badness(b.v, measure) - badness(a.v, measure)).slice(0, 6);
  render($("#panel"), html`
    <h1>${headline(shown())}</h1>
    <p>Daily river flow from an HBV model, checked against ${values(shown(), MEASURES[0], period).length} gauges for ${PERIOD_NAMES[period].replace(/^\w+ /, "")}${
      period === "train" ? ", the years it was fitted on" : period === "validation" ? ", the years used to choose between fits" : ", years it was never fitted on"}.</p>
    <h2>Scorecard</h2>
    <p class="note">No single measure shows how a model behaves. Choose one to colour the map.</p>
    ${modelCard(meta.catchments, period, measure)}
    <p class="note">Near-natural catchments are the ${meta.catchments.filter((c) => c.natural && c.scores).length} modelled ones in the UK Benchmark Network, where people alter flow little. The rest may be affected by abstractions, discharges or reservoirs, which the model does not represent.</p>
    <h2>${measure.name}${which === "all" ? "" : `, ${WHICH[which].toLowerCase()} catchments`}</h2>
    <p class="note">${measure.explain}</p>
    <div class="classes" role="group" aria-label="Catchments in each class. Choose one to show it alone on the map.">
      ${counts.map((n, i) => html`<button type="button" data-class="${i}" aria-pressed="${only === i}">
        <span>${className(i, measure)}</span>
        <span class="track">${n ? html`<i style="width:${(100 * n / most).toFixed(1)}%;background:${steps[i]}"></i>` : ""}</span>
        <span class="num">${n}</span></button>`).reverse()}
    </div>
    <p class="note">${only == null ? "Choose a class to show it alone on the map." : html`Showing one class. <button type="button" class="link" id="all">Show all</button>`}</p>
    <h2>${only == null ? "Furthest from observed" : "Furthest from observed in this class"}</h2>
    <ol class="worst">${worst.map(({ c, v }) => html`<li><a href="#g${c.id}">${c.name}</a><span class="num">${format(v, measure)}</span></li>`)}</ol>`);
}

function drawTable(): void {
  const list = shown().filter((c) => `${c.name} ${c.id}`.toLowerCase().includes(words.toLowerCase()));
  const by = MEASURES.find((m) => m.id === sort.by);
  const key = (c: Catchment): string | number | null => (by ? valueOf(c, by, period) : sort.by === "area" ? c.area : c.name);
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
      ${MEASURES.map((m) => html`<td class="num">${format(valueOf(c, m, period), m)}</td>`)}</tr>`)}</tbody></table>`);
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

function setMeasure(id: string): void {
  measure = MEASURES.find((m) => m.id === id)!;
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
  if (!selected) drawOverview();
}

function buildControls(): void {
  render($("#controls"), html`<div id="find"></div>
    <div><label for="measure">Colour by</label><select id="measure">${GROUPS.map((g) => html`<optgroup label="${g}">${
      MEASURES.filter((m) => m.group === g).map((m) => html`<option value="${m.id}">${m.name}</option>`)}</optgroup>`)}</select></div>
    <div><label for="period">Years</label><select id="period" data-period>${periodOptions()}</select></div>
    <div><label for="which">Catchments</label><select id="which" data-which>${whichOptions()}</select></div>`);
  searchBox($("#find"), meta.catchments, (id) => { location.hash = `g${id}`; });
  $<HTMLSelectElement>("#measure").onchange = (e) => setMeasure((e.target as HTMLSelectElement).value);

  render($("#view-catchments"), html`<h1>All catchments</h1>
    <div class="row"><div><label for="words">Filter by name or gauge number</label><input id="words" type="search" autocomplete="off"></div>
    <div><label for="period2">Years</label><select id="period2" data-period>${periodOptions()}</select></div>
    <div><label for="which2">Catchments</label><select id="which2" data-which>${whichOptions()}</select></div></div>
    <p class="note" id="count" aria-live="polite"></p><div class="scroll" id="rows"></div>`);
  $<HTMLInputElement>("#words").oninput = (e) => { words = (e.target as HTMLInputElement).value.trim(); drawTable(); };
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
      setMeasure(id);
      $(`[data-measure=${id}]`).focus({ preventScroll: true });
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
    void showCatchment(panel, meta, c);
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
        const v = valueOf(c, measure, period);
        render(tip, html`<b>${v == null ? "Not scored" : format(v, measure)}</b> ${c.name}`);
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
