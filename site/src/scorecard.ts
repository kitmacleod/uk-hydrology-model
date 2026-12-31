import { MODELS, type Catchment, type Model, type Period } from "./data";
import { html } from "./dom";
import { GROUPS, MEASURES, MODEL_NAMES, type Measure, badness, betterThan, format, median, quantile, valueOf } from "./measures";

export const values = (cs: Catchment[], m: Measure, model: Model, p: Period): number[] =>
  cs.flatMap((c) => valueOf(c, m, model, p) ?? []);

const grouped = (row: (m: Measure) => unknown, columns: number) =>
  GROUPS.map((g) => html`<tbody><tr class="group"><th scope="rowgroup" colspan="${columns}">${g}</th></tr>
    ${MEASURES.filter((m) => m.group === g).map(row)}</tbody>`);

const HEADS: Record<Model, string> = { ...MODEL_NAMES, mean: "Average" };
/** Choosing a model here is the same as choosing it in the list. */
const heads = (model: Model) => MODELS.map((x) => html`<th scope="col" class="num ${x === model ? "on" : ""}">
  <button type="button" class="link" data-pick="${x}" aria-pressed="${x === model}">${HEADS[x]}</button></th>`);

/** Medians over the catchments given. Choosing a measure colours the map by it. */
export function modelCard(cs: Catchment[], model: Model, p: Period, chosen: Measure) {
  return html`<table class="card">
    <thead><tr><th scope="col">Median</th>${heads(model)}</tr></thead>
    ${grouped((m) => html`<tr class="${m === chosen ? "chosen" : ""}">
      <th scope="row"><button type="button" class="link" data-measure="${m.id}" aria-pressed="${m === chosen}">${m.name}</button></th>
      ${MODELS.map((x) => { const v = values(cs, m, x, p); return html`<td class="num ${x === model ? "on" : ""}">${format(v.length ? median(v) : null, m)}</td>`; })}</tr>`, 4)}
  </table>`;
}

/**
 * Where one catchment stands among the rest. The strip runs from far off on the left to perfect
 * on the right, so that every measure reads the same way.
 */
function strip(v: number, all: number[], m: Measure) {
  const off = all.map((x) => badness(x, m)).sort((a, b) => a - b);
  const worst = quantile(off, 0.95) || 1;
  const x = (d: number) => 100 * (1 - Math.min(d / worst, 1));
  const [a, mid, b] = [0.75, 0.5, 0.25].map((q) => x(quantile(off, q)));
  return html`<span class="strip" aria-hidden="true"><i class="half" style="left:${a.toFixed(1)}%;width:${(b - a).toFixed(1)}%"></i>
    <i class="mid" style="left:${mid.toFixed(1)}%"></i><i class="dot" style="left:${x(badness(v, m)).toFixed(1)}%"></i></span>`;
}

export function catchmentCard(c: Catchment, all: Catchment[], model: Model, p: Period) {
  return html`<table class="card one">
    <thead><tr><th scope="col">Measure</th>${heads(model)}<th scope="col" class="rank">${HEADS[model]} against the rest</th></tr></thead>
    ${grouped((m) => {
      const v = valueOf(c, m, model, p), rest = values(all, m, model, p);
      return html`<tr title="${m.explain}"><th scope="row">${m.name}</th>
        ${MODELS.map((x) => html`<td class="num ${x === model ? "on" : ""}">${format(valueOf(c, m, x, p), m)}</td>`)}
        <td class="rank">${v == null ? "" : html`${strip(v, rest, m)}<small>better than ${betterThan(v, rest, m)}%</small>`}</td></tr>`;
    }, 5)}
  </table>`;
}
