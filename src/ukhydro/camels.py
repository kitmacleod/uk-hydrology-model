"""Download and read CAMELS-GB v2 (daily data for 671 British catchments).

Gauge ids are strings everywhere. Missing values stay NaN; nothing is filled.
"""
import csv
import hashlib
import io
import json
import sys
import time
import urllib.request
import zipfile
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd

BASE = "https://catalogue.ceh.ac.uk/datastore/eidchub/9a46d428-958f-4ac1-86eb-94eee70c0955/"
# The list of files and their checksums is published only inside this zip.
SUPPORTING = "https://data-package.ceh.ac.uk/sd/9a46d428-958f-4ac1-86eb-94eee70c0955.zip"
DAILY = "Catchment_Timeseries/hydro-meteorological/daily"
MAX_CONNECTIONS = 4


def _fetch(url: str) -> bytes:
    with urllib.request.urlopen(url, timeout=120) as r:
        return r.read()


def download(dest: Path, include_hourly: bool = False,
             fetch: Callable[[str], bytes] = _fetch, retries: int = 4) -> None:
    """Copy the dataset to `dest`, checking every file against its published SHA-256.

    Files already present and intact are kept, so a stopped download can be resumed.
    """
    dest = Path(dest)
    with zipfile.ZipFile(io.BytesIO(fetch(SUPPORTING))) as z:
        name = next(n for n in z.namelist() if n.endswith("ro-crate-metadata.json"))
        graph = json.loads(z.read(name))["@graph"]
    files = [(e["@id"].removeprefix("data/"), e["sha256"]) for e in graph
             if e["@id"].startswith("data/") and "sha256" in e]
    if not files:
        raise ValueError("the published file list names no data files")
    if not include_hourly:
        files = [f for f in files if "hourly" not in f[0].lower()]

    def get(item: tuple[str, str]) -> None:
        name, want = item
        path = dest / name
        if path.exists() and hashlib.sha256(path.read_bytes()).hexdigest() == want:
            return
        for attempt in range(retries):
            if attempt:
                time.sleep(2**attempt)
            try:
                body = fetch(BASE + name)
            except OSError:
                if attempt == retries - 1:
                    raise
                continue
            if hashlib.sha256(body).hexdigest() == want:
                path.parent.mkdir(parents=True, exist_ok=True)
                part = path.with_name(path.name + ".part")
                part.write_bytes(body)
                part.replace(path)
                return
        raise ValueError(f"{name}: checksum does not match the published one")

    with ThreadPoolExecutor(MAX_CONNECTIONS) as pool:
        list(pool.map(get, files))


def _read_attributes(path: Path) -> pd.DataFrame:
    """Read one table, rejoining commas the publisher left unquoted in the last column."""
    with open(path, newline="", encoding="utf-8-sig") as f:
        header, *rows = csv.reader(f)
    n = len(header)
    fixed = []
    for row in rows:
        if not row:
            continue
        if len(row) < n:
            raise ValueError(f"{path.name}: gauge {row[0]} has {len(row)} of {n} columns")
        fixed.append(row[: n - 1] + [",".join(row[n - 1:])])
    df = pd.DataFrame(fixed, columns=header).replace({"NaN": None, "NA": None, "": None})
    ids = df.pop("gauge_id")
    for col in df:
        try:
            df[col] = pd.to_numeric(df[col])
        except ValueError:
            pass  # a text column
    return df.set_index(pd.Index(ids.astype(str), name="gauge_id"))


def load_attributes(root: Path) -> pd.DataFrame:
    """All per-catchment attribute tables side by side, indexed by gauge id."""
    tables = []
    for path in sorted((Path(root) / "Catchment_Attributes").glob("*.csv")):
        if "groundwaterwell" in path.name.replace("_", "").lower():
            continue  # one row per well, not per catchment
        tables.append(_read_attributes(path))
    if not tables:
        raise FileNotFoundError(f"no attribute tables under {root}")
    out = pd.concat(tables, axis=1)
    return out.loc[:, ~out.columns.duplicated()]


def gauge_ids(root: Path) -> list[str]:
    """Every catchment with a daily file."""
    return sorted(f.name.split("_timeseries_")[1].split("_")[0]
                  for f in (Path(root) / DAILY).glob("*_daily_timeseries_*.csv"))


def load_daily(root: Path, gauge_id: str) -> pd.DataFrame:
    """Daily weather and flow (mm/day, `discharge_spec`) for one catchment."""
    found = list((Path(root) / DAILY).glob(f"*_daily_timeseries_{gauge_id}_*.csv"))
    if len(found) != 1:
        raise KeyError(f"gauge {gauge_id}: {len(found)} daily files found")
    return pd.read_csv(found[0], parse_dates=["date"], index_col="date")


if __name__ == "__main__":
    download(Path(sys.argv[1]))
