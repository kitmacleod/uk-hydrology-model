"""Daily mean flow from the Environment Agency's hydrology service (England only).

Values are provisional and can be revised. A day runs from 09:00 to 09:00, as in the model.
"""
import csv
import io
import time
import urllib.request
from collections.abc import Callable
from datetime import date

import numpy as np

URL = ("https://environment.data.gov.uk/hydrology/data/readings.csv?period=86400"
       "&observedProperty=waterFlow&_limit={limit}&mineq-date={first}&maxeq-date={last}")
LIMIT = 100_000  # about 1,000 gauges report each day
TIMEOUT = 60


def fetch(first: date, last: date, retries: int = 2) -> str:
    """Every gauge's daily mean flows between two days, both included."""
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(URL.format(limit=LIMIT, first=first, last=last),
                                        timeout=TIMEOUT) as r:
                return r.read().decode()
        except OSError:
            if attempt == retries - 1:
                raise
            time.sleep(10)
    raise AssertionError("unreachable")


def daily_flows(days, measures, area_km2,
                get: Callable[[date, date], str] = fetch) -> np.ndarray:
    """Flow in mm/day, shaped (day, catchment), for consecutive `days`.

    `measures` holds one service id per catchment, or an empty string. Days without a
    complete value are NaN.
    """
    days = np.asarray(days, "datetime64[D]")
    row = {str(d): i for i, d in enumerate(days)}
    column = {m: i for i, m in enumerate(measures) if m}
    flow = np.full((len(days), len(measures)), np.nan)
    lines = list(csv.DictReader(io.StringIO(get(days[0].item(), days[-1].item()))))
    if len(lines) >= LIMIT:
        raise ValueError("the flow service cut its answer short")
    for r in lines:
        i, j = row.get(r["date"]), column.get(r["measure"].rsplit("/", 1)[-1])
        if (i is not None and j is not None and r["value"] and r["completeness"] == "Complete"
                and r["quality"] != "Missing"):
            flow[i, j] = float(r["value"])
    return flow * 86.4 / np.asarray(area_km2)  # m3/s over km2 to mm/day
