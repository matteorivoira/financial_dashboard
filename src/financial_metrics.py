"""Financial-statement extraction and transparent ratio calculations."""
from __future__ import annotations

from typing import Iterable

import numpy as np
import pandas as pd

from .utils import as_number, safe_divide


ALIASES = {
    "revenue": ["Total Revenue", "Operating Revenue"],
    "gross_profit": ["Gross Profit"],
    "operating_income": ["Operating Income"],
    "ebitda": ["EBITDA", "Normalized EBITDA"],
    "net_income": ["Net Income", "Net Income Common Stockholders"],
    "total_assets": ["Total Assets"],
    "equity": ["Stockholders Equity", "Total Equity Gross Minority Interest"],
    "current_assets": ["Current Assets", "Total Current Assets"],
    "current_liabilities": ["Current Liabilities", "Total Current Liabilities"],
    "cash": ["Cash Cash Equivalents And Short Term Investments", "Cash And Cash Equivalents"],
    "debt": ["Total Debt"],
    "ocf": ["Operating Cash Flow", "Total Cash From Operating Activities"],
    "capex": ["Capital Expenditure", "Capital Expenditures"],
    "fcf": ["Free Cash Flow"],
    "diluted_shares": ["Diluted Average Shares", "Basic Average Shares"],
}


def statement_row(statement: pd.DataFrame, names: Iterable[str]) -> pd.Series:
    if statement is None or statement.empty:
        return pd.Series(dtype=float)
    for name in names:
        if name in statement.index:
            row = statement.loc[name]
            if isinstance(row, pd.DataFrame):
                row = row.iloc[0]
            return pd.to_numeric(row, errors="coerce")
    return pd.Series(index=statement.columns, dtype=float)


def latest(statement: pd.DataFrame, key: str) -> float:
    row = statement_row(statement, ALIASES[key]).dropna()
    return as_number(row.iloc[0]) if not row.empty else np.nan


def growth(row: pd.Series) -> float:
    values = pd.to_numeric(row, errors="coerce").dropna()
    if len(values) < 2:
        return np.nan
    return safe_divide(values.iloc[0], values.iloc[1]) - 1


def cagr(row: pd.Series) -> float:
    values = pd.to_numeric(row, errors="coerce").dropna()
    if len(values) < 2 or values.iloc[-1] <= 0 or values.iloc[0] <= 0:
        return np.nan
    return (values.iloc[0] / values.iloc[-1]) ** (1 / (len(values) - 1)) - 1


def calculate_metrics(info: dict, income: pd.DataFrame, balance: pd.DataFrame, cashflow: pd.DataFrame) -> dict:
    revenue_row = statement_row(income, ALIASES["revenue"])
    net_income_row = statement_row(income, ALIASES["net_income"])
    fcf_row = statement_row(cashflow, ALIASES["fcf"])

    revenue = latest(income, "revenue")
    gross_profit = latest(income, "gross_profit")
    operating_income = latest(income, "operating_income")
    net_income = latest(income, "net_income")
    ebitda = as_number(info.get("ebitda"))
    if pd.isna(ebitda):
        ebitda = latest(income, "ebitda")

    ocf = latest(cashflow, "ocf")
    capex = latest(cashflow, "capex")
    fcf = latest(cashflow, "fcf")
    if pd.isna(fcf) and pd.notna(ocf) and pd.notna(capex):
        # yfinance normally reports capex as a negative cash outflow.
        fcf = ocf + capex if capex < 0 else ocf - capex

    assets, equity = latest(balance, "total_assets"), latest(balance, "equity")
    current_assets = latest(balance, "current_assets")
    current_liabilities = latest(balance, "current_liabilities")
    cash = latest(balance, "cash")
    debt = as_number(info.get("totalDebt"))
    if pd.isna(debt):
        debt = latest(balance, "debt")

    return {
        "market_cap": as_number(info.get("marketCap")),
        "enterprise_value": as_number(info.get("enterpriseValue")),
        "price": as_number(info.get("currentPrice") or info.get("regularMarketPrice")),
        "week_52_high": as_number(info.get("fiftyTwoWeekHigh")),
        "week_52_low": as_number(info.get("fiftyTwoWeekLow")),
        "revenue": revenue,
        "ebitda": ebitda,
        "net_income": net_income,
        "operating_cash_flow": ocf,
        "free_cash_flow": fcf,
        "cash": cash,
        "total_debt": debt,
        "shares_outstanding": as_number(info.get("sharesOutstanding")),
        "revenue_growth": growth(revenue_row),
        "revenue_cagr": cagr(revenue_row),
        "net_income_growth": growth(net_income_row),
        "fcf_growth": growth(fcf_row),
        "gross_margin": safe_divide(gross_profit, revenue),
        "operating_margin": safe_divide(operating_income, revenue),
        "net_margin": safe_divide(net_income, revenue),
        "roa": safe_divide(net_income, assets),
        "roe": safe_divide(net_income, equity),
        "current_ratio": safe_divide(current_assets, current_liabilities),
        "debt_to_equity": safe_divide(debt, equity),
        "debt_to_ebitda": safe_divide(debt, ebitda),
        "cash_to_debt": safe_divide(cash, debt),
        "fcf_margin": safe_divide(fcf, revenue),
        "cash_conversion": safe_divide(fcf, net_income),
        "pe": as_number(info.get("trailingPE")),
        "forward_pe": as_number(info.get("forwardPE")),
        "price_to_sales": as_number(info.get("priceToSalesTrailing12Months")),
        "price_to_book": as_number(info.get("priceToBook")),
        "ev_to_revenue": as_number(info.get("enterpriseToRevenue")),
        "ev_to_ebitda": as_number(info.get("enterpriseToEbitda")),
    }


def history_frame(income: pd.DataFrame, balance: pd.DataFrame, cashflow: pd.DataFrame) -> pd.DataFrame:
    """Return annual statement history in chronological order."""
    columns = sorted(set(income.columns) | set(balance.columns) | set(cashflow.columns))
    result = pd.DataFrame(index=pd.to_datetime(columns))
    mappings = {
        "Revenue": (income, "revenue"), "Gross Profit": (income, "gross_profit"),
        "Operating Income": (income, "operating_income"), "Net Income": (income, "net_income"),
        "Operating Cash Flow": (cashflow, "ocf"), "Free Cash Flow": (cashflow, "fcf"),
        "Cash": (balance, "cash"), "Debt": (balance, "debt"),
    }
    for label, (statement, key) in mappings.items():
        row = statement_row(statement, ALIASES[key])
        result[label] = pd.Series(row.values, index=pd.to_datetime(row.index)).reindex(result.index)
    if result["Free Cash Flow"].isna().all():
        capex = statement_row(cashflow, ALIASES["capex"])
        capex = pd.Series(capex.values, index=pd.to_datetime(capex.index)).reindex(result.index)
        result["Free Cash Flow"] = result["Operating Cash Flow"] + capex.where(capex < 0, -capex)
    result["Gross Margin"] = result["Gross Profit"] / result["Revenue"]
    result["Operating Margin"] = result["Operating Income"] / result["Revenue"]
    result["Net Margin"] = result["Net Income"] / result["Revenue"]
    result.index.name = "Year"
    return result.sort_index()
