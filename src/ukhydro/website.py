"""Write the data files that the website in `site/` reads.

    python -m ukhydro.website DATA_ROOT RESULTS_DIR OUT_DIR

Re-runs HBV with the stored parameters, checks that it reproduces the stored scores, then
writes `catchments.json` and packed daily series for the test period to OUT_DIR.
"""
import argparse
import base64
import json
from pathlib import Path

import numpy as np
import pandas as pd

from ukhydro import __version__
from ukhydro import calibrate as cal
from ukhydro import camels, hbv
from ukhydro.protocol import PERIODS, select
from ukhydro.regional import simulate

PERIOD = "test"
SERIES = ["observed", "simulated", "rain"]
PER_SHARD = 10  # catchments in one file

# Values are stored as whole numbers on a log scale, about 0.3% apart.
LOWEST, HIGHEST, STEPS = 0.001, 1000.0, 4095
RATIO = np.log(HIGHEST / LOWEST) / (STEPS - 1)
MISSING = 65535

SCORES = list(cal.SCORES)
TOLERANCE = 0.02  # largest NSE or KGE difference allowed between stored and re-run scores


def encode(x) -> np.ndarray:
    """mm/day to little-endian codes: 0 is below 0.001, 65535 is missing."""
    x = np.asarray(x, float)
    if np.nanmax(x, initial=0) > HIGHEST:
        raise ValueError(f"value above {HIGHEST} mm/day")
    code = 1 + np.rint(np.log(np.clip(x, LOWEST, None) / LOWEST) / RATIO)
    code = np.where(x < LOWEST, 0, code)
    return np.where(np.isnan(x), MISSING, code).astype("<u2")


def _number(x, digits: int):
    return None if pd.isna(x) else round(float(x), digits)


def catchment_records(attrs: pd.DataFrame, scores: pd.DataFrame, params: pd.DataFrame) -> list[dict]:
    """One record per catchment. Those that were not modelled have no scores or flow file."""
    out = []
    modelled = {g: i for i, g in enumerate(params.index)}
    for g, a in attrs.sort_index().iterrows():
        row = {"id": g, "name": a["gauge_name"], "lat": _number(a["gauge_lat"], 4),
               "lon": _number(a["gauge_lon"], 4), "area": _number(a["area"], 1),
               "elev": _number(a["elev_mean"], 0), "rain": _number(a["p_mean"] * 365.25, 0),
               "bfi": _number(a["baseflow_index_ceh"], 2), "urban": _number(a["urban_perc_2022"], 0),
               "reservoirs": _number(a["num_reservoir"], 0),
               "natural": a["benchmark_catch"] == "Y"}
        if g in modelled:
            row["shard"] = modelled[g] // PER_SHARD
            row["scores"] = {p: [_number(scores.loc[(g, p), s], 3) for s in SCORES]
                             for p in ("train", "validation", "test")}
            row["params"] = {k: float(f"{params.loc[g, k]:.4g}") for k in hbv.PARAMS}
            limits = params.loc[g, "at_limit"]
            row["at_limit"] = [] if pd.isna(limits) else limits.split()
        out.append(row)
    return out


def check_scores(stored: pd.DataFrame, again: pd.DataFrame) -> None:
    """Stop if the stored parameters no longer give the stored scores."""
    gap = (stored[["nse", "kge"]] - again[["nse", "kge"]].reindex(stored.index)).abs()
    if (stored[["nse", "kge"]].isna() != again[["nse", "kge"]].reindex(stored.index).isna()).any(axis=None):
        raise ValueError("stored and re-run scores cover different catchments")
    worst = gap.max(axis=None)
    print(f"largest NSE or KGE difference from the stored scores: {worst:.4f}")
    if worst > TOLERANCE:
        raise ValueError(f"re-run scores differ by up to {worst:.3f}: {gap.max(axis=1).idxmax()}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("root", type=Path)
    ap.add_argument("results", type=Path)
    ap.add_argument("out", type=Path)
    args = ap.parse_args()

    text = {"gauge_id": str}
    params = pd.read_csv(args.results / "hbv_local_parameters.csv", dtype=text).set_index("gauge_id").sort_index()
    scores = pd.read_csv(args.results / "hbv_local_scores.csv", dtype=text).set_index(["gauge_id", "period"]).sort_index()
    ids = list(params.index)
    sims = simulate(args.root, ids, {k: params[k].to_numpy() for k in hbv.PARAMS})
    check_scores(scores, cal.score(sims, args.root).sort_index())

    flows = args.out / "flows"
    flows.mkdir(parents=True, exist_ok=True)
    for old in flows.glob("*.json"):
        old.unlink()
    start, end = PERIODS[PERIOD]
    for shard, first in enumerate(range(0, len(ids), PER_SHARD)):
        packed = {}
        for g in ids[first:first + PER_SHARD]:
            df = select(camels.load_daily(args.root, g), PERIOD)
            sim = sims.q_sim.sel(gauge_id=g).to_series().loc[start:end]
            codes = np.concatenate([encode(df[cal.FLOW]), encode(sim), encode(df[cal.INPUTS[0]])])
            packed[g] = base64.b64encode(codes.tobytes()).decode()
        # Text, not binary: web hosts compress JSON on the way to the browser.
        (flows / f"{shard}.json").write_text(json.dumps(packed, indent=0))

    records = catchment_records(camels.load_attributes(args.root), scores, params)
    meta = {"version": __version__, "start": start, "days": len(pd.date_range(start, end)), "series": SERIES,
            "lowest": LOWEST, "ratio": float(RATIO), "missing": MISSING, "scores": SCORES,
            "periods": {p: PERIODS[p] for p in ("train", "validation", "test")},
            "ranges": hbv.PARAMS, "catchments": records}
    (args.out / "catchments.json").write_text(json.dumps(meta, separators=(",", ":"), allow_nan=False))


if __name__ == "__main__":
    main()
