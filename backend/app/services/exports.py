"""Excel and PDF exports of a report (document + computed summary dictionaries)."""

import io
from datetime import date
from pathlib import Path
from xml.sax.saxutils import escape

from openpyxl import Workbook
from openpyxl.drawing.image import Image as XlImage
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import landscape, letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    Image,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from app.core.config import get_settings
from app.services.official_report import build_pdf, build_xlsx  # noqa: F401

ORG_LINES = [
    "Iglesia Cristiana Cuadrangular",
    "Distrito Nororiente",
    "Personería Jurídica Especial N° 2002 Diciembre 19 de 1996",
    "Nit. 890.200.937-3",
]
MONTHS = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
          "septiembre", "octubre", "noviembre", "diciembre"]  # fmt: skip


def month_label(period: date) -> str:
    return f"{MONTHS[period.month - 1].capitalize()} de {period.year}"


def cop(value: int) -> str:
    return f"$ {value:,.0f}".replace(",", ".")


DEFAULT_LOGO = Path(__file__).resolve().parent.parent / "assets" / "logo.png"
FLAG = DEFAULT_LOGO.with_name("flag.png")


def _logo_path() -> Path | None:
    configured = Path(get_settings().logo_path) if get_settings().logo_path else None
    if configured and configured.is_file():
        return configured
    return DEFAULT_LOGO if DEFAULT_LOGO.is_file() else None


def _no_formulas(wb: Workbook) -> None:
    """Names and places are typed by people: a leading "=" must never become a formula."""
    for sheet in wb.worksheets:
        for row in sheet.iter_rows():
            for cell in row:
                if cell.data_type == "f":
                    cell.data_type = "s"


def build_directory_xlsx(church: str, people: list) -> bytes:
    """The people of one church's directory, ready to open in Excel."""
    wb = Workbook()
    sheet = wb.active
    sheet.title = "Directorio"
    sheet.append([f"Directorio de {church}"])
    sheet["A1"].font = Font(name="Times New Roman", bold=True, size=13)
    sheet.append([])
    sheet.append(["Nombre", "Cédula", "Dirección", "Activo"])
    for cell in sheet[3]:
        cell.font = Font(name="Times New Roman", bold=True)
    for person in people:
        sheet.append(
            [
                person.full_name,
                str(person.document_id),
                person.address or "",
                "Sí" if person.is_active else "No",
            ]
        )
    for column, width in zip("ABCD", (34, 16, 40, 9), strict=True):
        sheet.column_dimensions[column].width = width
    sheet.freeze_panes = "A4"
    _no_formulas(wb)
    _serif(wb)
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


# ------------------------------------------------------------------ zone consolidated
CONSOLIDATED_COLUMNS = [
    ("church_name", "Iglesia", False),
    ("tithes", "Diezmos", True),
    ("offerings", "Ofrendas", True),
    ("total_entries", "Total entradas", True),
    ("district", "Distrito", True),
    ("finca", "Fondo E. Finca", True),
    ("total_expenses", "Total gastos", True),
    ("total_to_send", "Total a enviar", True),
    ("cash_balance", "Saldo en caja", True),
    ("converts", "Convertidos", False),
    ("baptized_water", "Bautizados agua", False),
    ("baptized_spirit", "Bautizados Espíritu", False),
    ("active_members", "Miembros activos", False),
]
STATUS_LABEL = {
    "submitted": "Enviado (sin recibir)",
    "returned": "Devuelto",
    "missing": "Sin informe",
}


def _consolidated_rows(data: dict) -> tuple[list[list], list]:
    rows = [[row.get(key, "") for key, _, _ in CONSOLIDATED_COLUMNS] for row in data["churches"]]
    totals = ["TOTAL ZONA"] + [data["totals"].get(key, 0) for key, _, _ in CONSOLIDATED_COLUMNS[1:]]
    return rows, totals


def _pending_lines(data: dict) -> list[list]:
    return [
        [p["church_name"], STATUS_LABEL.get(p["status"], p["status"]), p["late_days"] or ""]
        for p in data.get("pending", [])
    ]


def _serif(wb: Workbook) -> None:
    for ws in wb.worksheets:
        for row in ws.iter_rows():
            for cell in row:
                if cell.font.name != "Times New Roman":
                    cell.font = Font(
                        name="Times New Roman", bold=cell.font.bold, size=cell.font.size
                    )


def build_consolidated_xlsx(zone: str, period: date, data: dict) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Consolidado"
    ws.print_options.horizontalCentered = True
    bold = Font(name="Times New Roman", bold=True)
    head = PatternFill("solid", fgColor="DDE6F0")
    row = 1
    logo = _logo_path()
    if logo:
        image = XlImage(str(logo))
        image.width, image.height = 70, 70
        ws.add_image(image, "A1")
    flag = XlImage(str(FLAG))
    flag.width, flag.height = 63, 70
    ws.add_image(flag, "G1")
    for text in ORG_LINES:
        ws.cell(row=row, column=3, value=text).font = Font(
            name="Times New Roman", bold=row == 1, size=12 if row == 1 else 10
        )
        row += 1
    ws.cell(
        row=row + 1, column=1, value=f"Consolidado — {zone} — {month_label(period)}"
    ).font = Font(name="Times New Roman", bold=True, size=14)
    counts = data["counts"]
    ws.cell(
        row=row + 2,
        column=1,
        value=(
            f"Informes recibidos: {counts['received']} de {counts['total']} · "
            f"enviados por revisar: {counts['submitted']} · sin informe: {counts['missing']}"
        ),
    )
    row += 4
    for index, (_, label, _) in enumerate(CONSOLIDATED_COLUMNS, start=1):
        cell = ws.cell(row=row, column=index, value=label)
        cell.font, cell.fill = bold, head
    rows, totals = _consolidated_rows(data)
    for values in [*rows, totals]:
        row += 1
        for index, value in enumerate(values, start=1):
            cell = ws.cell(row=row, column=index, value=value)
            if CONSOLIDATED_COLUMNS[index - 1][2]:
                cell.number_format = '"$" #,##0'
            if values is totals:
                cell.font = bold
    ws.column_dimensions["A"].width = 30
    for index in range(2, len(CONSOLIDATED_COLUMNS) + 1):
        ws.column_dimensions[get_column_letter(index)].width = 16
    pending = _pending_lines(data)
    if pending:
        row += 3
        ws.cell(row=row, column=1, value="Iglesias sin recibir").font = bold
        for index, label in enumerate(["Iglesia", "Estado", "Días de retraso"], start=1):
            cell = ws.cell(row=row + 1, column=index, value=label)
            cell.font, cell.fill = bold, head
        for offset, values in enumerate(pending, start=2):
            for index, value in enumerate(values, start=1):
                ws.cell(row=row + offset, column=index, value=value)
    _no_formulas(wb)
    _serif(wb)
    buffer = io.BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


def build_consolidated_pdf(zone: str, period: date, data: dict) -> bytes:
    styles = getSampleStyleSheet()
    styles["Normal"].fontName, styles["Title"].fontName = "Times-Roman", "Times-Bold"
    small = ParagraphStyle("small", parent=styles["Normal"], fontSize=8)
    title = ParagraphStyle("title", parent=styles["Title"], fontSize=14)
    grid = TableStyle(
        [
            ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#DDE6F0")),
            ("FONTNAME", (0, 0), (-1, -1), "Times-Roman"),
            ("FONTSIZE", (0, 0), (-1, -1), 7),
            ("ALIGN", (1, 1), (-1, -1), "RIGHT"),
            ("FONTNAME", (0, -1), (-1, -1), "Times-Bold"),
        ]
    )
    story: list = []
    logo = _logo_path()
    if logo:
        story.append(Image(str(logo), width=1.6 * cm, height=1.6 * cm, hAlign="CENTER"))
    centred = ParagraphStyle("centred", parent=small, alignment=TA_CENTER)
    story.append(Paragraph("<br/>".join(ORG_LINES), centred))
    story.append(
        Paragraph(f"CONSOLIDADO — {escape(zone.upper())} — {month_label(period).upper()}", title)
    )
    counts = data["counts"]
    story.append(
        Paragraph(
            f"Informes recibidos: <b>{counts['received']}</b> de {counts['total']} · enviados por "
            f"revisar: {counts['submitted']} · sin informe: {counts['missing']}",
            centred,
        )
    )
    story.append(Spacer(1, 0.3 * cm))
    rows, totals = _consolidated_rows(data)
    table = [[label for _, label, _ in CONSOLIDATED_COLUMNS]]
    for values in [*rows, totals]:
        table.append(
            [cop(v) if CONSOLIDATED_COLUMNS[i][2] else str(v) for i, v in enumerate(values)]
        )
    t = Table(table, repeatRows=1)
    t.setStyle(grid)
    story.append(t)
    pending = _pending_lines(data)
    if pending:
        story.append(Spacer(1, 0.4 * cm))
        story.append(Paragraph("<b>Iglesias sin recibir</b>", small))
        sheet = Table(
            [["Iglesia", "Estado", "Días de retraso"], *[[str(c) for c in p] for p in pending]]
        )
        sheet.setStyle(grid)
        story.append(sheet)
    buffer = io.BytesIO()
    width, height = landscape(letter)

    def flag(canvas, _doc):  # top right corner of the first page, beside the heading
        canvas.drawImage(
            str(FLAG), width - 3 * cm, height - 3 * cm, 1.9 * cm, 2.1 * cm, mask="auto"
        )

    SimpleDocTemplate(
        buffer, pagesize=landscape(letter), leftMargin=1 * cm, rightMargin=1 * cm, topMargin=1 * cm
    ).build(story, onFirstPage=flag)
    return buffer.getvalue()
