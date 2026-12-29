"""Skill scores for daily flow, as (observed, simulated) date-indexed series.

Days without an observation are skipped. A missing simulated value on an observed
day makes the score NaN, so that it cannot pass unnoticed.
"""
import numpy as np
import pandas as pd

MIN_DAYS_FOR_PEAK = 330


def _pair(obs: pd.Series, sim: pd.Series) -> tuple[np.ndarray, np.ndarray]:
    sim = sim.reindex(obs.index)
    seen = obs.notna().to_numpy()
    return obs.to_numpy(float)[seen], sim.to_numpy(float)[seen]


def nse(obs: pd.Series, sim: pd.Series) -> float:
    """Nash-Sutcliffe efficiency."""
    o, s = _pair(obs, sim)
    if len(o) < 2 or o.std() == 0:
        return float("nan")
    return float(1 - ((s - o) ** 2).sum() / ((o - o.mean()) ** 2).sum())


def kge(obs: pd.Series, sim: pd.Series) -> float:
    """Kling-Gupta efficiency, 2009 form: correlation, ratio of standard deviations, ratio of means."""
    o, s = _pair(obs, sim)
    if len(o) < 2 or o.std() == 0:
        return float("nan")
    # A constant simulation has no defined correlation; count it as none.
    r = 0.0 if s.std() == 0 else np.corrcoef(o, s)[0, 1]
    return float(1 - np.sqrt((r - 1) ** 2 + (s.std() / o.std() - 1) ** 2 + (s.mean() / o.mean() - 1) ** 2))


def _bias(o: np.ndarray, s: np.ndarray) -> float:
    return float(100 * (s.sum() - o.sum()) / o.sum()) if o.sum() > 0 else float("nan")


def pbias(obs: pd.Series, sim: pd.Series) -> float:
    """Percentage bias in total flow; positive means too much water."""
    return _bias(*_pair(obs, sim))


def low_flow_bias(obs: pd.Series, sim: pd.Series) -> float:
    """Percentage bias on days at or below the observed flow exceeded 90% of the time."""
    o, s = _pair(obs, sim)
    if not len(o):
        return float("nan")
    low = o <= np.quantile(o, 0.1)
    return _bias(o[low], s[low])


def peak_error(obs: pd.Series, sim: pd.Series) -> float:
    """Median percentage error in the largest observed flow of each water year.

    The simulated peak may fall a day either side. Water years (October to September)
    with fewer than 330 observed days are left out, since their peak may be unseen.
    """
    sim = sim.reindex(obs.index)
    near = sim.rolling(3, center=True, min_periods=1).max()
    errors = []
    for _, year in obs.groupby((obs.index + pd.DateOffset(months=3)).year):
        if year.count() < MIN_DAYS_FOR_PEAK or year.max() <= 0:
            continue
        day = year.idxmax()
        errors.append(100 * (near[day] / year[day] - 1))
    return float(np.median(errors)) if errors else float("nan")
