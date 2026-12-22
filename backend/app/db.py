import os
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

# Set SL_TRUST_NAME to show a real trust name locally (see trust.local.bat.example).
TRUST_NAME = os.environ.get("SL_TRUST_NAME", "Demo School Trust")
SECRET = os.environ.get("SL_SECRET", "demo-secret-change-me")
PUBLIC_BASE = "http://localhost:5174"
DEMO_LINE = "Demo version. All names and figures are made up."

BACKEND_DIR = Path(__file__).resolve().parent.parent
DB_PATH = Path(os.environ.get("SL_DB", BACKEND_DIR / "scholar_ledger.db"))
UPLOADS = Path(os.environ.get("SL_UPLOADS", BACKEND_DIR / "uploads"))

engine = create_engine(f"sqlite:///{DB_PATH}", connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_db():
    with SessionLocal() as db:
        yield db


def now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def iso(dt):
    return dt.isoformat(timespec="seconds") + "Z" if dt else None
