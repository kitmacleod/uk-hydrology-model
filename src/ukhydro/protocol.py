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


def regions(gauge_ids: list[str], k: int = 10) -> dict[str, int]:
    """Assign each catchment to one of k regions, never splitting a hydrometric area.

    A gauge number starts with its hydrometric area. Those are numbered in order around the
    coast of Great Britain, so consecutive areas are neighbours. Two islands are numbered
    out of order: the Isle of Wight (101) goes beside Hampshire (42), and Anglesey (102)
    beside north-west Wales (65).
    """
    def area(g: str) -> float:
        a = int(g[:-3])
        return {101: 42.5, 102: 65.5}.get(a, a)

    ids = sorted(gauge_ids, key=lambda g: (area(g), g))
    sizes = pd.Series([area(g) for g in ids]).value_counts(sort=False).sort_index()
    middle = sizes.cumsum() - sizes / 2  # place each area by its middle catchment
    label = (middle * k // len(ids)).astype(int)
    return {g: int(label[area(g)]) for g in ids}
