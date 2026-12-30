"""Daily catchment weather from the Met Office UKV model's public archive.

    python -m ukhydro.ukv BOUNDARIES.shp OUT.npz 2024-12-29 2026-12-28

A day runs from 09:00 UTC to 09:00 UTC, as rain gauges are read. Rain comes from the first
six hours of the 09, 15, 21 and 03 UTC runs, which together cover the day. Temperature is the
mean of the eight values three hours apart. If a file is missing, the run six hours earlier
is used, up to 18 hours back.

Needs only numpy and netCDF4, so that it fits in a small cloud job.
"""
import argparse
import http.client
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta

import netCDF4
import numpy as np

from ukhydro.grids import UKV, average

BASE = "https://met-office-atmospheric-model-data.s3.eu-west-2.amazonaws.com/uk-deterministic-2km/"
RAIN = "precipitation_accumulation-PT01H"  # rain and snow together, as gauges measure
TEMPERATURE = "temperature_at_screen_level"
FALLBACKS = 3  # earlier runs to try
_netcdf = threading.Lock()  # the netCDF library is not safe to use from several threads


class Missing(Exception):
    """A file, and every earlier run that could replace it, is absent."""


def fetch(name: str, retries: int = 4) -> bytes | None:
    """One file, or None if the archive does not hold it."""
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(BASE + name, timeout=60) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            if attempt == retries - 1:
                raise
        except (OSError, http.client.HTTPException):  # dropped or cut short
            if attempt == retries - 1:
                raise
        time.sleep(2**attempt)


def name(run: datetime, hours: int, field: str) -> str:
    valid = run + timedelta(hours=hours)
    return f"{run:%Y%m%dT%H%MZ}/{valid:%Y%m%dT%H%MZ}-PT{hours:04d}H00M-{field}.nc"


def needed(day: date) -> list[tuple[datetime, int, str]]:
    """The run, hours ahead and field of every file that makes up one day."""
    start = datetime(day.year, day.month, day.day, 9)
    runs = [start + timedelta(hours=6 * k) for k in range(4)]
    return ([(r, h, RAIN) for r in runs for h in range(1, 7)]
            + [(r, h, TEMPERATURE) for r in runs for h in (3, 6)])


def read(body: bytes) -> np.ndarray:
    """The one gridded field in a file, in mm or degC."""
    with _netcdf, netCDF4.Dataset("memory", memory=body) as d:
        v = next(v for v in d.variables.values() if v.ndim == 2 and v.shape == (UKV.ny, UKV.nx))
        x, y = d["projection_x_coordinate"], d["projection_y_coordinate"]
        if abs(float(x[0]) - UKV.x0) > 1 or abs(float(y[0]) - UKV.y0) > 1:
            raise ValueError("the UKV grid has moved, so the catchment weights no longer fit")
        data = np.ma.filled(v[:].astype(np.float32), np.nan)
        if v.units == "m":
            return data * 1000
        if v.units == "K":
            return data - 273.15
        raise ValueError(f"unexpected units {v.units}")


def day_weather(day: date, w, get: Callable[[str], bytes | None] = fetch,
                threads: int = 16) -> tuple[np.ndarray, np.ndarray, int]:
    """Rain (mm) and mean temperature (degC) by catchment, and how many files were replaced."""
    def one(item):
        run, hours, field = item
        for back in range(FALLBACKS + 1):
            body = get(name(run - timedelta(hours=6 * back), hours + 6 * back, field))
            if body is not None:
                return average(read(body), w), back > 0
        raise Missing(name(run, hours, field))

    items = needed(day)
    with ThreadPoolExecutor(threads) as pool:
        got = list(pool.map(one, items))
    rain = sum(x for (x, _), (_, _, f) in zip(got, items) if f == RAIN)
    temperature = np.mean([x for (x, _), (_, _, f) in zip(got, items) if f == TEMPERATURE], 0)
    return np.maximum(rain, 0), temperature, sum(late for _, late in got)


def main() -> None:
    from pathlib import Path

    from ukhydro.grids import catchment_weights
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("boundaries", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("first", type=date.fromisoformat)
    ap.add_argument("last", type=date.fromisoformat)
    args = ap.parse_args()
    ids, w = catchment_weights(args.boundaries, UKV)
    days = [args.first + timedelta(days=k) for k in range((args.last - args.first).days + 1)]
    rain, temperature = [], []
    for day in days:
        p, t, replaced = day_weather(day, w)
        rain.append(p.astype(np.float32))
        temperature.append(t.astype(np.float32))
        print(day, f"{replaced} files replaced" if replaced else "", flush=True)
    np.savez_compressed(args.out, gauge_id=ids, day=np.array(days, "datetime64[D]"),
                        rain=np.stack(rain), temperature=np.stack(temperature))


if __name__ == "__main__":
    main()
