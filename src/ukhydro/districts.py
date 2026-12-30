"""Monthly gauge-based rain for nine Met Office districts, published within days.

The totals come from HadUK-Grid, so they tie live weather to measured rain without waiting for
the grids themselves, which are released once a year. The latest months are provisional.
"""
import urllib.request

import numpy as np
import pandas as pd

BASE = "https://www.metoffice.gov.uk/pub/data/weather/uk/climate/datasets/Rainfall/date/"
NAMES = ["Scotland_N", "Scotland_E", "Scotland_W", "England_E_and_NE", "England_NW_and_N_Wales",
         "Midlands", "East_Anglia", "England_SW_and_S_Wales", "England_SE_and_Central_S"]


def parse(text: str) -> pd.Series:
    """Monthly rain in mm. The file has a row for each year, then 12 months, then seasons."""
    lines = text.splitlines()
    first = next(i for i, line in enumerate(lines) if line.lower().startswith("year")) + 1
    out = {}
    for line in lines[first:]:
        year, *values = line.split()
        for month, value in enumerate(values[:12], 1):
            if value != "---":
                out[pd.Period(f"{year}-{month:02d}", "M")] = float(value)
    return pd.Series(out)


def load() -> pd.DataFrame:
    """Rain by month and district, up to the last month that has ended."""
    def get(name):
        request = urllib.request.Request(f"{BASE}{name}.txt", headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(request, timeout=60) as r:
            return parse(r.read().decode())
    table = pd.DataFrame({name: get(name) for name in NAMES})
    return table[table.index < pd.Timestamp.now("UTC").tz_localize(None).to_period("M")]


def monthly(day, rain) -> pd.DataFrame:
    """Totals for the months that `day` covers completely, by (month, catchment)."""
    period = pd.DatetimeIndex(np.asarray(day, "datetime64[ns]")).to_period("M")
    table = pd.DataFrame(rain).groupby(period)
    whole = table.size() == table.size().index.days_in_month
    return table.sum()[whole]


def assign(gauged: pd.DataFrame, districts: pd.DataFrame) -> np.ndarray:
    """The district whose monthly rain each catchment follows most closely."""
    both = districts.loc[gauged.index]
    return np.array([both.corrwith(gauged[c]).idxmax() for c in gauged])


def expected(gauged: pd.DataFrame, districts: pd.DataFrame, member) -> pd.DataFrame:
    """Measured rain over our catchments in each district, for every month on record.

    Our catchments do not sample a district evenly. Their usual share of its rain, from the
    months in `gauged`, turns the district's total into theirs.
    """
    out = {}
    for name in np.unique(member):
        ours = gauged.loc[:, member == name].mean(axis=1)
        out[name] = districts[name] * ours.sum() / districts.loc[ours.index, name].sum()
    return pd.DataFrame(out)


def factors(rain: pd.DataFrame, wanted: pd.DataFrame, member) -> np.ndarray:
    """What to multiply each catchment's rain by so that district totals match over all months."""
    months = rain.index.intersection(wanted.index)
    out = np.ones(rain.shape[1])
    for name in wanted:
        ours = rain.loc[months].loc[:, member == name].mean(axis=1)
        out[member == name] = wanted.loc[months, name].sum() / ours.sum()
    return out
