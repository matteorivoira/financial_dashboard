"""CSV and multi-sheet Excel export helpers."""
from __future__ import annotations

from io import BytesIO

import pandas as pd


RATIO_COLUMNS = [
    "ticker", "revenue_growth", "net_income_growth", "fcf_growth", "gross_margin",
    "operating_margin", "net_margin", "roa", "roe", "current_ratio", "debt_to_equity",
    "debt_to_ebitda", "cash_to_debt", "fcf_margin", "cash_conversion", "pe", "forward_pe",
    "price_to_sales", "price_to_book", "ev_to_revenue", "ev_to_ebitda",
]


def csv_bytes(df: pd.DataFrame) -> bytes:
    return df.to_csv(index=False).encode("utf-8")


def excel_workbook(summary: pd.DataFrame, rankings: pd.DataFrame, sector: pd.DataFrame,
                   company_financials: pd.DataFrame | None = None) -> bytes:
    output = BytesIO()
    ratios = summary[[c for c in RATIO_COLUMNS if c in summary.columns]]
    with pd.ExcelWriter(output, engine="xlsxwriter") as writer:
        sheets = {
            "Summary": summary, "Company Financials": company_financials if company_financials is not None else summary,
            "Ratios": ratios, "Rankings": rankings, "Sector Analysis": sector,
        }
        for name, frame in sheets.items():
            frame.to_excel(writer, sheet_name=name, index=False)
            worksheet = writer.sheets[name]
            worksheet.freeze_panes(1, 1)
            worksheet.autofilter(0, 0, max(len(frame), 1), max(len(frame.columns) - 1, 0))
            worksheet.set_row(0, 24, writer.book.add_format({"bold": True, "bg_color": "#16324F", "font_color": "white"}))
            for col_idx, col in enumerate(frame.columns):
                width = min(max(len(str(col)) + 2, frame[col].astype(str).str.len().quantile(.9) + 2 if len(frame) else 12), 28)
                worksheet.set_column(col_idx, col_idx, width)
    return output.getvalue()

