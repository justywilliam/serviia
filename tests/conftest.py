import os
import sys
import tempfile
from pathlib import Path

import pytest

TMP = tempfile.mkdtemp()
os.environ["DATABASE_URL"] = f"sqlite:///{TMP}/test.db"
os.environ["AI_API_KEY"] = ""
os.environ["ADMIN_PASSWORD"] = "admin123"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import db, seed, auth  # noqa: E402


@pytest.fixture(autouse=True)
def fresh_db():
    p = Path(TMP) / "test.db"
    if p.exists():
        p.unlink()
    db.init_schema()
    seed.run()
    auth.ensure_admin()
    db.set_setting("phase", "continuo")
    yield


@pytest.fixture
def src():
    sid = db.insert("sources", {"name": "teste", "connector": "extension", "config": {"platform": "facebook"},
                                "active": 1, "status": "funcionando", "created_at": db.now_iso()})
    return db.one("SELECT * FROM sources WHERE id=?", (sid,))
