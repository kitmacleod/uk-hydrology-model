"""Prepare everything the daily live run needs, in one small file.

    python -m ukhydro.live_setup CAMELS_ROOT RESULTS_DIR HADUK.npz UKV.npz 2026-09-30

HBV was calibrated on CEH-GEAR rain and CHESS temperature and evaporation, which end in 2019.
Two later sources carry it to the present, each adjusted to match the one before it:

    CEH-GEAR and CHESS  <-  HadUK-Grid (to December 2025)  <-  UKV forecasts (live)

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

from ukhydro import camels, hbv, live, pet
from ukhydro.calibrate import INPUTS
from ukhydro.grids import UKV, catchment_weights
from ukhydro.protocol import PERIODS

STATIONS = ("https://environment.data.gov.uk/hydrology/id/stations.json"
            "?observedProperty=waterFlow&_limit=5000")
SEPA_SERIES = Path(__file__).with_name("sepa_series.csv")  # written by ukhydro.sepa
RUN_FROM = "1990-10-01"  # over 30 years for the slowest groundwater stores to settle
LEAST_RAIN_DAYS = 360  # shortest overlap from which to compare UKV with HadUK-Grid


def month(day) -> np.ndarray:
    return np.asarray(day, "datetime64[M]").astype(int) % 12


def monthly_shift(source, target, day) -> np.ndarray:
    """What to add to `source` in each month so that averages match: (12, catchment)."""
    m = month(day)
    return np.stack([(target - source)[m == k].mean(0) for k in range(12)])


def rain_factor(source, target) -> np.ndarray:
    """What to multiply `source` by so that totals match, the same in every month."""
    return np.repeat((target.sum(0) / source.sum(0))[None], 12, 0)


def common_days(a, b) -> tuple[np.ndarray, np.ndarray]:
    _, i, j = np.intersect1d(a, b, return_indices=True)
    return i, j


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
    ap.add_argument("haduk", type=Path)
    ap.add_argument("ukv", type=Path)
    ap.add_argument("start_day", type=date.fromisoformat)
    ap.add_argument("--out", type=Path, default=live.SETUP)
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
    later, now = np.load(args.haduk), np.load(args.ukv)
    k = catchment_order(later["gauge_id"], ids)
    later = {"day": later["day"], "rain": later["rain"][:, k], "temperature": later["temperature"][:, k]}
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

    # Step 2: UKV to HadUK-Grid, over the days they share.
    i, j = common_days(now["day"], later["day"])
    if len(i) < LEAST_RAIN_DAYS:
        raise ValueError(f"UKV and HadUK-Grid share only {len(i)} days")
    ukv_factor = rain_factor(now["rain"][i], later["rain"][j])
    ukv_shift = monthly_shift(now["temperature"][i], later["temperature"][j], now["day"][i])

    setup = {"gauge_id": np.array(ids), "area": attrs["area"].to_numpy(float), "latitude": latitude,
             "start_day": np.datetime64(args.start_day), "pet_factor": pet_factor,
             "rain_factor": ukv_factor * had_factor, "temperature_shift": ukv_shift + had_shift}
    from_haduk = setup | {"rain_factor": had_factor, "temperature_shift": had_shift}

    # Step 3: run through all three spans to the start day.
    use = past >= np.datetime64(RUN_FROM)
    spans = [live.forcing(had_p[use], had_t[use], past[use], from_haduk),
             live.forcing(later["rain"], later["temperature"], later["day"], from_haduk)]
    new = (now["day"] > later["day"][-1]) & (now["day"] <= setup["start_day"])
    spans.append(live.forcing(now["rain"][new], now["temperature"][new], now["day"][new], setup))
    days = np.concatenate([past[use], later["day"], now["day"][new]])
    if (np.diff(days).astype(int) != 1).any() or days[-1] != setup["start_day"]:
        raise ValueError("the weather sources do not join up")
    weather = [np.concatenate(x) for x in zip(*spans)]
    if not all(np.isfinite(x).all() for x in weather):
        raise ValueError("the weather has gaps")
    values = {k: params[k].to_numpy(float) for k in hbv.PARAMS}
    _, out = hbv.simulate(values, *weather, xp=np)

    order, w = catchment_weights(args.root / "Catchment_Boundaries/camels_gb_v2_catchment_boundaries.shp", UKV)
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
