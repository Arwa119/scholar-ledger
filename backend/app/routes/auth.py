from fastapi import APIRouter, Depends, HTTPException

from ..auth import check_pw, current_user, hash_pw, make_token
from ..db import get_db, now
from ..models import Invite, User
from ..schemas import LoginIn, SignupIn, user_out

router = APIRouter()


@router.get("/health")
def health():
    return {"ok": True}


@router.post("/auth/login")
def login(body: LoginIn, db=Depends(get_db)):
    user = db.query(User).filter(User.email == body.email.lower()).first()
    if not user or not user.is_active or not check_pw(body.password, user.password_hash):
        raise HTTPException(401, "Email or password is wrong.")
    return {"token": make_token(user), "user": user_out(user)}


def _open_invite(db, code):
    inv = db.query(Invite).filter(Invite.code == code.strip().upper()).first()
    if inv and inv.used_by:
        raise HTTPException(400, "That invite code has already been used. Ask the school office for a new one.")
    if not inv:
        raise HTTPException(400, "We could not find that invite code. Check it with the school office.")
    return inv


@router.get("/auth/invite/{code}")
def invite_info(code: str, db=Depends(get_db)):
    try:
        inv = _open_invite(db, code)
    except HTTPException as e:
        raise HTTPException(404, e.detail)
    return {"role": inv.role, "fund_name": inv.fund.name if inv.fund else None,
            "family_name": inv.fund.family_name if inv.fund else None}


@router.post("/auth/signup")
def signup(body: SignupIn, db=Depends(get_db)):
    inv = _open_invite(db, body.code)
    email = body.email.lower()
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(409, "An account with that email already exists. Try signing in instead.")
    user = User(email=email, password_hash=hash_pw(body.password), name=body.name, phone=body.phone,
                role=inv.role, fund_id=inv.fund_id if inv.role == "sponsor" else None)
    db.add(user)
    db.flush()
    inv.used_by, inv.used_at = user.id, now()
    db.commit()
    return {"token": make_token(user), "user": user_out(user)}


@router.get("/me")
def me(user: User = Depends(current_user)):
    return user_out(user)
