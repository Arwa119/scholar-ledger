"""Fund term reports, simulated sending, share links, public page, CSV export and admin stats."""
import csv
import io
import re
import secrets

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response

from ..auth import check_fund, require
from ..db import PUBLIC_BASE, TRUST_NAME, get_db, iso, now
from ..models import Fund, Outbox, ProgressEntry, Report, Scholar, Term, User, current_term, get_or_404
from ..pdf import build_pdf
from ..schemas import SendIn, fund_out, term_out

router = APIRouter()
admin = require("admin")


def initials(first, last):
    return (first[:1] + last[:1]).upper()


def _avg(values):
    return round(sum(values) / len(values)) if values else None


def _fund_entries(db, fund_id, term_id):
    return db.query(ProgressEntry).join(Scholar).filter(Scholar.fund_id == fund_id, ProgressEntry.term_id == term_id).all()


def report_links(r: Report):
    return {"token": r.token, "share_url": f"{PUBLIC_BASE}/r/{r.token}",
            "pdf_url": f"/api/reports/{r.fund_id}/{r.term_id}/pdf", "generated_at": iso(r.generated_at)}


def build_report(db, fund: Fund, term: Term, share=False):
    """ReportData from SPEC.md. Scholars without consent_report are counted but never named."""
    rep = db.query(Report).filter_by(fund_id=fund.id, term_id=term.id).first()
    entries = _fund_entries(db, fund.id, term.id)
    by_scholar = {e.scholar_id: e for e in entries}
    active = [s for s in fund.scholars if s.is_active]
    named = sorted([s for s in active if s.consent_report], key=lambda s: (s.id not in by_scholar, s.first_name))
    bands = {b: 0 for b in "ABCDE"}
    for e in entries:
        bands[e.grade_band] += 1
    rows = []
    for s in named:
        e = by_scholar.get(s.id)
        photo = None
        if e and e.photo_path and s.consent_photo:
            photo = f"/api/photos/{e.id}" + (f"?share={rep.token}" if rep else "")
        rows.append({"first_name": s.first_name, "last_initial": s.last_name[:1].upper(),
                     "initials": initials(s.first_name, s.last_name), "class_name": s.class_name,
                     "attendance_pct": e.attendance_pct if e else None, "grade_band": e.grade_band if e else None,
                     "achievement": e.achievement if e else None, "note": (e.note or None) if e else None,
                     "photo_url": photo, "photo_path": e.photo_path if photo else None})
    trend = []
    for t in db.query(Term).filter(Term.start_date <= term.start_date).order_by(Term.start_date):
        te = entries if t.id == term.id else _fund_entries(db, fund.id, t.id)
        trend.append({"term_id": t.id, "term_name": t.name, "avg_attendance": _avg([e.attendance_pct for e in te]),
                      "entries": len(te)})
    if rep and share:
        report = {"pdf_url": f"/api/share/{rep.token}/pdf", "generated_at": iso(rep.generated_at)}
    else:
        report = report_links(rep) if rep else None
    fund_data = fund_out(fund)
    if share:  # family view: no office contact fields
        for k in ("contact_email", "contact_phone", "preferred_channel"):
            fund_data.pop(k)
    return {"trust_name": TRUST_NAME, "fund": fund_data, "term": term_out(term),
            "summary": {"scholars": len(active), "entries": len(entries),
                        "avg_attendance": _avg([e.attendance_pct for e in entries]),
                        "grade_bands": bands, "achievements": sum(bool(e.achievement) for e in entries)},
            "trend": trend, "scholars": rows,
            "pending": sum(1 for s in named if s.id not in by_scholar),
            "hidden_count": len(active) - len(named), "report": report,
            "share_url": f"{PUBLIC_BASE}/r/{rep.token}" if rep else None}


def _json(data):
    """Drop internal keys before returning ReportData as JSON."""
    data = dict(data, scholars=[{k: v for k, v in r.items() if k != "photo_path"} for r in data["scholars"]])
    data.pop("share_url")
    return data


def slug(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def _pdf_response(data):
    return Response(build_pdf(data), media_type="application/pdf", headers={
        "Content-Disposition": f'attachment; filename="{slug(data["fund"]["name"])}-{slug(data["term"]["name"])}.pdf"'})


def _fund_term(db, fund_id, term_id):
    return get_or_404(db, Fund, fund_id, "That fund"), get_or_404(db, Term, term_id, "That term")


def outbox_out(o: Outbox):
    return {"id": o.id, "fund_name": o.report.fund.name, "term_name": o.report.term.name, "channel": o.channel,
            "recipient": o.recipient, "message": o.message, "sent_at": iso(o.sent_at),
            "sent_by_name": o.sender.name if o.sender else None, "status": "simulated"}


# ---- admin reports ----

@router.get("/reports")
def list_reports(term_id: int | None = None, _=Depends(admin), db=Depends(get_db)):
    term = get_or_404(db, Term, term_id, "That term") if term_id else current_term(db)
    out = []
    for f in db.query(Fund).filter(Fund.is_active.is_(True)).order_by(Fund.id):
        rep = db.query(Report).filter_by(fund_id=f.id, term_id=term.id).first()
        last = rep and db.query(Outbox).filter_by(report_id=rep.id).order_by(Outbox.sent_at.desc()).first()
        out.append({"fund_id": f.id, "fund_name": f.name,
                    "entries_done": sum(e.scholar.is_active for e in _fund_entries(db, f.id, term.id)),
                    "scholars": sum(s.is_active for s in f.scholars),
                    "report": {"token": rep.token, "generated_at": iso(rep.generated_at)} if rep else None,
                    "last_sent": {"channel": last.channel, "sent_at": iso(last.sent_at)} if last else None})
    return out


@router.get("/reports/{fund_id}/{term_id}")
def preview_report(fund_id: int, term_id: int, user=Depends(require("admin", "sponsor")), db=Depends(get_db)):
    check_fund(user, fund_id)
    return _json(build_report(db, *_fund_term(db, fund_id, term_id)))


def _generate(db, fund, term, user):
    rep = db.query(Report).filter_by(fund_id=fund.id, term_id=term.id).first()
    if not rep:
        rep = Report(fund_id=fund.id, term_id=term.id, token=secrets.token_urlsafe(16))
        db.add(rep)
    rep.generated_at, rep.generated_by = now(), user.id
    db.commit()
    return rep


@router.post("/reports/{fund_id}/{term_id}/generate")
def generate_report(fund_id: int, term_id: int, user=Depends(admin), db=Depends(get_db)):
    rep = _generate(db, *_fund_term(db, fund_id, term_id), user)
    links = report_links(rep)
    links.pop("token")
    return {"token": rep.token, **links}


@router.get("/reports/{fund_id}/{term_id}/pdf")
def report_pdf(fund_id: int, term_id: int, user=Depends(require("admin", "sponsor")), db=Depends(get_db)):
    check_fund(user, fund_id)
    return _pdf_response(build_report(db, *_fund_term(db, fund_id, term_id)))


@router.post("/reports/{fund_id}/{term_id}/send")
def send_report(fund_id: int, term_id: int, body: SendIn, user=Depends(admin), db=Depends(get_db)):
    """Demo: records the message in the outbox. Never contacts any email or WhatsApp service."""
    fund, term = _fund_term(db, fund_id, term_id)
    recipient = fund.contact_email if body.channel == "email" else fund.contact_phone
    if not recipient:
        what = "email address" if body.channel == "email" else "WhatsApp number"
        raise HTTPException(400, f"This fund has no {what} yet. Add one on the fund page first.")
    rep = db.query(Report).filter_by(fund_id=fund.id, term_id=term.id).first() or _generate(db, fund, term, user)
    msg = (f"Assalam o Alaikum {fund.family_name} family, the {term.name} report for the {fund.name} is ready: "
           f"{PUBLIC_BASE}/r/{rep.token}. With thanks, {TRUST_NAME}.")
    item = Outbox(report_id=rep.id, channel=body.channel, recipient=recipient, message=msg, sent_by=user.id)
    db.add(item)
    db.commit()
    return {"outbox": outbox_out(item), "demo": True}


@router.get("/outbox")
def outbox(_=Depends(admin), db=Depends(get_db)):
    return [outbox_out(o) for o in db.query(Outbox).order_by(Outbox.sent_at.desc(), Outbox.id.desc())]


# ---- public ----

def _shared(db, token):
    rep = db.query(Report).filter_by(token=token).first()
    if not rep:
        raise HTTPException(404, "This report link is not valid. Ask the school office for a new one.")
    return build_report(db, rep.fund, rep.term, share=True)


@router.get("/share/{token}")
def share(token: str, db=Depends(get_db)):
    return _json(_shared(db, token))


@router.get("/share/{token}/pdf")
def share_pdf(token: str, db=Depends(get_db)):
    return _pdf_response(_shared(db, token))


def _latest_avg(entries_by_term, terms):
    """Average attendance for the most recent term that has any entries."""
    for t in terms:
        if entries_by_term.get(t.id):
            return _avg([e.attendance_pct for e in entries_by_term[t.id]])
    return None


@router.get("/public")
def public(db=Depends(get_db)):
    terms = db.query(Term).order_by(Term.start_date.desc()).all()
    active_entries = [e for e in db.query(ProgressEntry).join(Scholar).filter(Scholar.is_active.is_(True))
                      if e.scholar.fund.is_active]
    funds = []
    for f in db.query(Fund).filter(Fund.is_active.is_(True)).order_by(Fund.id):
        by_term = {}
        for e in active_entries:
            if e.scholar.fund_id == f.id:
                by_term.setdefault(e.term_id, []).append(e)
        funds.append({"id": f.id, "name": f.name, "family_name": f.family_name, "description": f.description,
                      "criteria": f.criteria, "established_year": f.established_year,
                      "scholar_count": sum(s.is_active for s in f.scholars),
                      "avg_attendance_latest": _latest_avg(by_term, terms),
                      "scholars": [{"first_name": s.first_name, "initials": initials(s.first_name, s.last_name)}
                                   for s in sorted(f.scholars, key=lambda s: s.first_name)
                                   if s.is_active and s.consent_public]})
    all_by_term = {}
    for e in active_entries:
        all_by_term.setdefault(e.term_id, []).append(e)
    return {"trust_name": TRUST_NAME, "funds": funds, "impact": {
        "funds": len(funds), "scholars": sum(f["scholar_count"] for f in funds),
        "terms_reported": db.query(Report.term_id).distinct().count(),
        "avg_attendance": _latest_avg(all_by_term, terms),
        "achievements": sum(bool(e.achievement) for e in active_entries)}}


# ---- export and stats ----

def _cell(v):
    # Spreadsheet formula injection guard for free text typed by staff.
    return "'" + v if isinstance(v, str) and v[:1] in ("=", "+", "-", "@") else v


@router.get("/export/csv")
def export_csv(term_id: int | None = None, _=Depends(admin), db=Depends(get_db)):
    q = db.query(ProgressEntry).join(Scholar).join(Term).join(Fund, Scholar.fund_id == Fund.id)
    name = "all-terms"
    if term_id is not None:
        name = slug(get_or_404(db, Term, term_id, "That term").name)
        q = q.filter(ProgressEntry.term_id == term_id)
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["fund", "family", "term", "scholar", "class", "attendance_pct", "grade_band", "achievement"])
    for e in q.order_by(Term.start_date, Fund.name, Scholar.first_name):
        s = e.scholar
        who = f"{s.first_name} {s.last_name[:1]}." if s.consent_public else "Name withheld"
        w.writerow([_cell(v) for v in (s.fund.name, s.fund.family_name, e.term.name, who, s.class_name,
                                         e.attendance_pct, e.grade_band, e.achievement)])
    return Response(buf.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="scholar-ledger-{name}.csv"'})


@router.get("/admin/stats")
def stats(_=Depends(admin), db=Depends(get_db)):
    term = current_term(db)
    scholars = db.query(Scholar).join(Fund).filter(Scholar.is_active.is_(True), Fund.is_active.is_(True)).all()
    done = {e.scholar_id for e in db.query(ProgressEntry).filter_by(term_id=term.id)}
    teachers = db.query(User).filter_by(role="teacher", is_active=True).order_by(User.name).all()
    pending = [{"teacher_id": t.id, "teacher_name": t.name,
                "pending": sum(1 for s in scholars if s.teacher_id == t.id and s.id not in done)} for t in teachers]
    sent = (db.query(Report.fund_id).join(Outbox, Outbox.report_id == Report.id)
            .filter(Report.term_id == term.id).distinct().count())
    recent = db.query(Outbox).order_by(Outbox.sent_at.desc(), Outbox.id.desc()).limit(5)
    return {"term": term_out(term), "funds": db.query(Fund).filter_by(is_active=True).count(),
            "scholars": len(scholars), "teachers": len(teachers),
            "sponsors": db.query(User).filter_by(role="sponsor", is_active=True).count(),
            "entries_done": sum(1 for s in scholars if s.id in done), "entries_expected": len(scholars),
            "pending_by_teacher": pending, "reports_sent_this_term": sent,
            "recent_outbox": [outbox_out(o) for o in recent]}
