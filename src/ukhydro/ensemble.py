"""Average the simulations of several models, and score the result.

    python -m ukhydro.ensemble DATA_ROOT OUT.csv HBV_LOCAL.nc TOPMODEL_LOCAL.nc
"""
import argparse
from pathlib import Path

import xarray as xr

from ukhydro.calibrate import score


def mean(members: list[xr.Dataset]) -> xr.Dataset:
    """Equal-weight mean flow. Every member must cover the same catchments and days."""
    members = [m.sortby("gauge_id") for m in members]
    members = xr.align(*members, join="exact")
    return sum(m[["q_sim"]] for m in members) / len(members)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("root", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("members", type=Path, nargs="+")
    args = ap.parse_args()
    sims = mean([xr.open_dataset(path).load() for path in args.members])
    score(sims, args.root).to_csv(args.out, float_format="%.4f")


if __name__ == "__main__":
    main()
