"""Find the SEPA flow series for each Scottish catchment.

    python -m ukhydro.sepa CAMELS_ROOT src/ukhydro/sepa_series.csv

SEPA does not publish the gauge numbers used by CAMELS-GB. A series is accepted if its gauge
is within 2 km and its daily flows for one past year agree with CAMELS-GB to within 5%.
"""
import argparse
import json
import urllib.parse
from pathlib import Path

import numpy as np
import pandas as pd

from ukhydro import camels, gauges

YEAR = ("2004-10-01", "2005-09-30")
NEAR, AGREE, LEAST_DAYS = 2000.0, 0.05, 100
BASE = gauges.SEPA.split("&request=")[0]


def table(**query) -> pd.DataFrame:
    head, *rows = json.loads(gauges.fetch(f"{BASE}&{urllib.parse.urlencode(query)}"))
    return pd.DataFrame(rows, columns=head)


def difference(theirs: pd.Series, ours: pd.Series) -> float:
    """Typical relative difference on days that both have, or infinity if there are too few."""
    both = pd.concat([theirs, ours], axis=1, join="inner").dropna()
    if len(both) < LEAST_DAYS:
        return np.inf
    a, b = both.iloc[:, 0], both.iloc[:, 1]
    return float(((a - b).abs() / b.clip(lower=0.01)).median())


def main() -> None:
    from pyproj import Transformer
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("root", type=Path)
    ap.add_argument("out", type=Path)
    args = ap.parse_args()
    series = table(request="getTimeseriesList", stationparameter_name="Flow", ts_name="Day.Mean",
                   returnfields="station_no,ts_id")
    stations = table(request="getStationList",
                     returnfields="station_no,station_latitude,station_longitude")
    series = series.merge(stations, on="station_no")
    series = series[(series.station_latitude != "") & (series.station_longitude != "")]
    to_grid = Transformer.from_crs("EPSG:4326", "EPSG:27700", always_xy=True)
    x, y = to_grid.transform(series.station_longitude.astype(float), series.station_latitude.astype(float))
    attrs = camels.load_attributes(args.root)
    gx, gy = to_grid.transform(attrs.gauge_lon.astype(float), attrs.gauge_lat.astype(float))
    pairs = [(g, t) for i, g in enumerate(attrs.index)
             for t in series.ts_id[np.hypot(x - gx[i], y - gy[i]) < NEAR]]

    wanted, theirs = sorted({t for _, t in pairs}), {}
    for k in range(0, len(wanted), 20):
        url = gauges.SEPA.format(ids=",".join(wanted[k:k + 20]), first=YEAR[0], last=YEAR[1])
        for s in json.loads(gauges.fetch(url)):
            theirs[s["ts_id"]] = pd.Series({pd.Timestamp(d[:10]): v for d, v in s["data"]}, dtype=float)
    best: dict[str, tuple[float, str]] = {}
    for g, t in pairs:
        ours = camels.load_daily(args.root, g).loc[YEAR[0]:YEAR[1], "discharge_vol"]
        gap = difference(theirs[t], ours)
        if gap < AGREE and (g not in best or gap < best[g][0]):
            best[g] = (gap, t)
    found = pd.DataFrame([(g, t) for g, (_, t) in sorted(best.items())], columns=["gauge_id", "ts_id"])
    found.to_csv(args.out, index=False)
    print(f"{len(found)} catchments matched")


if __name__ == "__main__":
    main()
