"""The monthly report as PDF and Excel, laid out like the district's official workbook.

Three documents, on legal paper: the monthly report, the money to send and the donations. Column
widths, row heights, merged cells, font sizes, wording and logos are the ones of that workbook, so
change them only when the official format changes.
"""

import io
import re
from datetime import date
from pathlib import Path

from openpyxl import Workbook
from openpyxl.cell.rich_text import CellRichText, TextBlock
from openpyxl.cell.text import InlineFont
from openpyxl.drawing.image import Image as XlImage
from openpyxl.drawing.spreadsheet_drawing import AnchorMarker, OneCellAnchor
from openpyxl.drawing.xdr import XDRPositiveSize2D
from openpyxl.styles import Alignment, Border, Font, Side
from openpyxl.utils import get_column_letter
from openpyxl.utils.units import pixels_to_EMU
from reportlab.lib.pagesizes import legal
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfgen.canvas import Canvas

ASSETS = Path(__file__).resolve().parent.parent / "assets"
PAGE_W, PAGE_H = legal

# The system's typeface is Times New Roman; these are the PDF's built-in equivalents.
REGULAR, BOLD, ITALIC = "Times-Roman", "Times-Bold", "Times-BoldItalic"

MONTHS_SHORT = "ene feb mar abr may jun jul ago sep oct nov dic".split()
MONTHS = ["ENERO", "FEBRERO", "MARZO", "ABRIL", "MAYO", "JUNIO", "JULIO", "AGOSTO",
          "SEPTIEMBRE", "OCTUBRE", "NOVIEMBRE", "DICIEMBRE"]  # fmt: skip


# the same heading on the three sheets
LETTERHEAD = [
    ("Iglesia Cristiana Cuadrangular", 22, BOLD),
    ("Distrito Nororiente", 15, ITALIC),
    ("Personería Jurídica Especial N° 2002 Diciembre 19 de 1996", 11, REGULAR),
    ("Nit. 890.200.937-3", 11, REGULAR),
]


def short_name(church: str) -> str:
    """The church's name without the words the sheet already writes before it."""
    words = r"^iglesia( cristiana)?( cuadrangular)?( de)? +"
    return re.sub(words, "", church, flags=re.I) or church


def number(value: int) -> str:
    return f"{value:,.0f}".replace(",", ".")


def cop(value: int) -> str:
    return f"$ {number(value)}"


def blank_if_none(value: int | None) -> int | None:
    """Like on paper: what did not happen is left blank."""
    return value or None


# how a figure is written: the text for the PDF and the number format for Excel
FORMATS = {
    "int": (str, "0"),
    "thousands": (number, "#,##0"),
    "cop": (cop, '"$ "#,##0'),
    "peso": (number, '_("$"* #,##0_);_("$"* (#,##0);_("$"* 0_)'),
    "month": (lambda d: f"{MONTHS_SHORT[d.month - 1]}-{d.year}", "mmm-yyyy"),
    "month_short": (lambda d: f"{MONTHS_SHORT[d.month - 1]}-{d.year % 100:02d}", "mmm-yy"),
}


class Sheet:
    """Draws on a PDF page using the workbook's rows and columns. Rows are numbered from 1."""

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

    def value(self, cells: str, value, kind: str = "int", size: float = 11, font: str = REGULAR,
              align: str = "center") -> None:  # fmt: skip
        if value is None:
            return
        if kind == "peso":  # peso sign at the left of the cell, figure at the right
            self.text(cells, "$", size, font)
            align = "right"
        self.text(cells, FORMATS[kind][0](value), size, font, align)

    def heading(self, cells: str, value: str, size: float, x: float, lift: float) -> None:
        """A title placed by hand, as it floats over the workbook's columns."""
        self.canvas.setFont(BOLD, size)
        row = int(cells[1:].split(":")[0])
        self.canvas.drawString(x + self.shift, self.y(row + 1) + lift, value)

    def header(self, cells: str) -> None:
        """Logos, names and flag, identical on every page."""
        centre = PAGE_W / 2
        self._image("logo.png", centre - 250, 24, 76, 70)
        self._image("flag.png", centre + 188, 22, 62, 69)
        base = PAGE_H - 40
        for index, (value, size, font) in enumerate(LETTERHEAD):
            self.canvas.setFont(font, size)
            self.canvas.drawCentredString(centre, base, value)
            base -= (18, 15, 13, 0)[index]

    def _image(self, name: str, x: float, top: float, width: float, height: float) -> None:
        self.canvas.drawImage(str(ASSETS / name), x, PAGE_H - top - height, width, height,
                              preserveAspectRatio=True, mask="auto")  # fmt: skip


class PdfBook:
    paged = True  # long lists must be split into pages by hand

    def __init__(self, title: str):
        self.buffer = io.BytesIO()
        self.canvas = Canvas(self.buffer, pagesize=legal)
        self.canvas.setTitle(title)
        self.pages = 0

    def sheet(self, name: str, widths: list[float], heights: dict[int, float], left: float,
              top: float, scale: float, points: list[float] | None = None) -> Sheet:  # fmt: skip
        if self.pages:
            self.canvas.showPage()
        self.pages += 1
        columns = points or [w * UNIT for w in widths]
        # centred on the paper; what is placed by hand moves by the same amount
        shift = (PAGE_W - sum(columns) * scale) / 2 - left
        sheet = Sheet(self.canvas, columns, heights, 14.4, left + shift, top, scale)
        sheet.shift = shift
        return sheet

    def content(self) -> bytes:
        self.canvas.showPage()
        self.canvas.save()
        return self.buffer.getvalue()


THIN = Side(style="thin")
FONTS = {REGULAR: (False, False), BOLD: (True, False), ITALIC: (True, True)}


class ExcelSheet:
    """The same calls as `Sheet`, written into a worksheet."""

    def __init__(self, ws, scale: float, columns: list[int], fit: float):
        self.ws, self.scale = ws, scale
        # column widths in pixels, and how much Excel shrinks the sheet to fit the paper
        self.columns, self.fit = columns, fit
        self.merged: set[str] = set()

    def _too_long(self, cells: str, value: str, size: float, font: str) -> bool:
        first, _, last = cells.partition(":")
        room = sum(self.columns[ord(first[0]) - 65 : ord((last or first)[0]) - 64])
        return pdfmetrics.stringWidth(value, font, size) / 0.75 > room - 4

    def merge(self, cells: str) -> None:
        if ":" in cells and cells not in self.merged:
            self.merged.add(cells)
            self.ws.merge_cells(cells)

    def box(self, cells: str, sides: str = "lrtb") -> None:
        if len(sides) == 4:
            self.merge(cells)
        first, _, last = cells.partition(":")
        rows = self.ws[f"{first}:{last or first}"]
        for r, row in enumerate(rows):
            for c, cell in enumerate(row):
                old = cell.border
                edge = {"l": c == 0, "r": c == len(row) - 1, "t": r == 0, "b": r == len(rows) - 1}
                new = {k: THIN if k in sides and edge[k] else None for k in edge}
                cell.border = Border(
                    left=new["l"] or old.left, right=new["r"] or old.right,
                    top=new["t"] or old.top, bottom=new["b"] or old.bottom,
                )  # fmt: skip

    def _put(self, cells: str, value, size: float, font: str, align: str, middle: bool = False,
             underline: bool = False):  # fmt: skip
        if align != "left":
            self.merge(cells)
        cell = self.ws[cells.split(":")[0]]
        cell.value = value
        bold, italic = FONTS[font]
        cell.font = Font(name="Times New Roman", size=size, bold=bold, italic=italic,
                         underline="single" if underline else None)  # fmt: skip
        # Excel cuts text that does not fit: shrink it, as the PDF does
        long = not middle and isinstance(value, str) and self._too_long(cells, value, size, font)
        if long and ":" in cells:
            self.merge(cells)
        cell.alignment = Alignment(
            horizontal=align, vertical="center" if middle else "bottom", wrap_text=middle,
            shrink_to_fit=long or (not middle and ":" in cells and align != "left"),
        )  # fmt: skip
        return cell

    def text(self, cells: str, value: str, size: float = 11, font: str = REGULAR,
             align: str = "left", middle: bool = False, underline: bool = False) -> None:  # noqa: E501  # fmt: skip
        if value:
            cell = self._put(cells, value, size, font, align, middle, underline)
            if cell.data_type == "f":  # typed by a person: never a formula
                cell.data_type = "s"

    def value(self, cells: str, value, kind: str = "int", size: float = 11, font: str = REGULAR,
              align: str = "center") -> None:  # fmt: skip
        if value is not None:
            if kind == "peso":
                align = "right"
            self._put(cells, value, size, font, align).number_format = FORMATS[kind][1]

    def heading(self, cells: str, value: str, size: float, x: float, lift: float) -> None:
        self.text(cells, value, round(size), BOLD)
        # a title spills over the empty cells at its right on purpose: never shrink it
        self.ws[cells.split(":")[0]].alignment = Alignment(vertical="bottom")

    def header(self, cells: str) -> None:
        """The same heading as on the PDF, sized so that it prints at the same size."""
        self.merge(cells)
        cell = self.ws[cells.partition(":")[0]]
        parts = []
        for index, (value, size, font) in enumerate(LETTERHEAD):
            style = InlineFont(
                rFont="Times New Roman",
                sz=round(size / self.fit),
                b=font != REGULAR,
                i=font == ITALIC,
            )
            end = "" if index == len(LETTERHEAD) - 1 else "\n"
            parts.append(TextBlock(style, value + end))
        cell.value = CellRichText(parts)
        cell.alignment = Alignment(horizontal="center", vertical="top", wrap_text=True)
        self._image("logo.png", -250, 76, 70)
        self._image("flag.png", 188, 62, 69)

    def _image(self, name: str, offset: float, width: float, height: float) -> None:
        """Places a picture `offset` printed points from the middle of the sheet."""
        image = XlImage(str(ASSETS / name))
        pixels = 1 / self.fit / 0.75  # printed points to sheet pixels
        x = max(0, round(sum(self.columns) / 2 + offset * pixels))
        column = 0
        while column < len(self.columns) - 1 and x >= self.columns[column]:
            x -= self.columns[column]
            column += 1
        size = XDRPositiveSize2D(pixels_to_EMU(width * pixels), pixels_to_EMU(height * pixels))
        start = AnchorMarker(col=column, colOff=pixels_to_EMU(x), row=0)
        image.anchor = OneCellAnchor(_from=start, ext=size)
        self.ws.add_image(image)


class ExcelBook:
    paged = False
    MARGINS = {"Reporte": (0.24, 0.35), "Dineros a enviar": (0.43, 0.35),
               "Donaciones": (0.71, 0.39)}  # fmt: skip

    def __init__(self):
        self.wb = Workbook()
        self.wb.remove(self.wb.active)

    def sheet(self, name: str, widths: list[float], heights: dict[int, float], left: float,
              top: float, scale: float, points: list[float] | None = None) -> ExcelSheet:  # noqa: E501  # fmt: skip
        ws = self.wb.create_sheet(name)
        if name == "Donaciones":  # as wide as the heading
            widths = [w * 1.12 for w in widths]
        for index, width in enumerate(widths, start=1):
            ws.column_dimensions[get_column_letter(index)].width = width
        for row, height in heights.items():
            ws.row_dimensions[row].height = height
        ws.sheet_view.showGridLines = False
        ws.print_options.horizontalCentered = True
        ws.page_setup.paperSize = ws.PAPERSIZE_LEGAL
        ws.page_setup.orientation = "portrait"
        ws.sheet_properties.pageSetUpPr.fitToPage = True
        ws.page_setup.fitToWidth = 1
        ws.page_setup.fitToHeight = 0 if name == "Donaciones" else 1
        if name == "Donaciones":
            ws.print_title_rows = "1:5"  # heading and column names again on every page
        side, upper = self.MARGINS[name]
        ws.page_margins.left = ws.page_margins.right = side
        ws.page_margins.top = ws.page_margins.bottom = upper
        ws.page_margins.header = ws.page_margins.footer = 0
        columns = [int(w * 7 + 5) for w in widths]
        fit = min(1.0, (8.5 - 2 * side) * 72 / (sum(columns) * 0.75))
        return ExcelSheet(ws, scale, columns, fit)

    def content(self) -> bytes:
        buffer = io.BytesIO()
        self.wb.save(buffer)
        return buffer.getvalue()


# ------------------------------------------------------------------ 1. monthly report
UNIT = 5.5  # points per unit of column width
REPORT_WIDTHS = [12.11, 13.33, 8.66, 15.0, 14.44, 16.55, 18.11, 18.0]
REPORT_HEIGHTS = {1: 32.4, 2: 23.4, 3: 18, 4: 18, 6: 24, **dict.fromkeys(range(8, 15), 17.4),
                  15: 18, 16: 18}  # fmt: skip
MIN_SERVICE_ROWS = 6


def report_page(book, church: str, period: date, document: dict, summary: dict) -> None:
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
    s = book.sheet("Reporte", REPORT_WIDTHS, heights, 18, 25, scale)

    s.header("A1:H4")
    s.text("A6:H6", "REPORTE MENSUAL", 20, BOLD, "center")

    for cell, label in (
        ("A8", "Nombre:"), ("F8", "Lugar:"), ("A9", "Mes y Año:"), ("F9", "Bautizados en Agua:"),
        ("A10", "Convertidos:"), ("F10", "Bautizados con el Espíritu Santo:"),
        ("A11", "Reintegrados:"), ("D11", "Trasladados:"), ("F11", "Sanidad Divina:"),
        ("A12", "Integrados:"), ("D12", "Retirados:"), ("F12", "Miembros Laicos:"),
        ("F13", "Miembros Defunciones:"), ("B14", "Miembros Activos:"), ("F14", "Adherentes:"),
        ("B15", "Miembros Inactivos:"), ("B16", "Total:"),
    ):  # fmt: skip
        column = cell[0]
        span = {"A": "B", "B": "C", "D": "D", "F": "G"}[column]
        s.text(f"{cell}:{span}{cell[1:]}", label, 13)

    s.text("B8:E8", document["pastor_name"], 13, underline=True)
    s.text("G8:H8", document["place"] or church, 13)
    s.value("B9", period, "month", align="right")
    for cell, key in (
        ("C10", "converts"), ("C11", "reinstated"), ("C12", "integrated"),
        ("E11", "transferred"), ("E12", "retired"), ("H9", "baptized_water"),
        ("H10", "baptized_spirit"), ("H11", "divine_healing"), ("H12", "lay_members"),
        ("H13", "deaths"),
    ):  # fmt: skip
        s.value(cell, blank_if_none(document[key]), size=13)
    s.value("D14", document["active_members"], size=13)
    s.value("D15", document["inactive_members"], size=14)
    s.value("D16", summary["members_total"], size=14)
    s.value("G14", blank_if_none(document["adherents"]), size=13)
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
            s.value(f"H{row}", amount, "cop", 12)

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
            s.value(f"A{row}", int(str(item["date"])[-2:]))
            s.value(f"B{row}", item["adults"])
            s.value(f"C{row}", item["children"])
            s.value(f"D{row}", item["tithes"], "thousands")
            s.value(f"E{row}", item["offerings"], "thousands")

    special = document["special_sunday_offering"]
    row = 26 + extra
    for cells in (f"A{row}:C{row}", f"D{row}", f"E{row}"):
        s.box(cells)
    s.text(f"A{row}:C{row}", "SUB TOTAL", 11, align="center")
    s.value(f"D{row}", summary["tithes"], "thousands", 12)
    s.value(f"E{row}", summary["offerings"] - special, "thousands", 12)
    row += 1
    for cells in (f"A{row}:C{row}", f"D{row}", f"E{row}"):
        s.box(cells)
    s.text(f"A{row}:C{row}", "Ofrenda Especial Dominical", 11, align="center")
    s.value(f"E{row}", blank_if_none(special), "thousands")

    # averages
    head = row + 1
    averages = document["averages"]
    for cells, label in ((f"A{head}:B{head}", "PROMEDIOS"), (f"C{head}", "CANT")):
        s.box(cells)
        s.text(cells, label, 11, align="center")
    s.box(f"D{head}")
    s.box(f"E{head}")
    labels = {1: "Adultos", 2: "Niños", 3: "Adultos", 4: "Niños", 7: "Adultos", 8: "Niños",
              9: "Adultos", 10: "Niños", 12: "Damas", 13: "Caballeros", 14: "Jóvenes",
              15: "Niños"}  # fmt: skip
    keys = {1: "sunday_school_adults", 2: "sunday_school_children", 3: "sunday_night_adults",
            4: "sunday_night_children", 5: "family_groups", 7: "family_group_adults",
            8: "family_group_children", 9: "weekly_adults", 10: "weekly_children",
            12: "groups_women", 13: "groups_men", 14: "groups_youth",
            15: "groups_children"}  # fmt: skip
    for offset, label in ((1, "Escuela Dominical"), (3, "Domingos Noches"),
                          (5, "No. Grupos Familiares"), (7, "Grupos Familiares"),
                          (9, "Reunión Semanal")):  # fmt: skip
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
        s.value(f"C{row}", blank_if_none(averages.get(keys.get(offset, ""))))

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
    s.value(f"D{totals}", summary["tithes"], "thousands", 14, BOLD)
    s.value(f"E{totals}", summary["offerings"], "thousands", 14, BOLD)
    s.text(f"F{totals}:G{totals}", "SALIDAS $", 11, BOLD, "center")
    s.value(f"H{totals}", summary["total_expenses"], "thousands", 14, BOLD)

    # balance
    before = document["previous_balance"]
    for row, label, value in (
        (previous, "Balances del mes anterior", before),
        (entries, "Total Entradas", summary["total_entries"]),
        (combined, "Total de Entradas y Balances", before + summary["total_entries"]),
    ):
        s.text(f"A{row}:C{row}", label, 11)
        s.value(f"D{row}", value, "thousands", 14, BOLD)
        s.box(f"D{row}", "b")
    for row, label, value in (
        (entries, "Total de Gastos", summary["total_expenses"]),
        (combined, "Balance en Caja", summary["cash_balance"]),
    ):
        s.text(f"F{row}:G{row}", label, 11, align="center")
        s.value(f"H{row}", value, "thousands", 14, BOLD)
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


OTHER_ROWS_PER_PAGE = 30


def send_page(book, period: date, summary: dict) -> None:
    named, others = send_lines(summary)
    # on paper a sheet does not grow: the lines under "OTROS" continue on more sheets
    size = OTHER_ROWS_PER_PAGE if book.paged else max(len(others), 1)
    chunks = [others[i : i + size] for i in range(0, len(others), size)] or [[]]
    for page, chunk in enumerate(chunks):
        _send_sheet(book, period, summary, named, chunk, page == len(chunks) - 1)


def _send_sheet(book, period: date, summary: dict, named: list, others: list, final: bool) -> None:
    total_row = max(23, 14 + len(others) + 1)
    heights = dict.fromkeys(range(6, total_row + 1), 20.1)
    heights.update({1: 38.4, 3: 23.4})
    widths = [8.43, 8.43, 8.43, 8.43, 8.43, 28.66, 8.43, 28.66]
    if not book.paged:
        heights.update({1: 110, 2: 36})  # room for the heading above the title
    # on paper the title and the table start below the heading
    s = book.sheet("Dineros a enviar", widths, heights, 31, 112 if book.paged else 30, 0.78,
                   points=[482, 0, 0, 0, 0, 0, 226, 0])  # fmt: skip

    s.header("A1:H1")
    s.heading("D1" if book.paged else "D2", "DINEROS A ENVIAR", 24.5 if book.paged else 30, 186, 8)
    month = f"MES DE:{MONTHS[period.month - 1]} DE {period.year}"
    s.heading("B3", month, 14 if book.paged else 18, 72, 6)

    labels = {6: "DETALLE", 7: "% AL DISTRITO", 8: "A FINCA", 9: "OFRENDA MISIONERA",
              10: "SUB-TOTAL", 11: "SEGURIDAD SOCIAL PASTOR",
              12: "RESERVA PRESTACIONES SOCIALES PASTOR", 13: "OTROS",
              total_row: "TOTAL" if final else "CONTINÚA EN LA SIGUIENTE HOJA"}  # fmt: skip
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
            total = summary["total_to_send"] if final else None
            s.value(figure, total, "thousands", 18, BOLD, "right")
        else:
            if row == 10:
                s.text(cells, label, 14, BOLD, "right")
            else:
                s.text(cells, label, 14)
            s.value(figure, amount, "thousands", 14)


# ------------------------------------------------------------------ 3. donations
DONATION_WIDTHS = [35.11, 29.0, 21.89]
MIN_DONOR_ROWS = 34
DONOR_ROWS_PER_PAGE = 52


def donation_pages(book, church: str, period: date, document: dict, summary: dict) -> None:
    donors = document["donors"]
    size = DONOR_ROWS_PER_PAGE if book.paged else max(len(donors), 1)
    chunks = [donors[i : i + size] for i in range(0, len(donors), size)] or [[]]
    for page, chunk in enumerate(chunks):
        final = page == len(chunks) - 1
        rows = max(MIN_DONOR_ROWS, len(chunk)) if len(chunks) == 1 else len(chunk)
        end = 5 + rows  # last donor row
        heights = {1: 88.5, 2: 30, 3: 19.5, 4: 19.5, 5: 44.25, end + 4: 18}
        s = book.sheet("Donaciones", DONATION_WIDTHS, heights, 50, 28, 0.87)

        s.header("A1:C1")
        s.text("B2", "DONACIONES", 14, BOLD, "center")
        s.text("A3", "Lugar:")
        place = f"Iglesia Cristiana Cuadrangular de {short_name(church)}"
        s.text("B3:C3", place, 11, align="center")
        s.text("A4", "Fecha:")
        s.value("B4:C4", period, "month_short")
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
                s.value(f"C{row}", donor["amount"], "peso")

        if final:
            for row in range(end + 1, end + 4):
                s.box(f"B{row}")
                s.box(f"C{row}")
            row = end + 4
            s.box(f"A{row}:B{row}", "lrb")
            s.box(f"C{row}")
            s.text(f"A{row}:B{row}", "SUBTOTAL", 14, BOLD, "center")
            s.value(f"C{row}", summary["donors_total"], "peso")
            various = document["various_offerings"]
            for row, label, value in (
                (end + 6, "VARIOS", various),
                (end + 7, "TOTAL", summary["donors_total"] + various),
            ):
                s.text(f"A{row}", label, 11, BOLD)
                s.box(f"B{row}")
                s.value(f"B{row}", value, "cop")


def _write(book, church: str, period: date, document: dict, summary: dict) -> bytes:
    report_page(book, church, period, document, summary)
    send_page(book, period, summary)
    donation_pages(book, church, period, document, summary)
    return book.content()


def build_pdf(church: str, period: date, document: dict, summary: dict) -> bytes:
    title = f"Reporte mensual - {church} - {period:%Y-%m}"
    return _write(PdfBook(title), church, period, document, summary)


def build_xlsx(church: str, period: date, document: dict, summary: dict) -> bytes:
    return _write(ExcelBook(), church, period, document, summary)
