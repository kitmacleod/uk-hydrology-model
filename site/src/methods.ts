import page from "../../docs/methods.md";
import { html, trusted } from "./dom";
import { GROUPS, MEASURES } from "./measures";

// The text is the project's own docs/methods.md. Only what belongs to the website is added here.
const MARK = "<!-- site: measures -->";
const [before, after] = page.split(MARK);
if (after == null) throw new Error(`docs/methods.md has no "${MARK}" line`);

export const methods = html`<div class="prose">
  ${trusted(before)}
  <h2 id="measures">Measures</h2>
  ${GROUPS.map((g) => html`<h3>${g}</h3><dl>${MEASURES.filter((m) => m.group === g).map((m) => html`<dt>${m.name}</dt><dd>${m.explain}</dd>`)}</dl>`)}
  ${trusted(after)}
  <p>Catchment boundaries are simplified for display. Coastline from Natural Earth. Map drawn with MapLibre, charts with uPlot.</p>
</div>`;
