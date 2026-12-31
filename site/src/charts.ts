import uPlot from "uplot";
import "uplot/dist/uPlot.min.css";
import type { Flows } from "./data";
import { durationCurve } from "./measures";
import { colours } from "./theme";

const FONT = '13px "Atkinson Hyperlegible Next Variable", sans-serif';
const utc = (t: number) => uPlot.tzDate(new Date(t * 1000), "Etc/UTC");
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

const axis = (): uPlot.Axis => {
  const c = colours();
  return { stroke: c.soft, font: FONT, grid: { stroke: c.grid, width: 1 }, ticks: { show: false }, size: 46, gap: 4 };
};

const tidy = (v: number) => (v >= 100 ? v.toFixed(0) : v >= 1 ? String(+v.toFixed(1)) : String(+v.toPrecision(1)));
/** Label only powers of ten. */
const decades = (_: uPlot, ticks: number[]) =>
  ticks.map((v) => (v && Math.abs(Math.log10(v) % 1) < 1e-6 ? tidy(v) : ""));
const positive = (x: (number | null)[]) => x.map((v) => (v ? v : null));

export interface Day { date: string; observed: number | null; simulated: number | null; rain: number | null }

/** Rain above flow, sharing one time axis. `span` is a year, all years, or a few recent months. */
export type Span = number | "all" | "recent";

let made = 0;

export class Hydrograph {
  private plots: uPlot[] = [];
  private watch: ResizeObserver;
  private flows: Flows | null = null;
  private range: [number, number] = [0, 0];
  private key = `hydrograph${made++}`; // so that two charts on a page do not move together

  constructor(private el: HTMLElement, private log: boolean, private onDay: (d: Day) => void) {
    this.watch = new ResizeObserver(() => {
      const width = el.clientWidth;
      if (width) for (const p of this.plots) p.setSize({ width, height: p.height });
    });
    this.watch.observe(el);
    // uPlot follows a mouse only. This adds touch and the arrow keys.
    const touch = (e: TouchEvent) => {
      const u = this.plots[1];
      if (u) u.setCursor({ left: e.touches[0].clientX - u.over.getBoundingClientRect().left, top: 10 });
    };
    el.addEventListener("touchstart", touch, { passive: true });
    el.addEventListener("touchmove", touch, { passive: true });
    el.addEventListener("keydown", (e) => {
      const move = { ArrowLeft: -1, ArrowRight: 1, PageDown: -30, PageUp: 30 }[e.key];
      const u = this.plots[1];
      if (!move || !u || !this.flows) return;
      e.preventDefault();
      const [a, b] = this.range;
      const at = Math.min(b, Math.max(a, (u.cursor.idx ?? a) + move));
      u.setCursor({ left: u.valToPos(this.flows.days[at], "x"), top: 10 });
    });
  }

  show(flows: Flows, span: Span, log = this.log): void {
    this.flows = flows;
    this.log = log;
    this.clear();
    const c = colours();
    const inYear = (t: number) => typeof span !== "number" || utc(t).getFullYear() === span;
    const a = flows.days.findIndex(inYear);
    const b = flows.days.findLastIndex(inYear);
    this.range = [a, b];
    const cut = (x: (number | null)[]) => x.slice(a, b + 1);
    const days = flows.days.slice(a, b + 1);
    const x: uPlot.Scale = { time: true, range: () => [days[0], days[days.length - 1]] };
    const base = { width: this.el.clientWidth, tzDate: utc, legend: { show: false }, padding: [8, 8, 0, 0] as uPlot.Padding };
    const cursor: uPlot.Cursor = { sync: { key: this.key, scales: ["x", null] }, y: false, drag: { x: false, y: false }, points: { size: 8 } };

    const rain = new uPlot({
      ...base, height: 84, cursor, scales: { x, y: { dir: -1, range: (_u, _lo, hi) => [0, Math.max(hi, 10)] } },
      axes: [{ ...axis(), show: false }, { ...axis(), space: 28 }],
      series: [{}, { stroke: c.rain, fill: c.rain, width: 0, paths: uPlot.paths.bars!({ size: [0.8, 12, 1] }), points: { show: false } }],
    }, [days, cut(flows.rain)], this.el);

    const pen = (stroke: string, width: number): uPlot.Series => ({ stroke, width, points: { show: false } });
    const flow = new uPlot({
      ...base, height: 250,
      cursor,
      scales: { x, y: log ? { distr: 3 } : { range: (_u, _lo, hi) => [0, hi * 1.05 || 1] } },
      axes: [
        { ...axis(), size: 30, space: 44, grid: { show: false },
          values: (_u, ticks) => ticks.map((t) => {
            const d = utc(t);
            return span === "all" ? String(d.getFullYear()) : span === "recent" ? `${d.getDate()} ${MONTHS[d.getMonth()]}` : MONTHS[d.getMonth()];
          }),
          splits: () => days.filter((t) => { const d = utc(t); return span === "recent" ? [1, 15].includes(d.getDate()) : d.getDate() === 1 && (span !== "all" || d.getMonth() === 0); }) },
        { ...axis(), values: log ? decades : undefined },
      ],
      series: [{}, pen(c.ink, span === "all" ? 1 : 2), pen(c.sim, span === "all" ? 1 : 2)],
      hooks: {
        setCursor: [(u) => {
          const i = u.cursor.idx;
          if (i == null) return;
          const d = utc(days[i]);
          this.onDay({ date: `${d.getDate()} ${MONTHS[d.getMonth()]} ${d.getFullYear()}`,
            observed: flows.observed[a + i], simulated: flows.simulated[a + i], rain: flows.rain[a + i] });
        }],
      },
    }, [days, log ? positive(cut(flows.observed)) : cut(flows.observed), log ? positive(cut(flows.simulated)) : cut(flows.simulated)], this.el);
    this.plots = [rain, flow];
  }

  private clear(): void {
    this.plots.forEach((p) => p.destroy());
    this.plots = [];
  }

  destroy(): void {
    this.watch.disconnect();
    this.clear();
  }
}

/** Share of days on which each flow is exceeded, on days with a measurement. */
export class DurationCurve {
  private plot: uPlot | null = null;
  private watch: ResizeObserver;

  constructor(private el: HTMLElement) {
    this.watch = new ResizeObserver(() => { if (el.clientWidth) this.plot?.setSize({ width: el.clientWidth, height: 220 }); });
    this.watch.observe(el);
  }

  show(flows: Flows, onPoint: (percent: number, observed: number, simulated: number) => void): void {
    this.plot?.destroy();
    const c = colours();
    const at = Array.from({ length: 199 }, (_, i) => 0.5 + i * 0.5);
    const seen = flows.simulated.map((v, i) => (flows.observed[i] == null ? null : v));
    const observed = durationCurve(flows.observed, at), simulated = durationCurve(seen, at);
    this.plot = new uPlot({
      width: this.el.clientWidth, height: 220, legend: { show: false }, padding: [8, 22, 0, 0],
      cursor: { y: false, drag: { x: false, y: false }, points: { size: 8 } },
      scales: { x: { time: false, range: () => [0, 100] }, y: { distr: 3 } },
      axes: [{ ...axis(), size: 30, grid: { show: false }, values: (_u, t) => t.map((v) => `${v}%`) }, { ...axis(), values: decades }],
      series: [{}, { stroke: c.ink, width: 2, points: { show: false } }, { stroke: c.sim, width: 2, points: { show: false } }],
      hooks: { setCursor: [(u) => { const i = u.cursor.idx; if (i != null) onPoint(at[i], observed[i], simulated[i]); }] },
    }, [at, positive(observed), positive(simulated)], this.el);
  }

  destroy(): void {
    this.watch.disconnect();
    this.plot?.destroy();
  }
}
