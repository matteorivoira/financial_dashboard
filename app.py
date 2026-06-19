from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from src.charts import heatmap, multi_line, ranking_bar, scatter, score_breakdown, style
from src.data_loader import load_price_series, load_research_data, load_universe, normalize_tickers
from src.dcf import project_dcf, scenario_table, sensitivity_table
from src.exports import RATIO_COLUMNS, csv_bytes, excel_workbook
from src.persistence import delete_watchlist, save_snapshot, save_watchlist, snapshot_history, watchlists
from src.report import company_tear_sheet
from src.research_features import (SECTOR_ETFS, data_quality, earnings_surprises, financial_alerts,
                                   historical_valuation, investment_thesis, performance_statistics,
                                   quarterly_trends)
from src.scoring_model import score_companies, valuation_label
from src.utils import compact_number, display_frame, multiple, percent


st.set_page_config(page_title="Financial Analysis Dashboard", page_icon="📈", layout="wide")

DEFAULT_TICKERS = "AAPL, MSFT, NVDA, GOOGL, META, AMZN, ORCL, CRM, ADBE, TSLA, NKE, LULU, SBUX, MCD, LVMUY, RACE, JPM, BAC, GS, MS, V, MA, BLK, JNJ, UNH, PFE, LLY, MRK, BA, CAT, LMT, RTX, GE, XOM, CVX, COP, KO, PEP, PG, COST"
PRESET_UNIVERSES = {
    "Full Coverage (40)": normalize_tickers(DEFAULT_TICKERS),
    "Mega-Cap Leaders": ["AAPL", "MSFT", "NVDA", "GOOGL", "META", "AMZN", "TSLA", "JPM", "LLY", "XOM"],
    "Technology": ["AAPL", "MSFT", "NVDA", "GOOGL", "META", "AMZN", "ORCL", "CRM", "ADBE"],
    "Consumer & Luxury": ["TSLA", "NKE", "LULU", "SBUX", "MCD", "LVMUY", "RACE"],
    "Financial Services": ["JPM", "BAC", "GS", "MS", "V", "MA", "BLK"],
    "Healthcare": ["JNJ", "UNH", "PFE", "LLY", "MRK"],
    "Industrials & Defense": ["BA", "CAT", "LMT", "RTX", "GE"],
    "Energy": ["XOM", "CVX", "COP"],
    "Consumer Staples": ["KO", "PEP", "PG", "COST"],
}
PERCENT_COLUMNS = ["revenue_growth", "revenue_cagr", "net_income_growth", "fcf_growth", "gross_margin", "operating_margin", "net_margin", "roa", "roe", "fcf_margin"]
MONEY_COLUMNS = ["market_cap", "enterprise_value", "revenue", "ebitda", "net_income", "operating_cash_flow", "free_cash_flow", "cash", "total_debt"]
SCORE_COLUMNS = ["quality_score", "growth_score", "profitability_score", "cash_flow_score", "balance_sheet_score", "valuation_score"]

st.markdown("""
<style>
    :root {color-scheme: dark;}
    .stApp {background: #07111f; color: #f1f5f9;}
    header[data-testid="stHeader"] {
        background:#0b1728 !important;
        border-bottom:1px solid #334155 !important;
        box-shadow:0 1px 8px rgba(0,0,0,.28);
    }
    header[data-testid="stHeader"] *, [data-testid="stToolbar"] * {
        color:#f8fafc !important;
    }
    header[data-testid="stHeader"] svg, [data-testid="stToolbar"] svg {
        fill:#f8fafc !important;
        color:#f8fafc !important;
    }
    header[data-testid="stHeader"] button,
    [data-testid="stToolbar"] button {
        background:transparent !important;
        border-color:transparent !important;
    }
    header[data-testid="stHeader"] button:hover,
    [data-testid="stToolbar"] button:hover {
        background:#17304f !important;
    }
    [data-testid="stDecoration"] {background:#38bdf8 !important;}
    .stApp p, .stApp label, .stApp li {color:#e2e8f0;}
    [data-testid="stSidebar"] {background: #0b1728; border-right: 1px solid #334155;}
    [data-testid="stSidebar"] p, [data-testid="stSidebar"] label,
    [data-testid="stSidebar"] span {color:#f1f5f9 !important;}
    [data-testid="stMetric"] {background: linear-gradient(145deg,#13243b,#0d1b2e); border:1px solid #334e6f; padding:16px; border-radius:12px;}
    [data-testid="stMetricLabel"] {color:#cbd5e1 !important;}
    [data-testid="stMetricValue"] {color:#ffffff !important;}
    [data-testid="stMetricDelta"] {color:#7dd3fc !important;}
    .block-container {padding-top: 1.6rem; max-width: 1550px;}
    h1,h2,h3,h4 {letter-spacing:-.02em; color:#ffffff !important;}
    .eyebrow {color:#7dd3fc; font-size:.78rem; font-weight:700; letter-spacing:.14em; text-transform:uppercase;}
    .subtle, [data-testid="stCaptionContainer"] p {color:#cbd5e1 !important; margin-top:-10px;}
    .stTabs [data-baseweb="tab-list"] {gap:8px; flex-wrap:wrap;}
    .stTabs [data-baseweb="tab"] {background:#13243b; border:1px solid #29415f; border-radius:8px; padding:8px 14px;}
    .stTabs [data-baseweb="tab"] p {color:#dbeafe !important; font-weight:600;}
    .stTabs [aria-selected="true"] {background:#0369a1 !important; border-color:#38bdf8 !important;}
    .stTabs [aria-selected="true"] p {color:#ffffff !important;}
    [data-baseweb="select"] > div, [data-baseweb="input"] > div,
    [data-testid="stNumberInput"] input {background:#13243b !important; color:#ffffff !important; border-color:#475569 !important;}
    [data-baseweb="select"] input, [data-baseweb="input"] input {color:#ffffff !important; -webkit-text-fill-color:#ffffff !important;}
    [data-baseweb="tag"] {background:#075985 !important;}
    [data-baseweb="tag"] span {color:#ffffff !important;}
    [data-testid="stExpander"] {background:#0d1b2e; border:1px solid #334155; border-radius:9px;}
    .stButton > button, .stDownloadButton > button, .stDownloadButton > a {
        background:#17304f; border:1px solid #3b82f6; color:#ffffff !important;
    }
    .stButton > button:hover, .stDownloadButton > button:hover, .stDownloadButton > a:hover {
        background:#1d4f7a; border-color:#7dd3fc;
    }
    .stButton > button p, .stDownloadButton p, .stDownloadButton a {color:#ffffff !important; font-weight:600;}
    [data-testid="stDataFrame"] {border:1px solid #334155; border-radius:8px; overflow:hidden;}
    [data-testid="stAlert"] {background:#11233a; color:#f8fafc; border:1px solid #3b82f6;}
    code {background:#172a44 !important; color:#e0f2fe !important;}
    hr {border-color:#334155 !important;}
</style>
""", unsafe_allow_html=True)


@st.cache_data(ttl=3600, show_spinner=False)
def cached_load(tickers: tuple[str, ...]):
    return load_universe(list(tickers))


@st.cache_data(ttl=3600, show_spinner=False)
def cached_research(ticker: str):
    return load_research_data(ticker)


@st.cache_data(ttl=3600, show_spinner=False)
def cached_prices(tickers: tuple[str, ...], period: str):
    return load_price_series(list(tickers), period)


def formatted_table(frame: pd.DataFrame) -> pd.io.formats.style.Styler:
    formats = {c: "{:.1%}" for c in PERCENT_COLUMNS if c in frame.columns}
    formats.update({c: lambda x: compact_number(x) for c in MONEY_COLUMNS if c in frame.columns})
    formats.update({c: "{:.2f}" for c in SCORE_COLUMNS if c in frame.columns})
    for c in ["debt_to_ebitda", "debt_to_equity", "current_ratio", "pe", "forward_pe", "price_to_sales", "price_to_book", "ev_to_revenue", "ev_to_ebitda"]:
        if c in frame.columns:
            formats[c] = "{:.2f}"
    return display_frame(frame).style.format(formats, na_rep="N/A")


def best_row(df: pd.DataFrame, column: str, ascending: bool = False):
    valid = df.dropna(subset=[column])
    if valid.empty:
        return None
    return valid.sort_values(column, ascending=ascending).iloc[0]


def apply_universe_preset() -> None:
    name = st.session_state.get("universe_preset")
    if name in st.session_state.get("available_presets", {}):
        st.session_state["ticker_picker"] = st.session_state["available_presets"][name]


def clear_ticker_selection() -> None:
    st.session_state["ticker_picker"] = []


def normalize_ticker_picker() -> None:
    st.session_state["ticker_picker"] = normalize_tickers(st.session_state.get("ticker_picker", []))


def create_custom_universe() -> None:
    name = st.session_state.get("new_universe_name", "").strip()
    chosen = normalize_tickers(st.session_state.get("ticker_picker", []))
    if not name:
        st.session_state["universe_message"] = ("error", "Enter a name for the custom universe.")
    elif not chosen:
        st.session_state["universe_message"] = ("error", "Select at least one ticker before saving.")
    else:
        save_watchlist(name, chosen)
        st.session_state["universe_preset"] = f"Saved · {name}"
        st.session_state["universe_message"] = ("success", f"Saved {name} with {len(chosen)} tickers.")


def remove_custom_universe() -> None:
    name = st.session_state.get("delete_universe_name")
    if name:
        delete_watchlist(name)
        st.session_state["universe_preset"] = "Full Coverage (40)"
        st.session_state["universe_message"] = ("success", f"Deleted custom universe: {name}.")


def analyst_summary(row: pd.Series) -> list[tuple[str, str]]:
    def phrase(value, strong, weak, positive, neutral, negative):
        if pd.isna(value): return "Data unavailable."
        if value >= strong: return positive
        if value < weak: return negative
        return neutral
    return [
        ("Growth", phrase(row.revenue_growth, .10, 0, "Revenue momentum is strong.", "Revenue growth is moderate.", "Revenue is contracting, indicating growth pressure.")),
        ("Profitability", phrase(row.operating_margin, .25, .10, "Operating profitability is strong.", "Operating profitability is healthy but not exceptional.", "Operating margins are thin and warrant monitoring.")),
        ("Cash flow", phrase(row.fcf_margin, .15, 0, "Free-cash-flow generation is robust.", "Cash generation is positive but moderate.", "Free cash flow is negative relative to revenue.")),
        ("Leverage", "Leverage risk is elevated at more than 4x debt/EBITDA." if pd.notna(row.debt_to_ebitda) and row.debt_to_ebitda > 4 else "Leverage appears manageable on the available data." if pd.notna(row.debt_to_ebitda) else "Leverage cannot be assessed reliably."),
        ("Valuation", "The earnings multiple is elevated and implies demanding expectations." if pd.notna(row.pe) and row.pe > 35 else "The earnings multiple is within a conventional range." if pd.notna(row.pe) and row.pe > 0 else "A meaningful earnings multiple is unavailable."),
        ("Overall", f"The cross-sectional financial quality score is {row.quality_score:.1f}/100 (rank {int(row['rank'])} of {len(scored)})." if pd.notna(row.quality_score) else "The available inputs are insufficient for an overall score."),
    ]


with st.sidebar:
    st.markdown("### Research Universe")
    # Initialize once. Passing the original universe as the widget's default on
    # every rerun would repopulate it after a user intentionally clears it.
    if "ticker_picker" not in st.session_state:
        st.session_state["ticker_picker"] = PRESET_UNIVERSES["Full Coverage (40)"].copy()
    saved_universes = {f"Saved · {name}": values for name, values in watchlists().items()}
    available_presets = {**PRESET_UNIVERSES, **saved_universes}
    st.session_state["available_presets"] = available_presets
    st.selectbox("Quick universe", list(available_presets), key="universe_preset")
    st.button("Apply selected universe", on_click=apply_universe_preset, use_container_width=True)
    existing_custom = st.session_state.get("ticker_picker", [])
    available_tickers = sorted(set(t for values in available_presets.values() for t in values) | set(existing_custom))
    with st.expander("Edit individual tickers"):
        selected_tickers = st.multiselect(
            "Search or add tickers", available_tickers,
            key="ticker_picker", accept_new_options=True, on_change=normalize_ticker_picker,
            placeholder="Type a ticker or choose from the list",
            help="Search the list, paste a new symbol and press Enter, or load a preset above.",
        )
        st.button("Clear all tickers", on_click=clear_ticker_selection, use_container_width=True)
        st.caption("This clears only the current selection. Saved universes are not deleted.")
    tickers = normalize_tickers(selected_tickers)
    st.caption(f"{len(tickers)} unique tickers selected")
    with st.expander("Save or manage custom universes"):
        st.text_input("New universe name", key="new_universe_name", placeholder="Example: AI Infrastructure")
        st.button("Save current selection", on_click=create_custom_universe, use_container_width=True)
        st.caption("Saved universes appear in the Quick universe menu. Saving an existing name updates it.")
        custom_names = sorted(watchlists())
        if custom_names:
            st.selectbox("Custom universe to delete", custom_names, key="delete_universe_name")
            st.button("Delete selected custom universe", on_click=remove_custom_universe, use_container_width=True)
    universe_message = st.session_state.pop("universe_message", None)
    if universe_message:
        getattr(st, universe_message[0])(universe_message[1])
    if len(tickers) > 50:
        st.warning("For a responsive dashboard, the first 50 tickers will be used.")
        tickers = tickers[:50]
    refresh = st.button("Refresh live data", type="primary", use_container_width=True)
    if refresh:
        cached_load.clear()
    st.divider()
    st.caption("Source: Yahoo Finance via yfinance. Cached for one hour. Financial information may be delayed, restated, or incomplete.")

st.markdown('<div class="eyebrow">Equity Research Workspace</div>', unsafe_allow_html=True)
st.title("Multi-Company Financial Analysis")
st.markdown('<p class="subtle">Cross-sectional fundamentals, valuation, quality scoring, and company-level diagnostics.</p>', unsafe_allow_html=True)

if not tickers:
    st.info("Enter at least one ticker in the sidebar to begin.")
    st.stop()

with st.spinner(f"Retrieving financials for {len(tickers)} companies…"):
    raw, details, errors = cached_load(tuple(tickers))

if raw.empty:
    st.error("No company data could be retrieved. Check your connection and ticker symbols, then refresh.")
    st.stop()

scored = score_companies(raw)
if errors:
    with st.expander(f"Data warnings ({len(errors)})"):
        st.write("\n".join(errors))

sector_metrics = ["revenue_growth", "operating_margin", "net_margin", "pe", "price_to_sales", "ev_to_ebitda", "quality_score"]
sector_summary = scored.groupby("sector", dropna=False)[sector_metrics].mean(numeric_only=True).reset_index()

tabs = st.tabs(["Executive", "Company Deep Dive", "Peer Comparison", "Quality Ranking", "Valuation & DCF", "Market & Earnings", "Sectors", "Research Library", "Export Center"])

with tabs[0]:
    st.subheader("Executive Dashboard")
    winners = {
        "Companies": (None, str(len(scored))),
        "Quality Leader": (best_row(scored, "quality_score"), "quality_score"),
        "Highest Growth": (best_row(scored, "revenue_growth"), "revenue_growth"),
        "Best Op. Margin": (best_row(scored, "operating_margin"), "operating_margin"),
        "Best FCF Margin": (best_row(scored, "fcf_margin"), "fcf_margin"),
        "Lowest Debt / EBITDA": (best_row(scored[scored.debt_to_ebitda >= 0], "debt_to_ebitda", True), "debt_to_ebitda"),
        "Largest Market Cap": (best_row(scored, "market_cap"), "market_cap"),
    }
    cols = st.columns(4)
    for i, (label, (row, metric)) in enumerate(winners.items()):
        if row is None:
            value, delta = metric if label == "Companies" else "N/A", None
        else:
            value = row.ticker
            raw_value = row[metric]
            delta = percent(raw_value) if metric in PERCENT_COLUMNS else compact_number(raw_value) if metric == "market_cap" else f"{raw_value:.1f}" if metric == "quality_score" else multiple(raw_value)
        cols[i % 4].metric(label, value, delta)
    c1, c2 = st.columns(2)
    c1.plotly_chart(ranking_bar(scored, "revenue", "Revenue Comparison"), use_container_width=True)
    c2.plotly_chart(ranking_bar(scored, "market_cap", "Market Capitalization"), use_container_width=True)
    c1.plotly_chart(ranking_bar(scored, "revenue_growth", "Revenue Growth Ranking", percent=True), use_container_width=True)
    c2.plotly_chart(ranking_bar(scored, "operating_margin", "Operating Margin Ranking", percent=True), use_container_width=True)
    c1.plotly_chart(ranking_bar(scored, "net_income", "Net Income Comparison"), use_container_width=True)
    c2.plotly_chart(ranking_bar(scored, "quality_score", "Financial Quality Ranking"), use_container_width=True)
    summary_cols = ["ticker", "company_name", "sector", "market_cap", "revenue", "revenue_growth", "gross_margin", "operating_margin", "net_margin", "free_cash_flow", "fcf_margin", "debt_to_ebitda", "pe", "ev_to_ebitda", "price_to_sales", "quality_score"]
    st.dataframe(formatted_table(scored[summary_cols]), use_container_width=True, hide_index=True, height=520)

with tabs[1]:
    st.subheader("Company Deep Dive")
    selected = st.selectbox("Company", scored.ticker.tolist(), format_func=lambda t: f"{t} — {scored.set_index('ticker').loc[t, 'company_name']}")
    row = scored.set_index("ticker").loc[selected]
    company = details[selected]
    st.markdown(f"### {row.company_name}  ·  `{selected}`")
    st.caption(f"{row.sector}  |  {row.industry}")
    metrics = [("Share Price", compact_number(row.price)), ("Market Cap", compact_number(row.market_cap)), ("Revenue", compact_number(row.revenue)), ("EBITDA", compact_number(row.ebitda)), ("Net Income", compact_number(row.net_income)), ("Free Cash Flow", compact_number(row.free_cash_flow)), ("Cash", compact_number(row.cash)), ("Debt", compact_number(row.total_debt))]
    for start in range(0, len(metrics), 4):
        for col, (label, value) in zip(st.columns(4), metrics[start:start + 4]): col.metric(label, value)
    with st.expander("Business profile", expanded=False): st.write(row.business_summary)
    history = company.history
    if history.empty:
        st.info("Annual statement history is unavailable for this company.")
    else:
        c1, c2 = st.columns(2)
        c1.plotly_chart(multi_line(history, ["Revenue", "Net Income"], "Revenue and Net Income Trend"), use_container_width=True)
        c2.plotly_chart(multi_line(history, ["Operating Cash Flow", "Free Cash Flow"], "Cash Flow Trend"), use_container_width=True)
        c1.plotly_chart(multi_line(history, ["Gross Margin", "Operating Margin", "Net Margin"], "Margin Trend", True), use_container_width=True)
        c2.plotly_chart(multi_line(history, ["Debt", "Cash"], "Debt and Cash Trend"), use_container_width=True)
    if not company.price_history.empty and "Close" in company.price_history:
        price_fig = px.line(company.price_history.reset_index(), x="Date", y="Close")
        st.plotly_chart(style(price_fig, "Five-Year Adjusted Stock Price"), use_container_width=True)
    ratio_cols = ["revenue_growth", "gross_margin", "operating_margin", "net_margin", "roa", "roe", "current_ratio", "debt_to_equity", "debt_to_ebitda", "fcf_margin", "pe", "price_to_sales", "ev_to_ebitda"]
    st.dataframe(formatted_table(pd.DataFrame([row[ratio_cols]])), use_container_width=True, hide_index=True)
    st.markdown("#### Automated Analyst Summary")
    for heading, sentence in analyst_summary(row): st.markdown(f"**{heading}:** {sentence}")
    alerts = financial_alerts(row, history)
    thesis = investment_thesis(row, alerts)
    st.markdown("#### Investment Thesis Framework")
    thesis_cols = st.columns(3)
    for col, heading, key in zip(thesis_cols, ["Thesis Drivers", "Key Risks", "Potential Catalysts"], ["drivers", "risks", "catalysts"]):
        with col:
            st.markdown(f"**{heading}**")
            for item in thesis[key]: st.markdown(f"- {item}")
    st.markdown("#### Financial Health Monitor")
    for alert in alerts:
        icon = "🔴" if alert["level"] == "High" else "🟠" if alert["level"] == "Medium" else "🟢"
        st.markdown(f"{icon} **{alert['title']}** — {alert['detail']}")
    completeness, quality_table = data_quality(row, company)
    with st.expander("Data quality and coverage"):
        st.metric("Data completeness", f"{completeness:.0f}%")
        st.dataframe(formatted_table(quality_table), use_container_width=True, hide_index=True)
        st.caption(f"Latest dashboard refresh: {pd.Timestamp.now(tz='UTC').strftime('%Y-%m-%d %H:%M UTC')} · Reporting currency: {company.info.get('financialCurrency', company.info.get('currency', 'N/A'))} · Fiscal year end: {company.info.get('lastFiscalYearEnd', 'N/A')}")

with tabs[2]:
    st.subheader("Peer Comparison")
    default_peers = scored.ticker.head(min(8, len(scored))).tolist()
    peers = st.multiselect("Select peers", scored.ticker.tolist(), default=default_peers)
    peer_df = scored[scored.ticker.isin(peers)]
    peer_metrics = [c for c in RATIO_COLUMNS[1:] if c in peer_df.columns]
    if peer_df.empty:
        st.info("Select at least one peer.")
    else:
        st.dataframe(formatted_table(peer_df[["ticker", "company_name", "sector"] + peer_metrics]), use_container_width=True, hide_index=True)
        chosen_metric = st.selectbox("Bar chart metric", peer_metrics, format_func=lambda x: x.replace("_", " ").title())
        c1, c2 = st.columns(2)
        c1.plotly_chart(ranking_bar(peer_df, chosen_metric, chosen_metric.replace("_", " ").title(), percent=chosen_metric in PERCENT_COLUMNS), use_container_width=True)
        c2.plotly_chart(scatter(peer_df, "revenue_growth", "operating_margin", "Growth vs Operating Margin"), use_container_width=True)
        c1.plotly_chart(scatter(peer_df, "revenue_growth", "ev_to_ebitda", "Growth vs EV / EBITDA"), use_container_width=True)
        heat_metrics = ["revenue_growth", "operating_margin", "net_margin", "roe", "fcf_margin", "debt_to_ebitda", "pe", "ev_to_ebitda"]
        c2.plotly_chart(heatmap(peer_df, heat_metrics, "Peer Ratio Heatmap (Standardized)"), use_container_width=True)

with tabs[3]:
    st.subheader("Financial Quality Ranking")
    st.caption("Sector-relative percentile scoring with sector-specific category weights where appropriate. Small sectors fall back to universe percentiles; missing categories are reweighted proportionally.")
    ranking_cols = ["rank", "ticker", "company_name", "sector", "scoring_basis", "quality_score", "growth_score", "profitability_score", "cash_flow_score", "balance_sheet_score", "valuation_score"]
    st.dataframe(formatted_table(scored[ranking_cols]), use_container_width=True, hide_index=True, height=520)
    c1, c2 = st.columns(2)
    c1.plotly_chart(ranking_bar(scored, "quality_score", "Top Companies by Financial Quality", top_n=10), use_container_width=True)
    c2.plotly_chart(score_breakdown(scored), use_container_width=True)
    st.plotly_chart(heatmap(scored, SCORE_COLUMNS, "Category Score Heatmap"), use_container_width=True)

with tabs[4]:
    st.subheader("Valuation & DCF")
    valuation_metrics = ["pe", "forward_pe", "price_to_sales", "price_to_book", "ev_to_revenue", "ev_to_ebitda"]
    sector_medians = scored.groupby("sector")[valuation_metrics].median(numeric_only=True)
    valuation_df = scored.copy()
    valuation_df["relative_valuation"] = valuation_df.apply(valuation_label, axis=1, sector_medians=sector_medians)
    cols = ["ticker", "sector", "market_cap", "enterprise_value"] + valuation_metrics + ["relative_valuation"]
    st.dataframe(formatted_table(valuation_df[cols]), use_container_width=True, hide_index=True)
    st.caption("Labels compare the median of available P/E, Price/Sales, and EV/EBITDA ratios with sector medians. They are descriptive, not investment recommendations.")
    c1, c2 = st.columns(2)
    c1.plotly_chart(ranking_bar(valuation_df[(valuation_df.ev_to_ebitda > 0)], "ev_to_ebitda", "EV / EBITDA Comparison"), use_container_width=True)
    c2.plotly_chart(scatter(valuation_df, "revenue_growth", "ev_to_ebitda", "Growth vs Valuation"), use_container_width=True)
    st.plotly_chart(scatter(valuation_df, "operating_margin", "ev_to_ebitda", "Profitability vs Valuation"), use_container_width=True)
    st.markdown("### Intrinsic Value Scenario Model")
    st.caption(f"Selected company: {selected}. The model uses unlevered free cash flow, a five-year explicit forecast, and a Gordon Growth terminal value.")
    reported_shares = row.get("shares_outstanding", np.nan)
    shares = reported_shares if pd.notna(reported_shares) and reported_shares > 0 else row.market_cap / row.price if pd.notna(row.market_cap) and pd.notna(row.price) and row.price > 0 else np.nan
    net_debt = (row.total_debt if pd.notna(row.total_debt) else 0) - (row.cash if pd.notna(row.cash) else 0)
    base_growth = float(np.clip(row.revenue_growth if pd.notna(row.revenue_growth) else .06, -.05, .25))
    base_margin = float(np.clip(row.operating_margin if pd.notna(row.operating_margin) else .18, .02, .55))
    dcf_cols = st.columns(4)
    dcf_growth = dcf_cols[0].number_input("Revenue growth (%)", min_value=-10.0, max_value=40.0, value=base_growth * 100, step=1.0) / 100
    dcf_margin = dcf_cols[1].number_input("EBIT margin (%)", min_value=1.0, max_value=70.0, value=base_margin * 100, step=1.0) / 100
    dcf_wacc = dcf_cols[2].number_input("WACC (%)", min_value=5.0, max_value=20.0, value=9.0, step=.5) / 100
    terminal_growth = dcf_cols[3].number_input("Terminal growth (%)", min_value=.0, max_value=6.0, value=2.5, step=.5) / 100
    forecast, dcf_result = project_dcf(row.revenue, net_debt, shares, dcf_growth, dcf_margin, dcf_wacc, terminal_growth)
    if not dcf_result:
        st.warning("A DCF cannot be calculated because revenue, share count, or another required input is unavailable.")
    else:
        dcf_kpis = st.columns(4)
        dcf_kpis[0].metric("Implied Value / Share", compact_number(dcf_result["implied_price"]), percent(dcf_result["implied_price"] / row.price - 1) if pd.notna(row.price) and row.price else None)
        dcf_kpis[1].metric("Enterprise Value", compact_number(dcf_result["enterprise_value"]))
        dcf_kpis[2].metric("Equity Value", compact_number(dcf_result["equity_value"]))
        dcf_kpis[3].metric("Terminal Value Share", percent(dcf_result["terminal_value_pct"]))
        st.dataframe(formatted_table(forecast), use_container_width=True, hide_index=True)
        c1, c2 = st.columns(2)
        scenarios = scenario_table(row.revenue, net_debt, shares, dcf_growth, dcf_margin, dcf_wacc, terminal_growth)
        c1.dataframe(formatted_table(scenarios), use_container_width=True, hide_index=True)
        sensitivity = sensitivity_table(row.revenue, net_debt, shares, dcf_growth, dcf_margin, dcf_wacc, terminal_growth)
        c2.dataframe(sensitivity.style.format("${:,.2f}"), use_container_width=True)
    st.markdown("### Historical Valuation Range")
    hist_valuation = historical_valuation(company, row)
    if hist_valuation.empty:
        st.info("Historical valuation cannot be estimated from the available annual share-count and price history.")
    else:
        hist_fig = px.line(hist_valuation.melt("Year", var_name="Multiple", value_name="Value"), x="Year", y="Value", color="Multiple", markers=True)
        st.plotly_chart(style(hist_fig, "Approximate Fiscal-Year Valuation Multiples"), use_container_width=True)
        historical_pe = hist_valuation["P/E"].dropna()
        if pd.notna(row.pe) and not historical_pe.empty:
            percentile_rank = (historical_pe <= row.pe).mean()
            st.caption(f"Current trailing P/E is near the {percentile_rank:.0%} percentile of the available fiscal-year observations. Historical values are approximations based on year-end prices and reported diluted shares.")

with tabs[5]:
    st.subheader("Market Performance & Earnings")
    st.caption("Detail datasets are loaded only when requested to keep the 40-company overview fast.")
    if st.toggle("Load market and earnings detail", value=False):
        sector_benchmark = SECTOR_ETFS.get(row.sector, "SPY")
        benchmark = st.selectbox("Benchmark", list(dict.fromkeys(["SPY", sector_benchmark, "QQQ", "IWM"])), index=0)
        period = st.selectbox("Performance period", ["1y", "3y", "5y"], index=2)
        with st.spinner("Loading benchmark and earnings detail…"):
            price_series = cached_prices((selected, benchmark), period)
            research = cached_research(selected)
        stats = performance_statistics(price_series, selected, benchmark)
        if price_series.empty or stats.empty:
            st.info("Benchmark price history is unavailable for this selection.")
        else:
            normalized = price_series.dropna().div(price_series.dropna().iloc[0]).sub(1)
            normalized.index.name = "Date"
            perf_fig = px.line(normalized.reset_index().melt("Date", var_name="Ticker", value_name="Return"), x="Date", y="Return", color="Ticker")
            perf_fig.update_yaxes(tickformat=".0%")
            st.plotly_chart(style(perf_fig, f"{selected} vs {benchmark} Total Return"), use_container_width=True)
            st.dataframe(stats.style.format({"Total Return": "{:.1%}", "Annualized Return": "{:.1%}", "Volatility": "{:.1%}", "Beta": "{:.2f}", "Sharpe (4% RF)": "{:.2f}", "Maximum Drawdown": "{:.1%}"}), use_container_width=True, hide_index=True)
        quarterly = quarterly_trends(research.quarterly_income)
        if not quarterly.empty:
            quarterly_fig = px.bar(quarterly.reset_index().melt("Quarter", var_name="Metric", value_name="Value"), x="Quarter", y="Value", color="Metric", barmode="group")
            st.plotly_chart(style(quarterly_fig, "Quarterly Revenue and Net Income"), use_container_width=True)
        else:
            st.info("Quarterly statement history is unavailable.")
        surprises = earnings_surprises(research.earnings_dates)
        if not surprises.empty:
            st.markdown("#### Earnings Surprises")
            st.dataframe(surprises.style.format({"EPS Estimate": "{:.2f}", "Reported EPS": "{:.2f}", "Surprise": "{:.1%}"}), use_container_width=True, hide_index=True)
        else:
            st.info("Earnings surprise history is unavailable from Yahoo Finance.")

with tabs[6]:
    st.subheader("Sector Analysis")
    st.dataframe(formatted_table(sector_summary), use_container_width=True, hide_index=True)
    c1, c2 = st.columns(2)
    c1.plotly_chart(ranking_bar(sector_summary.rename(columns={"sector": "ticker"}), "quality_score", "Average Quality Score by Sector", top_n=30), use_container_width=True)
    c2.plotly_chart(ranking_bar(sector_summary.rename(columns={"sector": "ticker"}), "operating_margin", "Average Operating Margin by Sector", top_n=30, percent=True), use_container_width=True)
    c1.plotly_chart(ranking_bar(sector_summary.rename(columns={"sector": "ticker"}), "revenue_growth", "Average Revenue Growth by Sector", top_n=30, percent=True), use_container_width=True)
    c2.plotly_chart(ranking_bar(sector_summary.rename(columns={"sector": "ticker"}), "ev_to_ebitda", "Average EV / EBITDA by Sector", top_n=30), use_container_width=True)
    st.caption("Quality scores are calculated primarily within sectors, reducing structural bias between business models. Groups with fewer than three companies use universe-wide percentiles.")

with tabs[7]:
    st.subheader("Research Library")
    st.write("Save reusable watchlists and point-in-time ranking snapshots locally with the project.")
    c1, c2 = st.columns(2)
    with c1.form("watchlist_form"):
        watchlist_name = st.text_input("Watchlist name", value="Core Coverage")
        save_watchlist_clicked = st.form_submit_button("Save current ticker universe", use_container_width=True)
        if save_watchlist_clicked and watchlist_name.strip():
            save_watchlist(watchlist_name, tickers); st.success(f"Saved {len(tickers)} tickers to {watchlist_name}.")
    with c2.form("snapshot_form"):
        snapshot_name = st.text_input("Snapshot name", value=pd.Timestamp.today().strftime("Research Snapshot %Y-%m-%d"))
        save_snapshot_clicked = st.form_submit_button("Save current rankings", use_container_width=True)
        if save_snapshot_clicked and snapshot_name.strip():
            save_snapshot(scored, snapshot_name); st.success("Point-in-time ranking snapshot saved.")
    saved_lists = watchlists()
    if saved_lists:
        st.markdown("#### Saved Watchlists")
        for name, saved_tickers in saved_lists.items():
            a, b = st.columns([4, 1])
            a.code(", ".join(saved_tickers), language=None)
            b.button(f"Load {name}", key=f"load_{name}", use_container_width=True,
                     on_click=lambda values=saved_tickers: st.session_state.update(ticker_picker=values))
    history_snapshots = snapshot_history()
    if not history_snapshots.empty:
        st.markdown("#### Snapshot History")
        snapshot_ticker = st.selectbox("Track score history", sorted(history_snapshots.ticker.unique()))
        tracked = history_snapshots[history_snapshots.ticker == snapshot_ticker].copy()
        tracked["saved_at"] = pd.to_datetime(tracked.saved_at)
        snapshot_fig = px.line(tracked, x="saved_at", y="quality_score", color="snapshot", markers=True)
        st.plotly_chart(style(snapshot_fig, f"{snapshot_ticker} Quality Score History"), use_container_width=True)
        st.dataframe(formatted_table(history_snapshots), use_container_width=True, hide_index=True)

with tabs[8]:
    st.subheader("Export Center")
    st.write("Download the current live-data snapshot. Exports preserve raw numeric values for downstream modeling.")
    ratio_df = scored[[c for c in RATIO_COLUMNS if c in scored.columns]]
    ranking_df = scored[["rank", "ticker", "company_name", "sector", "scoring_basis"] + SCORE_COLUMNS]
    financial_cols = ["ticker", "company_name", "revenue", "ebitda", "net_income", "operating_cash_flow", "free_cash_flow", "cash", "total_debt"]
    workbook = excel_workbook(scored, ranking_df, sector_summary, scored[financial_cols])
    c1, c2 = st.columns(2)
    c1.download_button("Download full dataset (CSV)", csv_bytes(scored), "financial_summary.csv", "text/csv", use_container_width=True)
    c2.download_button("Download ratio table (CSV)", csv_bytes(ratio_df), "financial_ratios.csv", "text/csv", use_container_width=True)
    c1.download_button("Download quality ranking (CSV)", csv_bytes(ranking_df), "financial_quality_ranking.csv", "text/csv", use_container_width=True)
    c2.download_button("Download complete Excel workbook", workbook, "financial_analysis_workbook.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", use_container_width=True, type="primary")
    tear_sheet = company_tear_sheet(row, company.history, thesis, alerts, dcf_result)
    st.download_button(f"Download {selected} research tear sheet (PDF)", tear_sheet, f"{selected}_research_tear_sheet.pdf", "application/pdf", use_container_width=True)

st.divider()
st.caption("Educational and portfolio use only — not investment advice. Verify material figures against company filings before making decisions.")
