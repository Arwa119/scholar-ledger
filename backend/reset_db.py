"""Delete the demo database and uploaded photos, then reseed. Run: python reset_db.py"""
import shutil
import sys

from app.db import DB_PATH, UPLOADS, engine
from app.main import init_db

engine.dispose()
try:
    DB_PATH.unlink(missing_ok=True)
except PermissionError:
    sys.exit("The database is in use. Stop the backend server (Ctrl+C in its window), then run this again.")
shutil.rmtree(UPLOADS, ignore_errors=True)
init_db()
print(f"Fresh demo data in {DB_PATH}")
