"""Teacher roster, progress entries and photos."""
import uuid

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse

from ..auth import optional_user, require
from ..db import UPLOADS, get_db, now
from ..models import ProgressEntry, Report, Scholar, Term, User, current_term, get_or_404
from ..schemas import ProgressIn, entry_out, scholar_out, term_out

router = APIRouter()
staff = require("admin", "teacher")
MAX_PHOTO = 2 * 1024 * 1024


@router.get("/teacher/roster")
def roster(user=Depends(require("teacher")), db=Depends(get_db)):
    term = current_term(db)
    scholars = db.query(Scholar).filter(Scholar.teacher_id == user.id, Scholar.is_active.is_(True)).all()
    entries = {e.scholar_id: e for e in db.query(ProgressEntry).filter(
        ProgressEntry.term_id == term.id, ProgressEntry.scholar_id.in_([s.id for s in scholars]))}
    rows = [{"scholar": scholar_out(s), "entry": entry_out(entries[s.id]) if s.id in entries else None} for s in scholars]
    rows.sort(key=lambda r: (r["entry"] is not None, r["scholar"]["first_name"], r["scholar"]["last_name"]))
    return {"term": term_out(term), "scholars": rows}


@router.get("/progress")
def list_progress(term_id: int | None = None, fund_id: int | None = None, scholar_id: int | None = None,
                  user=Depends(staff), db=Depends(get_db)):
    term_id = term_id or current_term(db).id
    q = db.query(ProgressEntry).join(Scholar).filter(ProgressEntry.term_id == term_id)
    if user.role == "teacher":
        q = q.filter(Scholar.teacher_id == user.id)
    if fund_id is not None:
        q = q.filter(Scholar.fund_id == fund_id)
    if scholar_id is not None:
        q = q.filter(ProgressEntry.scholar_id == scholar_id)
    return [{**entry_out(e), "scholar_name": f"{e.scholar.first_name} {e.scholar.last_name}",
             "fund_name": e.scholar.fund.name} for e in q.order_by(Scholar.first_name)]


def _can_write(user: User, scholar: Scholar, term: Term):
    if user.role == "teacher":
        if scholar.teacher_id != user.id:
            raise HTTPException(403, "This scholar is not on your list.")
        if not term.is_current:
            raise HTTPException(403, "Past terms are closed. Only the school office can change them.")


@router.put("/progress")
def save_progress(body: ProgressIn, user=Depends(staff), db=Depends(get_db)):
    scholar = get_or_404(db, Scholar, body.scholar_id, "That scholar")
    term = get_or_404(db, Term, body.term_id, "That term")
    _can_write(user, scholar, term)
    if not scholar.is_active:
        raise HTTPException(400, "This scholar is archived.")
    e = db.query(ProgressEntry).filter_by(scholar_id=scholar.id, term_id=term.id).first()
    if not e:
        e = ProgressEntry(scholar_id=scholar.id, term_id=term.id)
        db.add(e)
    e.teacher_id = user.id if user.role == "teacher" else scholar.teacher_id
    e.attendance_pct, e.grade_band = body.attendance_pct, body.grade_band
    e.achievement, e.note, e.updated_at = body.achievement, body.note, now()
    db.commit()
    return entry_out(e)


def _writable_entry(db, entry_id, user):
    e = get_or_404(db, ProgressEntry, entry_id, "That progress entry")
    _can_write(user, e.scholar, e.term)
    return e


def _remove_file(e: ProgressEntry):
    if e.photo_path:
        (UPLOADS / e.photo_path).unlink(missing_ok=True)
        e.photo_path = None


@router.post("/progress/{entry_id}/photo")
async def upload_photo(entry_id: int, file: UploadFile = File(...), user=Depends(staff), db=Depends(get_db)):
    e = _writable_entry(db, entry_id, user)
    if not e.scholar.consent_photo:
        raise HTTPException(400, "This family has not agreed to photos, so none can be added.")
    data = await file.read(MAX_PHOTO + 1)
    if len(data) > MAX_PHOTO:
        raise HTTPException(400, "That photo is too large. Please use one under 2 MB.")
    if data.startswith(b"\xff\xd8\xff"):
        ext = "jpg"
    elif data.startswith(b"\x89PNG\r\n\x1a\n"):
        ext = "png"
    else:
        raise HTTPException(400, "Please choose a JPEG or PNG photo.")
    UPLOADS.mkdir(parents=True, exist_ok=True)
    _remove_file(e)
    e.photo_path = f"{uuid.uuid4().hex}.{ext}"
    (UPLOADS / e.photo_path).write_bytes(data)
    e.updated_at = now()
    db.commit()
    return entry_out(e)


@router.delete("/progress/{entry_id}/photo")
def delete_photo(entry_id: int, user=Depends(staff), db=Depends(get_db)):
    e = _writable_entry(db, entry_id, user)
    _remove_file(e)
    db.commit()
    return entry_out(e)


@router.get("/photos/{entry_id}")
def get_photo(entry_id: int, share: str | None = None, user=Depends(optional_user), db=Depends(get_db)):
    e = get_or_404(db, ProgressEntry, entry_id, "That photo")
    s = e.scholar
    if not e.photo_path or not s.consent_photo or not (UPLOADS / e.photo_path).is_file():
        raise HTTPException(404, "That photo was not found.")
    family_ok = s.consent_report  # families never see photos of scholars kept out of their report
    allowed = (
        (share and family_ok and db.query(Report).filter_by(token=share, fund_id=s.fund_id, term_id=e.term_id).first())
        or (user and user.role == "admin")
        or (user and user.role == "teacher" and s.teacher_id == user.id)
        or (user and user.role == "sponsor" and user.fund_id == s.fund_id and family_ok)
    )
    if not allowed:
        raise HTTPException(403 if user else 401, "You do not have access to this photo.")
    return FileResponse(UPLOADS / e.photo_path, media_type="image/png" if e.photo_path.endswith("png") else "image/jpeg")
