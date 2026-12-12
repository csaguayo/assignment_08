
"""
geo.py — distances, and which ZIP code a point is in.

`haversine_km` is provided. You write `add_zips` and `zip_centers` with GeoPandas
(Lesson 6-4).
"""

import geopandas as gpd
import numpy as np
import pandas as pd

from .settings import LATLON_CRS, METERS_CRS


def haversine_km(lat1, lon1, lat2, lon2):
    """Straight-line distance in kilometers."""
    lat1, lon1, lat2, lon2 = (
        np.radians(np.asarray(x, dtype=float))
        for x in (lat1, lon1, lat2, lon2)
    )
    a = (
        np.sin((lat2 - lat1) / 2) ** 2
        + np.cos(lat1) * np.cos(lat2)
        * np.sin((lon2 - lon1) / 2) ** 2
    )
    km = 6371.0 * 2 * np.arcsin(np.sqrt(a))
    return km.item() if np.ndim(km) == 0 else km


def points_in_zips(
    frame: pd.DataFrame,
    lat: str,
    lon: str,
    zips: gpd.GeoDataFrame,
) -> pd.Series:
    """Return the ZIP code containing each geographic point."""
    rows = frame.dropna(subset=[lat, lon])

    points = gpd.GeoDataFrame(
        rows,
        geometry=gpd.points_from_xy(rows[lon], rows[lat]),
        crs=LATLON_CRS,
    )

    joined = gpd.sjoin(
        points,
        zips[["zip", "geometry"]],
        how="left",
        predicate="within",
    )

    joined = joined.loc[~joined.index.duplicated(keep="first")]

    return joined["zip"].reindex(frame.index)


def add_zips(
    customers: pd.DataFrame,
    zips: gpd.GeoDataFrame,
) -> pd.DataFrame:
    """Add home and work ZIP codes without changing the original DataFrame."""
    result = customers.copy()

    result["home_zip"] = points_in_zips(
        result, "home_lat", "home_lon", zips
    )

    result["work_zip"] = points_in_zips(
        result, "work_lat", "work_lon", zips
    )

    return result


def zip_centers(zips: gpd.GeoDataFrame) -> pd.DataFrame:
    """Return the geographic center of each ZIP code."""
    centers = zips.to_crs(METERS_CRS).centroid
    centers = centers.to_crs(LATLON_CRS)

    return pd.DataFrame({
        "zip": zips["zip"],
        "lat": centers.y,
        "lon": centers.x,
    })
