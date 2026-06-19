"""Formatting and safe-math helpers used throughout the dashboard."""
from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd


def safe_divide(numerator: Any, denominator: Any) -> float:
    """Return numerator / denominator, or NaN for invalid/zero inputs."""
    try:
        if pd.isna(numerator) or pd.isna(denominator) or float(denominator) == 0:
            return np.nan
        return float(numerator) / float(denominator)
    except (TypeError, ValueError, OverflowError):
        return np.nan


def as_number(value: Any) -> float:
    try:
        result = float(value)
        return result if math.isfinite(result) else np.nan
    except (TypeError, ValueError):
        return np.nan


def compact_number(value: Any) -> str:
    value = as_number(value)
    if pd.isna(value):
        return "N/A"
    for divisor, suffix in ((1e12, "T"), (1e9, "B"), (1e6, "M"), (1e3, "K")):
        if abs(value) >= divisor:
            return f"${value / divisor:,.2f}{suffix}"
    return f"${value:,.0f}"


def percent(value: Any) -> str:
    value = as_number(value)
    return "N/A" if pd.isna(value) else f"{value:.1%}"


def multiple(value: Any) -> str:
    value = as_number(value)
    return "N/A" if pd.isna(value) else f"{value:.2f}x"


def display_frame(df: pd.DataFrame) -> pd.DataFrame:
    """Replace numeric missing values with None for friendly Streamlit display."""
    return df.replace([np.inf, -np.inf], np.nan).where(pd.notna(df), None)

