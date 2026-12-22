"""Takes the screenshots used by the user manuals, from a running copy of the system with sample data.

Usage: python capture.py <output folder>   (needs playwright, Chrome, the app on :4200 and the API on :8000,
and sample users admin@e2e.org / zonal@e2e.org / pastor@e2e.org, as created by e2e/smoke.py).
"""

import os
import sys

from playwright.sync_api import sync_playwright

BASE = os.environ.get("BASE", "http://localhost:4200")
PW = os.environ.get("PW", "Sup3rsecret!pass")
CHROME = os.environ.get("CHROME_PATH", "C:/Program Files/Google/Chrome/Application/chrome.exe")
OUT = sys.argv[1]
os.makedirs(OUT, exist_ok=True)


def skip(page):
    for _ in range(3):
        for sel in ("button[data-tour-skip]", "button:has-text('Acepto y continúo')"):
            try:
                page.locator(sel).first.click(timeout=1000)
            except Exception:
                pass


def shot(page, name, selector=None, full=False):
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(700)
    path = os.path.join(OUT, name + ".png")
    if selector:
        page.locator(selector).first.screenshot(path=path)
    else:
        page.screenshot(path=path, full_page=full)
    print("shot", name)


def login(page, email):
    page.goto(f"{BASE}/login")
    page.fill("input[name=email]", email)
    page.fill("input[name=password]", PW)
    page.click("button:has-text('Ingresar')")
    page.wait_for_load_state("networkidle")
    skip(page)


def tab(page, label):
    page.click(f"button:has-text('{label}')")
    page.wait_for_timeout(600)


with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])

    def session(email, height=780):
        ctx = browser.new_context(viewport={"width": 1180, "height": height})
        page = ctx.new_page()
        login(page, email)
        return ctx, page

    # --- before signing in
    ctx = browser.new_context(viewport={"width": 1180, "height": 780})
    page = ctx.new_page()
    page.goto(f"{BASE}/login")
    shot(page, "login")
    page.goto(f"{BASE}/forgot-password")
    shot(page, "forgot")
    ctx.close()

    # --- pastor
    ctx, page = session("pastor@e2e.org")
    page.fill("input[name=month]", "2026-12")
    shot(page, "pastor-home")
    create = page.locator("button:has-text('Nuevo copiando el anterior')")
    page.wait_for_load_state("networkidle")
    if create.count():
        create.click()
    else:  # the draft of that month already exists: open it
        page.click("a:has-text('Abrir el informe')")
    page.wait_for_url("**/reports/**")
    skip(page)
    page.wait_for_load_state("networkidle")
    # sample content so the sections show a realistic report; the floating bars would cover the shots
    page.add_style_tag(content=".actions{position:static!important}.help-fab{display:none!important}")
    if page.locator("input[name=a0]").count() == 0:
        page.click("button:has-text('Agregar culto')")
    page.fill("input[name=a0]", "45")
    page.fill("input[name=t0]", "500000")
    page.fill("input[name=o0]", "300000")
    page.fill("input[name=various]", "300000")
    page.click("button:has-text('Guardar')")
    page.wait_for_timeout(900)
    shot(page, "pastor-report-top")
    for sec in ("data", "services", "donors", "expenses", "summary"):
        shot(page, f"pastor-sec-{sec}", f"#sec-{sec}")
    shot(page, "pastor-actions", ".actions")
    page.goto(f"{BASE}/")
    page.fill("input[name=month]", "2026-12")
    shot(page, "pastor-todo", "section.card")
    page.goto(f"{BASE}/historical")
    shot(page, "pastor-historical")
    page.goto(f"{BASE}/directory")
    shot(page, "pastor-directory")
    page.goto(f"{BASE}/access")
    shot(page, "pastor-access")
    page.goto(f"{BASE}/profile")
    shot(page, "pastor-profile")
    ctx.close()

    # --- zonal
    ctx, page = session("zonal@e2e.org", 1000)
    page.goto(f"{BASE}/zone")
    page.fill("input[name=month]", "2026-11")
    shot(page, "zonal-overview")
    page.goto(f"{BASE}/zone/dashboard")
    shot(page, "zonal-dashboard")
    page.goto(f"{BASE}/zone/parameters")
    shot(page, "zonal-parameters")
    page.goto(f"{BASE}/admin")
    shot(page, "zonal-churches")
    tab(page, "Pastores")
    shot(page, "zonal-pastors")
    page.goto(f"{BASE}/directory")
    shot(page, "zonal-directory")
    page.goto(f"{BASE}/access")
    shot(page, "zonal-access")
    ctx.close()

    # --- administrator
    ctx, page = session("admin@e2e.org")
    page.goto(f"{BASE}/admin")
    shot(page, "admin-zones")
    tab(page, "Cuentas")
    shot(page, "admin-accounts")
    tab(page, "Imágenes del ingreso")
    shot(page, "admin-images", full=True)
    page.goto(f"{BASE}/security")
    shot(page, "admin-security")
    page.goto(f"{BASE}/system")
    shot(page, "admin-system", full=True)
    page.goto(f"{BASE}/activity")
    shot(page, "admin-activity")
    ctx.close()
    browser.close()
