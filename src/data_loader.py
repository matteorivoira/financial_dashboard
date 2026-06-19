"""Live yfinance data ingestion with graceful per-company failures."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass

import pandas as pd
import yfinance as yf

from .financial_metrics import calculate_metrics, history_frame


@dataclass
class CompanyData:
    ticker: str
    info: dict
    income: pd.DataFrame
    balance: pd.DataFrame
    cashflow: pd.DataFrame
    history: pd.DataFrame
    price_history: pd.DataFrame


@dataclass
class ResearchData:
    quarterly_income: pd.DataFrame
    quarterly_cashflow: pd.DataFrame
    earnings_dates: pd.DataFrame


def normalize_tickers(text: str | list[str]) -> list[str]:
    raw = text if isinstance(text, list) else text.replace("\n", ",").split(",")
    return list(dict.fromkeys(str(t).strip().upper() for t in raw if str(t).strip()))


def load_company(ticker: str) -> CompanyData:
    asset = yf.Ticker(ticker)
    try:
        info = asset.get_info()
    except Exception:
        info = {}
    try:
        income = asset.income_stmt
    except Exception:
        income = pd.DataFrame()
    try:
        balance = asset.balance_sheet
    except Exception:
        balance = pd.DataFrame()
    try:
        cashflow = asset.cashflow
    except Exception:
        cashflow = pd.DataFrame()
    try:
        prices = asset.history(period="5y", auto_adjust=True)
    except Exception:
        prices = pd.DataFrame()
    income = income if isinstance(income, pd.DataFrame) else pd.DataFrame()
    balance = balance if isinstance(balance, pd.DataFrame) else pd.DataFrame()
    cashflow = cashflow if isinstance(cashflow, pd.DataFrame) else pd.DataFrame()
    prices = prices if isinstance(prices, pd.DataFrame) else pd.DataFrame()
    return CompanyData(ticker, info or {}, income, balance, cashflow,
                       history_frame(income, balance, cashflow), prices)


def load_research_data(ticker: str) -> ResearchData:
    """Load slower, detail-level datasets only when a company is selected."""
    asset = yf.Ticker(ticker)
    try:
        quarterly_income = asset.quarterly_income_stmt
    except Exception:
        quarterly_income = pd.DataFrame()
    try:
        quarterly_cashflow = asset.quarterly_cashflow
    except Exception:
        quarterly_cashflow = pd.DataFrame()
    try:
        earnings_dates = asset.get_earnings_dates(limit=16)
    except Exception:
        earnings_dates = pd.DataFrame()
    return ResearchData(
        quarterly_income if isinstance(quarterly_income, pd.DataFrame) else pd.DataFrame(),
        quarterly_cashflow if isinstance(quarterly_cashflow, pd.DataFrame) else pd.DataFrame(),
        earnings_dates if isinstance(earnings_dates, pd.DataFrame) else pd.DataFrame(),
    )


def load_price_series(tickers: list[str], period: str = "5y") -> pd.DataFrame:
    """Retrieve adjusted closing prices for a small comparison set."""
    data = yf.download(tickers, period=period, auto_adjust=True, progress=False, threads=True)
    if data.empty:
        return pd.DataFrame()
    if isinstance(data.columns, pd.MultiIndex):
        close = data["Close"] if "Close" in data.columns.get_level_values(0) else pd.DataFrame()
    else:
        close = data[["Close"]].rename(columns={"Close": tickers[0]})
    return close.dropna(how="all")


def load_universe(tickers: list[str], progress_callback=None) -> tuple[pd.DataFrame, dict[str, CompanyData], list[str]]:
    records, details, errors = [], {}, []
    # Statement endpoints are network-bound. A small worker pool prevents a
    # 40-company universe from turning several Yahoo round trips per ticker
    # into a long serial wait, while remaining conservative about rate limits.
    worker_count = min(8, max(len(tickers), 1))
    completed = 0

    def add_company(ticker: str, company: CompanyData) -> None:
        details[ticker] = company
        record = {
            "ticker": ticker,
            "company_name": company.info.get("longName") or company.info.get("shortName") or ticker,
            "sector": company.info.get("sector") or "Unknown",
            "industry": company.info.get("industry") or "Unknown",
            "business_summary": company.info.get("longBusinessSummary") or "Business summary unavailable.",
        }
        record.update(calculate_metrics(company.info, company.income, company.balance, company.cashflow))
        records.append(record)

    with ThreadPoolExecutor(max_workers=worker_count) as executor:
        futures = {executor.submit(load_company, ticker): ticker for ticker in tickers}
        for future in as_completed(futures):
            ticker = futures[future]
            completed += 1
            try:
                add_company(ticker, future.result())
            except Exception as exc:
                errors.append(f"{ticker}: {exc}")
            if progress_callback:
                progress_callback(completed / max(len(tickers), 1), ticker)

    # Preserve the user's requested ticker order after concurrent retrieval.
    order = {ticker: position for position, ticker in enumerate(tickers)}
    result = pd.DataFrame(records)
    if not result.empty:
        result["_order"] = result["ticker"].map(order)
        result = result.sort_values("_order").drop(columns="_order").reset_index(drop=True)
    return result, details, errors
