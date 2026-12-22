from fastapi import HTTPException
from sqlalchemy import Boolean, Column, Date, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import relationship

from .db import Base, now


class Fund(Base):
    __tablename__ = "funds"
    id = Column(Integer, primary_key=True)
    name = Column(String(120), nullable=False)
    family_name = Column(String(120), nullable=False)
    description = Column(String(400), default="")
    criteria = Column(String(400), default="")
    established_year = Column(Integer)
    contact_email = Column(String(120), default="")
    contact_phone = Column(String(30), default="")
    preferred_channel = Column(String(10), default="email")
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=now)
    scholars = relationship("Scholar", back_populates="fund")
    sponsors = relationship("User", back_populates="fund")


class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True)
    email = Column(String(120), unique=True, nullable=False)
    password_hash = Column(String(100), nullable=False)
    name = Column(String(80), nullable=False)
    role = Column(String(10), nullable=False)
    fund_id = Column(Integer, ForeignKey("funds.id"))
    phone = Column(String(30), default="")
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=now)
    fund = relationship("Fund", back_populates="sponsors")


class Scholar(Base):
    __tablename__ = "scholars"
    id = Column(Integer, primary_key=True)
    fund_id = Column(Integer, ForeignKey("funds.id"), nullable=False)
    teacher_id = Column(Integer, ForeignKey("users.id"))
    first_name = Column(String(60), nullable=False)
    last_name = Column(String(60), nullable=False)
    class_name = Column(String(40), default="")
    joined_year = Column(Integer)
    consent_report = Column(Boolean, default=True)
    consent_public = Column(Boolean, default=False)
    consent_photo = Column(Boolean, default=False)
    is_active = Column(Boolean, default=True)
    fund = relationship("Fund", back_populates="scholars")
    teacher = relationship("User")


class Term(Base):
    __tablename__ = "terms"
    id = Column(Integer, primary_key=True)
    name = Column(String(60), nullable=False)
    start_date = Column(Date, nullable=False)
    end_date = Column(Date, nullable=False)
    is_current = Column(Boolean, default=False)


class ProgressEntry(Base):
    __tablename__ = "progress_entries"
    __table_args__ = (UniqueConstraint("scholar_id", "term_id"),)
    id = Column(Integer, primary_key=True)
    scholar_id = Column(Integer, ForeignKey("scholars.id"), nullable=False)
    term_id = Column(Integer, ForeignKey("terms.id"), nullable=False)
    teacher_id = Column(Integer, ForeignKey("users.id"))
    attendance_pct = Column(Integer, nullable=False)
    grade_band = Column(String(1), nullable=False)
    achievement = Column(String(140), nullable=False)
    note = Column(String(280), default="")
    photo_path = Column(String(200))
    updated_at = Column(DateTime, default=now)
    scholar = relationship("Scholar")
    term = relationship("Term")


class Invite(Base):
    __tablename__ = "invites"
    id = Column(Integer, primary_key=True)
    code = Column(String(20), unique=True, nullable=False)
    role = Column(String(10), nullable=False)
    fund_id = Column(Integer, ForeignKey("funds.id"))
    created_by = Column(Integer, ForeignKey("users.id"))
    used_by = Column(Integer, ForeignKey("users.id"))
    used_at = Column(DateTime)
    created_at = Column(DateTime, default=now)
    fund = relationship("Fund")
    used_by_user = relationship("User", foreign_keys=[used_by])


class Report(Base):
    __tablename__ = "reports"
    __table_args__ = (UniqueConstraint("fund_id", "term_id"),)
    id = Column(Integer, primary_key=True)
    fund_id = Column(Integer, ForeignKey("funds.id"), nullable=False)
    term_id = Column(Integer, ForeignKey("terms.id"), nullable=False)
    token = Column(String(40), unique=True, nullable=False)
    generated_at = Column(DateTime, default=now)
    generated_by = Column(Integer, ForeignKey("users.id"))
    fund = relationship("Fund")
    term = relationship("Term")


class Outbox(Base):
    __tablename__ = "outbox"
    id = Column(Integer, primary_key=True)
    report_id = Column(Integer, ForeignKey("reports.id"), nullable=False)
    channel = Column(String(10), nullable=False)
    recipient = Column(String(120), nullable=False)
    message = Column(Text, nullable=False)
    sent_at = Column(DateTime, default=now)
    sent_by = Column(Integer, ForeignKey("users.id"))
    report = relationship("Report")
    sender = relationship("User")


def get_or_404(db, model, id_, what="That item"):
    obj = db.get(model, id_) if id_ is not None else None
    if not obj:
        raise HTTPException(404, f"{what} was not found.")
    return obj


def current_term(db):
    term = db.query(Term).filter(Term.is_current.is_(True)).first()
    if not term:
        raise HTTPException(400, "No current term is set. Ask the school office to choose one.")
    return term
