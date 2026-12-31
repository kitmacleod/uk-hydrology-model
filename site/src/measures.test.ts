import { expect, test } from "vitest";
import { decode } from "./data";
import { MEASURES, badness, betterThan, className, classOf, durationCurve, endsOf, format, limit, median } from "./measures";

const get = (id: string) => MEASURES.find((m) => m.id === id)!;
const nse = get("nse"), peak = get("peak_error");

test("a value on a limit belongs to the class above", () => {
  expect(classOf(0.49, nse.breaks)).toBe(0);
  expect(classOf(0.5, nse.breaks)).toBe(1);
  expect(classOf(0.95, nse.breaks)).toBe(nse.breaks.length);
});

test("class names cover every class", () => {
  expect(className(0, nse)).toBe("Below 0.5");
  expect(className(3, peak)).toBe("−10% to +10%");
  expect(className(6, peak)).toBe("+40% or more");
});

test("the colour scale says what its ends mean", () => {
  expect(endsOf(nse)).toEqual(["Worse", "Better"]);
  expect(endsOf(get("peak_timing"))).toEqual(["Better", "Worse"]);
  expect(endsOf(peak)).toEqual(["Too low", "Too high"]);
  expect(limit(10, peak)).toBe("+10%");
  expect(limit(0.25, get("peak_timing"))).toBe("0.25");
});

test("numbers carry a sign only when they are errors", () => {
  expect(format(-19.9, peak)).toBe("−20%");
  expect(format(-0.2, peak)).toBe("0%");
  expect(format(0.834, nse)).toBe("0.83");
  expect(format(null, nse)).toBe("–");
});

test("median and duration curve", () => {
  expect(median([3, 1, 2, 10])).toBe(2.5);
  expect(durationCurve([1, null, 5, 3], [0, 50, 100])).toEqual([5, 3, 1]);
});

test("decoding matches the packing in ukhydro.website", () => {
  const ratio = Math.log(1e6) / 4094;
  const [dry, low, high, missing] = decode(new Uint16Array([0, 1, 4095, 65535]), { lowest: 0.001, ratio, missing: 65535 });
  expect(dry).toBe(0);
  expect(low).toBeCloseTo(0.001);
  expect(high).toBeCloseTo(1000);
  expect(missing).toBeNull();
});

test("each kind of measure is written its own way", () => {
  expect(format(1.04, get("kge_alpha"))).toBe("1.04");
  expect(format(0.031, get("bfi_error"))).toBe("+0.03");
  expect(format(0.64, get("peak_timing"))).toBe("0.6 days");
  expect(className(0, get("peak_timing"))).toBe("Below 0.25 days");
});

test("distance from perfect works whichever way a measure runs", () => {
  expect(badness(1.2, get("kge_alpha"))).toBeCloseTo(badness(0.8, get("kge_alpha")));
  expect(betterThan(0.9, [0.9, 0.5, 0.95, 0.2, 0.7], nse)).toBe(75);
  expect(betterThan(0.2, [0.2, 1, 3], get("peak_timing"))).toBe(100);
});
