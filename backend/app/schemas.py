"""Request bodies (validated at the trust boundary) and the JSON shapes from SPEC.md section 2."""
from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from .db import iso
from .models import Fund, ProgressEntry, Scholar, Term, User

Email = Annotated[str, Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", max_length=120)]
Phone = Annotated[str, Field(max_length=30)]
Year = Annotated[int, Field(ge=1900, le=2100)]
Name = Annotated[str, Field(min_length=1, max_length=60)]


class In(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)  # unknown keys (id, counts) are ignored


class LoginIn(In):
    email: str
    password: str


class SignupIn(In):
    code: str = Field(min_length=1, max_length=20)
    name: str = Field(min_length=1, max_length=80)
    email: Email
    password: str = Field(min_length=8, max_length=72)
    phone: Phone = ""


class FundIn(In):
    name: str = Field(min_length=1, max_length=120)
    family_name: str = Field(min_length=1, max_length=120)
    description: str = Field("", max_length=400)
    criteria: str = Field("", max_length=400)
    established_year: Year | None = None
    contact_email: Email | Literal[""] = ""
    contact_phone: Phone = ""
    preferred_channel: Literal["email", "whatsapp"] = "email"
    is_active: bool = True


class FundPatch(In):
    name: str | None = Field(None, min_length=1, max_length=120)
    family_name: str | None = Field(None, min_length=1, max_length=120)
    description: str | None = Field(None, max_length=400)
    criteria: str | None = Field(None, max_length=400)
    established_year: Year | None = None
    contact_email: Email | Literal[""] | None = None
    contact_phone: Phone | None = None
    preferred_channel: Literal["email", "whatsapp"] | None = None
    is_active: bool | None = None


class ScholarIn(In):
    fund_id: int
    teacher_id: int | None = None
    first_name: Name
    last_name: Name
    class_name: str = Field("", max_length=40)
    joined_year: Year | None = None
    consent_report: bool = True
    consent_public: bool = False
    consent_photo: bool = False
    is_active: bool = True


class ScholarPatch(In):
    fund_id: int | None = None
    teacher_id: int | None = None
    first_name: Name | None = None
    last_name: Name | None = None
    class_name: str | None = Field(None, max_length=40)
    joined_year: Year | None = None
    consent_report: bool | None = None
    consent_public: bool | None = None
    consent_photo: bool | None = None
    is_active: bool | None = None


class UserPatch(In):
    name: str | None = Field(None, min_length=1, max_length=80)
    phone: Phone | None = None
    is_active: bool | None = None
    fund_id: int | None = None


class InviteIn(In):
    role: Literal["admin", "teacher", "sponsor"]
    fund_id: int | None = None


class TermIn(In):
    name: str = Field(min_length=1, max_length=60)
    start_date: date
    end_date: date


class ProgressIn(In):
    scholar_id: int
    term_id: int
    attendance_pct: int = Field(ge=0, le=100)
    grade_band: Literal["A", "B", "C", "D", "E"]
    achievement: str = Field(min_length=1, max_length=140)
    note: str = Field("", max_length=280)


class SendIn(In):
    channel: Literal["email", "whatsapp"]


# ---- output shapes ----

def user_out(u: User):
    return {"id": u.id, "email": u.email, "name": u.name, "role": u.role, "fund_id": u.fund_id,
            "fund_name": u.fund.name if u.fund else None, "phone": u.phone, "is_active": u.is_active}


def fund_out(f: Fund):
    return {"id": f.id, "name": f.name, "family_name": f.family_name, "description": f.description,
            "criteria": f.criteria, "established_year": f.established_year, "contact_email": f.contact_email,
            "contact_phone": f.contact_phone, "preferred_channel": f.preferred_channel, "is_active": f.is_active,
            "scholar_count": sum(s.is_active for s in f.scholars),
            "sponsor_count": sum(u.is_active and u.role == "sponsor" for u in f.sponsors)}


def scholar_out(s: Scholar):
    return {"id": s.id, "first_name": s.first_name, "last_name": s.last_name, "class_name": s.class_name,
            "joined_year": s.joined_year, "fund_id": s.fund_id, "fund_name": s.fund.name,
            "teacher_id": s.teacher_id, "teacher_name": s.teacher.name if s.teacher else None,
            "consent_report": s.consent_report, "consent_public": s.consent_public,
            "consent_photo": s.consent_photo, "is_active": s.is_active}


def term_out(t: Term):
    return {"id": t.id, "name": t.name, "start_date": t.start_date.isoformat(),
            "end_date": t.end_date.isoformat(), "is_current": t.is_current}


def entry_out(e: ProgressEntry):
    has_photo = bool(e.photo_path) and e.scholar.consent_photo
    return {"id": e.id, "scholar_id": e.scholar_id, "term_id": e.term_id, "teacher_id": e.teacher_id,
            "attendance_pct": e.attendance_pct, "grade_band": e.grade_band, "achievement": e.achievement,
            "note": e.note or "", "has_photo": has_photo, "photo_url": f"/api/photos/{e.id}" if has_photo else None,
            "updated_at": iso(e.updated_at)}
