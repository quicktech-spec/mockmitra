"""
tests/test_real_db_untouched.py
Proves that pytest routes database writes to the temporary DB path and leaves data/interviews.db untouched.
"""

import os
import hashlib
from sqlalchemy import text
from backend.db.database import DB_PATH, init_db, SessionLocal


def _sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def test_real_db_untouched_on_write():
    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    real_db = os.path.join(repo_root, "data", "interviews.db")
    assert os.path.abspath(DB_PATH) != os.path.abspath(real_db), (
        f"Expected temporary DB_PATH, got real_db: {DB_PATH}"
    )
    before_hash = _sha256(real_db) if os.path.exists(real_db) else None
    init_db()
    db = SessionLocal()
    try:
        db.execute(text(
            "INSERT INTO call_logs (organization_id, user_id, provider, model, call_type, input_tokens, output_tokens, latency_ms, status) "
            "VALUES ('default', 'test-user', 'test', 'test-model', 'test_isolation', 1, 1, 1.0, 'success')"
        ))
        db.commit()
    finally:
        db.close()
    after_hash = _sha256(real_db) if os.path.exists(real_db) else None
    assert before_hash == after_hash, "Real data/interviews.db was modified by test write!"
