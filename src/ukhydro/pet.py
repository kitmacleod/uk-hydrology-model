"""Potential evaporation from air temperature and the time of year.

Uses the formula of Oudin et al. (2005, J. Hydrology 303, 290-306), scaled month by month in
each catchment so that its average matches CHESS potential evaporation, which HBV was
calibrated on.
"""
import numpy as np


def sunshine(latitude, day_of_year) -> np.ndarray:
    """Evaporation (mm/day) that the sun's energy above the atmosphere could drive.

    Returns (day, catchment). Equations 21 to 25 of FAO Irrigation and Drainage Paper 56.
    """
    phi = np.radians(np.asarray(latitude, float))[None, :]
    angle = 2 * np.pi * np.asarray(day_of_year, float)[:, None] / 365
    tilt = 0.409 * np.sin(angle - 1.39)
    sunset = np.arccos(np.clip(-np.tan(phi) * np.tan(tilt), -1, 1))
    energy = (24 * 60 / np.pi * 0.0820 * (1 + 0.033 * np.cos(angle))
              * (sunset * np.sin(phi) * np.sin(tilt) + np.cos(phi) * np.cos(tilt) * np.sin(sunset)))
    return energy / 2.45


def oudin(temperature, latitude, day_of_year) -> np.ndarray:
    """Unscaled potential evaporation, mm/day, shaped (day, catchment)."""
    return sunshine(latitude, day_of_year) * np.maximum(np.asarray(temperature) + 5, 0) / 100


def monthly_scale(raw, target, month) -> np.ndarray:
    """What to multiply by in each month so that averages match: (12, catchment)."""
    month = np.asarray(month)
    return np.stack([np.nanmean(target[month == m], 0) / np.nanmean(raw[month == m], 0)
                     for m in range(1, 13)])
