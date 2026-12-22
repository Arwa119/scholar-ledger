from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .db import UPLOADS, Base, SessionLocal, engine
from .models import User
from .routes import admin, auth, progress, reports
from .seed import seed


def init_db():
    Base.metadata.create_all(engine)
    UPLOADS.mkdir(parents=True, exist_ok=True)
    with SessionLocal() as db:
        if not db.query(User).first():
            seed(db)


@asynccontextmanager
async def lifespan(_app):
    init_db()
    yield


app = FastAPI(title="Scholar Ledger API", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5174", "http://127.0.0.1:5174"],
                   allow_methods=["*"], allow_headers=["*"])
for r in (auth, admin, progress, reports):
    app.include_router(r.router, prefix="/api")
