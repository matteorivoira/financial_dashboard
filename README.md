# Multi-Company Financial Analysis Dashboard

An interactive equity-research dashboard that retrieves public-company data at runtime and compares 30–40 companies across growth, profitability, cash flow, liquidity, leverage, valuation, and financial quality.

The project is designed as a recruiter-friendly finance portfolio piece: a clean analyst workspace, transparent calculations, cross-sectional rankings, company diagnostics, and exportable research outputs.

## Key features

- Editable multi-company universe with a 40-company default watchlist
- Live market and annual financial-statement data from Yahoo Finance via `yfinance`
- Executive KPIs and cross-company rankings
- Company deep dives with statement, margin, cash, debt, and stock-price trends
- Rule-based analyst commentary for growth, profitability, cash flow, leverage, and valuation
- Automated investment-thesis drivers, risks, catalysts, and financial-health alerts
- Peer tables, scatterplots, ratio heatmaps, and selectable comparisons
- A transparent, sector-relative 0–100 financial quality model
- Sector aggregation and sector-relative valuation labels
- Five-year DCF forecasts with editable assumptions, bull/base/bear scenarios, and sensitivity tables
- Historical valuation ranges and benchmark-relative return, beta, volatility, Sharpe, and drawdown analysis
- Quarterly earnings trends and EPS surprise history when available
- Data-completeness diagnostics, reusable watchlists, and point-in-time score snapshots
- CSV exports plus a formatted, multi-tab Excel research workbook
- Downloadable two-page PDF company research tear sheets
- One-hour Streamlit caching and graceful missing-data handling

## Tools used

- Python
- Streamlit
- Pandas and NumPy
- yfinance
- Plotly
- OpenPyXL / XlsxWriter
- ReportLab

## Run locally

Python 3.10 or newer is recommended.

```bash
cd financial_dashboard
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

The first load can take several minutes for a 40-company universe because financial statements are retrieved for every ticker. Results are cached for one hour. Use **Refresh live data** in the sidebar to clear the cache and request a fresh snapshot.

## Customize the ticker universe

Use **Quick universe** in the sidebar to load the full coverage list, a sector group, a mega-cap list, or one of your saved universes. The searchable ticker picker lets you remove companies with one click or type a new symbol and press Enter. Open **Save or manage custom universes**, give the current selection a name, and save it for future sessions; custom universes can also be updated or deleted there. The supplied [optional ticker list](data/optional_ticker_list.csv) is another convenient starting universe. To change the permanent presets, edit `PRESET_UNIVERSES` near the top of `app.py`.

Yahoo Finance ticker conventions apply. For example, non-US listings or share classes may require exchange-specific symbols.

## Financial quality methodology

The model calculates percentile ranks primarily within each sector, so structurally different industries are compared more fairly. Sectors with fewer than three selected companies fall back to universe-wide percentiles. Scores remain relative—not absolute credit ratings or intrinsic-value estimates.

| Category | Weight | Inputs |
|---|---:|---|
| Growth | 20% | Revenue growth, net-income growth |
| Profitability | 25% | Gross, operating and net margins; ROE; ROA |
| Cash flow | 20% | FCF margin, cash conversion |
| Balance sheet | 20% | Current ratio, debt/EBITDA, debt/equity |
| Valuation | 15% | P/E, price/sales, EV/EBITDA |

Higher values rank better for growth, profitability, cash flow, and liquidity. Lower values rank better for leverage and valuation multiples. When a metric is missing, its category uses the remaining inputs. When an entire category is missing, the final score reweights the available categories proportionally.

Core formulas are implemented in `src/financial_metrics.py`, and weights/directions are visible in `src/scoring_model.py`.

## Project structure

```text
financial_dashboard/
├── app.py
├── requirements.txt
├── README.md
├── data/
│   └── optional_ticker_list.csv
├── exports/
│   └── generated_reports_go_here
└── src/
    ├── data_loader.py
    ├── financial_metrics.py
    ├── scoring_model.py
    ├── charts.py
    ├── exports.py
    ├── dcf.py
    ├── research_features.py
    ├── persistence.py
    ├── report.py
    └── utils.py
```

## Data limitations

- Yahoo Finance is a convenient public aggregator, not a substitute for audited filings.
- Field availability and naming vary by issuer, sector, domicile, and reporting standard.
- Annual statements can lag company filings, and market data can be delayed.
- Banks and insurers have structurally different balance sheets; EBITDA, current ratio, and conventional debt ratios may be unavailable or economically less meaningful.
- Cross-listed or OTC securities can have different currencies and reporting periods. This version does not perform currency normalization.
- Negative earnings, EBITDA, or equity can make common valuation and leverage ratios non-meaningful. The application displays unavailable data rather than forcing a result.
- Sector-relative labels are descriptive comparisons, not fair-value estimates or recommendations.

Always verify material figures against company filings before using them in research.

## Future improvements

- Add SEC EDGAR Company Facts as a filing-first US data source
- Support Financial Modeling Prep and Alpha Vantage keys through Streamlit secrets
- Normalize currencies and fiscal calendars for international comparisons
- Add quarterly and trailing-twelve-month analysis
- Persist snapshots in a database for reproducible point-in-time analysis
- Add consensus-estimate revisions and transcript-derived themes
- Add user authentication for hosted multi-user deployments
- Add unit tests with fixed statement fixtures and CI data-contract checks

## Skills demonstrated

Financial statement analysis, ratio analysis, equity research, valuation, financial modeling, Python data analysis, dashboard development, data visualization, quality-score design, and portfolio-ready reporting.

## Disclaimer

This project is for educational and portfolio purposes only. It is not investment advice. Financial data is pulled from public sources and may contain errors, delays, or missing values.
