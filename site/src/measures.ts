import type { Catchment, Period } from "./data";

export interface Measure {
  id: string;
  name: string;
  short: string;
  percent: boolean;
  /** Class limits, low to high. There is one more class than there are limits. */
  breaks: number[];
  explain: string;
}

export const MEASURES: Measure[] = [
  { id: "nse", name: "Overall fit (NSE)", short: "NSE", percent: false, breaks: [0.5, 0.6, 0.7, 0.8, 0.9],
    explain: "Nash–Sutcliffe efficiency. 1 is a perfect match; 0 is no better than using the average flow. High flows weigh most." },
  { id: "kge", name: "Overall fit (KGE)", short: "KGE", percent: false, breaks: [0.5, 0.6, 0.7, 0.8, 0.9],
    explain: "Kling–Gupta efficiency. Combines timing, variability and total volume. 1 is a perfect match." },
  { id: "pbias", name: "Total flow error", short: "Total flow", percent: true, breaks: [-20, -10, -5, 5, 10, 20],
    explain: "Simulated minus observed total flow, as a share of observed." },
  { id: "peak_error", name: "Yearly peak error", short: "Yearly peak", percent: true, breaks: [-40, -25, -10, 10, 25, 40],
    explain: "Typical error in the largest daily flow of each water year." },
  { id: "low_flow_bias", name: "Low flow error", short: "Low flow", percent: true, breaks: [-50, -25, -10, 10, 25, 50],
    explain: "Error on the driest tenth of days." },
];

export const PERIOD_NAMES: Record<Period, string> = {
  test: "Test 1998–2008", validation: "Validation 1975–1980", train: "Training 1988–1997",
};

export function valueOf(c: Catchment, m: Measure, p: Period): number | null {
  return c.scores?.[p][MEASURES.indexOf(m)] ?? null;
}

export function classOf(v: number, breaks: number[]): number {
  return breaks.filter((b) => v >= b).length;
}

const minus = (s: string) => s.replace("-", "−");

export function format(v: number | null | undefined, m: Measure): string {
  if (v == null) return "–";
  if (!m.percent) return minus(v.toFixed(2));
  const r = Math.round(v);
  return minus(`${r > 0 ? "+" : ""}${r === 0 ? 0 : r}%`);
}

export function className(i: number, m: Measure): string {
  const f = (v: number) => (m.percent ? minus(`${v > 0 ? "+" : ""}${v}%`) : v.toFixed(1));
  if (i === 0) return `Below ${f(m.breaks[0])}`;
  if (i === m.breaks.length) return `${f(m.breaks[i - 1])} or more`;
  return `${f(m.breaks[i - 1])} to ${f(m.breaks[i])}`;
}

export function median(values: number[]): number {
  const s = [...values].sort((a, b) => a - b);
  const h = s.length >> 1;
  return s.length % 2 ? s[h] : (s[h - 1] + s[h]) / 2;
}

/** Larger is worse, whichever measure is shown. */
export function badness(v: number, m: Measure): number {
  return m.percent ? Math.abs(v) : -v;
}

/** Flow exceeded on each of the given percentages of days. */
export function durationCurve(flow: (number | null)[], percents: number[]): number[] {
  const s = flow.filter((v): v is number => v != null).sort((a, b) => b - a);
  return percents.map((p) => {
    const at = (p / 100) * (s.length - 1);
    const i = Math.floor(at);
    return s[i] + (at - i) * ((s[i + 1] ?? s[i]) - s[i]);
  });
}
