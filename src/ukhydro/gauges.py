"""Daily mean flow from the live services for England and Scotland.

England: the Environment Agency's hydrology service. Scotland: SEPA's time series service.
Both are under the Open Government Licence. Values are provisional and can be revised. A day
runs from 09:00 to 09:00 and carries its first date, as in CAMELS-GB and the model.

A catchment's series is written as "ea:" or "sepa:" and the service's own id.
"""
import csv
import io
import json
import time
import urllib.request
from collections.abc import Callable
from datetime import date

import numpy as np

EA = ("https://environment.data.gov.uk/hydrology/data/readings.csv?period=86400"
      "&observedProperty=waterFlow&_limit={limit}&mineq-date={first}&maxeq-date={last}")
EA_LIMIT = 100_000  # about 1,000 gauges report each day
SEPA = ("https://timeseries.sepa.org.uk/KiWIS/KiWIS?service=kisters&type=queryServices"
        "&datasource=0&format=json&request=getTimeseriesValues&returnfields=Timestamp,Value"
        "&ts_id={ids}&from={first}T00:00:00Z&to={last}T23:59:59Z")
TIMEOUT = 60


def fetch(url: str, retries: int = 2) -> str:
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(url, timeout=TIMEOUT) as r:
                return r.read().decode()
        except OSError:
            if attempt == retries - 1:
                raise
            time.sleep(10)
    raise AssertionError("unreachable")


def _england(first: date, last: date, ids: list[str], get) -> list[tuple[str, str, float]]:
    """(series, date, m3/s). One request returns every gauge, so `ids` is not needed."""
    lines = list(csv.DictReader(io.StringIO(get(EA.format(limit=EA_LIMIT, first=first, last=last)))))
    if len(lines) >= EA_LIMIT:
        raise ValueError("the Environment Agency's answer was cut short")
    return [(r["measure"].rsplit("/", 1)[-1], r["date"], float(r["value"])) for r in lines
            if r["value"] and r["completeness"] == "Complete" and r["quality"] != "Missing"]


def _scotland(first: date, last: date, ids: list[str], get) -> list[tuple[str, str, float]]:
    answer = json.loads(get(SEPA.format(ids=",".join(ids), first=first, last=last)))
    if isinstance(answer, dict):  # errors come back as an object, not a list
        raise ValueError(f"SEPA: {answer.get('message')}")
    return [(s["ts_id"], when[:10], float(value)) for s in answer for when, value in s["data"]
            if value is not None]


SOURCES = {"ea": ("Environment Agency", _england), "sepa": ("SEPA", _scotland)}


def daily_flows(days, series, area_km2, get: Callable[[str], str] = fetch
                ) -> tuple[np.ndarray, list[str]]:
    """Flow in mm/day, shaped (day, catchment), for consecutive `days`, and any problems.

    `series` holds one entry per catchment, or an empty string. Days without a value are NaN.
    If one service fails, the other's values are still returned.
    """
    days = np.asarray(days, "datetime64[D]")
    row = {str(d): i for i, d in enumerate(days)}
    column = {str(s): i for i, s in enumerate(series) if s}
    flow, problems = np.full((len(days), len(series)), np.nan), []
    for source, (label, read) in SOURCES.items():
        ids = [s.split(":", 1)[1] for s in column if s.startswith(source + ":")]
        if not ids:
            continue
        try:
            for name, day, value in read(days[0].item(), days[-1].item(), ids, get):
                i, j = row.get(day), column.get(f"{source}:{name}")
                if i is not None and j is not None:
                    flow[i, j] = value
        except (OSError, KeyError, ValueError) as e:  # flows are a check, not a model input
            problems.append(f"{label} flows not updated: {type(e).__name__}: {e}")
    return flow * 86.4 / np.asarray(area_km2), problems  # m3/s over km2 to mm/day
