import type { Catchment, Model, Period } from "./data";

export interface Measure {
  id: string;
  name: string;
  short: string;
  group: Group | "Live";
  /** How to write the value: a plain number, a percentage, days, or a multiple. */
  unit: "number" | "percent" | "days" | "times";
  /** The value of a perfect simulation. */
  best: number;
  /** "score" can only fall short of the best value; "error" can miss it either way. */
  kind: "score" | "error";
  /** Class limits, low to high. There is one more class than there are limits. */
  breaks: number[];
  explain: string;
  /** What the lowest and highest classes mean, where endsOf would not say it well. */
  ends?: [string, string];
}

export const GROUPS = ["Overall", "Timing", "Variability", "Volume", "High flows", "Low flows"] as const;
export type Group = (typeof GROUPS)[number];

const FIT = [0.5, 0.6, 0.7, 0.8, 0.9];

/** In the order of the scorecard. */
export const MEASURES: Measure[] = [
  { id: "kge", name: "Overall fit (KGE)", short: "KGE", group: "Overall", unit: "number", best: 1, kind: "score", breaks: FIT,
    explain: "Kling–Gupta efficiency. Combines timing, variability and volume, which are also shown one by one. 1 is a perfect match." },
  { id: "nse", name: "Overall fit (NSE)", short: "NSE", group: "Overall", unit: "number", best: 1, kind: "score", breaks: FIT,
    explain: "Nash–Sutcliffe efficiency. 1 is a perfect match; 0 is no better than using the average flow. High flows weigh most." },
  { id: "kge_r", name: "Day-to-day timing", short: "Timing", group: "Timing", unit: "number", best: 1, kind: "score", breaks: [0.7, 0.8, 0.85, 0.9, 0.95],
    explain: "The timing part of KGE: correlation of observed and simulated daily flow. 1 is a perfect match." },
  { id: "peak_timing", name: "Yearly peak timing", short: "Peak timing", group: "Timing", unit: "days", best: 0, kind: "score", breaks: [0.25, 0.5, 1, 2, 3],
    explain: "Average days, early or late, between the observed peak of each water year and the largest simulated flow within a week of it." },
  { id: "kge_alpha", name: "Variability ratio", short: "Variability", group: "Variability", unit: "number", best: 1, kind: "error", breaks: [0.7, 0.8, 0.9, 1.1, 1.2, 1.3], ends: ["Varies too little", "Varies too much"],
    explain: "The variability part of KGE: standard deviation of simulated flow over observed. Below 1, the simulated river varies too little." },
  { id: "fdc_mid", name: "Flashiness error", short: "Flashiness", group: "Variability", unit: "percent", best: 0, kind: "error", breaks: [-30, -20, -10, 10, 20, 30], ends: ["Too gentle", "Too flashy"],
    explain: "Error in the slope of the flow duration curve between flows exceeded 20% and 70% of the time. Below 0, the simulated river responds too gently." },
  { id: "pbias", name: "Total flow error", short: "Total flow", group: "Volume", unit: "percent", best: 0, kind: "error", breaks: [-20, -10, -5, 5, 10, 20],
    explain: "The volume part of KGE, as a percentage: simulated minus observed total flow, over observed." },
  { id: "peak_error", name: "Yearly peak error", short: "Yearly peak", group: "High flows", unit: "percent", best: 0, kind: "error", breaks: [-40, -25, -10, 10, 25, 40],
    explain: "Median error in the largest daily flow of each water year." },
  { id: "fdc_high", name: "Highest 2% of flows", short: "Highest 2%", group: "High flows", unit: "percent", best: 0, kind: "error", breaks: [-40, -25, -10, 10, 25, 40],
    explain: "Error in the volume of the highest 2% of flows, whichever days they fall on." },
  { id: "log_nse", name: "Low flow fit (log NSE)", short: "Log NSE", group: "Low flows", unit: "number", best: 1, kind: "score", breaks: FIT,
    explain: "Nash–Sutcliffe efficiency of the logarithm of flow, so that low flows count as much as high ones." },
  { id: "low_flow_bias", name: "Driest days error", short: "Driest days", group: "Low flows", unit: "percent", best: 0, kind: "error", breaks: [-50, -25, -10, 10, 25, 50],
    explain: "Error in total flow on the driest tenth of observed days." },
  { id: "fdc_low", name: "Lowest 30% of flows", short: "Lowest 30%", group: "Low flows", unit: "percent", best: 0, kind: "error", breaks: [-50, -25, -10, 10, 25, 50],
    explain: "Error in the volume of the lowest 30% of flows, whichever days they fall on." },
  { id: "bfi_error", name: "Baseflow index error", short: "Baseflow", group: "Low flows", unit: "number", best: 0, kind: "error", breaks: [-0.1, -0.05, -0.02, 0.02, 0.05, 0.1],
    explain: "Simulated minus observed baseflow index, the share of flow that comes from slow, stored water." },
];

/** Not a score: the last day of the live run, against each river's average. Coloured like an error, around 1. */
export const LATEST: Measure = {
  id: "latest", name: "Latest flow", short: "Latest", group: "Live", unit: "times", best: 1, kind: "error", breaks: [0.25, 0.5, 0.8, 1.25, 2, 4], ends: ["Below average", "Above average"],
  explain: "Simulated flow on the latest day, as a multiple of the catchment's average simulated flow in 1998 to 2008.",
};

export const MODEL_NAMES: Record<Model, string> = { hbv: "HBV", topmodel: "TOPMODEL", mean: "Average of both" };

export const PERIOD_NAMES: Record<Period, string> = {
  test: "Test 1998–2008", validation: "Validation 1975–1980", train: "Training 1988–1997",
};

let columns: string[] = [];
/** The order of the scores in catchments.json. */
export function setColumns(names: string[]): void {
  const missing = MEASURES.filter((m) => !names.includes(m.id));
  if (missing.length) throw new Error(`no scores for ${missing.map((m) => m.id)}`);
  columns = names;
}

export function valueOf(c: Catchment, m: Measure, model: Model, p: Period): number | null {
  return c.scores?.[model][p][columns.indexOf(m.id)] ?? null;
}

export function classOf(v: number, breaks: number[]): number {
  return breaks.filter((b) => v >= b).length;
}

const UNITS: Record<Measure["unit"], string> = { number: "", percent: "%", days: " days", times: "×" };

const minus = (s: string) => s.replace("-", "−");

const signed = (m: Measure) => m.kind === "error" && m.best === 0;

export function format(v: number | null | undefined, m: Measure): string {
  if (v == null) return "–";
  const text = m.unit === "percent" ? v.toFixed(0) : m.unit === "days" ? v.toFixed(1) : m.unit === "times" ? v.toFixed(v < 10 ? 1 : 0) : v.toFixed(2);
  const zero = Number(text) === 0;
  const plus = signed(m) && v > 0 && !zero ? "+" : "";
  return minus(plus + (zero ? text.replace("-", "") : text)) + UNITS[m.unit];
}

/** What the two ends of the colour scale mean, low values first. */
export function endsOf(m: Measure): [string, string] {
  if (m.ends) return m.ends;
  if (m.kind === "error") return ["Too low", "Too high"];
  return m.best === 0 ? ["Better", "Worse"] : ["Worse", "Better"];
}

/** A class limit, as short as it can be written. Days carry no unit. */
export function limit(v: number, m: Measure): string {
  return minus(`${signed(m) && v > 0 ? "+" : ""}${v}`) + (m.unit === "days" ? "" : UNITS[m.unit]);
}

export function className(i: number, m: Measure): string {
  const f = (v: number) => limit(v, m);
  const tail = m.unit === "days" ? UNITS.days : "";
  if (i === 0) return `Below ${f(m.breaks[0])}${tail}`;
  if (i === m.breaks.length) return `${f(m.breaks[i - 1])}${tail} or more`;
  return `${f(m.breaks[i - 1])} to ${f(m.breaks[i])}${tail}`;
}

export function median(values: number[]): number {
  const s = [...values].sort((a, b) => a - b);
  const h = s.length >> 1;
  return s.length % 2 ? s[h] : (s[h - 1] + s[h]) / 2;
}

/** Distance from a perfect simulation: larger is worse, whichever measure is shown. */
export const badness = (v: number, m: Measure): number => Math.abs(v - m.best);

export function quantile(sorted: number[], q: number): number {
  const at = q * (sorted.length - 1), i = Math.floor(at);
  return sorted[i] + (at - i) * ((sorted[i + 1] ?? sorted[i]) - sorted[i]);
}

/** Percentage of the other values that are further from perfect than this one. */
export function betterThan(v: number, all: number[], m: Measure): number {
  if (all.length < 2) return 0;
  return Math.round((100 * all.filter((x) => badness(x, m) > badness(v, m)).length) / (all.length - 1));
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
