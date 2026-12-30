import type { Catchment, Period } from "./data";
import { html } from "./dom";
import { GROUPS, MEASURES, type Measure, badness, betterThan, format, median, quantile, valueOf } from "./measures";

export const values = (cs: Catchment[], m: Measure, p: Period): number[] =>
  cs.flatMap((c) => valueOf(c, m, p) ?? []);

const grouped = (row: (m: Measure) => unknown, columns: number) =>
  GROUPS.map((g) => html`<tbody><tr class="group"><th scope="rowgroup" colspan="${columns}">${g}</th></tr>
    ${MEASURES.filter((m) => m.group === g).map(row)}</tbody>`);

/** Medians for the model as a whole. Choosing a measure colours the map by it. */
export function modelCard(all: Catchment[], p: Period, chosen: Measure) {
  const natural = all.filter((c) => c.natural), other = all.filter((c) => !c.natural);
  return html`<table class="card">
    <thead><tr><th scope="col">Median</th><th scope="col" class="num">All</th><th scope="col" class="num">Near-natural</th><th scope="col" class="num">Other</th></tr></thead>
    ${grouped((m) => html`<tr class="${m === chosen ? "chosen" : ""}">
      <th scope="row"><button type="button" class="link" data-measure="${m.id}" aria-pressed="${m === chosen}">${m.name}</button></th>
      ${[all, natural, other].map((cs) => { const v = values(cs, m, p); return html`<td class="num">${format(v.length ? median(v) : null, m)}</td>`; })}</tr>`, 4)}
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

export function catchmentCard(c: Catchment, all: Catchment[]) {
  return html`<table class="card one">
    <thead><tr><th scope="col">Measure</th><th scope="col" class="num">Test</th><th scope="col">Against the rest</th>
      <th scope="col" class="num wide">Validation</th><th scope="col" class="num wide">Training</th></tr></thead>
    ${grouped((m) => {
      const v = valueOf(c, m, "test"), rest = values(all, m, "test");
      return html`<tr title="${m.explain}"><th scope="row">${m.name}</th><td class="num"><b>${format(v, m)}</b></td>
        <td class="rank">${v == null ? "" : html`${strip(v, rest, m)}<small>better than ${betterThan(v, rest, m)}%</small>`}</td>
        <td class="num wide">${format(valueOf(c, m, "validation"), m)}</td><td class="num wide">${format(valueOf(c, m, "train"), m)}</td></tr>`;
    }, 5)}
  </table>`;
}
