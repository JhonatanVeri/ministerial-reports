"""End-to-end smoke test: real API (PostgreSQL) + Angular dev server + headless Chrome.

Prerequisites: API on :8000, `ng serve` on :4200 (proxying /api), a fresh database, and
`pip install playwright`. Run:  python e2e/smoke.py  (set BACKEND_PY to the backend venv python).
"""

import os
import re
import subprocess
import sys

from playwright.sync_api import Page, expect, sync_playwright

BASE = os.environ.get("BASE_URL", "http://localhost:4200")
BACKEND = os.environ.get("BACKEND_DIR", "backend")
PY = os.path.abspath(os.environ.get("BACKEND_PY", f"{BACKEND}/.venv/bin/python"))
PASSWORD = "Sup3rsecret!pass"
SHOTS = os.environ.get("SHOTS", "/tmp/e2e")
os.makedirs(SHOTS, exist_ok=True)


def cli(*args: str) -> str:
    out = subprocess.run(
        [PY, "-m", "app.cli", *args], cwd=BACKEND, capture_output=True, text=True, check=True
    )
    return out.stdout.strip()


def activate(page: Page, link: str) -> None:
    page.goto(link)
    page.fill("input[name=pw]", PASSWORD)
    page.click("button:has-text('Guardar')")
    accept_notice(page)


def accept_notice(page: Page) -> None:
    """The personal-data notice (Ley 1581) appears the first time a user logs in."""
    page.wait_for_url(re.compile(r"/(privacy|admin)?$"))
    if page.url.endswith("/privacy"):
        page.click("button:has-text('Acepto y continúo')")
        page.wait_for_url(re.compile(r"/(admin)?$"))


def login(page: Page, email: str) -> None:
    page.goto(f"{BASE}/login")
    page.fill("input[name=email]", email)
    page.fill("input[name=password]", PASSWORD)
    page.click("button:has-text('Ingresar')")
    page.wait_for_load_state("networkidle")


def logout(page: Page) -> None:
    page.click("button:has-text('Salir')")
    page.wait_for_url(re.compile(r"/login"))


def step(name: str) -> None:
    print(f"- {name}", flush=True)


def main() -> None:
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.environ.get("CHROME_PATH", "/usr/bin/google-chrome"), args=["--no-sandbox"])
        page = browser.new_page(viewport={"width": 420, "height": 900})
        page.on("pageerror", lambda e: print("PAGE ERROR:", e))
        page.on("console", lambda m: print("CONSOLE:", m.text) if m.type == "error" else None)

        step("admin activates account")
        activate(page, cli("create-admin", "--email", "admin@e2e.org", "--name", "Admin E2E"))
        page.screenshot(path=f"{SHOTS}/01-after-admin-activation.png")
        expect(page.locator("h1")).to_have_text("Administración")

        step("admin creates a zone and invites the zonal pastor")
        page.fill("input[name=zname]", "Zona Sur")
        page.click("button:has-text('Crear zona')")
        expect(page.locator("li", has_text="Zona Sur")).to_be_visible()
        page.fill("input[name=zn]", "Pastor Zonal")
        page.fill("input[name=ze]", "zonal@e2e.org")
        page.click("button:has-text('Invitar')")
        expect(page.locator("[role=status]")).to_contain_text("Invitación enviada")
        logout(page)

        step("zonal activates, creates a church and invites its pastor")
        activate(page, cli("invitation-link", "--email", "zonal@e2e.org"))
        page.goto(f"{BASE}/admin")
        page.fill("input[name=cname]", "Iglesia La Laguna")
        page.click("button:has-text('Crear iglesia')")
        expect(page.locator("li", has_text="Iglesia La Laguna")).to_be_visible()
        page.fill("input[name=pn]", "Pastor Laguna")
        page.fill("input[name=pe]", "pastor@e2e.org")
        page.fill("input[name=ps]", "2026-01-01")
        page.click("button:has-text('Invitar')")
        expect(page.locator("[role=status]")).to_contain_text("Invitación enviada")
        logout(page)

        step("pastor creates and fills the report")
        activate(page, cli("invitation-link", "--email", "pastor@e2e.org"))
        page.click("button:has-text('Nuevo reporte')")
        page.wait_for_url(re.compile(r"/reports/"))
        page.fill("input[name=pastor]", "Pastor Laguna")
        page.fill("input[name=place]", "La Laguna")
        cultos = page.locator(".card", has=page.locator("h2", has_text="Cultos"))
        donantes = page.locator(".card", has=page.locator("h2", has_text="Donantes"))
        gastos = page.locator(".card", has=page.locator("h2", has_text="Gastos"))
        page.click("button:has-text('Agregar culto')")
        cultos.locator("input[type=date]").fill("2026-11-01")
        cultos.locator("input[placeholder=Diezmos]").fill("500000")
        cultos.locator("input[placeholder=Ofrendas]").fill("300000")
        page.click("button:has-text('Agregar donante')")
        donantes.locator("input[placeholder='Nombre completo']").fill("Juan Perez")
        donantes.locator("input[placeholder='Cédula']").fill("1090123456")
        donantes.locator("input[placeholder=Valor]").fill("500000")
        page.fill("input[name=various]", "300000")
        page.click("button:has-text('Agregar gasto')")
        gastos.locator("input[placeholder=Concepto]").fill("Servicios")
        gastos.locator("input[placeholder=Valor]").fill("100000")
        page.click("button:has-text('Guardar')")
        expect(page.locator("[role=status]")).to_contain_text("Guardado")
        page.screenshot(path=f"{SHOTS}/02-report-saved.png", full_page=True)
        expect(page.locator("dl")).to_contain_text("800.000")  # total entradas
        expect(page.locator("dl")).to_contain_text("612.000")  # balance en caja

        step("pastor attaches a receipt and sends the report")
        with open(f"{SHOTS}/receipt.jpg", "wb") as f:
            f.write(b"\xff\xd8\xff\xe0" + b"0" * 300)
        page.set_input_files("input[type=file]", f"{SHOTS}/receipt.jpg")
        expect(page.locator("a", has_text="receipt.jpg")).to_be_visible()
        page.click("button:has-text('Enviar al pastor zonal')")
        expect(page.locator("[role=status]")).to_contain_text("enviado")
        report_url = page.url
        logout(page)

        step("zonal sees it in the overview, receives it and sees the consolidated totals")
        login(page, "zonal@e2e.org")
        page.goto(f"{BASE}/zone")
        page.wait_for_load_state("networkidle")
        page.fill("input[name=month]", "2026-11")
        page.wait_for_load_state("networkidle")
        page.screenshot(path=f"{SHOTS}/03-zone-overview.png", full_page=True)
        page.click("button:has-text('Marcar como recibido')")
        expect(page.locator("[role=status]")).to_contain_text("recibido")
        page.wait_for_load_state("networkidle")
        page.goto(report_url)
        expect(page.locator("h1")).to_contain_text("La Laguna")  # now the zonal can open it
        page.goto(f"{BASE}/zone")
        page.fill("input[name=month]", "2026-11")
        expect(page.locator("section.card")).to_contain_text("Consolidado")
        page.screenshot(path=f"{SHOTS}/04-consolidated.png", full_page=True)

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
        expect(page.locator("[role=status]")).to_contain_text("enviado")
        page.click("button:has-text('Ver historial')")
        expect(page.locator("li", has_text="Devuelto con observaciones")).to_be_visible()
        page.screenshot(path=f"{SHOTS}/05-history.png", full_page=True)

        browser.close()
    print("E2E OK")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:  # noqa: BLE001
        print("E2E FAILED:", exc)
        sys.exit(1)
