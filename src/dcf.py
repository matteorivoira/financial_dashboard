"""Transparent unlevered DCF and scenario analysis."""
from __future__ import annotations

import numpy as np
import pandas as pd


def project_dcf(
    revenue: float,
    net_debt: float,
    shares: float,
    growth: float,
    exit_margin: float,
    wacc: float,
    terminal_growth: float,
    years: int = 5,
    tax_rate: float = 0.21,
    da_pct: float = 0.04,
    capex_pct: float = 0.05,
    nwc_pct: float = 0.01,
) -> tuple[pd.DataFrame, dict]:
    inputs = [revenue, shares, growth, exit_margin, wacc, terminal_growth]
    if any(pd.isna(v) for v in inputs) or revenue <= 0 or shares <= 0 or wacc <= terminal_growth:
        return pd.DataFrame(), {}
    rows, prior_revenue = [], float(revenue)
    for year in range(1, years + 1):
        # Fade growth modestly toward terminal growth and margin toward the selected exit level.
        year_growth = growth + (terminal_growth - growth) * ((year - 1) / max(years, 1)) * 0.35
        year_revenue = prior_revenue * (1 + year_growth)
        margin = exit_margin
        ebit = year_revenue * margin
        nopat = ebit * (1 - tax_rate)
        da, capex = year_revenue * da_pct, year_revenue * capex_pct
        delta_nwc = max(year_revenue - prior_revenue, 0) * nwc_pct
        ufcf = nopat + da - capex - delta_nwc
        discount_factor = 1 / ((1 + wacc) ** year)
        rows.append({"Year": year, "Revenue": year_revenue, "Growth": year_growth, "EBIT Margin": margin,
                     "NOPAT": nopat, "D&A": da, "Capex": capex, "Change in NWC": delta_nwc,
                     "Unlevered FCF": ufcf, "PV of FCF": ufcf * discount_factor})
        prior_revenue = year_revenue
    forecast = pd.DataFrame(rows)
    terminal_fcf = forecast.iloc[-1]["Unlevered FCF"] * (1 + terminal_growth)
    terminal_value = terminal_fcf / (wacc - terminal_growth)
    pv_terminal = terminal_value / ((1 + wacc) ** years)
    enterprise_value = forecast["PV of FCF"].sum() + pv_terminal
    equity_value = enterprise_value - net_debt
    return forecast, {
        "pv_forecast": forecast["PV of FCF"].sum(), "pv_terminal": pv_terminal,
        "enterprise_value": enterprise_value, "equity_value": equity_value,
        "implied_price": equity_value / shares, "terminal_value_pct": pv_terminal / enterprise_value if enterprise_value else np.nan,
    }


def scenario_table(revenue: float, net_debt: float, shares: float, base_growth: float,
                   base_margin: float, wacc: float, terminal_growth: float) -> pd.DataFrame:
    definitions = {
        "Bear": (base_growth - 0.04, base_margin - 0.03, wacc + 0.01, terminal_growth - 0.005),
        "Base": (base_growth, base_margin, wacc, terminal_growth),
        "Bull": (base_growth + 0.04, base_margin + 0.03, wacc - 0.01, terminal_growth + 0.005),
    }
    rows = []
    for name, (growth, margin, scenario_wacc, terminal) in definitions.items():
        _, result = project_dcf(revenue, net_debt, shares, growth, margin, scenario_wacc, terminal)
        rows.append({"Scenario": name, "Revenue Growth": growth, "EBIT Margin": margin,
                     "WACC": scenario_wacc, "Terminal Growth": terminal,
                     "Implied Price": result.get("implied_price", np.nan)})
    return pd.DataFrame(rows)


def sensitivity_table(revenue: float, net_debt: float, shares: float, growth: float,
                      margin: float, wacc: float, terminal_growth: float) -> pd.DataFrame:
    wacc_values = np.linspace(max(wacc - .02, terminal_growth + .01), wacc + .02, 5)
    terminal_values = np.linspace(max(terminal_growth - .01, 0), min(terminal_growth + .01, wacc - .01), 5)
    result = pd.DataFrame(index=[f"{x:.1%}" for x in wacc_values], columns=[f"{x:.1%}" for x in terminal_values], dtype=float)
    for w in wacc_values:
        for g in terminal_values:
            _, output = project_dcf(revenue, net_debt, shares, growth, margin, w, g)
            result.loc[f"{w:.1%}", f"{g:.1%}"] = output.get("implied_price", np.nan)
    result.index.name = "WACC / Terminal Growth"
    return result

