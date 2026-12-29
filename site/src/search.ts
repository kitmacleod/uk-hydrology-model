import type { Catchment } from "./data";
import { html, render } from "./dom";

/** Find-as-you-type box over catchment names and gauge numbers. */
export function searchBox(root: HTMLElement, catchments: Catchment[], pick: (id: string) => void): void {
  render(root, html`<label for="search">Find a catchment</label>
    <input id="search" type="search" role="combobox" aria-expanded="false" aria-controls="found" aria-autocomplete="list"
      autocomplete="off" placeholder="River, place or gauge number">
    <ul id="found" role="listbox" aria-label="Matching catchments" hidden></ul>`);
  const input = root.querySelector("input")!, list = root.querySelector("ul")!;
  let hits: Catchment[] = [], at = -1;

  const draw = () => {
    render(list, hits.length
      ? html`${hits.map((c, i) => html`<li role="option" id="found-${i}" data-i="${i}" aria-selected="${i === at}">${c.name} <small>${c.id}</small></li>`)}`
      : html`<li class="none">No catchment matches. Try a river name.</li>`);
    list.hidden = !input.value.trim();
    input.setAttribute("aria-expanded", String(!list.hidden));
    if (at >= 0) input.setAttribute("aria-activedescendant", `found-${at}`);
    else input.removeAttribute("aria-activedescendant");
  };
  const close = () => { list.hidden = true; input.setAttribute("aria-expanded", "false"); };
  const choose = (c?: Catchment) => { if (c) { input.value = ""; close(); input.blur(); pick(c.id); } };

  input.addEventListener("input", () => {
    const words = input.value.toLowerCase().split(/\s+/).filter(Boolean);
    hits = catchments.filter((c) => words.every((w) => `${c.name} ${c.id}`.toLowerCase().includes(w))).slice(0, 7);
    at = hits.length ? 0 : -1;
    draw();
  });
  input.addEventListener("keydown", (e) => {
    if (e.key === "Escape") return close();
    if (e.key === "Enter") return choose(hits[at]);
    if (!hits.length || (e.key !== "ArrowDown" && e.key !== "ArrowUp")) return;
    e.preventDefault();
    at = (at + (e.key === "ArrowDown" ? 1 : hits.length - 1)) % hits.length;
    draw();
  });
  input.addEventListener("blur", close);
  // mousedown comes before blur, so the list is still open.
  list.addEventListener("mousedown", (e) => {
    e.preventDefault();
    const li = (e.target as Element).closest<HTMLElement>("li[data-i]");
    if (li) choose(hits[Number(li.dataset.i)]);
  });
}
