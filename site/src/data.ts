export const PERIODS = ["test", "validation", "train"] as const;
export type Period = (typeof PERIODS)[number];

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
  scores?: Record<Period, (number | null)[]>;
  params?: Record<string, number>;
  at_limit?: string[];
}

export interface Meta {
  /** Of the code that made the data. */
  version: string;
  start: string;
  days: number;
  series: string[];
  lowest: number;
  ratio: number;
  missing: number;
  scores: string[];
  periods: Record<Period, [string, string]>;
  ranges: Record<string, [number, number]>;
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

const shards = new Map<number, Promise<Record<string, string>>>();

function loadShard(n: number): Promise<Record<string, string>> {
  let p = shards.get(n);
  if (!p) {
    p = fetch(`./data/flows/${n}.json`).then((r) => {
      if (!r.ok) throw new Error(`flows ${n}: ${r.status}`);
      return r.json();
    });
    p.catch(() => shards.delete(n)); // so that a retry can work
    shards.set(n, p);
  }
  return p;
}

export async function loadFlows(m: Meta, c: Catchment): Promise<Flows> {
  const bytes = Uint8Array.from(atob((await loadShard(c.shard!))[c.id]), (s) => s.charCodeAt(0));
  const all = new Uint16Array(bytes.buffer);
  const get = (name: string) => {
    const at = m.series.indexOf(name) * m.days;
    return decode(all.subarray(at, at + m.days), m);
  };
  const t0 = Date.parse(m.start) / 1000;
  return {
    days: Array.from({ length: m.days }, (_, i) => t0 + i * 86400),
    observed: get("observed"),
    simulated: get("simulated"),
    rain: get("rain"),
  };
}
