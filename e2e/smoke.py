"""End-to-end smoke test: real API (PostgreSQL) + Angular dev server + headless Chrome.

Prerequisites: API on :8000, `ng serve` on :4200 (proxying /api), a fresh database, and
`pip install playwright`. Run:  python e2e/smoke.py  (set BACKEND_PY to the backend venv python).
"""

import os
import re
import subprocess
import sys
from datetime import datetime
from zoneinfo import ZoneInfo

from playwright.sync_api import Page, expect, sync_playwright
from playwright.sync_api import TimeoutError as PlaywrightTimeout

BASE = os.environ.get("BASE_URL", "http://localhost:4200")
BACKEND = os.environ.get("BACKEND_DIR", "backend")
PY = os.path.abspath(os.environ.get("BACKEND_PY", f"{BACKEND}/.venv/bin/python"))
PASSWORD = "Sup3rsecret!pass"
SHOTS = os.environ.get("SHOTS", "/tmp/e2e")

# the API dates everything in Colombia; the months the test writes must follow the calendar
TIMEZONE = "America/Bogota"
TODAY = datetime.now(ZoneInfo(TIMEZONE)).date()
NAMES = "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre"


def month(back: int) -> str:
    """The month `back` months before this one, as YYYY-MM."""
    year, index = divmod(TODAY.year * 12 + TODAY.month - 1 - back, 12)
    return f"{year}-{index + 1:02d}"


def month_title(back: int) -> str:
    year, number = month(back).split("-")
    return f"{NAMES.split()[int(number) - 1]} de {year}"


os.makedirs(SHOTS, exist_ok=True)


def cli(*args: str) -> str:
    out = subprocess.run(
        [PY, "-m", "app.cli", *args],
        cwd=BACKEND,
        capture_output=True,
        text=True,
        check=True,
    )
    return out.stdout.strip()


def activate(page: Page, link: str) -> None:
    page.goto(link)
    page.fill("input[name=password]", PASSWORD)
    page.fill("input[name=repeat]", PASSWORD)
    page.click("button:has-text('Guardar')")
    accept_notice(page)


def accept_notice(page: Page) -> None:
    """The personal-data notice (Ley 1581) appears the first time a user logs in."""
    page.wait_for_url(re.compile(r"/(privacy|admin)?$"))
    if page.url.endswith("/privacy"):
        page.click("button:has-text('Acepto y continúo')")
        page.wait_for_url(re.compile(r"/(admin)?$"))
    skip_tour(page)


def login(page: Page, email: str) -> None:
    page.goto(f"{BASE}/login")
    page.fill("input[name=email]", email)
    page.fill("input[name=password]", PASSWORD)
    page.click("button:has-text('Ingresar')")
    page.wait_for_load_state("networkidle")
    if page.url.rstrip("/").endswith(("/privacy", "/login")) is False:
        skip_tour(page)


def skip_tour(page: Page) -> None:
    """The tutorial opens on each person's first visit."""
    skip = page.locator("button[data-tour-skip]")
    try:
        skip.wait_for(timeout=2000)
    except PlaywrightTimeout:
        return
    skip.click()


def confirm(page: Page) -> None:
    page.click("dialog button[data-confirm]")


def logout(page: Page) -> None:
    page.click("button[data-user]")
    page.click("button:has-text('Salir')")
    page.wait_for_url(re.compile(r"/login"))


def plant_login_code(email: str, code: str) -> None:
    """The real code only exists in the e-mail; the test stores a known one for that user."""
    script = (
        "from datetime import timedelta\n"
        "from sqlalchemy import select\n"
        "from app.db import SessionLocal\n"
        "from app.models import User\n"
        "from app.models.common import utcnow\n"
        "from app.services.login_code import _digest\n"
        "with SessionLocal() as db:\n"
        f"    u = db.scalar(select(User).where(User.email == {email!r}))\n"
        f"    u.login_code_hash = _digest({code!r})\n"
        "    u.login_code_expires_at = utcnow() + timedelta(minutes=5)\n"
        "    u.login_code_attempts = 0\n"
        "    db.commit()\n"
    )
    subprocess.run([PY, "-c", script], cwd=BACKEND, check=True)


def step(name: str) -> None:
    print(f"- {name}", flush=True)


def make_picture() -> str:
    from PIL import Image

    path = os.path.join(SHOTS, "e2e-picture.png")
    Image.new("RGB", (900, 600), (180, 60, 60)).save(path)
    return path


def main() -> None:
    with sync_playwright() as p:
        browser = p.chromium.launch(
            executable_path=os.environ.get("CHROME_PATH", "/usr/bin/google-chrome"),
            args=["--no-sandbox"],
        )
        page = browser.new_page(viewport={"width": 1100, "height": 900}, timezone_id=TIMEZONE)
        page.on("pageerror", lambda e: print("PAGE ERROR:", e))
        page.on(
            "console",
            lambda m: print("CONSOLE:", m.text) if m.type == "error" else None,
        )

        step("admin activates account")
        activate(page, cli("create-admin", "--email", "admin@e2e.org", "--name", "Admin E2E"))
        page.screenshot(path=f"{SHOTS}/01-after-admin-activation.png")
        expect(page.locator("h1")).to_have_text("Administración")

        step("admin creates a zone and invites the zonal pastor")
        page.click("button:has-text('Nueva zona')")
        page.fill("input[name=zname]", "Zona Sur")
        page.click("button:has-text('Crear zona')")
        expect(page.locator("li", has_text="Zona Sur")).to_be_visible()
        page.click("li:has-text('Zona Sur') button:has-text('Cambiar nombre')")
        page.fill("input[name=zname]", "Zona Sur Oriente")
        page.click("button:has-text('Guardar nombre')")
        expect(page.locator("li", has_text="Zona Sur Oriente")).to_be_visible()
        page.screenshot(path=f"{SHOTS}/01b-zone-renamed.png")
        page.click("button:has-text('Nueva zona')")
        page.fill("input[name=zname]", "Zona Zeta")
        page.click("button:has-text('Crear zona')")
        zeta = page.locator("li", has_text="Zona Zeta")
        zeta.locator("button:has-text('Desactivar')").click()
        confirm(page)
        expect(zeta.locator(".pill")).to_have_text("Inactiva")
        zeta.locator("button:has-text('Reactivar')").click()
        expect(zeta.locator("button:has-text('Cambiar pastor zonal')")).to_be_visible()
        page.click("button:has-text('Invitar pastor zonal')")
        page.fill("input[name=zn]", "Pastor Zonal")
        page.fill("input[name=ze]", "zonal@e2e.org")
        page.click("dialog button:has-text('Invitar')")
        expect(page.locator("[role=status]")).to_contain_text("Invitación enviada")
        page.click("[role=tab]:has-text('Cuentas')")
        page.select_option("select[name=role-filter]", "pastor")
        expect(page.locator("li", has_text="Sin resultados")).to_be_visible()
        page.select_option("select[name=role-filter]", "zonal")
        page.select_option("select[name=state-filter]", "pending")
        expect(page.locator("li", has_text="Pastor Zonal")).to_be_visible()
        page.select_option("select[name=state-filter]", "inactive")
        expect(page.locator("li", has_text="Sin resultados")).to_be_visible()
        page.screenshot(path=f"{SHOTS}/01a-accounts-filters.png")
        logout(page)

        step("zonal activates, creates a church and invites its pastor")
        activate(page, cli("invitation-link", "--email", "zonal@e2e.org"))
        page.goto(f"{BASE}/admin")
        page.click("button:has-text('Nueva iglesia')")
        page.fill("input[name=cname]", "Iglesia La Laguna")
        page.click("button:has-text('Crear iglesia')")
        expect(page.locator("li", has_text="Iglesia La Laguna")).to_be_visible()
        page.click("li:has-text('Iglesia La Laguna') button:has-text('Editar')")
        page.fill("input[name=cplace]", "Vereda La Laguna")
        page.click("button:has-text('Guardar cambios')")
        expect(page.locator("li", has_text="Vereda La Laguna")).to_be_visible()
        page.click("button:has-text('Invitar pastor')")
        page.fill("input[name=pn]", "Pastor Laguna")
        page.fill("input[name=pe]", "pastor@e2e.org")
        page.fill("input[name=ps]", "2026-01-01")
        page.click("dialog button:has-text('Invitar')")
        expect(page.locator("[role=status]")).to_contain_text("Invitación enviada")

        step("zonal edits a pastor and deactivates and reactivates a church")
        page.click("[role=tab]:has-text('Pastores')")
        page.locator("tr", has_text="Pastor Laguna").locator("button:has-text('Editar')").click()
        page.fill("input[name=up]", "3001234567")
        page.click("dialog button:has-text('Guardar cambios')")
        expect(page.locator("[role=status]")).to_contain_text("Datos guardados")
        page.click("[role=tab]:has-text('Iglesias')")
        page.click("button:has-text('Nueva iglesia')")
        page.fill("input[name=cname]", "Iglesia Temporal")
        page.click("button:has-text('Crear iglesia')")
        temp = page.locator("li", has_text="Iglesia Temporal")
        expect(temp.locator("button:has-text('Cambiar pastor')")).to_be_visible()
        temp.locator("button:has-text('Desactivar')").click()
        confirm(page)
        expect(temp.locator(".pill")).to_have_text("Inactiva")
        page.screenshot(path=f"{SHOTS}/01c-church-inactive.png")
        temp.locator("button:has-text('Reactivar')").click()
        expect(temp.locator("button:has-text('Cambiar pastor')")).to_be_visible()
        page.click("[role=tab]:has-text('Pastores')")
        page.screenshot(path=f"{SHOTS}/01d-pastors.png")

        step("zonal creates, edits, ends and reopens a rubro")
        page.goto(f"{BASE}/zone/parameters")
        initial = page.locator("tr", has_text="Valor inicial del sistema")
        expect(initial).to_have_count(3)  # 10 %, 1 % and day 5 are shown, not hidden
        expect(page.locator("tr", has_text="Porcentaje Distrito")).to_contain_text("10 %")
        expect(page.locator("tr", has_text="Día límite")).to_contain_text("Día 5")
        page.locator("tr", has_text="Fondo E. Finca").locator("button:has-text('Cambiar')").click()
        expect(page.locator("input[name=value]")).to_have_value(
            "1"
        )  # pre-filled, only to be edited
        page.click("button:has-text('Nuevo rubro')")
        page.fill("input[name=rname]", "Fondo social")
        page.click("dialog button:has-text('Crear rubro')")
        row = page.locator("tr", has_text="Fondo social")
        expect(row).to_be_visible()
        row.locator("button:has-text('Editar')").click()
        page.fill("input[name=rname]", "Fondo solidario")
        page.click("dialog button:has-text('Guardar cambios')")
        row = page.locator("tr", has_text="Fondo solidario")
        expect(row).to_be_visible()
        row.locator("button:has-text('Terminar')").click()
        confirm(page)
        expect(row.locator("button:has-text('Reactivar')")).to_be_visible()
        row.locator("button:has-text('Reactivar')").click()
        expect(row.locator("button:has-text('Terminar')")).to_be_visible()
        page.screenshot(path=f"{SHOTS}/01e-rubros.png")
        logout(page)

        step("pastor creates and fills the report")
        activate(page, cli("invitation-link", "--email", "pastor@e2e.org"))
        expect(page.locator(".todo")).to_contain_text("Falta crear el informe")
        page.click("button:has-text('Nuevo informe')")
        page.wait_for_url(re.compile(r"/reports/"))
        skip_tour(page)  # the report explains itself the first time
        page.fill("input[name=pastor]", "Pastor Laguna")
        page.fill("input[name=place]", "La Laguna")
        cultos = page.locator(".card", has=page.locator("h2", has_text="Cultos"))
        donantes = page.locator(".card", has=page.locator("h2", has_text="Donantes"))
        gastos = page.locator(".card", has=page.locator("h2", has_text="Gastos"))
        page.click("button:has-text('Agregar culto')")
        cultos.locator("input[type=date]").fill(f"{month(1)}-01")
        cultos.locator("input[placeholder=Diezmos]").fill("500000")
        cultos.locator("input[placeholder=Ofrendas]").fill("300000")
        page.click("button:has-text('Agregar donante')")
        donantes.locator("input[placeholder='Nombre completo *']").fill("Juan Perez")
        donantes.locator("input[placeholder='Cédula *']").fill("1090123456")
        donantes.locator("input[placeholder=Valor]").fill("500000")
        page.fill("input[name=various]", "300000")
        page.click("button:has-text('Agregar gasto')")
        gastos.locator("input[placeholder='Concepto *']").fill("Servicios")
        gastos.locator("input[placeholder=Valor]").fill("100000")
        page.click("button:has-text('Guardar')")
        expect(page.locator("[role=status]")).to_contain_text("Guardado")
        page.screenshot(path=f"{SHOTS}/02-report-saved.png", full_page=True)
        expect(page.locator("dl")).to_contain_text("800.000")  # total entradas
        expect(page.locator("dl")).to_contain_text("612.000")  # balance en caja

        step("pastor deletes a report that was never sent")
        editing_url = page.url
        page.goto(f"{BASE}/")
        page.fill("input[name=month]", month(4))
        page.click(f"button:has-text('Nuevo informe ({month_title(4)})')")
        page.wait_for_url(re.compile(r"/reports/"))
        skip_tour(page)
        page.goto(f"{BASE}/")
        row = page.locator("tr", has_text=month_title(4).capitalize())
        expect(row).to_be_visible()
        row.locator("button:has-text('Eliminar')").click()
        confirm(page)
        expect(page.locator("tr", has_text=month_title(4).capitalize())).to_have_count(0)
        page.goto(editing_url)
        page.wait_for_load_state("networkidle")

        step("pastor adds, edits and deactivates a person of the directory")
        draft_url = page.url
        page.goto(f"{BASE}/directory")
        page.click("button:has-text('Agregar persona')")
        page.fill("input[name=n]", "Maria Lopez")
        page.fill("input[name=d]", "1090999888")
        page.click("dialog button:has-text('Agregar')")
        expect(page.locator("tr", has_text="Maria Lopez")).to_be_visible()
        row = page.locator("tr", has_text="Maria Lopez")
        row.locator("button:has-text('Editar')").click()
        page.fill("input[name=n]", "Maria Lopez Perez")
        page.click("dialog button:has-text('Guardar cambios')")
        expect(page.locator("tr", has_text="Maria Lopez Perez")).to_be_visible()
        row = page.locator("tr", has_text="Maria Lopez Perez")
        expect(row.locator("input.switch")).to_be_checked()
        page.screenshot(path=f"{SHOTS}/02b-directory.png")
        with page.expect_download() as info:
            page.click("button:has-text('Descargar Excel')")
        assert info.value.suggested_filename.startswith("directorio-")
        row.locator("input.switch").click()
        expect(row).to_contain_text("Inactivo")
        expect(row.locator("input.switch")).not_to_be_checked()
        page.goto(draft_url)
        page.wait_for_load_state("networkidle")

        step("pastor keeps working without a connection and it syncs when it returns")
        page.click("a[title=Informes]")  # the list is seen online once, so it is kept on the device
        expect(page.locator("a:has-text('Abrir')").first).to_be_visible()
        page.click("a:has-text('Abrir')")
        expect(page.locator("h1")).to_contain_text("La Laguna")  # the report is kept as well
        page.click("a[title=Informes]")
        expect(page.locator("a:has-text('Abrir')").first).to_be_visible()
        page.context.set_offline(True)
        expect(page.locator(".offline-bar")).to_be_visible()
        page.click("a:has-text('Abrir')")
        expect(page.locator("text=Sin conexión: ves la última copia")).to_be_visible()
        page.fill("input[name=place]", "La Laguna Alta")
        expect(page.locator(".state")).to_contain_text("Cambios sin guardar")
        page.click("a[title=Informes]")
        expect(page.locator("text=Sin conexión: ves la lista guardada")).to_be_visible()
        page.click("a:has-text('Abrir')")
        expect(page.locator("input[name=place]")).to_have_value(
            "La Laguna Alta"
        )  # the typed text is still there
        page.screenshot(path=f"{SHOTS}/02c-offline.png")
        page.context.set_offline(False)
        expect(page.locator(".state")).to_contain_text(
            "Todo guardado"
        )  # sent by itself on reconnect
        expect(page.locator(".offline-bar")).to_have_count(0)
        page.reload()
        page.wait_for_load_state("networkidle")
        expect(page.locator("input[name=place]")).to_have_value("La Laguna Alta")

        step("pastor attaches a receipt and sends the report")
        with open(f"{SHOTS}/receipt.jpg", "wb") as f:
            f.write(b"\xff\xd8\xff\xe0" + b"0" * 300)
        page.set_input_files("input[type=file]", f"{SHOTS}/receipt.jpg")
        expect(page.locator("a", has_text="receipt.jpg")).to_be_visible()
        step("the receipt opens in the viewer and can be magnified")
        page.locator("a", has_text="receipt.jpg").click()
        expect(page.locator(".viewer-stage img")).to_be_attached()
        page.click("button[aria-label=Acercar]")
        expect(page.locator(".viewer-actions")).to_contain_text("150 %")
        page.click("button[aria-label=Acercar]")
        expect(page.locator(".viewer-actions")).to_contain_text("200 %")
        page.screenshot(path=f"{SHOTS}/05-receipt-viewer.png")
        page.keyboard.press("Escape")
        expect(page.locator(".viewer-stage")).to_have_count(0)
        page.click("button:has-text('Enviar al pastor zonal')")
        confirm(page)
        expect(page.locator("[role=status]")).to_contain_text("enviado")
        report_url = page.url
        page.goto(BASE + "/")
        expect(page.locator(".todo.todo-ok")).to_contain_text("espera la revisión")
        logout(page)

        step("zonal sees it in the overview, receives it and sees the consolidated totals")
        login(page, "zonal@e2e.org")
        page.goto(f"{BASE}/zone")
        page.wait_for_load_state("networkidle")
        page.fill("input[name=month]", month(1))
        page.wait_for_load_state("networkidle")
        page.screenshot(path=f"{SHOTS}/03-zone-overview.png", full_page=True)
        page.click("tbody button:has-text('Marcar como recibido')")
        confirm(page)
        expect(page.locator("[role=status]")).to_contain_text("recibido")
        page.wait_for_load_state("networkidle")
        page.goto(report_url)
        expect(page.locator("h1")).to_contain_text("La Laguna")  # now the zonal can open it
        page.goto(f"{BASE}/zone")
        page.fill("input[name=month]", month(1))
        expect(page.locator("section.card", has_text="Consolidado")).to_be_visible()
        page.screenshot(path=f"{SHOTS}/04-consolidated.png", full_page=True)

        step("zonal reads the directory of the zone without being able to change it")
        page.goto(f"{BASE}/directory")
        expect(page.locator("tr", has_text="Maria Lopez Perez")).to_be_visible()
        assert page.locator("button:has-text('Agregar persona')").count() == 0
        assert page.locator("button:has-text('Editar')").count() == 0
        assert page.locator("input.switch").count() == 0
        page.screenshot(path=f"{SHOTS}/04b-zonal-directory.png")

        step("export downloads work")
        page.goto(report_url)
        for fmt in ("Excel", "PDF"):
            with page.expect_download() as info:
                page.click(f"button:has-text('{fmt}')")
            assert info.value.suggested_filename.endswith(".xlsx" if fmt == "Excel" else ".pdf")

        step("zonal returns the report with an observation about the receipt")
        page.goto(report_url)
        page.fill("input[name=obs]", "El comprobante no es legible")
        page.select_option("select[name=obsfile]", label="Comprobante: receipt.jpg")
        page.click("button:has-text('Devolver con observaciones')")
        page.wait_for_url(re.compile(r"/zone$"))
        logout(page)

        step("pastor sees the observation, resolves it and sends the report again")
        login(page, "pastor@e2e.org")
        page.goto(report_url)
        expect(page.locator(".obs").first).to_contain_text("sobre el comprobante receipt.jpg")
        page.click("button:has-text('Ya la atendí')")
        expect(page.locator(".obs")).to_have_count(0)
        page.click("button:has-text('Enviar al pastor zonal')")
        confirm(page)
        expect(page.locator("[role=status]")).to_contain_text("enviado")
        page.click("button:has-text('Ver historial')")
        expect(page.locator("li", has_text="Devuelto con observaciones")).to_be_visible()
        page.screenshot(path=f"{SHOTS}/05-history.png", full_page=True)

        step("pastor loads the totals of past months")
        page.goto(f"{BASE}/historical")
        page.wait_for_load_state("networkidle")
        page.fill(f"input[name=t{month(2)}-01]", "3000000")
        page.fill(f"input[name=o{month(2)}-01]", "500000")
        page.fill(f"input[name=e{month(2)}-01]", "2000000")
        page.fill(f"input[name=t{month(3)}-01]", "2800000")
        page.click("button:has-text('Guardar totales')")
        confirm(page)  # that month has only tithes: the empty boxes are saved as zero
        expect(page.locator("[role=status]")).to_contain_text("Guardados 2 meses")
        page.screenshot(path=f"{SHOTS}/06-historical.png", full_page=True)

        step("admin uploads the sign-in pictures and the sign-in page shows them")
        picture = make_picture()
        logout(page)
        login(page, "zonal@e2e.org")
        page.goto(f"{BASE}/zone/dashboard")
        page.wait_for_load_state("networkidle")
        expect(page.locator(".kpi", has_text="Entradas")).to_contain_text("6.300.000")
        expect(page.locator("table").first).to_contain_text("(+1 históricos)")
        with page.expect_download() as info:
            page.click("button:has-text('Consolidado Excel')")
        assert info.value.suggested_filename.endswith(".xlsx")
        page.screenshot(path=f"{SHOTS}/07-dashboard.png", full_page=True)
        logout(page)
        login(page, "admin@e2e.org")
        page.goto(f"{BASE}/admin")
        page.click("button[role=tab]:has-text('Imágenes')")
        page.set_input_files("input[name=bg]", picture)
        expect(page.locator("img[alt='Fondo actual']")).to_be_visible()
        page.set_input_files("input[name=gallery]", picture)
        expect(page.locator("img[alt='Imagen de la galería']")).to_have_count(1)
        page.set_input_files("input[name=gallery]", picture)
        gallery = page.locator("img[alt='Imagen de la galería']")
        expect(gallery).to_have_count(2)
        first = gallery.first.get_attribute("src")
        page.click("button[aria-label='Mover a la derecha'] >> nth=0")
        expect(gallery.last).to_have_attribute("src", first)  # it moved to the end
        page.set_input_files("input[name=replace] >> nth=-1", picture)
        expect(gallery).to_have_count(2)
        expect(gallery.last).not_to_have_attribute("src", first)  # replaced: a new picture
        page.screenshot(path=f"{SHOTS}/07a-gallery.png")
        page.click("button:has-text('Quitar') >> nth=-1")
        confirm(page)
        expect(gallery).to_have_count(1)
        logout(page)
        page.goto(f"{BASE}/login")
        expect(page.locator(".strip img")).to_have_count(4)  # 1 uploaded + 3 built-in
        expect(page.locator(".strip img[src*='/api/public/login-images/']")).to_have_count(1)
        page.screenshot(path=f"{SHOTS}/07-login.png")
        login(page, "admin@e2e.org")
        page.goto(f"{BASE}/admin")
        page.click("button[role=tab]:has-text('Imágenes')")
        page.click("button:has-text('Quitar') >> nth=-1")
        confirm(page)
        expect(page.locator("img[alt='Imagen de la galería']")).to_have_count(0)
        logout(page)
        login(page, "zonal@e2e.org")

        step("zonal checks the activity log, the profile and the global search")
        page.goto(f"{BASE}/activity")
        expect(page.locator("tbody")).to_contain_text("Devolvió informe")
        with page.expect_download() as info:
            page.click("button:has-text('Descargar Excel')")
        assert info.value.suggested_filename == "actividad.xlsx"
        page.goto(f"{BASE}/profile")
        page.fill("input[name=phone]", "3000000000")
        page.click("button:has-text('Guardar datos')")
        expect(page.locator("[role=status]")).to_contain_text("Datos guardados")
        page.fill("input[name=global-search]", "Laguna")
        expect(page.locator(".search .drop a").first).to_be_visible()

        step("admin connects the zone's Drive and asks the zonal pastor for an e-mailed code")
        logout(page)
        login(page, "admin@e2e.org")
        page.goto(f"{BASE}/admin")
        page.click("button:has-text('Google Drive')")
        page.fill("input[name=dtoken]", "1//refresh-token-e2e")
        page.fill("input[name=dfolder]", "folder-e2e-1")
        page.click("button:has-text('Conectar Drive')")
        expect(page.locator("[role=status]").first).to_contain_text("Drive conectado")
        page.goto(f"{BASE}/security")
        page.locator("input.switch[aria-label='Pedir código a Pastores zonales']").check()
        expect(page.locator("[role=status]").first).to_contain_text("Se pedirá el código")
        logout(page)

        step("the zonal pastor signs in with the e-mailed code and sees the animation")
        page.goto(f"{BASE}/login")
        page.fill("input[name=email]", "zonal@e2e.org")
        page.fill("input[name=password]", PASSWORD)
        page.click("button:has-text('Ingresar')")
        expect(page.locator("input[name=code]")).to_be_visible()  # code step
        expect(page.locator("input[name=email]")).to_have_count(0)  # the code has its own card
        expect(page.locator(".code-card")).to_contain_text("@e2e.org")
        page.screenshot(path=f"{SHOTS}/06-code-card.png")
        plant_login_code("zonal@e2e.org", "123456")
        page.fill("input[name=code]", "000000")  # wrong first: stays on the form
        expect(page.locator(".error")).to_contain_text("incorrecto")
        plant_login_code("zonal@e2e.org", "123456")
        page.fill("input[name=code]", "123456")  # the sixth digit sends it by itself
        expect(page.locator(".welcome")).to_be_visible()
        page.screenshot(path=f"{SHOTS}/06-code-accepted.png")
        page.wait_for_url(re.compile(r"/$"))
        page.goto(f"{BASE}/zone/parameters")
        expect(page.locator("body")).to_contain_text("conectado (carpeta folder-e2e-1)")
        expect(page.locator("input[name=dtoken]")).to_have_count(0)

        browser.close()
    print("E2E OK")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:  # noqa: BLE001
        print("E2E FAILED:", exc)
        sys.exit(1)
