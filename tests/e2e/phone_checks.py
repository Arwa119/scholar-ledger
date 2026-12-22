"""Phone-width (390px) layout checks. Needs both servers running. Run: python tests/e2e/phone_checks.py"""
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE = "http://localhost:5174"
SHOTS = Path(__file__).resolve().parents[2] / "screenshots"


def login(page, label, home):
    page.goto(BASE + "/login")
    page.get_by_role("button", name=label).click()
    page.wait_for_url(f"**{home}")
    page.wait_for_load_state("networkidle")


with sync_playwright() as p:
    b = p.chromium.launch()
    page = b.new_page(viewport={"width": 390, "height": 844})
    login(page, "Teacher", "/teacher")
    page.locator(".roster-row").filter(has_text="To fill in").first.click()
    page.wait_for_load_state("networkidle")
    page.mouse.wheel(0, 900)
    page.locator("#f-attendance_pct").fill("140")
    page.get_by_role("button", name="Save progress").click()
    page.wait_for_timeout(300)
    box = page.locator("#f-attendance_pct").bounding_box()
    bar = page.locator(".side").bounding_box()
    print("focused field top", box["y"], "sticky bar bottom", bar["y"] + bar["height"])
    assert box["y"] >= bar["y"] + bar["height"], "sticky bar covers the focused field"
    page.screenshot(path=str(SHOTS / "14c-teacher-error-viewport-phone.png"))

    page.goto(BASE + "/login")
    page.evaluate("localStorage.clear()")
    login(page, "School office", "/admin")
    for path in ("/admin/scholars", "/admin/people", "/admin/funds", "/admin/outbox"):
        page.goto(BASE + path)
        page.wait_for_load_state("networkidle")
        wide = page.evaluate("""() => [...document.querySelectorAll('body *')]
            .filter(e => e.getBoundingClientRect().right > innerWidth + 1 && !e.closest('.table-scroll'))
            .slice(0, 4).map(e => e.tagName + '.' + e.className + ' ' + Math.round(e.getBoundingClientRect().right))""")
        print(path, document_w := page.evaluate("document.documentElement.scrollWidth"), wide)
        assert document_w <= 390, f"{path} scrolls sideways"
    page.goto(BASE + "/admin/people")
    page.wait_for_load_state("networkidle")
    page.screenshot(path=str(SHOTS / "07b-admin-people-viewport-phone.png"))
    assert page.evaluate("[...document.querySelectorAll('.code')].every(e => e.getClientRects().length === 1)"), "invite code wraps"
    assert page.evaluate("[...document.querySelectorAll('.table-scroll')].every(e => e.scrollWidth <= e.clientWidth)"), "people table clipped"

    page.goto(BASE + "/admin/reports")
    page.wait_for_load_state("networkidle")
    for name in ("Generate", "Send by email", "Send by WhatsApp", "Regenerate"):
        page.get_by_role("button", name=name).first.click()
        page.wait_for_timeout(300)
    assert page.locator(".toast").count() <= 2, "more than two toasts on screen"
    assert page.locator(".rr-note").count() > 0, "no pending warning next to Send"

    desk = b.new_page(viewport={"width": 1440, "height": 900})
    login(desk, "School office", "/admin")
    desk.goto(BASE + "/admin/terms")
    desk.wait_for_load_state("networkidle")
    assert desk.evaluate("document.documentElement.scrollHeight") <= 900, "short page taller than the window"
    print("all phone checks passed")
    b.close()
