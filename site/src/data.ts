export const PERIODS = ["test", "validation", "train"] as const;
export type Period = (typeof PERIODS)[number];

/** What the scores and simulated flows can come from. */
export const MODELS = ["hbv", "topmodel", "mean"] as const;
export type Model = (typeof MODELS)[number];
export type Member = Exclude<Model, "mean">;

export interface Catchment {
  id: string;
  name: string;
  lat: number;
  lon: number;
  area: number;
  elev: number | null;
  rain: number | null;
  bfi: number | null;
  urban: number | null;
  reservoirs: number | null;
  /** In the UK Benchmark Network: flow is close to natural. */
  natural: boolean;
  /** The rest is absent where the model was not fitted. */
  shard?: number;
  scores?: Record<Model, Record<Period, (number | null)[]>>;
  params?: Record<Member, Record<string, number>>;
  at_limit?: Record<Member, string[]>;
  /** Mean simulated flow of HBV, 1998 to 2008, in mm/day. */
  usual?: number;
}

export interface Meta {
  /** Of the code that made the data. */
  version: string;
  start: string;
  days: number;
  /** The series in each folder of flow files, in order. */
  series: Record<string, string[]>;
  lowest: number;
  ratio: number;
  missing: number;
  scores: string[];
  periods: Record<Period, [string, string]>;
  ranges: Record<Member, Record<string, [number, number]>>;
  catchments: Catchment[];
}

/** Daily values in mm/day. Null is a day without a measurement. */
export interface Flows {
  days: number[];
  observed: (number | null)[];
  simulated: (number | null)[];
  rain: (number | null)[];
}

export async function loadMeta(): Promise<Meta> {
  const r = await fetch("./data/catchments.json");
  if (!r.ok) throw new Error(`catchments.json: ${r.status}`);
  return r.json();
}

/** Undo the log-scale packing written by `ukhydro.website`. */
export function decode(codes: Uint16Array, m: Pick<Meta, "lowest" | "ratio" | "missing">) {
  return Array.from(codes, (c) =>
    c === m.missing ? null : c === 0 ? 0 : m.lowest * Math.exp((c - 1) * m.ratio));
}

const files = new Map<string, Promise<Record<string, string>>>();

function loadFile(path: string): Promise<Record<string, string>> {
  let p = files.get(path);
  if (!p) {
    p = fetch(`./data/${path}.json`).then((r) => {
      if (!r.ok) throw new Error(`${path}: ${r.status}`);
      return r.json();
    });
    p.catch(() => files.delete(path)); // so that a retry can work
    files.set(path, p);
  }
  return p;
}

async function loadSeries(m: Meta, c: Catchment, folder: string): Promise<Record<string, (number | null)[]>> {
  const bytes = Uint8Array.from(atob((await loadFile(`${folder}/${c.shard}`))[c.id]), (s) => s.charCodeAt(0));
  const all = new Uint16Array(bytes.buffer);
  return Object.fromEntries(m.series[folder].map((name, i) => [name, decode(all.subarray(i * m.days, (i + 1) * m.days), m)]));
}

export async function loadFlows(m: Meta, c: Catchment, model: Model): Promise<Flows> {
  const [{ observed, rain, hbv }, { topmodel }] = await Promise.all([
    loadSeries(m, c, "flows"),
    model === "hbv" ? { topmodel: [] } : loadSeries(m, c, "flows-topmodel")]);
  const t0 = Date.parse(m.start) / 1000;
  return {
    days: Array.from({ length: m.days }, (_, i) => t0 + i * 86400),
    observed, rain,
    simulated: model === "hbv" ? hbv : model === "topmodel" ? topmodel : hbv.map((v, i) => (v! + topmodel[i]!) / 2),
  };
}
