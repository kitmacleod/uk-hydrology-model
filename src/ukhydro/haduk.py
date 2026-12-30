"""Daily catchment rain and temperature from HadUK-Grid (Met Office, via CEDA).

    python -m ukhydro.haduk BOUNDARIES.shp OUT.npz 2022-10 2025-12

Files need a free CEDA account. Put an access token, which lasts three days, in CEDA_TOKEN.
"""
import argparse
import calendar
import os
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import netCDF4
import numpy as np

from ukhydro.grids import HADUK, average, catchment_weights

VERSION, RELEASED = "v1.3.2.ceda", "v20260512"
BASE = f"https://dap.ceda.ac.uk/badc/ukmo-hadobs/data/insitu/MOHC/HadOBS/HadUK-Grid/{VERSION}/1km"
FIELDS = ("rainfall", "tasmax", "tasmin")


class _NoLogin(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise PermissionError("CEDA asked for a login: the token is missing or has expired")


def fetch(field: str, year: int, month: int) -> bytes:
    last = calendar.monthrange(year, month)[1]
    url = (f"{BASE}/{field}/day/{RELEASED}/{field}_hadukgrid_uk_1km_day_"
           f"{year}{month:02d}01-{year}{month:02d}{last}.nc")
    request = urllib.request.Request(url)
    if token := os.environ.get("CEDA_TOKEN"):
        request.add_header("Authorization", f"Bearer {token}")
    with urllib.request.build_opener(_NoLogin).open(request, timeout=300) as r:
        return r.read()


def month_average(body: bytes, field: str, w) -> np.ndarray:
    with netCDF4.Dataset("memory", memory=body) as d:
        if (abs(float(d["projection_x_coordinate"][0]) - HADUK.x0) > 1
                or abs(float(d["projection_y_coordinate"][0]) - HADUK.y0) > 1):
            raise ValueError("unexpected HadUK-Grid layout")
        return np.stack([average(np.ma.filled(day.astype(np.float32), np.nan), w)
                         for day in d[field][:]])


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("boundaries", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("first")
    ap.add_argument("last")
    args = ap.parse_args()
    ids, w = catchment_weights(args.boundaries, HADUK)
    months = np.arange(np.datetime64(args.first), np.datetime64(args.last) + 1).tolist()
    jobs = [(f, m.year, m.month) for f in FIELDS for m in months]
    with ThreadPoolExecutor(3) as pool:
        # Files are averaged one at a time, in order: netCDF cannot be used from threads.
        parts = [month_average(body, job[0], w)
                 for job, body in zip(jobs, pool.map(lambda j: fetch(*j), jobs))]
    n = len(months)
    rain, high, low = (np.concatenate(parts[i * n:(i + 1) * n]) for i in range(3))
    first = np.datetime64(args.first, "D")
    np.savez_compressed(args.out, gauge_id=ids, day=first + np.arange(len(rain)),
                        rain=rain.astype(np.float32), temperature=((high + low) / 2).astype(np.float32))


if __name__ == "__main__":
    main()
