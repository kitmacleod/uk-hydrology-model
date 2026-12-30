"""Skill scores for daily flow, as (observed, simulated) date-indexed series.

Days without an observation are skipped. A missing simulated value on an observed
day makes the score NaN, so that it cannot pass unnoticed.
"""
import numpy as np
import pandas as pd
from scipy.signal import lfilter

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


def _kge_parts(obs: pd.Series, sim: pd.Series) -> tuple[float, float, float]:
    o, s = _pair(obs, sim)
    if len(o) < 2 or o.std() == 0:
        return (float("nan"),) * 3
    # A constant simulation has no defined correlation; count it as none.
    r = 0.0 if s.std() == 0 else float(np.corrcoef(o, s)[0, 1])
    return r, float(s.std() / o.std()), float(s.mean() / o.mean())


def kge(obs: pd.Series, sim: pd.Series) -> float:
    """Kling-Gupta efficiency, 2009 form: correlation, ratio of standard deviations, ratio of means."""
    r, alpha, beta = _kge_parts(obs, sim)
    return float(1 - np.sqrt((r - 1) ** 2 + (alpha - 1) ** 2 + (beta - 1) ** 2))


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


def kge_r(obs: pd.Series, sim: pd.Series) -> float:
    """Timing part of KGE: correlation of observed and simulated flow."""
    return _kge_parts(obs, sim)[0]


def kge_alpha(obs: pd.Series, sim: pd.Series) -> float:
    """Variability part of KGE: simulated over observed standard deviation."""
    return _kge_parts(obs, sim)[1]


def kge_beta(obs: pd.Series, sim: pd.Series) -> float:
    """Volume part of KGE: simulated over observed mean."""
    return _kge_parts(obs, sim)[2]


def _logs(o: np.ndarray, s: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Logs of flow, after adding 1% of mean observed flow so that dry days count."""
    add = 0.01 * o.mean()
    return np.log(o + add), np.log(s + add)


def log_nse(obs: pd.Series, sim: pd.Series) -> float:
    """Nash-Sutcliffe efficiency of log flow, which gives low flows their due weight."""
    o, s = _pair(obs, sim)
    if len(o) < 2 or o.std() == 0:
        return float("nan")
    o, s = _logs(o, s)
    return float(1 - ((s - o) ** 2).sum() / ((o - o.mean()) ** 2).sum())


def fdc_high(obs: pd.Series, sim: pd.Series) -> float:
    """Percentage bias in the highest 2% of flows, each series ranked by itself."""
    o, s = (np.sort(x)[::-1] for x in _pair(obs, sim))
    n = int(np.ceil(0.02 * len(o)))
    return _bias(o[:n], s[:n])


def fdc_mid(obs: pd.Series, sim: pd.Series) -> float:
    """Percentage bias in the slope of the log flow duration curve from 20% to 70% exceedance.

    Positive means the simulated river is flashier than the observed one.
    """
    o, s = _pair(obs, sim)
    if len(o) < 2 or o.mean() <= 0 or np.isnan(s).any():
        return float("nan")
    slopes = [np.quantile(x, 0.8) - np.quantile(x, 0.3) for x in _logs(o, s)]
    return float(100 * (slopes[1] / slopes[0] - 1)) if slopes[0] > 0 else float("nan")


def fdc_low(obs: pd.Series, sim: pd.Series) -> float:
    """Percentage bias in the lowest 30% of flows, each series ranked by itself, without logs.

    Positive means too much water at low flow.
    """
    o, s = (np.sort(x) for x in _pair(obs, sim))
    n = int(np.ceil(0.3 * len(o)))
    return _bias(o[:n], s[:n])


def _baseflow(q: np.ndarray, alpha: float = 0.925, passes: int = 3) -> np.ndarray:
    """Slow part of flow: Lyne and Hollick filter, run forward, backward, forward.

    The ends are reflected by 30 days, as in Ladson et al. (2013).
    """
    pad = 30
    x = np.concatenate([q[pad:0:-1], q, q[-2:-pad - 2:-1]])
    for _ in range(passes):
        gain = (1 + alpha) / 2
        quick = lfilter([gain, -gain], [1, -alpha], x - x[0])
        x = np.where(quick > 0, x - quick, x)[::-1]
    # An odd number of passes leaves the series reversed.
    return x[::-1][pad:-pad] if passes % 2 else x[pad:-pad]


MIN_RUN_FOR_BASEFLOW = 90


def bfi_error(obs: pd.Series, sim: pd.Series) -> float:
    """Simulated minus observed baseflow index.

    The filter needs unbroken flow, so both series are split at gaps in the observations
    and runs under 90 days are left out.
    """
    sim = sim.reindex(obs.index)
    seen = obs.notna()
    base, total = np.zeros(2), np.zeros(2)
    for _, run in obs[seen].groupby((~seen).cumsum()[seen]):
        if len(run) < MIN_RUN_FOR_BASEFLOW:
            continue
        pair = [run.to_numpy(float), sim[run.index].to_numpy(float)]
        base += [_baseflow(q).sum() for q in pair]
        total += [q.sum() for q in pair]
    if not (total > 0).all():  # also when the simulation has gaps
        return float("nan")
    index = base / total
    return float(index[1] - index[0])


def peak_timing(obs: pd.Series, sim: pd.Series, window: int = 7) -> float:
    """Average days between the largest observed flow of each water year and the simulated peak.

    The simulated peak is the largest flow within a week either side. Early and late count
    alike. Years with fewer than 330 observed days are left out.
    """
    sim = sim.reindex(obs.index)
    days = []
    for _, year in obs.groupby((obs.index + pd.DateOffset(months=3)).year):
        if year.count() < MIN_DAYS_FOR_PEAK or year.max() <= 0:
            continue
        day = year.idxmax()
        near = sim.loc[day - pd.Timedelta(days=window):day + pd.Timedelta(days=window)]
        if near.isna().any():
            return float("nan")
        days.append(abs((near.idxmax() - day).days))
    return float(np.mean(days)) if days else float("nan")
