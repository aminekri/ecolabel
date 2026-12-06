"""Nutri-Score style grade A-E for a footprint (CLAUDE.md section 4.1).

    co2_points   = number of thresholds.co2_g   strictly below the value   (0..4)
    water_points = same with thresholds.water_ml
    points       = floor((co2_points + water_points) / 2 + 0.5)            # round half up
    waste penalty: an option keeping >= 95 % of the task quality saves >= 50 % CO2 -> +1, >= 80 % -> +2
    grade        = "ABCDE"[min(points, 4)]

The thresholds are the quintiles of the dataset's 191 (model, length) pairs (grade_thresholds.json).
``engine_logic.js`` is the JS twin of this file: keep the two in sync.
"""
from __future__ import annotations

import math
from bisect import bisect_left

from .config import TABLES

THRESHOLDS: dict = TABLES["grade_thresholds"]
CO2_CUTS: list = THRESHOLDS["co2_g"]
WATER_CUTS: list = THRESHOLDS["water_ml"]
GRADES: list = THRESHOLDS["grades"]  # ["A", "B", "C", "D", "E"]

# Waste penalty tiers: (minimum share of CO2 saved by a >= 95 %-quality alternative, extra points)
WASTE_TIERS = ((0.8, 2), (0.5, 1))


def points(value: float, cuts: list) -> int:
    """Number of cuts strictly below ``value`` (0..len(cuts)), like ``np.searchsorted(cuts, v, side='left')``."""
    if not (value >= 0):  # also rejects NaN
        raise ValueError(f"value must be a number >= 0, got {value!r}")
    return bisect_left(cuts, value)


def grade_points(co2_g: float, water_ml: float, waste_saving: float = 0.0) -> int:
    """Total points 0..4 (A..E).  ``waste_saving`` is a fraction in 0..1, not a percentage."""
    base = (points(co2_g, CO2_CUTS) + points(water_ml, WATER_CUTS)) / 2
    pts = math.floor(base + 0.5)  # round half up
    for min_saving, extra in WASTE_TIERS:
        if waste_saving >= min_saving:
            pts += extra
            break
    return min(pts, len(GRADES) - 1)


def grade(co2_g: float, water_ml: float, waste_saving: float = 0.0) -> str:
    """Grade letter for a footprint.

    ``waste_saving``: fraction (0..1) of CO2 that a >= 95 %-quality alternative would have saved.
    """
    return GRADES[grade_points(co2_g, water_ml, waste_saving)]


def grade_range(co2_range: tuple, water_range: tuple, waste_saving: float = 0.0) -> tuple[str, str]:
    """(best, worst) grade over the min and max utilisation scenarios (``footprint()['co2_range']`` etc.)."""
    best = grade(co2_range[0], water_range[0], waste_saving)
    worst = grade(co2_range[1], water_range[1], waste_saving)
    return best, worst
