"""Generate a polished company research tear sheet as a PDF."""
from __future__ import annotations

from io import BytesIO

import pandas as pd
from reportlab.graphics.shapes import Drawing, Line, Rect, String
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from .utils import compact_number, multiple, percent


NAVY, BLUE, SLATE, LIGHT, GREEN, RED = colors.HexColor("#0B1728"), colors.HexColor("#168AAD"), colors.HexColor("#475569"), colors.HexColor("#E2E8F0"), colors.HexColor("#15803D"), colors.HexColor("#B91C1C")


def _footer(canvas, doc):
    canvas.saveState()
    canvas.setStrokeColor(colors.HexColor("#CBD5E1")); canvas.line(42, 34, letter[0] - 42, 34)
    canvas.setFont("Helvetica", 7); canvas.setFillColor(SLATE)
    canvas.drawString(42, 22, "Educational portfolio research - not investment advice")
    canvas.drawRightString(letter[0] - 42, 22, f"Page {doc.page}")
    canvas.restoreState()


def _trend_chart(history: pd.DataFrame) -> Drawing:
    drawing = Drawing(500, 155)
    drawing.add(String(0, 140, "Annual revenue and free cash flow trend", fontName="Helvetica-Bold", fontSize=10, fillColor=NAVY))
    if history.empty or "Revenue" not in history:
        drawing.add(String(0, 70, "Historical series unavailable", fontSize=9, fillColor=SLATE)); return drawing
    data = history.tail(5).copy()
    for column in ["Revenue", "Free Cash Flow"]:
        if column not in data:
            data[column] = 0.0
        data[column] = pd.to_numeric(data[column], errors="coerce").replace([float("inf"), float("-inf")], 0).fillna(0)
    maximum = max(data["Revenue"].abs().max(), data.get("Free Cash Flow", pd.Series([0])).abs().max(), 1)
    base_y, chart_h, bar_w = 25, 95, 34
    drawing.add(Line(25, base_y, 490, base_y, strokeColor=LIGHT))
    for i, (date, values) in enumerate(data.iterrows()):
        x = 45 + i * 88
        revenue_h = max(float(values.get("Revenue", 0)) / maximum * chart_h, 0)
        fcf_h = max(float(values.get("Free Cash Flow", 0)) / maximum * chart_h, 0)
        drawing.add(Rect(x, base_y, bar_w, revenue_h, fillColor=BLUE, strokeColor=None))
        drawing.add(Rect(x + bar_w + 3, base_y, bar_w, fcf_h, fillColor=GREEN, strokeColor=None))
        drawing.add(String(x + 8, 10, str(pd.Timestamp(date).year), fontSize=7, fillColor=SLATE))
    drawing.add(Rect(355, 140, 8, 8, fillColor=BLUE, strokeColor=None)); drawing.add(String(367, 140, "Revenue", fontSize=7))
    drawing.add(Rect(420, 140, 8, 8, fillColor=GREEN, strokeColor=None)); drawing.add(String(432, 140, "FCF", fontSize=7))
    return drawing


def company_tear_sheet(row: pd.Series, history: pd.DataFrame, thesis: dict, alerts: list[dict], dcf_result: dict | None = None) -> bytes:
    output = BytesIO()
    doc = SimpleDocTemplate(output, pagesize=letter, rightMargin=42, leftMargin=42, topMargin=42, bottomMargin=46,
                            title=f"{row.get('ticker')} Research Tear Sheet")
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="TitleCenter", parent=styles["Title"], textColor=NAVY, alignment=TA_CENTER, fontSize=22, leading=26))
    styles.add(ParagraphStyle(name="Section", parent=styles["Heading2"], textColor=NAVY, fontSize=13, spaceBefore=12, spaceAfter=7))
    styles.add(ParagraphStyle(name="BodySmall", parent=styles["BodyText"], fontSize=8.5, leading=12, textColor=SLATE))
    story = [Paragraph(str(row.get("company_name", row.get("ticker"))), styles["TitleCenter"]),
             Paragraph(f"{row.get('ticker')} | {row.get('sector', 'Unknown')} | Automated research tear sheet", ParagraphStyle("Subtitle", parent=styles["BodyText"], alignment=TA_CENTER, textColor=SLATE)), Spacer(1, 14)]
    metrics = [
        ["Share Price", compact_number(row.get("price")), "Market Cap", compact_number(row.get("market_cap"))],
        ["Revenue", compact_number(row.get("revenue")), "Free Cash Flow", compact_number(row.get("free_cash_flow"))],
        ["Revenue Growth", percent(row.get("revenue_growth")), "Operating Margin", percent(row.get("operating_margin"))],
        ["P/E", multiple(row.get("pe")), "EV / EBITDA", multiple(row.get("ev_to_ebitda"))],
        ["Quality Score", f"{row.get('quality_score', float('nan')):.1f}/100", "Universe Rank", f"#{int(row['rank'])}" if pd.notna(row.get("rank")) else "N/A"],
    ]
    table = Table(metrics, colWidths=[1.15 * inch, 1.35 * inch, 1.15 * inch, 1.35 * inch], rowHeights=.34 * inch)
    table.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F8FAFC")), ("GRID", (0, 0), (-1, -1), .4, LIGHT),
                               ("FONTNAME", (0, 0), (-1, -1), "Helvetica"), ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                               ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"), ("FONTSIZE", (0, 0), (-1, -1), 8),
                               ("TEXTCOLOR", (0, 0), (-1, -1), NAVY), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LEFTPADDING", (0, 0), (-1, -1), 8)]))
    story.extend([table, Spacer(1, 12), _trend_chart(history), Paragraph("Investment Thesis", styles["Section"])])
    thesis_rows = []
    for heading, key in [("Drivers", "drivers"), ("Risks", "risks"), ("Potential Catalysts", "catalysts")]:
        text = "<br/>".join(f"- {item}" for item in thesis.get(key, []))
        thesis_rows.append([Paragraph(f"<b>{heading}</b>", styles["BodySmall"]), Paragraph(text, styles["BodySmall"])])
    thesis_table = Table(thesis_rows, colWidths=[1.2 * inch, 5.25 * inch])
    thesis_table.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), .4, LIGHT), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                                      ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#EFF6FF")), ("LEFTPADDING", (0, 0), (-1, -1), 8),
                                      ("RIGHTPADDING", (0, 0), (-1, -1), 8), ("TOPPADDING", (0, 0), (-1, -1), 7), ("BOTTOMPADDING", (0, 0), (-1, -1), 7)]))
    story.extend([thesis_table, PageBreak(), Paragraph("Financial Diagnostics", styles["Section"])])
    ratio_data = [["Metric", "Value"], ["Gross Margin", percent(row.get("gross_margin"))], ["Operating Margin", percent(row.get("operating_margin"))],
                  ["Net Margin", percent(row.get("net_margin"))], ["ROE", percent(row.get("roe"))], ["FCF Margin", percent(row.get("fcf_margin"))],
                  ["Current Ratio", multiple(row.get("current_ratio"))], ["Debt / EBITDA", multiple(row.get("debt_to_ebitda"))],
                  ["Price / Sales", multiple(row.get("price_to_sales"))]]
    ratio_table = Table(ratio_data, colWidths=[2.4 * inch, 1.5 * inch], repeatRows=1)
    ratio_table.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), NAVY), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                                     ("GRID", (0, 0), (-1, -1), .4, LIGHT), ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                                     ("FONTSIZE", (0, 0), (-1, -1), 8.5), ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
                                     ("LEFTPADDING", (0, 0), (-1, -1), 8), ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]))
    story.extend([ratio_table, Paragraph("Risk and Monitoring Flags", styles["Section"])])
    for alert in alerts:
        color = RED if alert["level"] == "High" else colors.HexColor("#B45309") if alert["level"] == "Medium" else GREEN
        story.append(KeepTogether([Paragraph(f"<font color='{color.hexval()}'><b>{alert['level']}: {alert['title']}</b></font>", styles["BodySmall"]), Paragraph(alert["detail"], styles["BodySmall"]), Spacer(1, 6)]))
    if dcf_result:
        story.extend([Paragraph("DCF Valuation Snapshot", styles["Section"]),
                      Paragraph(f"Implied equity value per share: <b>{compact_number(dcf_result.get('implied_price'))}</b><br/>Enterprise value: {compact_number(dcf_result.get('enterprise_value'))}<br/>Terminal value contribution: {percent(dcf_result.get('terminal_value_pct'))}", styles["BodySmall"])])
    story.extend([Spacer(1, 14), Paragraph("Methodology and Disclaimer", styles["Section"]),
                  Paragraph("This automated report combines public data, transparent financial ratios, cross-sectional percentile scoring, and rule-based commentary. It is intended for educational and portfolio use only. It is not investment advice, a recommendation, or a substitute for audited filings and independent due diligence.", styles["BodySmall"])])
    doc.build(story, onFirstPage=_footer, onLaterPages=_footer)
    return output.getvalue()
