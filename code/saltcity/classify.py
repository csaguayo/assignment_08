
"""
classify.py — why did each visit happen?

Classifies customer visits using time of day, weekday,
distance from home and work, and commute detour.
"""

import numpy as np
import pandas as pd

from .settings import (
    DURING_WORK,
    NEAR_HOME,
    ON_THE_WAY_HOME,
    ON_THE_WAY_TO_WORK,
    OTHER,
)

# Time thresholds
WORK_STARTS_BY = 10.0
WORK_ENDS_BY = 15.5
EVENING_ENDS_BY = 19.5

# Distance thresholds in kilometers
MAX_HOME_DISTANCE = 3.0
MAX_WORK_DISTANCE = 2.0
MAX_COMMUTE_DETOUR = 2.0


def classify_visits(visits: pd.DataFrame) -> pd.DataFrame:
    """Assign a reason to each visit using time and geographic features."""
    result = visits.copy()

    weekday = result["weekday"]
    hour = result["hour"]
    has_work = result["has_work"]

    near_home = result["d_home"] <= MAX_HOME_DISTANCE
    near_work = result["d_work"] <= MAX_WORK_DISTANCE
    on_commute = result["detour"] <= MAX_COMMUTE_DETOUR

    result["reason"] = np.select(
        [
            weekday
            & has_work
            & on_commute
            & (hour < WORK_STARTS_BY),

            weekday
            & has_work
            & near_work
            & (hour >= WORK_STARTS_BY)
            & (hour < WORK_ENDS_BY),

            weekday
            & has_work
            & on_commute
            & (hour >= WORK_ENDS_BY)
            & (hour < EVENING_ENDS_BY),

            near_home,
        ],
        [
            ON_THE_WAY_TO_WORK,
            DURING_WORK,
            ON_THE_WAY_HOME,
            NEAR_HOME,
        ],
        default=OTHER,
    )

    return result
