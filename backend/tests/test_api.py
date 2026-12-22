import re
import socket
import struct
import zlib

ADMIN, TEACHER, TEACHER2, SPONSOR, SPONSOR2 = (
    "admin@demo.pk", "teacher@demo.pk", "teacher2@demo.pk", "sponsor@demo.pk", "sponsor2@demo.pk")


def tiny_png():
    raw = b"\x00\x1e\x7a\x6c" * 1
    chunk = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


def my_scholars(client, auth, email):
    return client.get("/api/teacher/roster", headers=auth(email)).json()["scholars"]


# ---- auth ----

def test_health(client):
    assert client.get("/api/health").json() == {"ok": True}


def test_login_each_role(client, auth):
    for email, role in [(ADMIN, "admin"), (TEACHER, "teacher"), (SPONSOR, "sponsor")]:
        me = client.get("/api/me", headers=auth(email)).json()
        assert me["role"] == role and me["email"] == email
    assert client.get("/api/me", headers=auth(SPONSOR)).json()["fund_id"] == 1


def test_login_wrong_password_and_no_token(client):
    r = client.post("/api/auth/login", json={"email": "ADMIN@demo.pk", "password": "nope12345"})
    assert r.status_code == 401 and r.json()["detail"] == "Email or password is wrong."
    assert client.get("/api/me").status_code == 401
    assert client.get("/api/me", headers={"Authorization": "Bearer junk"}).status_code == 401


def test_signup_with_both_seed_codes_and_reuse_refused(client):
    info = client.get("/api/auth/invite/family-2027").json()
    assert info["role"] == "sponsor" and info["fund_name"] == "Rahat Ara Memorial Fund"

    r = client.post("/api/auth/signup", json={"code": "TEACH-2027", "name": "New Teacher",
                                              "email": "New.Teacher@demo.pk", "password": "longenough"})
    assert r.status_code == 200, r.text
    assert r.json()["user"]["role"] == "teacher" and r.json()["user"]["email"] == "new.teacher@demo.pk"

    r = client.post("/api/auth/signup", json={"code": "FAMILY-2027", "name": "Second Qureshi",
                                              "email": "q2@demo.pk", "password": "longenough", "phone": "0300-0000099"})
    assert r.status_code == 200
    assert r.json()["user"]["role"] == "sponsor" and r.json()["user"]["fund_id"] == 1

    again = client.post("/api/auth/signup", json={"code": "TEACH-2027", "name": "X", "email": "x@demo.pk",
                                                  "password": "longenough"})
    assert again.status_code == 400 and "already been used" in again.json()["detail"]
    assert client.get("/api/auth/invite/TEACH-2027").status_code == 404
    assert client.post("/api/auth/signup", json={"code": "NOPE-0000", "name": "X", "email": "y@demo.pk",
                                                 "password": "longenough"}).status_code == 400


def test_signup_validation(client, auth):
    code = client.post("/api/invites", json={"role": "teacher"}, headers=auth(ADMIN)).json()["code"]
    assert re.fullmatch(r"TEACH-[A-Z0-9]{4}", code)
    short = client.post("/api/auth/signup", json={"code": code, "name": "A", "email": "a@demo.pk", "password": "short"})
    assert short.status_code == 422
    taken = client.post("/api/auth/signup", json={"code": code, "name": "A", "email": "admin@demo.pk",
                                                  "password": "longenough"})
    assert taken.status_code == 409
    assert client.post("/api/invites", json={"role": "sponsor"}, headers=auth(ADMIN)).status_code == 400


def test_archived_user_is_locked_out(client, auth):
    h = auth(ADMIN)
    r = client.post("/api/auth/signup", json={"code": client.post("/api/invites", json={"role": "teacher"}, headers=h).json()["code"],
                                              "name": "Leaver", "email": "leaver@demo.pk", "password": "longenough"})
    token, uid = r.json()["token"], r.json()["user"]["id"]
    assert client.patch(f"/api/users/{uid}", json={"is_active": False}, headers=h).json()["is_active"] is False
    assert client.get("/api/me", headers={"Authorization": f"Bearer {token}"}).status_code == 401
    me_id = client.get("/api/me", headers=h).json()["id"]
    assert client.patch(f"/api/users/{me_id}", json={"is_active": False}, headers=h).status_code == 400


# ---- role and ownership ----

def test_teacher_cannot_use_admin_routes(client, auth):
    h = auth(TEACHER)
    for path in ["/api/users", "/api/invites", "/api/outbox", "/api/admin/stats", "/api/reports",
                 "/api/export/csv", "/api/funds", "/api/reports/1/3"]:
        assert client.get(path, headers=h).status_code == 403, path
    assert client.post("/api/funds", json={"name": "X", "family_name": "Y"}, headers=h).status_code == 403
    assert client.post("/api/terms/1/make-current", headers=h).status_code == 403
    assert client.get("/api/terms", headers=h).status_code == 200


def test_sponsor_sees_only_own_fund(client, auth):
    h = auth(SPONSOR)
    assert [f["id"] for f in client.get("/api/funds", headers=h).json()] == [1]
    assert client.get("/api/funds/1", headers=h).status_code == 200
    assert client.get("/api/funds/2", headers=h).status_code == 403
    assert client.get("/api/reports/2/3", headers=h).status_code == 403
    assert client.get("/api/reports/2/3/pdf", headers=h).status_code == 403
    assert client.get("/api/reports/1/3", headers=h).status_code == 200
    assert client.get("/api/scholars", headers=h).status_code == 403
    assert client.get("/api/progress", headers=h).status_code == 403


def test_teacher_sees_only_own_scholars(client, auth):
    h = auth(TEACHER)
    me = client.get("/api/me", headers=h).json()["id"]
    assert all(s["teacher_id"] == me for s in client.get("/api/scholars?teacher_id=3", headers=h).json())
    assert all(e["teacher_id"] == me for e in client.get("/api/progress?term_id=1", headers=h).json())


# ---- progress ----

def test_teacher_fills_pending_scholar(client, auth):
    h = auth(TEACHER)
    rows = my_scholars(client, auth, TEACHER)
    pending = [r for r in rows if r["entry"] is None]
    assert len(pending) >= 3 and rows[0]["entry"] is None  # pending first
    term = client.get("/api/teacher/roster", headers=h).json()["term"]
    sid = pending[0]["scholar"]["id"]
    body = {"scholar_id": sid, "term_id": term["id"], "attendance_pct": 93, "grade_band": "B",
            "achievement": "  Read twelve library books this term.  ", "note": "Steady and cheerful."}
    r = client.put("/api/progress", json=body, headers=h)
    assert r.status_code == 200, r.text
    assert r.json()["achievement"] == "Read twelve library books this term."
    # upsert: second save updates the same row
    r2 = client.put("/api/progress", json={**body, "attendance_pct": 95}, headers=h)
    assert r2.json()["id"] == r.json()["id"] and r2.json()["attendance_pct"] == 95
    after = [x for x in my_scholars(client, auth, TEACHER) if x["entry"] is None]
    assert len(after) == len(pending) - 1


def test_progress_validation(client, auth):
    h = auth(TEACHER)
    sid = my_scholars(client, auth, TEACHER)[0]["scholar"]["id"]
    base = {"scholar_id": sid, "term_id": 3, "attendance_pct": 90, "grade_band": "A", "achievement": "Good work."}
    assert client.put("/api/progress", json={**base, "attendance_pct": 101}, headers=h).status_code == 422
    assert client.put("/api/progress", json={**base, "grade_band": "F"}, headers=h).status_code == 422
    assert client.put("/api/progress", json={**base, "achievement": "x" * 141}, headers=h).status_code == 422
    assert client.put("/api/progress", json={**base, "achievement": "   "}, headers=h).status_code == 422
    assert client.put("/api/progress", json={**base, "note": "x" * 281}, headers=h).status_code == 422


def test_teacher_blocked_on_other_teachers_scholar_and_past_term(client, auth):
    h = auth(TEACHER)
    other = my_scholars(client, auth, TEACHER2)[0]["scholar"]["id"]
    mine = my_scholars(client, auth, TEACHER)[0]["scholar"]["id"]
    body = {"term_id": 3, "attendance_pct": 90, "grade_band": "A", "achievement": "Good work."}
    assert client.put("/api/progress", json={**body, "scholar_id": other}, headers=h).status_code == 403
    assert client.put("/api/progress", json={**body, "scholar_id": mine, "term_id": 1}, headers=h).status_code == 403
    # the school office may correct a past term
    assert client.put("/api/progress", json={**body, "scholar_id": mine, "term_id": 1}, headers=auth(ADMIN)).status_code == 200


def test_photo_upload_rules(client, auth):
    h = auth(TEACHER)
    rows = [r for r in my_scholars(client, auth, TEACHER) if r["entry"]]
    yes = next(r for r in rows if r["scholar"]["consent_photo"])
    no = next(r for r in rows if not r["scholar"]["consent_photo"])
    url = f"/api/progress/{yes['entry']['id']}/photo"

    assert client.post(url, files={"file": ("a.png", b"GIF89a....", "image/png")}, headers=h).status_code == 400
    big = b"\xff\xd8\xff" + b"0" * (2 * 1024 * 1024)
    assert client.post(url, files={"file": ("a.jpg", big, "image/jpeg")}, headers=h).status_code == 400
    assert client.post(f"/api/progress/{no['entry']['id']}/photo", files={"file": ("a.png", tiny_png(), "image/png")},
                       headers=h).status_code == 400
    assert client.post(url, files={"file": ("a.png", tiny_png(), "image/png")}, headers=auth(TEACHER2)).status_code == 403

    r = client.post(url, files={"file": ("a.png", tiny_png(), "image/png")}, headers=h)
    assert r.status_code == 200 and r.json()["has_photo"]
    photo = client.get(r.json()["photo_url"], headers=h)
    assert photo.status_code == 200 and photo.headers["content-type"] == "image/png"
    assert client.get(r.json()["photo_url"]).status_code == 401
    assert client.get(r.json()["photo_url"], headers=auth(TEACHER2)).status_code == 403
    assert client.delete(url, headers=h).json()["has_photo"] is False


# ---- reports, sharing, sending ----

def test_report_pdf(client, auth):
    for h in (auth(ADMIN), auth(SPONSOR)):
        r = client.get("/api/reports/1/2/pdf", headers=h)
        assert r.status_code == 200 and r.headers["content-type"] == "application/pdf"
        assert r.content.startswith(b"%PDF")
        assert len(re.findall(rb"/Type /Page\b(?!s)", r.content)) == 1  # one page
        assert 'filename="rahat-ara-memorial-fund-spring-2026.pdf"' in r.headers["content-disposition"]


def test_report_respects_consent_report(client, auth):
    data = client.get("/api/reports/1/2", headers=auth(ADMIN)).json()
    scholars = client.get("/api/scholars?fund_id=1", headers=auth(ADMIN)).json()
    hidden = [s for s in scholars if not s["consent_report"]]
    assert hidden and data["hidden_count"] == len(hidden)
    assert {r["first_name"] for r in data["scholars"]}.isdisjoint({s["first_name"] for s in hidden})
    assert data["summary"]["scholars"] == len(scholars)  # still counted
    assert [t["term_name"] for t in data["trend"]] == ["Autumn 2025", "Spring 2026"]


def test_generate_and_share_link(client, auth):
    h = auth(ADMIN)
    gen = client.post("/api/reports/2/3/generate", json={}, headers=h).json()
    assert gen["share_url"] == f"http://localhost:5174/r/{gen['token']}"
    again = client.post("/api/reports/2/3/generate", headers=h).json()
    assert again["token"] == gen["token"]  # regenerating keeps the token

    shared = client.get(f"/api/share/{gen['token']}")  # logged out
    assert shared.status_code == 200
    body = shared.json()
    assert body["fund"]["id"] == 2 and body["term"]["id"] == 3
    assert "token" not in body["report"] and "contact_email" not in body["fund"]
    pdf = client.get(f"/api/share/{gen['token']}/pdf")
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")
    assert client.get("/api/share/not-a-real-token").status_code == 404


def test_send_is_simulated(client, auth, monkeypatch):
    def no_network(*a, **k):
        raise AssertionError("send must not open a network connection")
    monkeypatch.setattr(socket.socket, "connect", no_network)
    monkeypatch.setattr(socket, "create_connection", no_network)

    h = auth(ADMIN)
    r = client.post("/api/reports/3/3/send", json={"channel": "whatsapp"}, headers=h)
    assert r.status_code == 200, r.text
    item = r.json()["outbox"]
    assert r.json()["demo"] is True and item["status"] == "simulated"
    assert item["recipient"] == "0300-0000103" and item["channel"] == "whatsapp"
    assert item["message"].startswith("Assalam o Alaikum Siddiqui family, the Autumn 2026 report for the Bilqees")
    assert client.get("/api/outbox", headers=h).json()[0]["id"] == item["id"]
    row = next(x for x in client.get("/api/reports", headers=h).json() if x["fund_id"] == 3)
    assert row["report"] and row["last_sent"]["channel"] == "whatsapp"
    assert client.get("/api/admin/stats", headers=h).json()["reports_sent_this_term"] >= 1
    assert client.post("/api/reports/3/3/send", json={"channel": "fax"}, headers=h).status_code == 422


# ---- public and export ----

def test_public_page_hides_non_consented(client, auth):
    pub = client.get("/api/public").json()
    scholars = client.get("/api/scholars", headers=auth(ADMIN)).json()
    for f in pub["funds"]:
        allowed = sorted(s["first_name"] for s in scholars if s["fund_id"] == f["id"] and s["consent_public"] and s["is_active"])
        assert sorted(x["first_name"] for x in f["scholars"]) == allowed
        assert all(set(x) == {"first_name", "initials"} for x in f["scholars"])
        assert "contact_email" not in f
    assert pub["impact"]["scholars"] == sum(s["is_active"] for s in scholars)
    assert sum(len(f["scholars"]) for f in pub["funds"]) < pub["impact"]["scholars"]


def test_csv_export(client, auth):
    r = client.get("/api/export/csv?term_id=2", headers=auth(ADMIN))
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/csv")
    lines = r.text.strip().splitlines()
    assert lines[0] == "fund,family,term,scholar,class,attendance_pct,grade_band,achievement"
    assert len(lines) == 23 and all(",Spring 2026," in line for line in lines[1:])
    assert any(",Name withheld," in line for line in lines)
    assert not any("Khan" in line for line in lines)  # never a full last name
    assert len(client.get("/api/export/csv", headers=auth(ADMIN)).text.strip().splitlines()) > 23


# ---- admin management ----

def test_admin_fund_scholar_term_flow(client, auth):
    h = auth(ADMIN)
    fund = client.post("/api/funds", json={"name": "Test Fund", "family_name": "Test", "preferred_channel": "email"},
                       headers=h).json()
    assert fund["scholar_count"] == 0
    teacher = client.get("/api/users?role=teacher", headers=h).json()[0]["id"]
    s = client.post("/api/scholars", json={"fund_id": fund["id"], "teacher_id": teacher, "first_name": "Test",
                                           "last_name": "Pupil", "class_name": "Grade 5"}, headers=h)
    assert s.status_code == 200 and s.json()["consent_public"] is False
    assert client.post("/api/scholars", json={"fund_id": 999, "first_name": "A", "last_name": "B"},
                       headers=h).status_code == 400
    assert client.patch(f"/api/scholars/{s.json()['id']}", json={"is_active": False}, headers=h).json()["is_active"] is False
    assert client.patch(f"/api/funds/{fund['id']}", json={"is_active": False}, headers=h).json()["is_active"] is False
    assert fund["id"] not in [f["id"] for f in client.get("/api/public").json()["funds"]]
    assert client.patch("/api/funds/999", json={"name": "X"}, headers=h).status_code == 404

    t = client.post("/api/terms", json={"name": "Spring 2027", "start_date": "2027-01-04", "end_date": "2027-05-28"},
                    headers=h).json()
    assert client.post("/api/terms", json={"name": "Bad", "start_date": "2027-05-01", "end_date": "2027-01-01"},
                       headers=h).status_code == 400
    assert client.get("/api/terms", headers=h).json()[0]["id"] == t["id"]  # newest first
    client.post(f"/api/terms/{t['id']}/make-current", headers=h)
    assert [x["id"] for x in client.get("/api/terms", headers=h).json() if x["is_current"]] == [t["id"]]
    client.post("/api/terms/3/make-current", headers=h)  # restore for other tests


def test_invite_delete_rules(client, auth):
    h = auth(ADMIN)
    inv = client.post("/api/invites", json={"role": "sponsor", "fund_id": 2}, headers=h).json()
    assert inv["code"].startswith("FAMILY-") and inv["fund_name"] == "Mian Nazir Ahmed Scholarship"
    assert client.delete(f"/api/invites/{inv['id']}", headers=h).status_code == 204
    used = next(i for i in client.get("/api/invites", headers=h).json() if i["code"] == "TEACH-2027")
    assert used["used_by_name"] == "New Teacher"
    assert client.delete(f"/api/invites/{used['id']}", headers=h).status_code == 400
