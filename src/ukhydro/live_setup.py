"""Prepare everything the daily live run needs, in one small file.

    python -m ukhydro.live_setup CAMELS_ROOT RESULTS_DIR UKV.npz 2026-09-30

HBV was calibrated on CEH-GEAR rain and CHESS temperature and evaporation, which end in 2019.
Later sources carry it to the present, each adjusted to match the one before it:

- HadUK-Grid catchment averages in CAMELS-GB, to September 2022;
- a stand-in until UKV begins: the weather of four years earlier, with each month's rain
  scaled to what was measured in the district;
- UKV forecasts, scaled in the same way up to the start day.

After that, live rain gets a fixed factor from the last 12 measured months. UKV's bias shifts
when the Met Office changes the model, so older months would mislead.

HBV is run on them in turn, from 1990, and its stores on the last day given are saved as the
starting point for the live run. No river flow is used.
"""
import argparse
import json
import urllib.request
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

from ukhydro import camels, districts, hbv, live, pet
from ukhydro.calibrate import INPUTS
from ukhydro.grids import UKV, catchment_weights
from ukhydro.protocol import PERIODS

STATIONS = ("https://environment.data.gov.uk/hydrology/id/stations.json"
            "?observedProperty=waterFlow&_limit=5000")
SEPA_SERIES = Path(__file__).with_name("sepa_series.csv")  # written by ukhydro.sepa
RUN_FROM = "1990-10-01"  # over 30 years for the slowest groundwater stores to settle
MONTHS = 12  # recent months from which to set the factor for live rain
EARLIER = np.timedelta64(4 * 365 + 1, "D")  # keeps the stand-in on the same calendar day
NORMAL = ("2010-01-01", "2021-12-31")  # years that set each district's usual share


def month(day) -> np.ndarray:
    return np.asarray(day, "datetime64[M]").astype(int) % 12


def monthly_shift(source, target, day) -> np.ndarray:
    """What to add to `source` in each month so that averages match: (12, catchment)."""
    m = month(day)
    return np.stack([(target - source)[m == k].mean(0) for k in range(12)])


def rain_factor(source, target) -> np.ndarray:
    """What to multiply `source` by so that totals match, the same in every month."""
    return np.repeat((target.sum(0) / source.sum(0))[None], 12, 0)


def fit_months(rain, day, wanted: pd.DataFrame, member) -> np.ndarray:
    """Scale daily rain so that each month's total over each district is the measured one."""
    out = np.array(rain, float)
    period = pd.DatetimeIndex(np.asarray(day, "datetime64[ns]")).to_period("M")
    for m in period.unique():
        days = period == m
        part_of_month = days.sum() / m.days_in_month
        for name in wanted:
            cells = np.ix_(days, member == name)
            out[cells] *= part_of_month * wanted.loc[m, name] / out[cells].sum(0).mean()
    return out


def england_series(ids: list[str], stations: list[dict]) -> list[str]:
    """The Environment Agency's daily mean flow series for each catchment, or an empty string."""
    found = {}
    for s in stations:
        for m in s.get("measures", []):
            series = m["@id"].rsplit("/", 1)[-1]
            if "-flow-m-86400-m3s-" in series and "nrfaStationID" in s:
                found.setdefault(str(s["nrfaStationID"]), f"ea:{series}")
    return [found.get(g, "") for g in ids]


def catchment_order(source, ids) -> np.ndarray:
    place = {g: i for i, g in enumerate(source.tolist())}
    return np.array([place[g] for g in ids])


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("root", type=Path)
    ap.add_argument("results", type=Path)
    ap.add_argument("ukv", type=Path)
    ap.add_argument("start_day", type=date.fromisoformat)
    ap.add_argument("--out", type=Path, default=live.SETUP)
    ap.add_argument("--stations", type=Path, help="a saved copy of the STATIONS answer")
    args = ap.parse_args()

    params = pd.read_csv(args.results / "hbv_local_parameters.csv", dtype={"gauge_id": str}
                         ).set_index("gauge_id").sort_index()
    ids = params.index.tolist()
    attrs = camels.load_attributes(args.root).loc[ids]
    latitude = attrs["gauge_lat"].to_numpy(float)

    # Daily tables on a (day, catchment) layout.
    tables = [camels.load_daily(args.root, g) for g in ids]
    past = tables[0].index.to_numpy("datetime64[D]")
    column = lambda name: np.stack([t[name].to_numpy(float) for t in tables], 1)
    gear, chess_pet, chess_t = (column(c) for c in INPUTS)
    had_p, had_t = column("precipitation_haduk"), column("temperature_haduk")
    now = np.load(args.ukv)
    k = catchment_order(now["gauge_id"], ids)
    now = {"day": now["day"], "rain": now["rain"][:, k], "temperature": now["temperature"][:, k]}

    # Step 1: HadUK-Grid to the calibration data, over the calibration years.
    first, last = (np.datetime64(d) for d in PERIODS["train"])
    fit = (past >= first) & (past <= last)
    doy = (past - past.astype("datetime64[Y]")).astype(int) + 1
    had_factor = rain_factor(had_p[fit], gear[fit])
    had_shift = monthly_shift(had_t[fit], chess_t[fit], past[fit])
    pet_factor = pet.monthly_scale(pet.oudin(chess_t[fit], latitude, doy[fit]), chess_pet[fit],
                                   month(past[fit]) + 1)

    # Step 2: UKV to measured district rain, over the last year. UKV
    # temperature is used as it is: its district means were within 0.4 degC of measurements.
    normal = (past >= np.datetime64(NORMAL[0])) & (past <= np.datetime64(NORMAL[1]))
    gauged = districts.monthly(past[normal], had_p[normal])
    measured = districts.load()
    member = districts.assign(gauged, measured)
    wanted = districts.expected(gauged, measured, member)
    live_months = districts.monthly(now["day"], now["rain"])
    recent = live_months.loc[live_months.index.intersection(wanted.index)[-MONTHS:]]
    if len(recent) < MONTHS:
        raise ValueError("too little UKV rain to compare with measurements")
    print("Live rain factor from", recent.index[0], "to", recent.index[-1])
    ukv_factor = np.repeat(districts.factors(recent, wanted, member)[None], 12, 0)

    setup = {"gauge_id": np.array(ids), "area": attrs["area"].to_numpy(float), "latitude": latitude,
             "start_day": np.datetime64(args.start_day), "pet_factor": pet_factor,
             "rain_factor": ukv_factor * had_factor, "temperature_shift": had_shift}
    from_haduk = setup | {"rain_factor": had_factor, "temperature_shift": had_shift}

    # Step 3: the stand-in for the days between CAMELS-GB and UKV.
    gap = np.arange(past[-1], now["day"][0])[1:]
    place = np.searchsorted(past, gap - EARLIER)
    gap_p = fit_months(had_p[place], gap, wanted, member)

    # Step 4: run through all three spans to the start day.
    use = past >= np.datetime64(RUN_FROM)
    spans = [live.forcing(had_p[use], had_t[use], past[use], from_haduk),
             live.forcing(gap_p, had_t[place], gap, from_haduk)]
    new = now["day"] <= setup["start_day"]
    now_p = fit_months(now["rain"][new], now["day"][new], wanted, member)
    spans.append(live.forcing(now_p, now["temperature"][new], now["day"][new], from_haduk))
    days = np.concatenate([past[use], gap, now["day"][new]])
    if (np.diff(days).astype(int) != 1).any() or days[-1] != setup["start_day"]:
        raise ValueError("the weather sources do not join up")
    weather = [np.concatenate(x) for x in zip(*spans)]
    if not all(np.isfinite(x).all() for x in weather):
        raise ValueError("the weather has gaps")
    values = {k: params[k].to_numpy(float) for k in hbv.PARAMS}
    _, out = hbv.simulate(values, *weather, xp=np)

    order, w = catchment_weights(args.root / "Catchment_Boundaries/camels_gb_v2_catchment_boundaries.shp", UKV)
    if args.stations:
        stations = json.loads(args.stations.read_text())["items"]
    else:
        with urllib.request.urlopen(STATIONS, timeout=120) as r:
            stations = json.load(r)["items"]
    setup |= select_weights(w, catchment_order(order, ids))
    scotland = pd.read_csv(SEPA_SERIES, dtype=str).set_index("gauge_id").ts_id
    series = [e or (f"sepa:{scotland[g]}" if g in scotland else "")
              for g, e in zip(ids, england_series(ids, stations))]
    setup |= {"series": np.array(series)}
    setup |= {f"param_{k}": v for k, v in values.items()}
    setup |= {f"store_{k}": out[k][-1] for k in hbv.STORES}
    np.savez_compressed(args.out, **{k: v.astype(np.float32) if v.dtype == float else v
                                     for k, v in setup.items()})
    print(f"{len(ids)} catchments, {(setup['series'] != '').sum()} with live gauges, "
          f"{args.out.stat().st_size / 1e3:.0f} kB")
    for name, x in (("HadUK-Grid", had_factor), ("UKV", ukv_factor)):
        print(f"{name} rain factor, 5th, 50th, 95th percentile:", np.percentile(x, [5, 50, 95]).round(3))


def select_weights(w, order) -> dict[str, np.ndarray]:
    """Grid weights for some of the catchments, in a new order."""
    pieces = [slice(w["first"][i], w["first"][i + 1]) for i in order]
    return {"cell": np.concatenate([w["cell"][p] for p in pieces]),
            "share": np.concatenate([w["share"][p] for p in pieces]),
            "first": np.cumsum([0] + [p.stop - p.start for p in pieces]).astype(np.int32)}


if __name__ == "__main__":
    main()
