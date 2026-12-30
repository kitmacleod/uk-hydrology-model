const ESCAPES: Record<string, string> = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };

class Safe {
  constructor(readonly text: string) {}
}

/** Build HTML. Everything put into the template is escaped unless it came from `html` too. */
export function html(parts: TemplateStringsArray, ...values: unknown[]): Safe {
  const show = (v: unknown): string =>
    v instanceof Safe ? v.text : Array.isArray(v) ? v.map(show).join("") : String(v ?? "").replace(/[&<>"']/g, (c) => ESCAPES[c]);
  return new Safe(parts.reduce((out, part, i) => out + show(values[i - 1]) + part));
}

/** HTML from our own files, used as it is. */
export const trusted = (text: string) => new Safe(text);

export function render(el: Element, content: Safe): void {
  el.innerHTML = content.text;
}

export const $ = <T extends HTMLElement = HTMLElement>(selector: string, root: ParentNode = document) =>
  root.querySelector<T>(selector)!;
