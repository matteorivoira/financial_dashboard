"""Cross-sectional financial quality scoring model."""
from __future__ import annotations

import numpy as np
import pandas as pd


CATEGORIES = {
    "growth_score": ({"revenue_growth": True, "net_income_growth": True}, 0.20),
    "profitability_score": ({"gross_margin": True, "operating_margin": True, "net_margin": True, "roe": True, "roa": True}, 0.25),
    "cash_flow_score": ({"fcf_margin": True, "cash_conversion": True}, 0.20),
    "balance_sheet_score": ({"current_ratio": True, "debt_to_ebitda": False, "debt_to_equity": False}, 0.20),
    "valuation_score": ({"pe": False, "price_to_sales": False, "ev_to_ebitda": False}, 0.15),
}

SECTOR_WEIGHTS = {
    "Technology": {"growth_score": .25, "profitability_score": .25, "cash_flow_score": .20, "balance_sheet_score": .15, "valuation_score": .15},
    "Financial Services": {"growth_score": .15, "profitability_score": .30, "cash_flow_score": .10, "balance_sheet_score": .25, "valuation_score": .20},
    "Energy": {"growth_score": .15, "profitability_score": .20, "cash_flow_score": .20, "balance_sheet_score": .25, "valuation_score": .20},
    "Healthcare": {"growth_score": .20, "profitability_score": .25, "cash_flow_score": .20, "balance_sheet_score": .20, "valuation_score": .15},
}


def _percentile_score(series: pd.Series, higher_is_better: bool) -> pd.Series:
    clean = pd.to_numeric(series, errors="coerce").replace([np.inf, -np.inf], np.nan)
    valid = clean.notna()
    result = pd.Series(np.nan, index=series.index, dtype=float)
    if valid.sum() == 1:
        result.loc[valid] = 50.0
    elif valid.any():
        result.loc[valid] = clean[valid].rank(pct=True, ascending=higher_is_better) * 100
    return result


def score_companies(df: pd.DataFrame, sector_aware: bool = True) -> pd.DataFrame:
    scored = df.copy()
    for category, (metrics, weight) in CATEGORIES.items():
        pieces = []
        for metric, direction in metrics.items():
            values = scored.get(metric, pd.Series(index=scored.index, dtype=float))
            global_score = _percentile_score(values, direction)
            if sector_aware and "sector" in scored and scored["sector"].notna().any():
                sector_score = pd.Series(np.nan, index=scored.index, dtype=float)
                for _, indexes in scored.groupby("sector").groups.items():
                    # Small groups are too noisy for a meaningful within-sector percentile.
                    sector_score.loc[indexes] = _percentile_score(values.loc[indexes], direction) if len(indexes) >= 3 else global_score.loc[indexes]
                pieces.append(sector_score)
            else:
                pieces.append(global_score)
        scored[category] = pd.concat(pieces, axis=1).mean(axis=1, skipna=True)
    default_weights = {category: weight for category, (_, weight) in CATEGORIES.items()}
    totals = []
    for _, row in scored.iterrows():
        weights = SECTOR_WEIGHTS.get(row.get("sector"), default_weights) if sector_aware else default_weights
        numerator = sum(row.get(category, np.nan) * weight for category, weight in weights.items() if pd.notna(row.get(category)))
        denominator = sum(weight for category, weight in weights.items() if pd.notna(row.get(category)))
        totals.append(numerator / denominator if denominator else np.nan)
    scored["quality_score"] = totals
    scored["scoring_basis"] = "Sector-relative" if sector_aware else "Universe-relative"
    scored["rank"] = scored["quality_score"].rank(method="min", ascending=False).astype("Int64")
    return scored.sort_values(["quality_score", "ticker"], ascending=[False, True])


def valuation_label(row: pd.Series, sector_medians: pd.DataFrame) -> str:
    sector = row.get("sector", "Unknown")
    if sector not in sector_medians.index:
        return "Insufficient data"
    comparisons = []
    for metric in ["pe", "price_to_sales", "ev_to_ebitda"]:
        value, median = row.get(metric), sector_medians.loc[sector, metric]
        if pd.notna(value) and pd.notna(median) and median > 0 and value > 0:
            comparisons.append(value / median)
    if not comparisons:
        return "Insufficient data"
    relative = float(np.median(comparisons))
    return "Cheap" if relative < 0.80 else "Expensive" if relative > 1.20 else "Reasonable"
