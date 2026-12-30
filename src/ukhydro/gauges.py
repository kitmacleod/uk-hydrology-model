"""Daily mean flow from the Environment Agency's hydrology service (England only).

Values are provisional and can be revised. A day runs from 09:00 to 09:00, as in the model.
"""
import csv
import io
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from datetime import date

import numpy as np

URL = ("https://environment.data.gov.uk/hydrology/data/readings.csv"
       "?period=86400&observedProperty=waterFlow&_limit=20000&date=")


def fetch(day: date, retries: int = 3) -> str:
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(f"{URL}{day}", timeout=90) as r:
                return r.read().decode()
        except OSError:
            if attempt == retries - 1:
                raise
            time.sleep(5 * 2**attempt)
    raise AssertionError("unreachable")


def daily_flow(day: date, measures, area_km2, get: Callable[[date], str] = fetch) -> np.ndarray:
    """Flow in mm/day for each measure, NaN where there is no complete daily value.

    `measures` holds one service id per catchment, or an empty string.
    """
    got = {}
    for row in csv.DictReader(io.StringIO(get(day))):
        if row["completeness"] == "Complete" and row["quality"] != "Missing" and row["value"]:
            got[row["measure"].rsplit("/", 1)[-1]] = float(row["value"])
    flow = np.array([got.get(m, np.nan) if m else np.nan for m in measures])
    return flow * 86.4 / np.asarray(area_km2)  # m3/s over km2 to mm/day
