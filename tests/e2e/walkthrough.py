"""End-to-end walk-through of Scholar Ledger as a real user.

Needs: backend on :8765 (fresh seed: `python backend/reset_db.py`), frontend dev on :5174.
Run:   python tests/e2e/walkthrough.py
Writes screenshots to ../../screenshots and prints PASS/ISSUE lines. Exit code 1 if any check failed.
"""
import csv
import io
import json
import os
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright, expect

BASE = "http://localhost:5174"
ROOT = Path(__file__).resolve().parents[2]
SHOTS = ROOT / "screenshots"
DL = ROOT / "tests" / "e2e" / "downloads"
SHOTS.mkdir(exist_ok=True)
DL.mkdir(parents=True, exist_ok=True)

DESKTOP = {"width": 1440, "height": 900}
PHONE = {"width": 390, "height": 844}

issues, passes = [], []


def check(ok, what):
    (passes if ok else issues).append(what)
    print(("PASS  " if ok else "ISSUE ") + what)
    return ok


def watch(page, tag, expected_4xx=()):
    """Record console errors, page errors, failed requests and unexpected 4xx/5xx."""
    # 4xx/5xx are reported by the response hook below (with expected ones filtered), so skip the browser's duplicate log line
    page.on("console", lambda m: m.type == "error" and not m.text.startswith("Failed to load resource") and issues.append(f"[{tag}] console error: {m.text[:200]}"))
    page.on("pageerror", lambda e: issues.append(f"[{tag}] page error: {e}"))
    page.on("requestfailed", lambda r: "ERR_ABORTED" not in (r.failure or "") and issues.append(f"[{tag}] request failed: {r.url} {r.failure}"))

    def resp(r):
        if "/api/" in r.url and r.status >= 400 and not any(x in r.url for x in expected_4xx):
            issues.append(f"[{tag}] HTTP {r.status} {r.request.method} {r.url}")
    page.on("response", resp)


def new_page(browser, viewport, tag, expected_4xx=()):
    ctx = browser.new_context(viewport=viewport, accept_downloads=True, permissions=["clipboard-read", "clipboard-write"])
    page = ctx.new_page()
    watch(page, tag, expected_4xx)
    return ctx, page


def shot(page, name):
    page.wait_for_timeout(250)
    page.screenshot(path=str(SHOTS / f"{name}.png"), full_page=True)


def no_hscroll(page, where):
    w = page.evaluate("() => [document.documentElement.scrollWidth, window.innerWidth]")
    check(w[0] <= w[1] + 1, f"{where}: no horizontal page scroll ({w[0]} vs {w[1]})")


def demo_login(page, label, home):
    page.goto(f"{BASE}/login")
    page.get_by_role("button", name=label).click()
    page.wait_for_url(f"**{home}")
    page.wait_for_load_state("networkidle")


def api(page, path, method="GET", body=None):
    return page.evaluate(
        """async ([p, m, b]) => {
            const r = await fetch('/api' + p, {method: m, headers: {'Content-Type': 'application/json',
                Authorization: 'Bearer ' + localStorage.getItem('sl_token')}, body: b ? JSON.stringify(b) : undefined});
            let j = null; try { j = await r.json() } catch {}
            return {status: r.status, body: j};
        }""",
        [path, method, body],
    )


def run():
    with sync_playwright() as p:
        browser = p.chromium.launch()

        # ---------- 1. public page ----------
        for vp, sfx in ((DESKTOP, "desktop"), (PHONE, "phone")):
            ctx, page = new_page(browser, vp, f"public-{sfx}")
            page.goto(BASE + "/")
            page.wait_for_load_state("networkidle")
            text = page.inner_text("body")
            check(os.environ.get("SL_TRUST_NAME", "Demo School Trust") in text, f"public {sfx}: trust name shown")
            check("Demo version. All names and figures are made up." in text, f"public {sfx}: demo line shown")
            check(page.locator(".plaque").count() == 4, f"public {sfx}: 4 fund plaques")
            for hidden in ("Mahnoor", "Rimsha", "Danish"):
                check(hidden not in text, f"public {sfx}: non-consenting scholar {hidden} not shown")
            for last in ("Khan", "Habib", "Iqbal"):
                check(last not in text, f"public {sfx}: last name {last} not shown")
            check("How reports reach families" in text, f"public {sfx}: steps section")
            no_hscroll(page, f"public {sfx}")
            shot(page, f"01-public-{sfx}")
            ctx.close()

        # ---------- 2. sign up with invite codes ----------
        ctx, page = new_page(browser, DESKTOP, "signup", expected_4xx=("/auth/invite/", "/auth/login"))
        page.goto(BASE + "/signup?code=TEACH-2027")
        expect(page.get_by_text("You are joining as a")).to_be_visible()
        check("teacher" in page.inner_text(".joining"), "signup TEACH-2027: says joining as a teacher")
        shot(page, "02-signup-teacher")
        page.get_by_label("Your name").fill("Nadia Test")
        page.get_by_label("Email").fill("nadia.test@demo.pk")
        page.get_by_label("Password").fill("short")
        page.get_by_role("button", name="Create account").click()
        check(page.get_by_text("Use at least 8 characters").is_visible(), "signup: short password rejected with plain message")
        page.get_by_label("Password").fill("demo12345")
        page.get_by_role("button", name="Create account").click()
        page.wait_for_url("**/teacher")
        check(True, "signup TEACH-2027: lands on /teacher")
        page.wait_for_load_state("networkidle")
        shot(page, "02b-new-teacher-home")
        page.get_by_role("button", name="Sign out").click()
        page.wait_for_url("**/login")

        page.goto(BASE + "/signup")
        page.get_by_label("Invite code").fill("family-2027")
        page.get_by_role("button", name="Check code").click()
        expect(page.locator(".joining")).to_be_visible()
        j = page.inner_text(".joining")
        check("Qureshi family" in j and "Rahat Ara Memorial Fund" in j, f"signup FAMILY-2027: names family+fund ({j[:90]})")
        shot(page, "02c-signup-family")
        page.get_by_label("Family or contact name").fill("Test Qureshi")
        page.get_by_label("Email").fill("test.qureshi@demo.pk")
        page.get_by_label("Password").fill("demo12345")
        page.get_by_role("button", name="Create account").click()
        page.wait_for_url("**/sponsor")
        page.wait_for_load_state("networkidle")
        check("Rahat Ara Memorial Fund" in page.inner_text("main"), "new family account sees Rahat Ara fund")
        page.get_by_role("button", name="Sign out").click()
        page.wait_for_url("**/login")

        page.goto(BASE + "/signup?code=TEACH-2027")
        expect(page.locator(".field-error")).to_be_visible()
        check("already been used" in page.inner_text(".field-error"), "signup: reused code refused with plain message")
        shot(page, "02d-signup-used-code")

        page.goto(BASE + "/login")
        page.get_by_label("Email").fill("admin@demo.pk")
        page.get_by_label("Password").fill("wrongpass")
        page.get_by_role("button", name="Sign in", exact=True).click()
        expect(page.locator(".field-error")).to_be_visible()
        check("wrong" in page.inner_text(".field-error").lower(), "login: wrong password shows message")
        ctx.close()

        # login page screenshots
        for vp, sfx in ((DESKTOP, "desktop"), (PHONE, "phone")):
            ctx, page = new_page(browser, vp, f"login-{sfx}")
            page.goto(BASE + "/login")
            page.wait_for_load_state("networkidle")
            no_hscroll(page, f"login {sfx}")
            shot(page, f"03-login-{sfx}")
            ctx.close()

        # ---------- 3. each demo button ----------
        for label, home in (("School office", "/admin"), ("Teacher", "/teacher"), ("Donor family", "/sponsor")):
            ctx, page = new_page(browser, DESKTOP, f"demo-{home}")
            demo_login(page, label, home)
            check(page.url.endswith(home), f"demo button {label} -> {home}")
            ctx.close()

        # ---------- 4. admin flow ----------
        ctx, page = new_page(browser, DESKTOP, "admin")
        demo_login(page, "School office", "/admin")
        shot(page, "04-admin-home-desktop")
        t = page.inner_text("main")
        check("Autumn 2026" in t, "admin home: current term shown")

        page.get_by_role("navigation").get_by_role("link", name="Funds", exact=True).click()
        page.wait_for_load_state("networkidle")
        shot(page, "05-admin-funds-desktop")
        page.get_by_role("button", name="Add a fund").click()
        panel = page.get_by_role("dialog")
        panel.get_by_role("button", name="Add fund").click()
        check(panel.locator(".field-error").is_visible(), "add fund: empty form shows error")
        panel.get_by_label("Fund name").fill("Shamim Haider Library Fund")
        panel.get_by_label("Family name").fill("Haider")
        panel.get_by_label("About the fund").fill("Buys reading books for the junior school library and pays fees for two readers each year.")
        panel.get_by_label("Who it supports").fill("Grades 3 to 6. Keen readers whose families cannot pay fees.")
        panel.get_by_label("Year started").fill("2024")
        panel.get_by_label("Family email").fill("family5@demo.pk")
        panel.get_by_label("Family phone (WhatsApp)").fill("0300-0000105")
        shot(page, "05b-admin-add-fund-panel")
        panel.get_by_role("button", name="Add fund").click()
        expect(page.get_by_role("dialog")).to_have_count(0)
        check(page.get_by_role("link", name="Shamim Haider Library Fund").is_visible(), "admin: new fund appears in list")
        page.get_by_role("link", name="Shamim Haider Library Fund").click()
        page.wait_for_load_state("networkidle")
        shot(page, "05c-admin-fund-detail-new")
        page.goto(BASE + "/admin/funds/1")
        page.wait_for_load_state("networkidle")
        shot(page, "05d-admin-fund-detail-1")
        new_fund_id = [f for f in api(page, "/funds")["body"] if f["name"] == "Shamim Haider Library Fund"][0]["id"]

        page.get_by_role("navigation").get_by_role("link", name="Scholars", exact=True).click()
        page.wait_for_load_state("networkidle")
        shot(page, "06-admin-scholars-desktop")
        page.get_by_role("button", name="Add a scholar").click()
        panel = page.get_by_role("dialog")
        panel.get_by_label("First name", exact=True).fill("Rubab")
        panel.get_by_label("Last name", exact=True).fill("Zafar")
        panel.locator("select").nth(0).select_option("Grade 4")
        panel.locator("select").nth(1).select_option(str(new_fund_id))
        panel.locator("select").nth(2).select_option(label="Farah Naveed")
        panel.get_by_label("Show their first name on the public page").check()
        shot(page, "06b-admin-add-scholar-panel")
        panel.get_by_role("button", name="Add scholar").click()
        expect(page.get_by_role("dialog")).to_have_count(0)
        check("Rubab Zafar" in page.inner_text("main"), "admin: new scholar appears")

        page.get_by_role("navigation").get_by_role("link", name="People and invites", exact=True).click()
        page.wait_for_load_state("networkidle")
        expect(page.locator("tr").filter(has_text="TEACH-2027")).to_contain_text("Used by")
        check(True, "people: seeded codes listed as used")
        page.locator("label.inline-field", has_text="Joining as").locator("select").select_option("sponsor")
        page.get_by_role("button", name="Create invite code").click()
        check(page.locator(".toast-error").is_visible(), "invite: sponsor without fund refused")
        page.locator("label.inline-field", has_text="For fund").locator("select").select_option(str(new_fund_id))
        page.get_by_role("button", name="Create invite code").click()
        expect(page.locator(".toast-ok").filter(has_text="Invite FAMILY-")).to_be_visible()
        check(True, "invite: FAMILY- code created")
        shot(page, "07-admin-people-desktop")

        page.get_by_role("navigation").get_by_role("link", name="Terms", exact=True).click()
        page.wait_for_load_state("networkidle")
        shot(page, "08-admin-terms-desktop")

        page.get_by_role("navigation").get_by_role("link", name="Term reports", exact=True).click()
        page.wait_for_load_state("networkidle")
        shot(page, "09-admin-reports-desktop")
        page.goto(BASE + "/admin/reports/1/3")
        page.wait_for_load_state("networkidle")
        shot(page, "10-admin-report-preview-desktop")
        with page.expect_download() as d:
            page.get_by_role("button", name="Download PDF").click()
        dl = d.value
        pdf_path = DL / dl.suggested_filename
        dl.save_as(pdf_path)
        check(pdf_path.read_bytes()[:4] == b"%PDF", f"admin: PDF downloads ({dl.suggested_filename})")
        check(dl.suggested_filename != "term-report.pdf", "admin: PDF filename is fund/term slug")
        if page.get_by_role("button", name="Generate private link").count():
            page.get_by_role("button", name="Generate private link").click()
            expect(page.get_by_role("button", name="Copy private link")).to_be_visible()
        page.get_by_role("button", name="Send to family by WhatsApp").click()
        expect(page.locator(".toast").filter(has_text="Demo: not actually sent")).to_be_visible()
        check(True, "admin: send shows 'Demo: not actually sent' toast")
        page.get_by_role("button", name="Copy private link").click()
        share_url = page.evaluate("navigator.clipboard.readText()")
        check("/r/" in share_url, f"admin: copied private link {share_url}")

        page.get_by_role("navigation").get_by_role("link", name="Outbox", exact=True).click()
        page.wait_for_load_state("networkidle")
        first = page.locator(".outbox-row").first.inner_text()
        check("Rahat Ara" in first and "Autumn 2026" in first and "Demo: not actually sent" in first, "outbox: newest is today's simulated send")
        shot(page, "11-admin-outbox-desktop")

        page.get_by_role("navigation").get_by_role("link", name="Term reports", exact=True).click()
        page.wait_for_load_state("networkidle")
        row = page.locator(".rr").filter(has_text="Mian Nazir")
        row.get_by_role("button", name="Send by email").click()
        expect(page.locator(".toast").filter(has_text="Demo: not actually sent")).to_be_visible()
        expect(row).to_contain_text("Last sent by email")
        check(True, "reports list: send by email recorded on the row")
        shot(page, "09b-admin-reports-after-send")

        page.get_by_role("navigation").get_by_role("link", name="Overview", exact=True).click()
        page.wait_for_load_state("networkidle")
        shot(page, "04b-admin-home-after-send")

        page.get_by_role("navigation").get_by_role("link", name="Annual report export", exact=True).click()
        page.wait_for_load_state("networkidle")
        shot(page, "12-admin-export-desktop")
        with page.expect_download() as d:
            page.get_by_role("button", name="Download CSV").click()
        dl = d.value
        csv_path = DL / dl.suggested_filename
        dl.save_as(csv_path)
        rows = list(csv.DictReader(io.StringIO(csv_path.read_text(encoding="utf-8-sig"))))
        check(list(rows[0].keys()) == ["fund", "family", "term", "scholar", "class", "attendance_pct", "grade_band", "achievement"], "CSV: header columns")
        names = {r["scholar"] for r in rows}
        check("Name withheld" in names and not any("Shah" in n or "Mahnoor" in n for n in names), "CSV: non-consenting names withheld")
        check(any(n.endswith(".") and len(n.split()) == 2 for n in names), "CSV: consenting names as 'First L.'")
        print(f"      CSV {dl.suggested_filename}: {len(rows)} rows")
        ctx.close()

        # public shows new scholar
        ctx, page = new_page(browser, DESKTOP, "public-after")
        page.goto(BASE + "/")
        page.wait_for_load_state("networkidle")
        t = page.inner_text("main")
        check("Shamim Haider Library Fund" in t and "Rubab" in t and "Zafar" not in t, "public: new fund + consenting scholar first name only")
        ctx.close()

        # ---------- 5. teacher on phone ----------
        ctx, page = new_page(browser, PHONE, "teacher-phone", expected_4xx=("/api/progress", "/api/funds"))
        demo_login(page, "Teacher", "/teacher")
        no_hscroll(page, "teacher home phone")
        shot(page, "13-teacher-home-phone")
        pend_before = page.locator(".status-pending").count()
        check(pend_before >= 3, f"teacher: has pending scholars ({pend_before})")
        first_row = page.locator(".roster-row").first
        check("To fill in" in first_row.inner_text(), "teacher: pending listed first")
        first_row.click()
        page.wait_for_url("**/teacher/entry/**")
        page.wait_for_load_state("networkidle")
        no_hscroll(page, "teacher entry phone")
        shot(page, "14-teacher-entry-phone")
        page.locator("#f-attendance_pct").fill("140")
        page.get_by_role("button", name="Save progress").click()
        err = page.locator(".field-error")
        check(err.count() >= 1 and "0 to 100" in err.first.inner_text(), "teacher: attendance 140 rejected with message")
        check("Pick a grade band" in page.inner_text("form"), "teacher: missing grade band flagged")
        shot(page, "14b-teacher-entry-errors-phone")
        # buttons >= 44px
        h = page.get_by_role("button", name="Save progress").bounding_box()["height"]
        check(h >= 44, f"teacher: save button tall enough ({h}px)")
        seg = page.locator(".seg").first.bounding_box()
        check(seg["height"] >= 44, f"teacher: grade buttons tall enough ({seg['height']}px)")
        page.locator("#f-attendance_pct").fill("88")
        page.locator(".seg").nth(1).click()
        page.locator("#f-achievement").fill("Read her first full English storybook aloud to the class.")
        page.locator("#f-note").fill("More confident after the winter break.")
        page.get_by_role("button", name="Save progress").click()
        page.wait_for_url("**/teacher")
        expect(page.locator(".saved-banner")).to_be_visible()
        check(page.get_by_role("link", name="Next:").count() == 1 or "Next:" in page.inner_text(".saved-banner"), "teacher: next pending scholar offered")
        page.wait_for_load_state("networkidle")
        shot(page, "15-teacher-saved-phone")
        check(page.locator(".status-pending").count() == pend_before - 1, "teacher: pending count dropped by one")
        # role guard
        page.goto(BASE + "/admin")
        page.wait_for_url("**/teacher")
        check(page.url.endswith("/teacher"), "guard: teacher visiting /admin is sent to /teacher")
        page.goto(BASE + "/sponsor")
        page.wait_for_url("**/teacher")
        check(page.url.endswith("/teacher"), "guard: teacher visiting /sponsor is sent to /teacher")
        # API ownership: Bilal (id 2) belongs to another teacher? try past term
        r = api(page, "/progress", "PUT", {"scholar_id": 1, "term_id": 1, "attendance_pct": 90, "grade_band": "A", "achievement": "x"})
        check(r["status"] == 403, f"API: teacher writing past term refused ({r['status']})")
        r = api(page, "/funds")
        check(r["status"] == 403, f"API: teacher cannot list funds ({r['status']})")
        # menu + sign out on phone
        page.get_by_role("button", name="Menu").click()
        shot(page, "16-teacher-menu-open-phone")
        page.get_by_role("button", name="Sign out").click()
        page.wait_for_url("**/login")
        page.goto(BASE + "/teacher")
        page.wait_for_url("**/login")
        check(page.url.endswith("/login"), "logout: protected page sends back to login")
        ctx.close()

        # ---------- 6. sponsor ----------
        ctx, page = new_page(browser, DESKTOP, "sponsor", expected_4xx=("/reports/2/3",))
        demo_login(page, "Donor family", "/sponsor")
        shot(page, "17-sponsor-home-desktop")
        t = page.inner_text("main")
        check("Rahat Ara Memorial Fund" in t, "sponsor: sees own fund")
        check("88%" in t or "Ayesha" in t, "sponsor: sees today's new entry / scholars")
        check(page.locator("svg.trend").count() == 1 and page.locator("svg.trend circle").count() >= 3, "sponsor: trend chart with 3 terms")
        check("Mahnoor" not in t, "sponsor: no-report-consent scholar not named")
        check("not named at the family" in t, "sponsor: hidden scholar note shown")
        r = api(page, "/funds")
        check(r["status"] == 200 and len(r["body"]) == 1 and r["body"][0]["id"] == 1, "API: sponsor lists only own fund")
        r = api(page, "/reports/2/3")
        check(r["status"] == 403, f"API: sponsor blocked from fund 2 report ({r['status']})")
        r = api(page, "/reports/2/3/pdf")
        check(r["status"] == 403, f"API: sponsor blocked from fund 2 PDF ({r['status']})")
        page.locator("label.inline-field", has_text="Term").locator("select").select_option(label="Spring 2026")
        page.wait_for_load_state("networkidle")
        check("Spring 2026" in page.inner_text("main"), "sponsor: term picker switches to Spring 2026")
        shot(page, "17b-sponsor-spring-desktop")
        page.locator("label.inline-field", has_text="Term").locator("select").select_option(label="Autumn 2026 (current)")
        page.wait_for_load_state("networkidle")
        with page.expect_download() as d:
            page.get_by_role("button", name="Download PDF").click()
        sp = DL / ("sponsor-" + d.value.suggested_filename)
        d.value.save_as(sp)
        check(sp.read_bytes()[:4] == b"%PDF", "sponsor: PDF downloads")
        check(page.get_by_role("button", name="Copy private link").count() == 1, "sponsor: copy private link available")
        page.goto(BASE + "/teacher")
        page.wait_for_url("**/sponsor")
        check(True, "guard: sponsor visiting /teacher is sent to /sponsor")
        ctx.close()

        ctx, page = new_page(browser, PHONE, "sponsor-phone")
        demo_login(page, "Donor family", "/sponsor")
        no_hscroll(page, "sponsor phone")
        shot(page, "17c-sponsor-home-phone")
        ctx.close()

        # ---------- 7. share link logged out ----------
        for vp, sfx in ((DESKTOP, "desktop"), (PHONE, "phone")):
            ctx, page = new_page(browser, vp, f"share-{sfx}")
            page.goto(share_url)
            page.wait_for_load_state("networkidle")
            t = page.inner_text("body")
            check("Rahat Ara Memorial Fund" in t and "Autumn 2026" in t, f"share {sfx}: opens logged out")
            check(page.locator(".side").count() == 0, f"share {sfx}: no app nav")
            check("family1@demo.pk" not in t and "0300-0000101" not in t, f"share {sfx}: no contact details leak")
            no_hscroll(page, f"share {sfx}")
            shot(page, f"18-share-{sfx}")
            if sfx == "desktop":
                href = page.get_by_role("link", name="Download PDF").get_attribute("href")
                r = page.request.get(BASE + href)
                check(r.status == 200 and r.body()[:4] == b"%PDF", "share: PDF link works logged out")
                (DL / "share.pdf").write_bytes(r.body())
            ctx.close()
        ctx, page = new_page(browser, DESKTOP, "share-bad", expected_4xx=("/share/",))
        page.goto(BASE + "/r/not-a-real-token")
        page.wait_for_load_state("networkidle")
        check("does not open a report" in page.inner_text("body"), "share: bad token shows friendly page")
        ctx.close()

        # logged-out guard
        ctx, page = new_page(browser, DESKTOP, "guest")
        page.goto(BASE + "/admin/funds")
        page.wait_for_url("**/login")
        check(True, "guard: guest visiting /admin/funds sent to login")
        page.goto(BASE + "/nope")
        check("Page not found" in page.inner_text("body"), "404 page shown")
        ctx.close()

        # ---------- 8. screenshot gallery: every admin screen on phone ----------
        ctx, page = new_page(browser, PHONE, "admin-phone")
        demo_login(page, "School office", "/admin")
        for path, name in (("/admin", "04"), ("/admin/reports", "09"), ("/admin/reports/1/3", "10"), ("/admin/funds", "05"),
                           ("/admin/funds/1", "05d"), ("/admin/scholars", "06"), ("/admin/people", "07"),
                           ("/admin/terms", "08"), ("/admin/outbox", "11"), ("/admin/export", "12")):
            page.goto(BASE + path)
            page.wait_for_load_state("networkidle")
            no_hscroll(page, f"admin phone {path}")
            shot(page, f"{name}-admin{path.replace('/', '-')}-phone")
        page.goto(BASE + "/admin/scholars")
        page.wait_for_load_state("networkidle")
        page.get_by_role("button", name="Edit Ayesha Khan").click()
        shot(page, "06c-admin-edit-scholar-phone")
        ctx.close()

        browser.close()

    print(f"\n{len(passes)} passed, {len(issues)} issues")
    for i in issues:
        print(" -", i)
    (ROOT / "tests" / "e2e" / "last_run.json").write_text(json.dumps({"passes": passes, "issues": issues}, indent=1))
    return 1 if issues else 0


if __name__ == "__main__":
    sys.exit(run())
