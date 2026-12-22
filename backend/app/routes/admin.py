"""Funds, scholars, people, invites and terms."""
import secrets
import string

from fastapi import APIRouter, Depends, HTTPException, Response

from ..auth import check_fund, current_user, require
from ..db import get_db, iso
from ..models import Fund, Invite, Scholar, Term, User, get_or_404
from ..schemas import (FundIn, FundPatch, InviteIn, ScholarIn, ScholarPatch, TermIn, UserPatch, fund_out,
                       scholar_out, term_out, user_out)

router = APIRouter()
admin = require("admin")


def _patch(obj, body, nullable=()):
    for k, v in body.model_dump(exclude_unset=True).items():
        if v is not None or k in nullable:
            setattr(obj, k, v)


# ---- funds ----

@router.get("/funds")
def list_funds(user=Depends(require("admin", "sponsor")), db=Depends(get_db)):
    q = db.query(Fund)
    if user.role == "sponsor":
        q = q.filter(Fund.id == user.fund_id)
    return [fund_out(f) for f in q.order_by(Fund.id)]


@router.get("/funds/{fund_id}")
def get_fund(fund_id: int, user=Depends(require("admin", "sponsor")), db=Depends(get_db)):
    check_fund(user, fund_id)
    return fund_out(get_or_404(db, Fund, fund_id, "That fund"))


@router.post("/funds")
def create_fund(body: FundIn, _=Depends(admin), db=Depends(get_db)):
    fund = Fund(**body.model_dump())
    db.add(fund)
    db.commit()
    return fund_out(fund)


@router.patch("/funds/{fund_id}")
def update_fund(fund_id: int, body: FundPatch, _=Depends(admin), db=Depends(get_db)):
    fund = get_or_404(db, Fund, fund_id, "That fund")
    _patch(fund, body, nullable=("established_year",))
    db.commit()
    return fund_out(fund)


# ---- scholars ----

def _check_links(db, fund_id, teacher_id):
    if fund_id is not None and not db.get(Fund, fund_id):
        raise HTTPException(400, "Choose a fund that exists.")
    if teacher_id is not None:
        t = db.get(User, teacher_id)
        if not t or t.role != "teacher":
            raise HTTPException(400, "Choose a teacher from the list.")


@router.get("/scholars")
def list_scholars(fund_id: int | None = None, teacher_id: int | None = None, active: bool | None = None,
                  user=Depends(require("admin", "teacher")), db=Depends(get_db)):
    if user.role == "teacher":
        teacher_id = user.id
    q = db.query(Scholar)
    if fund_id is not None:
        q = q.filter(Scholar.fund_id == fund_id)
    if teacher_id is not None:
        q = q.filter(Scholar.teacher_id == teacher_id)
    if active is not None:
        q = q.filter(Scholar.is_active.is_(active))
    return [scholar_out(s) for s in q.order_by(Scholar.first_name, Scholar.last_name)]


@router.post("/scholars")
def create_scholar(body: ScholarIn, _=Depends(admin), db=Depends(get_db)):
    _check_links(db, body.fund_id, body.teacher_id)
    s = Scholar(**body.model_dump())
    db.add(s)
    db.commit()
    return scholar_out(s)


@router.patch("/scholars/{scholar_id}")
def update_scholar(scholar_id: int, body: ScholarPatch, _=Depends(admin), db=Depends(get_db)):
    s = get_or_404(db, Scholar, scholar_id, "That scholar")
    _check_links(db, body.fund_id, body.teacher_id)
    _patch(s, body, nullable=("teacher_id", "joined_year"))
    db.commit()
    return scholar_out(s)


# ---- people ----

@router.get("/users")
def list_users(role: str | None = None, _=Depends(admin), db=Depends(get_db)):
    q = db.query(User)
    if role:
        q = q.filter(User.role == role)
    return [user_out(u) for u in q.order_by(User.role, User.name)]


@router.patch("/users/{user_id}")
def update_user(user_id: int, body: UserPatch, me=Depends(admin), db=Depends(get_db)):
    u = get_or_404(db, User, user_id, "That person")
    if body.is_active is False and u.id == me.id:
        raise HTTPException(400, "You cannot archive your own account.")
    if body.fund_id is not None:
        if u.role != "sponsor":
            raise HTTPException(400, "Only donor family accounts are linked to a fund.")
        _check_links(db, body.fund_id, None)
    _patch(u, body)
    db.commit()
    return user_out(u)


# ---- invites ----

def invite_out(i: Invite):
    return {"id": i.id, "code": i.code, "role": i.role, "fund_id": i.fund_id,
            "fund_name": i.fund.name if i.fund else None,
            "used_by_name": i.used_by_user.name if i.used_by_user else None,
            "used_at": iso(i.used_at), "created_at": iso(i.created_at)}


@router.get("/invites")
def list_invites(_=Depends(admin), db=Depends(get_db)):
    return [invite_out(i) for i in db.query(Invite).order_by(Invite.created_at.desc(), Invite.id.desc())]


@router.post("/invites")
def create_invite(body: InviteIn, me=Depends(admin), db=Depends(get_db)):
    if body.role == "sponsor":
        if body.fund_id is None:
            raise HTTPException(400, "Choose the fund this family supports.")
        _check_links(db, body.fund_id, None)
    prefix = {"teacher": "TEACH", "sponsor": "FAMILY", "admin": "ADMIN"}[body.role]
    alphabet = string.ascii_uppercase + string.digits
    while True:
        code = f"{prefix}-" + "".join(secrets.choice(alphabet) for _ in range(4))
        if not db.query(Invite).filter(Invite.code == code).first():
            break
    inv = Invite(code=code, role=body.role, fund_id=body.fund_id if body.role == "sponsor" else None, created_by=me.id)
    db.add(inv)
    db.commit()
    return invite_out(inv)


@router.delete("/invites/{invite_id}", status_code=204)
def delete_invite(invite_id: int, _=Depends(admin), db=Depends(get_db)):
    inv = get_or_404(db, Invite, invite_id, "That invite")
    if inv.used_by:
        raise HTTPException(400, "That invite has been used, so it stays on record.")
    db.delete(inv)
    db.commit()
    return Response(status_code=204)


# ---- terms ----

@router.get("/terms")
def list_terms(_=Depends(current_user), db=Depends(get_db)):
    return [term_out(t) for t in db.query(Term).order_by(Term.start_date.desc())]


@router.post("/terms")
def create_term(body: TermIn, _=Depends(admin), db=Depends(get_db)):
    if body.end_date <= body.start_date:
        raise HTTPException(400, "The term must end after it starts.")
    t = Term(name=body.name, start_date=body.start_date, end_date=body.end_date, is_current=False)
    db.add(t)
    db.commit()
    return term_out(t)


@router.post("/terms/{term_id}/make-current")
def make_current(term_id: int, _=Depends(admin), db=Depends(get_db)):
    t = get_or_404(db, Term, term_id, "That term")
    db.query(Term).update({Term.is_current: False})
    t.is_current = True
    db.commit()
    return term_out(t)
