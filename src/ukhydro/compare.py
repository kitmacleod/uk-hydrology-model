"""Where, and in which conditions, do two models do better or worse?

    python -m ukhydro.compare DATA_ROOT OUT.csv PERIOD HBV_LOCAL.nc TOPMODEL_LOCAL.nc

Days are sorted into classes that no model has a say in: season, whether observed flow is
rising or falling, and how wet the last 90 days were. Catchments are grouped by geology and
climate. OUT.csv has one row per catchment group, class of day and model.
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr

from ukhydro import calibrate as cal
from ukhydro import camels, geology
from ukhydro.protocol import PERIODS, select

RAIN, PET = cal.INPUTS[:2]
SEASONS = {12: "winter", 3: "spring", 6: "summer", 9: "autumn"}
DRY_DAY = 0.5  # mm
MIN_RECESSION_DAYS = 60
EVENT_RAIN = 10.0  # mm in a day


def group(attributes: pd.DataFrame, chalk: pd.Series) -> pd.Series:
    """Chalk where it underlies over half the catchment, else by aridity (PET over rain)."""
    names = np.select([chalk.reindex(attributes.index) > 50, attributes.aridity < 0.45, attributes.aridity < 0.7],
                      ["Chalk", "wet", "middling"], "dry")
    return pd.Series(names, attributes.index)


def day_classes(q: pd.Series, rain: pd.Series, pet: pd.Series) -> pd.DataFrame:
    """Season, limb of the observed hydrograph, and wetness of the 90 days before."""
    season = pd.Series([SEASONS[m // 3 * 3 or 12] for m in q.index.month], q.index)
    phase = np.where(q > q.shift(1) * 1.05, "rising",
                     np.where(q >= q.median(), "falling, high", "falling, low"))
    net = (rain - pet).rolling(90, min_periods=1).sum().shift(1)
    rank = net.rank(pct=True)
    wetness = np.where(rank <= 1 / 3, "dry", np.where(rank <= 2 / 3, "middling", "wet"))
    return pd.DataFrame({"season": season, "phase": phase, "wetness": wetness}, q.index)


def class_errors(obs: pd.Series, sim: pd.Series, classes: pd.Series) -> pd.DataFrame:
    """By class: volume bias (%), squared error of root flow over its variance, share of all error."""
    seen = obs.notna()
    obs, sim, classes = obs[seen], sim.reindex(obs.index)[seen], classes[seen]
    square = (np.sqrt(sim) - np.sqrt(obs)) ** 2
    volumes = pd.DataFrame({"obs": obs, "sim": sim}).groupby(classes).sum()
    return pd.DataFrame({"bias": 100 * (volumes.sim / volumes.obs - 1),
                         "error": square.groupby(classes).mean() / np.sqrt(obs).var(),
                         "share": square.groupby(classes).sum() / square.sum()})


def event_response(q: pd.Series, rain: pd.Series, wetness: pd.Series, seen: pd.Series) -> pd.Series:
    """Flow gained over three days per mm of rain, for days with over 10 mm, by wetness before."""
    three = lambda x: x + x.shift(-1) + x.shift(-2)
    gained = three(q) - 3 * q.shift(1)
    use = (rain > EVENT_RAIN) & (three(seen.astype(float)) + seen.shift(1, fill_value=False) == 4)
    return gained[use].groupby(wetness[use]).sum() / three(rain)[use].groupby(wetness[use]).sum()


def recession_exponent(q: pd.Series, rain: pd.Series) -> float:
    """b in -dq/dt = a q^b (Brutsaert and Nieber, 1977), from days after three dry ones.

    A linear store gives 1 and the exponential store of TOPMODEL gives 2. Fitted through the
    means of twelve equal groups of days, so the many low flows do not swamp the rest.
    """
    dry = (rain < DRY_DAY).rolling(3).sum() == 3
    fall, middle = q.shift(1) - q, (q.shift(1) + q) / 2
    use = dry & (fall > 0) & (middle > 0)
    if use.sum() < MIN_RECESSION_DAYS:
        return float("nan")
    x, fall = np.log(middle[use]), fall[use]
    bins = pd.qcut(x, 12, labels=False, duplicates="drop")
    return float(np.polyfit(x.groupby(bins).mean(), np.log(fall.groupby(bins).mean()), 1)[0])


def compare(root: Path, period: str, sims: dict[str, xr.Dataset]) -> pd.DataFrame:
    """One row per catchment, class of day and model."""
    rows = []
    for g in next(iter(sims.values())).gauge_id.values:
        df = camels.load_daily(root, g).loc[:cal.LAST_DAY]
        if cal.coverage(df, period) < cal.MIN_COVERAGE:
            continue
        start, end = PERIODS[period]
        early = df.loc[pd.Timestamp(start) - pd.Timedelta(days=100):end]  # to know wetness on day one
        classes = day_classes(early[cal.FLOW], early[RAIN], early[PET]).loc[start:]
        df = select(df, period)
        obs, seen = df[cal.FLOW], df[cal.FLOW].notna()
        observed = event_response(obs, df[RAIN], classes.wetness, seen)
        b = recession_exponent(obs, df[RAIN])
        for name, data in sims.items():
            sim = data.q_sim.sel(gauge_id=g).to_series().reindex(df.index)
            for kind in classes:
                for cls, r in class_errors(obs, sim, classes[kind]).iterrows():
                    rows.append({"gauge_id": g, "model": name, "kind": kind, "class": cls, **r})
            for cls, x in event_response(sim, df[RAIN], classes.wetness, seen).items():
                rows.append({"gauge_id": g, "model": name, "kind": "rain response", "class": cls,
                             "simulated": x, "observed": observed.get(cls)})
            rows.append({"gauge_id": g, "model": name, "kind": "recession exponent", "class": "all",
                         "simulated": recession_exponent(sim, df[RAIN]), "observed": b})
    return pd.DataFrame(rows)


def summarise(table: pd.DataFrame, groups: pd.Series) -> pd.DataFrame:
    """Medians over the catchments of each group, and how often each model has the smaller error."""
    keys = ["gauge_id", "kind", "class"]
    miss = table.error.fillna((table.simulated - table.observed).abs())
    table = table.assign(group=table.gauge_id.map(groups), miss=miss)
    best = table.groupby(keys).miss.transform("min")
    table = table.assign(better=(table.miss == best).where(table.miss.notna()))
    everyone = table.assign(group="all")
    by = pd.concat([everyone, table]).groupby(["kind", "class", "group", "model"], sort=True)
    out = by[["bias", "error", "share", "simulated", "observed"]].median()
    return out.assign(better=by.better.apply(lambda x: x.dropna().astype(float).mean()), catchments=by.gauge_id.nunique())


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("root", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("period", choices=["train", "validation", "test"])
    ap.add_argument("hbv", type=Path)
    ap.add_argument("topmodel", type=Path)
    args = ap.parse_args()
    sims = {k: xr.open_dataset(getattr(args, k)).load() for k in ("hbv", "topmodel")}
    chalk = pd.read_csv(args.root / geology.FILE, dtype={"gauge_id": str}).set_index("gauge_id").bedrock_chalk_perc
    table = compare(args.root, args.period, sims)
    summary = summarise(table, group(camels.load_attributes(args.root), chalk))
    summary.to_csv(args.out, float_format="%.3f")


if __name__ == "__main__":
    main()
