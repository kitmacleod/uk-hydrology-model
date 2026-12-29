"""Fixed evaluation periods and catchment folds (docs/adr/0007)."""
import numpy as np
import pandas as pd

PERIODS: dict[str, tuple[str, str]] = {
    "warmup": ("1970-10-01", "1974-12-31"),
    "validation": ("1975-01-01", "1980-12-31"),
    "train": ("1988-01-01", "1997-12-31"),
    "test": ("1998-01-01", "2008-12-31"),
    "locked": ("2009-01-01", "2022-09-30"),
}


def select(df, period: str, unlock: bool = False):
    """Rows of a date-indexed table in one period, both end days included."""
    if period == "locked" and not unlock:
        raise PermissionError("the locked period is for the final evaluation only; "
                              "pass unlock=True if this is it")
    start, end = PERIODS[period]
    return df.loc[start:end]


def folds(gauge_ids: list[str], k: int = 5, seed: int = 2026) -> dict[str, int]:
    """Assign each catchment to one of k near-equal groups, whatever the input order."""
    ids = sorted(gauge_ids)
    order = np.random.default_rng(seed).permutation(len(ids))
    return {ids[j]: int(i % k) for i, j in enumerate(order)}
