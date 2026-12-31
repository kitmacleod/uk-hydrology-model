import { expect, test } from "vitest";
import type { Catchment } from "./data";
import { Live, offBy } from "./live";

const day = (i: number) => new Date(Date.UTC(2026, 10, 1 + i)).toISOString().slice(0, 10);
const days = Array.from({ length: 40 }, (_, i) => day(i));
const file = {
  layout: 1, made_at: "", days, catchments: {
    a: { simulated: days.map(() => 1), rain: days.map(() => 0), observed: days.map((_, i) => (i < 35 ? 2 : null)) },
    b: { simulated: days.map(() => 3), rain: days.map(() => 0) },
    c: { simulated: days.map(() => 3), rain: days.map(() => 0), observed: days.map((_, i) => (i < 5 ? 2 : null)) },
  },
};
const live = new Live(file);

test("volumes are compared only on measured days, and only where there are enough", () => {
  expect(live.volumeError("a")).toBeCloseTo(-50);
  expect(live.volumeError("b")).toBeNull();
  expect(live.volumeError("c")).toBeNull();
  expect(live.overall()).toEqual({ error: -50, gauges: 1 });
});

test("a catchment without a gauge still has simulated flow", () => {
  expect(live.hasGauge("b")).toBe(false);
  expect(live.flows("b")!.observed.every((v) => v == null)).toBe(true);
  expect(live.flows("x")).toBeNull();
});

test("the last day is compared with the usual flow", () => {
  expect(live.level({ id: "b", usual: 1.5 } as Catchment)).toBe(2);
  expect(live.level({ id: "b" } as Catchment)).toBeNull();
});

test("one or two days behind is normal, a week is late", () => {
  const last = Date.parse(days[39]);
  expect(live.isLate(last + 2 * 86400e3)).toBe(false);
  expect(live.isLate(last + 7 * 86400e3)).toBe(true);
});

test("an unknown layout is refused, not misread", () => {
  expect(() => new Live({ ...file, layout: 2 })).toThrow("layout 2");
});

test("errors are put in words", () => {
  expect(offBy(-15.2, "low", "high")).toBe("15% too low");
  expect(offBy(3, "low", "high")).toBe("about right");
});
