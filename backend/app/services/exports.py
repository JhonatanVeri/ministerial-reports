"""Excel and PDF exports of a report (document + computed summary dictionaries)."""

import io
from datetime import date
from pathlib import Path
from xml.sax.saxutils import escape

from openpyxl import Workbook
from openpyxl.drawing.image import Image as XlImage
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from reportlab.lib import colors
from reportlab.lib.pagesizes import landscape, letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    Image,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from app.core.config import get_settings

ORG_LINES = [
    "Iglesia Cristiana Cuadrangular",
    "Distrito Nororiente",
    "Personería Jurídica Especial N° 2002 Diciembre 19 de 1996",
    "Nit. 890.200.937-3",
]
MONTHS = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
          "septiembre", "octubre", "noviembre", "diciembre"]  # fmt: skip
MOVEMENTS = [
    ("converts", "Convertidos"), ("reinstated", "Reintegrados"), ("integrated", "Integrados"),
    ("transferred", "Trasladados"), ("retired", "Retirados"),
    ("baptized_water", "Bautizados en agua"),
    ("baptized_spirit", "Bautizados con el Espíritu Santo"),
    ("divine_healing", "Sanidad divina"), ("lay_members", "Miembros laicos"),
    ("deaths", "Defunciones"), ("adherents", "Adherentes"),
]  # fmt: skip
AVERAGE_LABELS = {
    "sunday_school_adults": "Escuela dominical (adultos)",
    "sunday_school_children": "Escuela dominical (niños)",
    "sunday_night_adults": "Domingos noches (adultos)",
    "sunday_night_children": "Domingos noches (niños)",
    "family_groups": "No. grupos familiares",
    "family_group_adults": "Grupos familiares (adultos)",
    "family_group_children": "Grupos familiares (niños)",
    "weekly_adults": "Reunión semanal (adultos)",
    "weekly_children": "Reunión semanal (niños)",
    "groups_women": "Reuniones grupos: damas",
    "groups_men": "Reuniones grupos: caballeros",
    "groups_youth": "Reuniones grupos: jóvenes",
    "groups_children": "Reuniones grupos: niños",
}
KIND = {"sunday": "Domingo", "weekday": "Entre semana"}


def month_label(period: date) -> str:
    return f"{MONTHS[period.month - 1].capitalize()} de {period.year}"


def cop(value: int) -> str:
    return f"$ {value:,.0f}".replace(",", ".")


DEFAULT_LOGO = Path(__file__).resolve().parent.parent / "assets" / "logo.png"


def _logo_path() -> Path | None:
    configured = Path(get_settings().logo_path) if get_settings().logo_path else None
    if configured and configured.is_file():
        return configured
    return DEFAULT_LOGO if DEFAULT_LOGO.is_file() else None


def _sent_lines(summary: dict) -> list[tuple[str, int]]:
    return [(line["name"], line["amount"]) for line in summary["to_send"]]


def _expense_rows(document: dict, summary: dict) -> list[tuple[str, int]]:
    rows = [("Porcentaje Distrito", summary["district"]), ("Fondo E. Finca", summary["finca"])]
    rows += [(line["name"], line["amount"]) for line in summary["percent_lines"]]
    rows += [(e["name"], e["amount"]) for e in document["expenses"]]
    return rows


def _no_formulas(wb: Workbook) -> None:
    """Names and places are typed by people: a leading "=" must never become a formula."""
    for sheet in wb.worksheets:
        for row in sheet.iter_rows():
            for cell in row:
                if cell.data_type == "f":
                    cell.data_type = "s"


# ------------------------------------------------------------------ Excel
def build_xlsx(church: str, period: date, document: dict, summary: dict) -> bytes:
    wb = Workbook()
    bold = Font(bold=True)
    head = PatternFill("solid", fgColor="DDE6F0")
    money = '"$" #,##0'

    def put_header(ws, title: str) -> int:
        row = 1
        logo = _logo_path()
        if logo:
            image = XlImage(str(logo))
            image.width, image.height = 70, 70
            ws.add_image(image, "A1")
        for text in ORG_LINES:
            ws.cell(row=row, column=3, value=text).font = Font(
                bold=row == 1, size=12 if row == 1 else 10
            )
            row += 1
        ws.cell(row=row + 1, column=1, value=title).font = Font(bold=True, size=14)
        return row + 3

    def table(
        ws, row: int, headers: list[str], rows: list[list], money_cols: tuple[int, ...] = ()
    ) -> int:
        for index, header in enumerate(headers, start=1):
            cell = ws.cell(row=row, column=index, value=header)
            cell.font, cell.fill = bold, head
        for values in rows:
            row += 1
            for index, value in enumerate(values, start=1):
                cell = ws.cell(row=row, column=index, value=value)
                if index in money_cols:
                    cell.number_format = money
        return row + 2

    # --- Sheet 1: monthly report
    ws = wb.active
    ws.title = "Reporte"
    row = put_header(ws, "REPORTE MENSUAL")
    ws.cell(row=row, column=1, value="Nombre:").font = bold
    ws.cell(row=row, column=2, value=document["pastor_name"])
    ws.cell(row=row, column=5, value="Lugar:").font = bold
    ws.cell(row=row, column=6, value=document["place"] or church)
    ws.cell(row=row + 1, column=1, value="Mes y año:").font = bold
    ws.cell(row=row + 1, column=2, value=month_label(period))
    row += 3
    row = table(
        ws, row, ["Movimiento", "Cantidad"], [[label, document[key]] for key, label in MOVEMENTS]
    )
    row = table(
        ws, row, ["Miembros", "Cantidad"],
        [["Activos", document["active_members"]], ["Inactivos", document["inactive_members"]],
         ["Total", summary["members_total"]]],
    )  # fmt: skip
    services = [
        [s["date"], KIND[s["kind"]], s["adults"], s["children"], s["tithes"], s["offerings"]]
        for s in document["services"]
    ]
    services.append(
        [
            "SUBTOTAL",
            "",
            "",
            "",
            summary["tithes"] - 0,
            summary["offerings"] - document["special_sunday_offering"],
        ]
    )
    services.append(
        ["Ofrenda especial dominical", "", "", "", "", document["special_sunday_offering"]]
    )
    services.append(["TOTALES", "", "", "", summary["tithes"], summary["offerings"]])
    row = table(
        ws, row, ["Fecha", "Tipo", "Adultos", "Niños", "Diezmos", "Ofrendas"], services, (5, 6)
    )
    averages = [[AVERAGE_LABELS.get(k, k), v] for k, v in document["averages"].items()]
    if averages:
        row = table(ws, row, ["Promedios", "Cantidad"], averages)
    gastos = [[name, amount] for name, amount in _expense_rows(document, summary)]
    gastos.append(["SALIDAS $", summary["total_expenses"]])
    row = table(ws, row, ["Gastos", "Valor"], gastos, (2,))
    table(
        ws, row, ["Balance", "Valor"],
        [["Balance del mes anterior", document["previous_balance"]],
         ["Total entradas", summary["total_entries"]],
         ["Total de entradas y balances", document["previous_balance"] + summary["total_entries"]],
         ["Total de gastos", summary["total_expenses"]],
         ["Balance en caja", summary["cash_balance"]]],
        (2,),
    )  # fmt: skip

    # --- Sheet 2: money to send
    ws2 = wb.create_sheet("Dineros a enviar")
    row = put_header(ws2, f"DINEROS A ENVIAR — {month_label(period).upper()}")
    rows = [[name, amount] for name, amount in _sent_lines(summary)]
    rows.append(["TOTAL", summary["total_to_send"]])
    table(ws2, row, ["Detalle", "Cantidad"], rows, (2,))

    # --- Sheet 3: donors
    ws3 = wb.create_sheet("Donaciones")
    row = put_header(ws3, f"DONACIONES — {church}")
    donors = [[d["full_name"], d["document_id"], d["amount"]] for d in document["donors"]]
    donors.append(["SUBTOTAL", "", summary["donors_total"]])
    donors.append(["VARIOS", "", document["various_offerings"]])
    donors.append(["TOTAL", "", summary["donors_total"] + document["various_offerings"]])
    table(ws3, row, ["Nombre", "Cédula", "Cantidad"], donors, (3,))

    for sheet in wb.worksheets:
        for index in range(1, 7):
            sheet.column_dimensions[get_column_letter(index)].width = 26
        for cells in sheet.iter_rows():
            for cell in cells:
                cell.alignment = Alignment(vertical="center")
    _no_formulas(wb)
    buffer = io.BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


# ------------------------------------------------------------------ PDF
def build_pdf(church: str, period: date, document: dict, summary: dict) -> bytes:
    styles = getSampleStyleSheet()
    small = ParagraphStyle("small", parent=styles["Normal"], fontSize=8)
    title = ParagraphStyle("title", parent=styles["Title"], fontSize=15)
    grid = TableStyle(
        [
            ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#DDE6F0")),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("ALIGN", (1, 1), (-1, -1), "RIGHT"),
        ]
    )

    def grid_table(data, widths=None):
        t = Table(data, colWidths=widths, repeatRows=1)
        t.setStyle(grid)
        return t

    story: list = []

    def header(subtitle: str) -> None:
        logo = _logo_path()
        if logo:
            story.append(Image(str(logo), width=1.8 * cm, height=1.8 * cm, hAlign="LEFT"))
        story.append(Paragraph("<br/>".join(ORG_LINES), small))
        story.append(Paragraph(subtitle, title))
        story.append(
            Paragraph(
                f"<b>Iglesia:</b> {escape(church)} &nbsp; "
                f"<b>Lugar:</b> {escape(document['place'])} &nbsp; "
                f"<b>Pastor:</b> {escape(document['pastor_name'])} &nbsp; "
                f"<b>Mes:</b> {month_label(period)}",
                small,
            )
        )
        story.append(Spacer(1, 0.3 * cm))

    # Face 1
    header("REPORTE MENSUAL — CARA 1")
    movements = [["Movimiento", "Cantidad"]]
    movements += [[label, str(document[key])] for key, label in MOVEMENTS]
    members = [
        ["Miembros", "Cantidad"],
        ["Activos", str(document["active_members"])],
        ["Inactivos", str(document["inactive_members"])],
        ["Total", str(summary["members_total"])],
    ]
    story.append(Table([[grid_table(movements), grid_table(members)]], colWidths=[9 * cm, 7 * cm]))
    story.append(Spacer(1, 0.3 * cm))
    rows = [["Fecha", "Tipo", "Adultos", "Niños", "Diezmos", "Ofrendas"]]
    for s in document["services"]:
        rows.append(
            [
                s["date"],
                KIND[s["kind"]],
                s["adults"],
                s["children"],
                cop(s["tithes"]),
                cop(s["offerings"]),
            ]
        )
    rows.append(
        ["Ofrenda especial dominical", "", "", "", "", cop(document["special_sunday_offering"])]
    )
    rows.append(["TOTALES", "", "", "", cop(summary["tithes"]), cop(summary["offerings"])])
    story.append(grid_table(rows))
    if document["averages"]:
        story.append(Spacer(1, 0.3 * cm))
        avg = [["Promedios", "Cantidad"]] + [
            [AVERAGE_LABELS.get(k, k), str(v)] for k, v in document["averages"].items()
        ]
        story.append(grid_table(avg, [9 * cm, 3 * cm]))
    story.append(PageBreak())

    # Face 2
    header("REPORTE MENSUAL — CARA 2")
    expenses = [["Gastos", "Valor"]] + [[n, cop(a)] for n, a in _expense_rows(document, summary)]
    expenses.append(["SALIDAS $", cop(summary["total_expenses"])])
    story.append(grid_table(expenses, [11 * cm, 4 * cm]))
    story.append(Spacer(1, 0.3 * cm))
    balance = [
        ["Balance", "Valor"],
        ["Balance del mes anterior", cop(document["previous_balance"])],
        ["Total entradas", cop(summary["total_entries"])],
        ["Total de gastos", cop(summary["total_expenses"])],
        ["Balance en caja", cop(summary["cash_balance"])],
    ]
    story.append(grid_table(balance, [11 * cm, 4 * cm]))
    story.append(Spacer(1, 0.3 * cm))
    send = [["Dineros a enviar", "Cantidad"]] + [[n, cop(a)] for n, a in _sent_lines(summary)]
    send.append(["TOTAL", cop(summary["total_to_send"])])
    story.append(grid_table(send, [11 * cm, 4 * cm]))

    # Donors
    story.append(PageBreak())
    header("DONACIONES")
    donors = [["Nombre", "Cédula", "Cantidad"]] + [
        [d["full_name"], d["document_id"], cop(d["amount"])] for d in document["donors"]
    ]
    donors.append(["Subtotal", "", cop(summary["donors_total"])])
    donors.append(["Varios", "", cop(document["various_offerings"])])
    donors.append(["Total", "", cop(summary["donors_total"] + document["various_offerings"])])
    story.append(grid_table(donors, [8 * cm, 4 * cm, 4 * cm]))

    buffer = io.BytesIO()
    SimpleDocTemplate(buffer, pagesize=letter, leftMargin=1.5 * cm, rightMargin=1.5 * cm).build(
        story
    )
    return buffer.getvalue()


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
    "missing": "Sin reporte",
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


def build_consolidated_xlsx(zone: str, period: date, data: dict) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Consolidado"
    bold = Font(bold=True)
    head = PatternFill("solid", fgColor="DDE6F0")
    row = 1
    logo = _logo_path()
    if logo:
        image = XlImage(str(logo))
        image.width, image.height = 70, 70
        ws.add_image(image, "A1")
    for text in ORG_LINES:
        ws.cell(row=row, column=3, value=text).font = Font(
            bold=row == 1, size=12 if row == 1 else 10
        )
        row += 1
    ws.cell(
        row=row + 1, column=1, value=f"Consolidado — {zone} — {month_label(period)}"
    ).font = Font(bold=True, size=14)
    counts = data["counts"]
    ws.cell(
        row=row + 2,
        column=1,
        value=(
            f"Reportes recibidos: {counts['received']} de {counts['total']} · "
            f"enviados por revisar: {counts['submitted']} · sin reporte: {counts['missing']}"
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
    buffer = io.BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


def build_consolidated_pdf(zone: str, period: date, data: dict) -> bytes:
    styles = getSampleStyleSheet()
    small = ParagraphStyle("small", parent=styles["Normal"], fontSize=8)
    title = ParagraphStyle("title", parent=styles["Title"], fontSize=14)
    grid = TableStyle(
        [
            ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#DDE6F0")),
            ("FONTSIZE", (0, 0), (-1, -1), 7),
            ("ALIGN", (1, 1), (-1, -1), "RIGHT"),
            ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
        ]
    )
    story: list = []
    logo = _logo_path()
    if logo:
        story.append(Image(str(logo), width=1.6 * cm, height=1.6 * cm, hAlign="LEFT"))
    story.append(Paragraph("<br/>".join(ORG_LINES), small))
    story.append(
        Paragraph(f"CONSOLIDADO — {escape(zone.upper())} — {month_label(period).upper()}", title)
    )
    counts = data["counts"]
    story.append(
        Paragraph(
            f"Reportes recibidos: <b>{counts['received']}</b> de {counts['total']} · enviados por "
            f"revisar: {counts['submitted']} · sin reporte: {counts['missing']}",
            small,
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
    SimpleDocTemplate(
        buffer, pagesize=landscape(letter), leftMargin=1 * cm, rightMargin=1 * cm, topMargin=1 * cm
    ).build(story)
    return buffer.getvalue()
