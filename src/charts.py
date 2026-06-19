"""Reusable Plotly chart builders."""
from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go


COLORS = ["#38BDF8", "#818CF8", "#34D399", "#FBBF24", "#FB7185"]


def style(fig: go.Figure, title: str | None = None) -> go.Figure:
    fig.update_layout(
        title=title, template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)", font=dict(color="#CBD5E1"),
        margin=dict(l=20, r=20, t=55, b=20), hoverlabel=dict(bgcolor="#0F172A"),
        legend_title_text="",
    )
    fig.update_xaxes(gridcolor="rgba(148,163,184,.12)", zeroline=False)
    fig.update_yaxes(gridcolor="rgba(148,163,184,.12)", zeroline=False)
    return fig


def ranking_bar(df: pd.DataFrame, metric: str, title: str, top_n: int = 15, percent: bool = False) -> go.Figure:
    data = df[["ticker", metric]].dropna().sort_values(metric).tail(top_n)
    fig = px.bar(data, x=metric, y="ticker", orientation="h", color=metric,
                 color_continuous_scale=["#1E3A8A", "#38BDF8"])
    fig.update_coloraxes(showscale=False)
    fig.update_traces(hovertemplate="%{y}: %{x:.1%}<extra></extra>" if percent else "%{y}: %{x:,.2f}<extra></extra>")
    fig.update_xaxes(tickformat=".0%" if percent else "~s")
    return style(fig, title)


def scatter(df: pd.DataFrame, x: str, y: str, title: str, size: str = "market_cap") -> go.Figure:
    columns = ["ticker", "sector", x, y] + ([size] if size in df.columns else [])
    data = df[columns].dropna(subset=[x, y]).copy()
    if size in data:
        data[size] = data[size].clip(lower=0)
    fig = px.scatter(data, x=x, y=y, text="ticker", color="sector",
                     size=size if size in data and data[size].gt(0).any() else None,
                     hover_name="ticker", size_max=45)
    fig.update_traces(textposition="top center")
    return style(fig, title)


def heatmap(df: pd.DataFrame, metrics: list[str], title: str) -> go.Figure:
    data = df.set_index("ticker")[metrics].apply(pd.to_numeric, errors="coerce")
    normalized = (data - data.mean()) / data.std().replace(0, 1)
    fig = px.imshow(normalized, aspect="auto", color_continuous_scale="RdYlGn", color_continuous_midpoint=0,
                    labels={"color": "Z-score"})
    return style(fig, title)


def multi_line(history: pd.DataFrame, columns: list[str], title: str, percent: bool = False) -> go.Figure:
    available = [c for c in columns if c in history and history[c].notna().any()]
    data = history.reset_index().melt(id_vars="Year", value_vars=available, var_name="Metric", value_name="Value")
    fig = px.line(data, x="Year", y="Value", color="Metric", markers=True, color_discrete_sequence=COLORS)
    fig.update_yaxes(tickformat=".0%" if percent else "~s")
    return style(fig, title)


def score_breakdown(df: pd.DataFrame, top_n: int = 10) -> go.Figure:
    categories = ["growth_score", "profitability_score", "cash_flow_score", "balance_sheet_score", "valuation_score"]
    data = df.nlargest(top_n, "quality_score")[["ticker"] + categories].melt("ticker", var_name="Category", value_name="Score")
    data["Category"] = data["Category"].str.replace("_score", "", regex=False).str.replace("_", " ").str.title()
    fig = px.bar(data, x="ticker", y="Score", color="Category", barmode="group", color_discrete_sequence=COLORS)
    return style(fig, "Category Score Breakdown")

