import type { Catchment, Flows } from "./data";
import { median } from "./measures";

/** Written once a day by `ukhydro.live`, and copied in when the site is built. Flows are in mm/day. */
interface File {
  layout: number;
  made_at: string;
  days: string[];
  catchments: Record<string, { simulated: (number | null)[]; rain: (number | null)[]; observed?: (number | null)[] }>;
}

const LAYOUT = 1;
const LATE = 3; // days behind today before the page says so
const ENOUGH = 30; // measured days needed to compare volumes

export class Live {
  readonly days: number[];

  constructor(private file: File) {
    if (file.layout !== LAYOUT || !file.days.length) throw new Error(`live.json: layout ${file.layout}, ${file.days.length} days`);
    this.days = file.days.map((d) => Date.parse(d) / 1000);
  }

  get last(): Date { return new Date(this.days[this.days.length - 1] * 1000); }

  /** A run in the morning covers the day before, so one day behind is normal. */
  isLate(now = Date.now()): boolean { return now - this.last.getTime() > LATE * 86400e3; }

  /** Null where the model does not run. */
  flows(id: string): Flows | null {
    const c = this.file.catchments[id];
    return c ? { days: this.days, simulated: c.simulated, rain: c.rain, observed: c.observed ?? this.days.map(() => null) } : null;
  }

  hasGauge(id: string): boolean { return !!this.file.catchments[id]?.observed?.some((v) => v != null); }

  /** Simulated flow on the last day, as a multiple of the average for 1998 to 2008. */
  level(c: Catchment): number | null {
    const v = this.file.catchments[c.id]?.simulated.at(-1);
    return v == null || !c.usual ? null : v / c.usual;
  }

  /** Simulated against measured volume, in percent, over the days that have a measurement. */
  volumeError(id: string): number | null {
    const c = this.file.catchments[id];
    let simulated = 0, observed = 0, n = 0;
    c?.observed?.forEach((o, i) => {
      const s = c.simulated[i];
      if (o == null || s == null) return;
      simulated += s;
      observed += o;
      n++;
    });
    return n >= ENOUGH && observed > 0 ? 100 * (simulated / observed - 1) : null;
  }

  /** The typical volume error, and how many gauges it comes from. */
  overall(): { error: number; gauges: number } | null {
    const all = Object.keys(this.file.catchments).flatMap((id) => this.volumeError(id) ?? []);
    return all.length ? { error: median(all), gauges: all.length } : null;
  }
}

export async function loadLive(): Promise<Live> {
  const r = await fetch("./data/live.json");
  if (!r.ok) throw new Error(`live.json: ${r.status}`);
  return new Live(await r.json());
}

export const longDate = (d: Date) => d.toLocaleDateString("en-GB", { day: "numeric", month: "long", timeZone: "UTC" });

/** "about right", or how far out and which way. */
export const offBy = (percent: number, low: string, high: string) =>
  Math.abs(percent) < 5 ? "about right" : `${Math.abs(percent).toFixed(0)}% too ${percent < 0 ? low : high}`;
