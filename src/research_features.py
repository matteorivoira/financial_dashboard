"""Portfolio analytics, alerts, thesis text, valuation history, and data diagnostics."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .financial_metrics import ALIASES, statement_row


SECTOR_ETFS = {
    "Technology": "XLK", "Financial Services": "XLF", "Healthcare": "XLV",
    "Industrials": "XLI", "Energy": "XLE", "Consumer Cyclical": "XLY",
    "Consumer Defensive": "XLP", "Communication Services": "XLC",
    "Real Estate": "XLRE", "Utilities": "XLU", "Basic Materials": "XLB",
}


def performance_statistics(prices: pd.DataFrame, ticker: str, benchmark: str) -> pd.DataFrame:
    data = prices[[c for c in [ticker, benchmark] if c in prices]].dropna()
    if len(data) < 30 or ticker not in data or benchmark not in data:
        return pd.DataFrame()
    returns = data.pct_change().dropna()
    rows = []
    for symbol in [ticker, benchmark]:
        series = returns[symbol]
        cumulative = (1 + series).cumprod()
        years = max(len(series) / 252, 1 / 252)
        total_return = cumulative.iloc[-1] - 1
        annual_return = cumulative.iloc[-1] ** (1 / years) - 1
        annual_vol = series.std() * np.sqrt(252)
        sharpe = (annual_return - .04) / annual_vol if annual_vol else np.nan
        drawdown = cumulative / cumulative.cummax() - 1
        beta = series.cov(returns[benchmark]) / returns[benchmark].var() if returns[benchmark].var() else np.nan
        rows.append({"Ticker": symbol, "Total Return": total_return, "Annualized Return": annual_return,
                     "Volatility": annual_vol, "Beta": beta, "Sharpe (4% RF)": sharpe,
                     "Maximum Drawdown": drawdown.min()})
    return pd.DataFrame(rows)


def financial_alerts(row: pd.Series, history: pd.DataFrame) -> list[dict]:
    alerts = []
    def add(level, title, detail): alerts.append({"level": level, "title": title, "detail": detail})
    if pd.notna(row.get("revenue_growth")) and row.revenue_growth < 0: add("High", "Revenue contraction", "Latest annual revenue declined year over year.")
    if pd.notna(row.get("fcf_margin")) and row.fcf_margin < 0: add("High", "Negative free cash flow", "Free cash flow is negative relative to revenue.")
    if pd.notna(row.get("debt_to_ebitda")) and row.debt_to_ebitda > 4: add("High", "Elevated leverage", "Debt exceeds 4x EBITDA.")
    if pd.notna(row.get("current_ratio")) and row.current_ratio < 1: add("Medium", "Liquidity pressure", "Current liabilities exceed current assets.")
    if pd.notna(row.get("pe")) and row.pe > 40: add("Medium", "Demanding valuation", "The trailing earnings multiple exceeds 40x.")
    if len(history) >= 2 and history["Operating Margin"].notna().sum() >= 2:
        margin = history["Operating Margin"].dropna()
        if margin.iloc[-1] < margin.iloc[-2] - .02: add("Medium", "Margin deterioration", "Operating margin declined by more than 200 basis points.")
    if not alerts: add("Low", "No major rule-based flags", "Available fundamentals do not trigger the dashboard's risk thresholds.")
    return alerts


def investment_thesis(row: pd.Series, alerts: list[dict]) -> dict:
    drivers, risks, catalysts = [], [], []
    if pd.notna(row.get("revenue_growth")) and row.revenue_growth > .10: drivers.append("Double-digit revenue growth supports operating momentum.")
    if pd.notna(row.get("operating_margin")) and row.operating_margin > .20: drivers.append("Strong operating margins indicate pricing power or attractive unit economics.")
    if pd.notna(row.get("fcf_margin")) and row.fcf_margin > .15: drivers.append("High free-cash-flow conversion provides strategic flexibility.")
    if pd.notna(row.get("quality_score")) and row.quality_score >= 70: drivers.append("The company ranks in the stronger tier of the selected research universe.")
    risks.extend(a["detail"] for a in alerts if a["level"] in {"High", "Medium"})
    if pd.notna(row.get("revenue_growth")) and row.revenue_growth > 0: catalysts.append("Sustained top-line execution above current growth expectations.")
    if pd.notna(row.get("operating_margin")): catalysts.append("Incremental margin expansion through operating leverage or mix improvement.")
    catalysts.append("Capital allocation actions, product launches, or favorable estimate revisions.")
    return {
        "drivers": drivers[:3] or ["Further fundamental evidence is needed to establish a positive thesis driver."],
        "risks": risks[:3] or ["Execution, competition, macroeconomic sensitivity, and valuation remain general risks."],
        "catalysts": catalysts[:3],
    }


def data_quality(row: pd.Series, company) -> tuple[float, pd.DataFrame]:
    fields = {
        "Market data": ["market_cap", "price"], "Income statement": ["revenue", "net_income", "ebitda"],
        "Cash flow": ["operating_cash_flow", "free_cash_flow"], "Balance sheet": ["cash", "total_debt"],
        "Valuation": ["pe", "price_to_sales", "ev_to_ebitda"],
    }
    rows = []
    for group, columns in fields.items():
        available = sum(pd.notna(row.get(c)) for c in columns)
        rows.append({"Category": group, "Available": available, "Expected": len(columns), "Completeness": available / len(columns)})
    table = pd.DataFrame(rows)
    return float(table.Available.sum() / table.Expected.sum() * 100), table


def quarterly_trends(quarterly_income: pd.DataFrame) -> pd.DataFrame:
    if quarterly_income is None or quarterly_income.empty:
        return pd.DataFrame()
    revenue = statement_row(quarterly_income, ALIASES["revenue"])
    net_income = statement_row(quarterly_income, ALIASES["net_income"])
    result = pd.DataFrame({"Revenue": revenue, "Net Income": net_income})
    result.index = pd.to_datetime(result.index)
    result.index.name = "Quarter"
    return result.sort_index()


def earnings_surprises(earnings_dates: pd.DataFrame) -> pd.DataFrame:
    if earnings_dates is None or earnings_dates.empty:
        return pd.DataFrame()
    wanted = [c for c in ["EPS Estimate", "Reported EPS", "Surprise(%)"] if c in earnings_dates.columns]
    result = earnings_dates[wanted].copy().reset_index()
    first = result.columns[0]
    result = result.rename(columns={first: "Earnings Date", "Surprise(%)": "Surprise"})
    if "Surprise" in result and result["Surprise"].abs().median(skipna=True) > 2:
        result["Surprise"] = result["Surprise"] / 100
    return result.sort_values("Earnings Date")


def historical_valuation(company, row: pd.Series) -> pd.DataFrame:
    """Approximate annual P/E and P/S using fiscal-year financials and year-end prices."""
    if company.price_history.empty or company.income.empty:
        return pd.DataFrame()
    revenue = statement_row(company.income, ALIASES["revenue"])
    net_income = statement_row(company.income, ALIASES["net_income"])
    shares = statement_row(company.income, ALIASES["diluted_shares"])
    prices = company.price_history["Close"].resample("YE").last()
    if getattr(prices.index, "tz", None) is not None:
        prices.index = prices.index.tz_localize(None)
    rows = []
    for fiscal_date in revenue.index:
        date = pd.Timestamp(fiscal_date)
        nearest_prices = prices[prices.index <= date]
        share_count = shares.get(fiscal_date, row.get("shares_outstanding", np.nan))
        if nearest_prices.empty or pd.isna(share_count) or share_count <= 0:
            continue
        market_cap = nearest_prices.iloc[-1] * share_count
        ni, sales = net_income.get(fiscal_date, np.nan), revenue.get(fiscal_date, np.nan)
        rows.append({"Year": date, "P/E": market_cap / ni if pd.notna(ni) and ni > 0 else np.nan,
                     "Price / Sales": market_cap / sales if pd.notna(sales) and sales > 0 else np.nan})
    return pd.DataFrame(rows).sort_values("Year") if rows else pd.DataFrame()
