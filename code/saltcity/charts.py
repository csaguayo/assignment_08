
"""
charts.py — every chart on the dashboard, built by a function that returns it.
"""

import folium
import geopandas as gpd
import matplotlib.pyplot as plt
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import seaborn as sns
from matplotlib.figure import Figure

from .settings import REASON_COLORS, REASONS, SYRACUSE


def make_heatmap(table: pd.DataFrame, title: str) -> Figure:
    """Create a heatmap showing counts by hour and category."""
    fig, ax = plt.subplots(figsize=(11, 3.6))

    sns.heatmap(
        table,
        ax=ax,
        cmap="YlOrBr",
        linewidths=0.5,
    )

    ax.set_title(title)
    ax.set_xlabel("Hour of the day")
    ax.set_ylabel("")

    fig.tight_layout()

    return fig


def make_violin(frame: pd.DataFrame, by: str = "shop") -> Figure:
    """Show the distribution of order totals by shop or reason."""
    fig, ax = plt.subplots(figsize=(11, 4))

    if by == "reason":
        order = [
            reason for reason in REASONS
            if reason in frame[by].unique()
        ]
    else:
        order = sorted(frame[by].dropna().unique())

    sns.violinplot(
        data=frame,
        x=by,
        y="total",
        order=order,
        ax=ax,
        cut=0,
    )

    ax.set_title(f"What an order comes to, by {by}")
    ax.set_ylabel("Order total ($)")
    ax.set_xlabel("")

    fig.tight_layout()

    return fig


def make_trend(
    monthly: pd.DataFrame,
    by: str = "shop",
    value: str = "sales",
) -> go.Figure:
    """Create an interactive monthly trend chart."""
    options = {}

    if by == "reason":
        options["color_discrete_map"] = REASON_COLORS

    fig = px.line(
        monthly,
        x="month",
        y=value,
        color=by,
        markers=True,
        title=f"Monthly {value} by {by}",
        **options,
    )

    return fig


def make_shop_map(
    shops: pd.DataFrame,
    orders: pd.DataFrame,
) -> folium.Map:
    """Map existing coffee shops and their competitors."""
    fmap = folium.Map(
    location=SYRACUSE,
    zoom_start=12,
    tiles="CartoDB positron",
)
    revenue = orders.groupby("shop")["total"].sum()
    largest_revenue = revenue.max() if not revenue.empty else 0

    for _, shop in shops.iterrows():
        name = shop["shop"]
        location = [shop["lat"], shop["lon"]]

        if shop["kind"] == "ours":
            shop_revenue = revenue.get(name, 0)

            radius = (
                6 + 18 * shop_revenue / largest_revenue
                if largest_revenue > 0
                else 6
            )

            folium.CircleMarker(
                location=location,
                radius=radius,
                color="green",
                fill=True,
                fill_color="green",
                fill_opacity=0.7,
                popup=f"{name}: ${shop_revenue:,.2f}",
                tooltip=name,
            ).add_to(fmap)

        else:
            folium.Marker(
                location=location,
                icon=folium.Icon(color="red"),
                popup=name,
                tooltip=name,
            ).add_to(fmap)

    return fmap


def make_choropleth(
    zips: gpd.GeoDataFrame,
    table: pd.DataFrame,
    column: str,
    title: str,
    shops: pd.DataFrame | None = None,
) -> go.Figure:
    """Map geographic values by ZIP code."""
    values = zips[["zip"]].merge(
        table[["zip", column]],
        on="zip",
        how="left",
    )

    values[column] = values[column].fillna(0)

    fig = px.choropleth_map(
        values,
        geojson=zips.__geo_interface__,
        locations="zip",
        featureidkey="properties.zip",
        color=column,
        color_continuous_scale="Oranges",
        map_style="carto-positron",
        center={"lat": 43.06, "lon": -76.14},
        zoom=9.5,
        opacity=0.75,
        title=title,
    )

    if shops is not None:
        colors = shops["kind"].map({
            "ours": "green",
            "rival": "red",
        })

        fig.add_scattermap(
            lat=shops["lat"],
            lon=shops["lon"],
            text=shops["shop"],
            mode="markers",
            marker={
                "size": 11,
                "color": colors.tolist(),
            },
            name="shops",
        )

    return fig


def close(fig: Figure) -> None:
    """Free a matplotlib Figure once Streamlit has drawn it.  *(Provided.)*"""
    plt.close(fig)
