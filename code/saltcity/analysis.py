
"""
analysis.py — the tables behind the charts, and the site score.

Each function returns a small DataFrame a chart builder can draw.
"""

import geopandas as gpd
import numpy as np
import pandas as pd

from .geo import haversine_km, zip_centers
from .settings import (
    DAY_NAMES,
    NEAR_HOME,
    OPEN_HOURS,
    REASONS,
    RIVAL_KM,
    RIVAL_PENALTY,
    SERVED_KM,
    WORKDAY_REASONS,
)


def busy_table(orders: pd.DataFrame, shop: str | None = None) -> pd.DataFrame:
    """Count orders by day of the week and hour."""
    result = orders.copy()

    if shop is not None:
        result = result[result["shop"] == shop].copy()

    result["day"] = result["timestamp"].dt.day_of_week.map(
        dict(enumerate(DAY_NAMES))
    )
    result["hour"] = result["timestamp"].dt.hour

    table = result.pivot_table(
        index="day",
        columns="hour",
        values="order_id",
        aggfunc="count",
        fill_value=0,
    )

    return table.reindex(
        index=DAY_NAMES,
        columns=OPEN_HOURS,
        fill_value=0,
    )


def reason_table(visits: pd.DataFrame, shop: str | None = None) -> pd.DataFrame:
    """Count visits by reason and hour."""
    result = visits.copy()

    if shop is not None:
        result = result[result["shop"] == shop].copy()

    result["hour"] = result["hour"].astype(int)

    table = result.pivot_table(
        index="reason",
        columns="hour",
        values="order_id",
        aggfunc="count",
        fill_value=0,
    )

    return table.reindex(
        index=REASONS,
        columns=OPEN_HOURS,
        fill_value=0,
    )


def monthly_sales(orders: pd.DataFrame, by: str = "shop") -> pd.DataFrame:
    """Calculate monthly sales and order counts by shop or reason."""
    result = orders.copy()

    result["month"] = result["timestamp"].dt.strftime("%Y-%m")

    summary = (
        result.groupby(["month", by])
        .agg(
            sales=("total", "sum"),
            orders=("order_id", "count"),
        )
        .reset_index()
    )

    summary["sales"] = summary["sales"].round(2)

    return summary.sort_values(
        ["month", by]
    ).reset_index(drop=True)


def members_by_zip(customers: pd.DataFrame) -> pd.DataFrame:
    """Count loyalty members by their home ZIP code."""
    return (
        customers["home_zip"]
        .value_counts(dropna=True)
        .rename_axis("zip")
        .reset_index(name="members")
    )


def add_anchor_zip(visits: pd.DataFrame) -> pd.DataFrame:
    """Assign each visit to its relevant home or work ZIP code."""
    result = visits.copy()

    result["anchor_zip"] = np.select(
        [
            result["reason"].isin(WORKDAY_REASONS),
            result["reason"] == NEAR_HOME,
        ],
        [
            result["work_zip"],
            result["home_zip"],
        ],
        default=None,
    )

    return result


def demand_by_zip(visits: pd.DataFrame) -> pd.DataFrame:
    """Count visits anchored to each ZIP code."""
    result = add_anchor_zip(visits)

    return (
        result["anchor_zip"]
        .value_counts(dropna=True)
        .rename_axis("zip")
        .reset_index(name="visits")
    )


def site_scores(demand: pd.DataFrame, zips: gpd.GeoDataFrame,
                shops: pd.DataFrame) -> pd.DataFrame:
    """Score every ZIP as the place for shop #4, best first.  *(Provided.)*

    `demand` is demand_by_zip's table. Returns one row per ZIP in `zips`:

        zip  visits  ours_km  rival_km  served  score  rank

    - `visits`: from `demand` (0 for a ZIP that anchors none).
    - `ours_km` / `rival_km`: km from the ZIP's center (zip_centers) to the
      nearest of *our* shops / the nearest rival (`kind` in shops), rounded to 2.
    - `served`: True when `ours_km` <= settings.SERVED_KM — we already have a shop
      there, so it is not a candidate.
    - `score`: 0 when served; otherwise `visits`, times settings.RIVAL_PENALTY
      when `rival_km` <= settings.RIVAL_KM.
    - `rank`: 1 for the highest score (`score.rank(ascending=False,
      method="first")` as int), sorted by rank.

    How it works: zip_centers (yours) gives each ZIP's center; a `how="cross"`
    merge pairs every center with every shop, haversine_km measures each pair, and
    `groupby("zip")["km"].min()` keeps the nearest. It works once zip_centers and
    demand_by_zip do.
    """
    centers = zip_centers(zips).merge(demand, on="zip", how="left")
    centers["visits"] = centers["visits"].fillna(0).astype(int)

    def nearest(kind: str) -> pd.Series:
        """km from each ZIP center to the nearest shop of this `kind`, by zip."""
        spots = shops.loc[shops["kind"] == kind, ["lat", "lon"]]
        pairs = centers[["zip", "lat", "lon"]].merge(
            spots.rename(columns={"lat": "s_lat", "lon": "s_lon"}), how="cross")
        pairs["km"] = haversine_km(pairs["lat"], pairs["lon"],
                                   pairs["s_lat"], pairs["s_lon"])
        return pairs.groupby("zip")["km"].min()

    centers["ours_km"] = centers["zip"].map(nearest("ours")).round(2)
    centers["rival_km"] = centers["zip"].map(nearest("rival")).round(2)
    centers["served"] = centers["ours_km"] <= SERVED_KM
    penalty = np.where(centers["rival_km"] <= RIVAL_KM, RIVAL_PENALTY, 1.0)
    centers["score"] = np.where(centers["served"], 0.0, centers["visits"] * penalty)
    centers["rank"] = centers["score"].rank(ascending=False, method="first").astype(int)
    columns = ["zip", "visits", "ours_km", "rival_km", "served", "score", "rank"]
    return centers.sort_values("rank")[columns].reset_index(drop=True)
