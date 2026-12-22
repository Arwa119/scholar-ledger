import os
import sys
import tempfile
from pathlib import Path

import pytest

# Point the app at a throwaway DB and uploads folder before it is imported.
_tmp = Path(tempfile.mkdtemp(prefix="scholar_ledger_test_"))
os.environ["SL_DB"] = str(_tmp / "test.db")
os.environ["SL_UPLOADS"] = str(_tmp / "uploads")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c


_tokens = {}


@pytest.fixture(scope="session")
def auth(client):
    """auth("admin@demo.pk") -> headers. Tokens are cached because bcrypt is slow on purpose."""
    def headers(email):
        if email not in _tokens:
            r = client.post("/api/auth/login", json={"email": email, "password": "demo1234"})
            assert r.status_code == 200, r.text
            _tokens[email] = r.json()["token"]
        return {"Authorization": f"Bearer {_tokens[email]}"}
    return headers
