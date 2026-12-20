"""The monthly report as PDF, laid out like the district's official workbook.

Three documents, on legal paper: the monthly report, the money to send and the donations. Column
widths, row heights, merged cells, font sizes, wording and logos are the ones of that workbook, so
change them only when the official format changes.
"""

import io
from datetime import date
from pathlib import Path

from reportlab.lib.pagesizes import legal
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

ASSETS = Path(__file__).resolve().parent.parent / "assets"
PAGE_W, PAGE_H = legal

# Carlito has the same measures as Calibri, the workbook's font, and may be distributed (OFL).
REGULAR, BOLD, ITALIC = "Carlito", "Carlito-Bold", "Carlito-BoldItalic"
for _name, _file in ((REGULAR, "Regular"), (BOLD, "Bold"), (ITALIC, "BoldItalic")):
    pdfmetrics.registerFont(TTFont(_name, str(ASSETS / "fonts" / f"Carlito-{_file}.ttf")))

MONTHS_SHORT = "ene feb mar abr may jun jul ago sep oct nov dic".split()
MONTHS = ["ENERO", "FEBRERO", "MARZO", "ABRIL", "MAYO", "JUNIO", "JULIO", "AGOSTO",
          "SEPTIEMBRE", "OCTUBRE", "NOVIEMBRE", "DICIEMBRE"]  # fmt: skip


def number(value: int) -> str:
    return f"{value:,.0f}".replace(",", ".")


def cop(value: int) -> str:
    return f"$ {number(value)}"


def count(value: int | None) -> str:
    """Like on paper: what did not happen is left blank."""
    return str(value) if value else ""


class Sheet:
    """Draws on a page using the workbook's rows and columns. Rows are numbered from 1."""

    def __init__(self, canvas: Canvas, columns: list[float], heights: dict[int, float],
                 default_height: float, left: float, top: float, scale: float):  # fmt: skip
        self.canvas, self.scale, self.top = canvas, scale, top
        self.heights, self.default_height = heights, default_height
        self.x = [left]
        for width in columns:
            self.x.append(self.x[-1] + width * scale)

    def y(self, row: int) -> float:
        """Upper edge of a row."""
        used = sum(self.heights.get(r, self.default_height) for r in range(1, row))
        return PAGE_H - self.top - used * self.scale

    def area(self, cells: str) -> tuple[float, float, float, float]:
        """x0, bottom, x1, top of "A1" or "A1:C2"."""
        first, _, last = cells.partition(":")
        last = last or first
        return (
            self.x[ord(first[0]) - 65],
            self.y(int(last[1:]) + 1),
            self.x[ord(last[0]) - 64],
            self.y(int(first[1:])),
        )

    def box(self, cells: str, sides: str = "lrtb") -> None:
        x0, y0, x1, y1 = self.area(cells)
        lines = {"l": (x0, y0, x0, y1), "r": (x1, y0, x1, y1),
                 "t": (x0, y1, x1, y1), "b": (x0, y0, x1, y0)}  # fmt: skip
        self.canvas.setLineWidth(0.6)
        for side in sides:
            self.canvas.line(*lines[side])

    def text(self, cells: str, value: str, size: float = 11, font: str = REGULAR,
             align: str = "left", middle: bool = False, underline: bool = False) -> None:  # noqa: E501  # fmt: skip
        """Writes inside the cells, shrinking what would not fit."""
        if not value:
            return
        x0, y0, x1, y1 = self.area(cells)
        size *= self.scale
        room = x1 - x0 - 4
        lines = [value]
        if middle and pdfmetrics.stringWidth(value, font, size) > room and " " in value:
            head, _, tail = value.rpartition(" ")
            lines = [head, tail]
        widest = max(pdfmetrics.stringWidth(line, font, size) for line in lines)
        if widest > room:
            size *= room / widest
        self.canvas.setFont(font, size)
        base = y0 + size * 0.28
        if middle:
            base = (y0 + y1) / 2 - size * 0.32 + size * 1.2 * (len(lines) - 1) / 2
        for line in lines:
            width = pdfmetrics.stringWidth(line, font, size)
            x = {"left": x0 + 2, "center": (x0 + x1 - width) / 2, "right": x1 - 2 - width}[align]
            self.canvas.drawString(x, base, line)
            if underline:
                self.canvas.setLineWidth(0.5)
                self.canvas.line(x, base - 1.4, x + width, base - 1.4)
            base -= size * 1.2

    def accounting(self, cell: str, value: int, size: float = 11) -> None:
        """Peso sign at the left of the cell, figure at the right."""
        self.text(cell, "$", size)
        self.text(cell, number(value), size, align="right")


def picture(canvas: Canvas, name: str, x: float, top: float, width: float, height: float) -> None:
    canvas.drawImage(str(ASSETS / "official" / name), x, PAGE_H - top - height, width, height,
                     preserveAspectRatio=True, mask="auto")  # fmt: skip


# ------------------------------------------------------------------ 1. monthly report
UNIT = 5.5  # points per unit of column width
REPORT_COLUMNS = [w * UNIT for w in (12.11, 13.33, 8.66, 15.0, 14.44, 16.55, 18.11, 18.0)]
REPORT_HEIGHTS = {1: 32.4, 2: 23.4, 3: 18, 4: 18, 6: 24, **dict.fromkeys(range(8, 15), 17.4),
                  15: 18, 16: 18}  # fmt: skip
MIN_SERVICE_ROWS = 6


def report_page(canvas: Canvas, church: str, period: date, document: dict, summary: dict) -> None:
    services = sorted(document["services"], key=lambda s: str(s["date"]))
    expenses = [("Porcentaje Distrito", summary["district"]), ("Fondo E. Finca", summary["finca"])]
    expenses += [(line["name"], line["amount"]) for line in summary["percent_lines"]]
    expenses += [(e["name"], e["amount"]) for e in document["expenses"]]

    slots = max(MIN_SERVICE_ROWS, len(services))
    extra = slots - MIN_SERVICE_ROWS
    last = max(51 + extra, 18 + len(expenses))  # last row of the table
    totals = last + 1
    previous, entries, combined = totals + 2, totals + 3, totals + 4

    heights = dict(REPORT_HEIGHTS)
    heights.update(dict.fromkeys(range(18, totals + 1), 20.1))
    heights.update({previous: 18.75, entries: 24, combined: 25.5})
    total_height = sum(heights.get(r, 14.4) for r in range(1, combined + 1))
    scale = min(0.78, (PAGE_H - 50) / total_height)
    s = Sheet(canvas, REPORT_COLUMNS, heights, 14.4, 18, 25, scale)

    picture(canvas, "emblem-blue.jpeg", 27, 27, 82, 75)
    picture(canvas, "flag.png", 437, 25, 70, 78)
    s.text("C1:H1", "Iglesia Cristiana Cuadrangular", 25, BOLD)
    s.text("E2:H2", "Distrito Nororiente", 18, ITALIC)
    s.text("C3:G3", "Personería Jurídia Especial N° 2002 Diciembre 19 de 1996", 14, align="center")
    s.text("E4:G4", "Nit. 890.200.937-3", 14)
    s.text("A6:H6", "REPORTE MENSUAL", 20, BOLD, "center")

    for cell, label in (
        ("A8", "Nombre:"), ("F8", "Lugar:"), ("A9", "Mes y Año:"), ("F9", "Bautizados en Agua:"),
        ("A10", "Convertidos:"), ("F10", "Bautizados con el Espíritu Santo:"),
        ("A11", "Reintregrados:"), ("D11", "Trasladados:"), ("F11", "Sanidad Divina:"),
        ("A12", "Integrados:"), ("D12", "Retirados:"), ("F12", "Miembros Laicos:"),
        ("F13", "Miembros Defunciones:"), ("B14", "Miembros Activos:"), ("F14", "Adherentes:"),
        ("B15", "Miembros Inactivos:"), ("B16", "Total:"),
    ):  # fmt: skip
        column = cell[0]
        span = {"A": "B", "B": "C", "D": "D", "F": "G"}[column]
        s.text(f"{cell}:{span}{cell[1:]}", label, 13)

    s.text("B8:E8", document["pastor_name"], 13, underline=True)
    s.text("G8:H8", document["place"] or church, 13)
    s.text("B9", f"{MONTHS_SHORT[period.month - 1]}-{period.year}", 11, align="right")
    for cell, key in (
        ("C10", "converts"), ("C11", "reinstated"), ("C12", "integrated"),
        ("E11", "transferred"), ("E12", "retired"), ("H9", "baptized_water"),
        ("H10", "baptized_spirit"), ("H11", "divine_healing"), ("H12", "lay_members"),
        ("H13", "deaths"),
    ):  # fmt: skip
        s.text(cell, count(document[key]), 13, align="center")
    s.text("D14", str(document["active_members"]), 13, align="center")
    s.text("D15", str(document["inactive_members"]), 14, align="center")
    s.text("D16", str(summary["members_total"]), 14, align="center")
    s.text("G14", count(document["adherents"]), 13, align="center")
    for cells in ("G8:H8", "B9", "H9", "C10", "H10", "C11", "E11", "H11", "C12", "H12", "H13",
                  "D14", "G14", "D15", "D16"):  # fmt: skip
        s.box(cells, "b")

    # table header
    for cells, label in (("A18:C18", "FECHA Y ASISTENCIA"), ("D18", "DIEZMOS"),
                         ("E18", "OFRENDAS"), ("F18:H18", "GASTOS")):  # fmt: skip
        s.box(cells)
        s.text(cells, label, 11, BOLD, "center")

    # right side: expenses
    for index, row in enumerate(range(19, last + 1)):
        s.box(f"F{row}:G{row}")
        s.box(f"H{row}")
        if index < len(expenses):
            name, amount = expenses[index]
            s.text(f"F{row}:G{row}", name, 11)
            s.text(f"H{row}", cop(amount), 12, align="center")

    # left side: dated services
    for column, label in zip("ABC", ("DIA", "ADULTOS", "NIÑOS"), strict=True):
        s.box(f"{column}19")
        s.text(f"{column}19", label, 9, align="center")
    s.box("D19")
    s.box("E19")
    for index in range(slots):
        row = 20 + index
        for column in "ABCDE":
            s.box(f"{column}{row}")
        if index < len(services):
            item = services[index]
            values = (str(int(str(item["date"])[-2:])), str(item["adults"]), str(item["children"]),
                      number(item["tithes"]), number(item["offerings"]))  # fmt: skip
            for column, value in zip("ABCDE", values, strict=True):
                s.text(f"{column}{row}", value, 11, align="center")

    special = document["special_sunday_offering"]
    row = 26 + extra
    for cells in (f"A{row}:C{row}", f"D{row}", f"E{row}"):
        s.box(cells)
    s.text(f"A{row}:C{row}", "SUB TOTAL", 11, align="center")
    s.text(f"D{row}", number(summary["tithes"]), 12, align="center")
    s.text(f"E{row}", number(summary["offerings"] - special), 12, align="center")
    row += 1
    for cells in (f"A{row}:C{row}", f"D{row}", f"E{row}"):
        s.box(cells)
    s.text(f"A{row}:C{row}", "Ofrenda Especial Dominical", 11, align="center")
    s.text(f"E{row}", number(special) if special else "", 11, align="center")

    # averages
    head = row + 1
    averages = document["averages"]
    for cells, label in ((f"A{head}:B{head}", "PROMEDIOS"), (f"C{head}", "CANT")):
        s.box(cells)
        s.text(cells, label, 11, align="center")
    s.box(f"D{head}")
    s.box(f"E{head}")
    labels = {1: "Adultos", 2: "Niños", 3: "Adultos", 4: "Niños", 7: "Adultos", 8: "Niños",
              9: "Adultos", 10: "Niños", 12: "Damas", 13: "Caballeros", 14: "Jovenes",
              15: "Niños"}  # fmt: skip
    keys = {1: "sunday_school_adults", 2: "sunday_school_children", 3: "sunday_night_adults",
            4: "sunday_night_children", 5: "family_groups", 7: "family_group_adults",
            8: "family_group_children", 9: "weekly_adults", 10: "weekly_children",
            12: "groups_women", 13: "groups_men", 14: "groups_youth",
            15: "groups_children"}  # fmt: skip
    for offset, label in ((1, "Escuela Dominical"), (3, "Domingos Noches"),
                          (5, "No. Grupos Familiares"), (7, "Grupos Familiares"),
                          (9, "Reunion Semanal")):  # fmt: skip
        cells = f"A{head + offset}:A{head + offset + 1}"
        s.box(cells)
        s.text(cells, label, 11, align="center", middle=True)
    block = f"A{head + 11}:A{head + 14}"
    s.box(block)
    s.text(block, "Reuniones Grupos", 11, align="center", middle=True)
    row = head + 15
    s.box(f"A{row}")
    for offset in range(1, 16):
        row = head + offset
        for column in "BCDE":
            s.box(f"{column}{row}")
        s.text(f"B{row}", labels.get(offset, ""), 11, align="center")
        s.text(f"C{row}", count(averages.get(keys.get(offset, ""))), 11, align="center")

    # blank rows down to the totals, paired in column A as on paper
    row = head + 16
    while row <= last:
        end = min(row + 1, last)
        s.box(f"A{row}:A{end}")
        for blank in range(row, end + 1):
            for column in "BCDE":
                s.box(f"{column}{blank}")
        row = end + 1

    for cells in (f"A{totals}", f"B{totals}:C{totals}", f"D{totals}", f"E{totals}",
                  f"F{totals}:G{totals}", f"H{totals}"):  # fmt: skip
        s.box(cells)
    s.text(f"B{totals}:C{totals}", "TOTALES $", 11, BOLD, "center")
    s.text(f"D{totals}", number(summary["tithes"]), 14, BOLD, "center")
    s.text(f"E{totals}", number(summary["offerings"]), 14, BOLD, "center")
    s.text(f"F{totals}:G{totals}", "SALIDAS $", 11, BOLD, "center")
    s.text(f"H{totals}", number(summary["total_expenses"]), 14, BOLD, "center")

    # balance
    before = document["previous_balance"]
    for row, label, value in (
        (previous, "Balances del mes anterior", before),
        (entries, "Total Entradas", summary["total_entries"]),
        (combined, "Total de Entradas y Balances", before + summary["total_entries"]),
    ):
        s.text(f"A{row}:C{row}", label, 11)
        s.text(f"D{row}", number(value), 14, BOLD, "center")
        s.box(f"D{row}", "b")
    for row, label, value in (
        (entries, "Total de Gastos", summary["total_expenses"]),
        (combined, "Balance en Caja", summary["cash_balance"]),
    ):
        s.text(f"F{row}:G{row}", label, 11, align="center")
        s.text(f"H{row}", number(value), 14, BOLD, "center")
        s.box(f"H{row}", "b")


# ------------------------------------------------------------------ 2. money to send
def send_lines(summary: dict) -> tuple[list[int | None], list[tuple[str, int]]]:
    """Amounts for the printed lines (district, farm, missionary offering, social security,
    reserve) and the other lines that are sent, which go under "OTROS"."""
    named = [None, None, None, None, None]
    others = []
    fixed = {"Porcentaje Distrito": 0, "Fondo E. Finca": 1}
    for line in summary["to_send"]:
        name = line["name"].casefold()
        slot = fixed.get(line["name"])
        if slot is None:
            if "misionera" in name and "zon" not in name:
                slot = 2
            elif "seguridad social" in name:
                slot = 3
            elif "prestaciones" in name:
                slot = 4
        if slot is None:
            others.append((line["name"], line["amount"]))
        else:
            named[slot] = (named[slot] or 0) + line["amount"]
    return named, others


def send_page(canvas: Canvas, period: date, summary: dict) -> None:
    named, others = send_lines(summary)
    total_row = max(23, 14 + len(others) + 1)
    heights = dict.fromkeys(range(6, total_row + 1), 20.1)
    heights.update({1: 38.4, 3: 23.4})
    s = Sheet(canvas, [482, 0, 0, 0, 0, 0, 226, 0], heights, 14.4, 31, 30, 0.78)

    canvas.setFont(BOLD, 24.5)
    canvas.drawString(186, s.y(2) + 8, "DINEROS A ENVIAR")
    canvas.setFont(BOLD, 14)
    canvas.drawString(72, s.y(4) + 6, f"MES DE:{MONTHS[period.month - 1]} DE {period.year}")

    labels = {6: "DETALLE", 7: "% AL DISTRITO", 8: "A FINCA", 9: "OFRENDA MISIONERA",
              10: "SUB-TOTAL", 11: "SEGURIDAD SOCIAL PASTOR",
              12: "RESERVA PRESTACIONES SOCIALES PASTOR", 13: "OTROS",
              total_row: "TOTAL"}  # fmt: skip
    values = {7: named[0], 8: named[1], 9: named[2], 11: named[3], 12: named[4]}
    values[10] = sum(v or 0 for v in named[:3])
    for index, (name, amount) in enumerate(others):
        labels[14 + index] = name
        values[14 + index] = amount

    for row in range(6, total_row + 1):
        s.box(f"A{row}:F{row}")
        s.box(f"G{row}:H{row}")
        label = labels.get(row, "")
        amount = values.get(row)
        cells, figure = f"A{row}:F{row}", f"G{row}:H{row}"
        if row == 6:
            s.text(cells, label, 14, BOLD, "center")
            s.text(figure, "CANTIDAD", 14, align="center")
        elif row == total_row:
            s.text(cells, label, 16, BOLD, "right")
            s.text(figure, number(summary["total_to_send"]), 18, BOLD, "right")
        else:
            if row == 10:
                s.text(cells, label, 14, BOLD, "right")
            else:
                s.text(cells, label, 14)
            s.text(figure, "" if amount is None else number(amount), 14, align="center")


# ------------------------------------------------------------------ 3. donations
DONATION_COLUMNS = [w * UNIT for w in (35.11, 29.0, 21.89)]
MIN_DONOR_ROWS = 34
DONOR_ROWS_PER_PAGE = 52


def donation_pages(canvas: Canvas, church: str, period: date, document: dict,
                   summary: dict) -> None:  # fmt: skip
    donors = document["donors"]
    chunks = [
        donors[i : i + DONOR_ROWS_PER_PAGE] for i in range(0, len(donors), DONOR_ROWS_PER_PAGE)
    ] or [[]]
    for page, chunk in enumerate(chunks):
        final = page == len(chunks) - 1
        rows = max(MIN_DONOR_ROWS, len(chunk)) if len(chunks) == 1 else len(chunk)
        end = 5 + rows  # last donor row
        heights = {1: 88.5, 2: 30, 3: 19.5, 4: 19.5, 5: 44.25, end + 4: 18}
        s = Sheet(canvas, DONATION_COLUMNS, heights, 14.4, 50, 28, 0.87)

        picture(canvas, "seal.png", 49, 28, 94, 83)
        picture(canvas, "banner.png", 221, 40, 252, 70)
        s.text("B2", "DONACIONES", 14, BOLD, "center")
        s.text("A3", "Lugar:")
        s.text("B3:C3", f"Iglesia Cristiana Cuadrangular de {church}", 11, align="center")
        s.text("A4", "Fecha:")
        s.text("B4:C4", f"{MONTHS_SHORT[period.month - 1]}-{period.year % 100:02d}", 11,
               align="center")  # fmt: skip
        s.box("B3:C3", "b")
        s.box("B4:C4", "b")
        for column, label, align in (("A", "NOMBRE", "left"), ("B", "CEDULA", "center"),
                                     ("C", "CANTIDAD", "left")):  # fmt: skip
            s.box(f"{column}5")
            s.text(f"{column}5", label, 12, BOLD, align)

        for index in range(rows):
            row = 6 + index
            for column in "ABC":
                s.box(f"{column}{row}")
            if index < len(chunk):
                donor = chunk[index]
                s.text(f"A{row}", donor["full_name"])
                s.text(f"B{row}", donor["document_id"], align="center")
                s.accounting(f"C{row}", donor["amount"])

        if final:
            for row in range(end + 1, end + 4):
                s.box(f"B{row}")
                s.box(f"C{row}")
            row = end + 4
            s.box(f"A{row}:B{row}", "lrb")
            s.box(f"C{row}")
            s.text(f"A{row}:B{row}", "SUBTOTAL", 14, BOLD, "center")
            s.accounting(f"C{row}", summary["donors_total"])
            various = document["various_offerings"]
            for row, label, value in (
                (end + 6, "VARIOS", various),
                (end + 7, "TOTAL", summary["donors_total"] + various),
            ):
                s.text(f"A{row}", label, 11, BOLD)
                s.box(f"B{row}")
                s.text(f"B{row}", cop(value), 11, align="center")
        else:
            canvas.showPage()


def build_pdf(church: str, period: date, document: dict, summary: dict) -> bytes:
    buffer = io.BytesIO()
    canvas = Canvas(buffer, pagesize=legal)
    canvas.setTitle(f"Reporte mensual - {church} - {period:%Y-%m}")
    report_page(canvas, church, period, document, summary)
    canvas.showPage()
    send_page(canvas, period, summary)
    canvas.showPage()
    donation_pages(canvas, church, period, document, summary)
    canvas.showPage()
    canvas.save()
    return buffer.getvalue()
