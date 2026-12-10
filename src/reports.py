"""Downloadable CSV, Excel, and PDF reports with report date and data limitations."""
from __future__ import annotations

import csv
import io
import textwrap
from datetime import datetime

import pandas as pd
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas


def csv_report(rows):
    if not rows:
        return ""
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=list(rows[0].keys()), extrasaction="ignore")
    writer.writeheader()
    for row in rows:
        safe = {}
        for key, value in row.items():
            if isinstance(value, str) and value[:1] in {"=", "+", "-", "@", "\t", "\r"}:
                value = "'" + value
            safe[key] = value
        writer.writerow(safe)
    return stream.getvalue()


def excel_report(rows, sheet_name="Report"):
    """Create a formula-safe XLSX workbook for report or query rows."""
    frame = pd.DataFrame(rows) if rows else pd.DataFrame({"Notice": ["No records matched."]})
    frame.columns = [
        ("'" + str(c) if str(c)[:1] in {"=", "+", "-", "@", "\t", "\r"} else str(c))
        for c in frame.columns
    ]
    for column in frame.columns:
        frame[column] = frame[column].map(
            lambda value: "'" + value
            if isinstance(value, str) and value[:1] in {"=", "+", "-", "@", "\t", "\r"}
            else value
        )
    buffer = io.BytesIO()
    title = (sheet_name or "Report")[:31]
    with pd.ExcelWriter(buffer, engine="xlsxwriter") as writer:
        frame.to_excel(writer, index=False, sheet_name=title)
        workbook = writer.book
        worksheet = writer.sheets[title]
        header = workbook.add_format(
            {"bold": True, "bg_color": "#E8EEF4", "font_color": "#17212F", "border": 1}
        )
        for column, name in enumerate(frame.columns):
            worksheet.write(0, column, str(name), header)
            width = min(42, max(12, len(str(name)) + 2))
            worksheet.set_column(column, column, width)
        worksheet.freeze_panes(1, 0)
        if len(frame.columns) > 0:
            worksheet.autofilter(0, 0, max(0, len(frame)), len(frame.columns) - 1)
    return buffer.getvalue()


def pdf_report(title, summary, notes=None):
    buffer = io.BytesIO()
    page = canvas.Canvas(buffer, pagesize=letter)
    _, height = letter
    y = height - 55

    def ensure_space(needed: int = 20):
        nonlocal y
        if y < 65 + needed:
            page.showPage()
            y = height - 50
            page.setFont("Helvetica", 9)

    page.setTitle(title)
    page.setFont("Helvetica-Bold", 17)
    page.drawString(45, y, str(title)[:80])
    y -= 26
    page.setFont("Helvetica", 9)
    page.drawString(45, y, "Generated: " + datetime.now().astimezone().strftime("%Y-%m-%d %H:%M %Z"))
    y -= 24

    for key, value in summary.items():
        if isinstance(value, float):
            text = f"{key.replace('_', ' ').title()}: {value:.3f}"
        else:
            text = f"{key.replace('_', ' ').title()}: {value}"
        for line in textwrap.wrap(text, width=102) or [text]:
            ensure_space(16)
            page.drawString(45, y, line)
            y -= 15

    y -= 10
    ensure_space(30)
    page.setFont("Helvetica-Bold", 10)
    page.drawString(45, y, "Limitations")
    y -= 16
    page.setFont("Helvetica", 9)
    for note in notes or [
        "Dataset origin is not verified.",
        "salary_lpa units and resume_score scale are unverified.",
    ]:
        wrapped = textwrap.wrap("• " + str(note), width=102, subsequent_indent="  ")
        for line in wrapped:
            ensure_space(15)
            page.drawString(45, y, line)
            y -= 14

    page.save()
    return buffer.getvalue()