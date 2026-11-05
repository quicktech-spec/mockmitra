#!/usr/bin/env python3
"""
scripts/test_migration_copy.py

Tests the additive database migration on a COPY of data/interviews.db:
- Creates a copy of data/interviews.db in a temp directory
- Inspects row counts and tables before migration
- Runs run_migrations on the copy
- Inspects row counts and tables after migration
- Verifies that all existing rows are preserved, new table is created, and device_id column exists
"""

import os
import sys
import shutil
import sqlite3
import tempfile
from sqlalchemy import create_engine

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from backend.db.migrate import run_migrations

def get_db_stats(db_path: str):
    con = sqlite3.connect(db_path)
    cur = con.cursor()
    tables = [t[0] for t in cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'").fetchall()]
    row_counts = {}
    table_columns = {}
    for t in tables:
        count = cur.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
        row_counts[t] = count
        cols = [c[1] for c in cur.execute(f"PRAGMA table_info({t})").fetchall()]
        table_columns[t] = cols
    con.close()
    return tables, row_counts, table_columns

def main():
    print("=" * 80)
    print("TESTING ADDITIVE MIGRATION ON A COPY OF data/interviews.db")
    print("=" * 80)

    original_db = os.path.join(REPO_ROOT, "data", "interviews.db")
    if not os.path.exists(original_db):
        print(f"ERROR: {original_db} does not exist!")
        sys.exit(1)

    with tempfile.TemporaryDirectory() as tmp_dir:
        copy_db = os.path.join(tmp_dir, "interviews_copy.db")
        shutil.copy2(original_db, copy_db)
        print(f"[1/4] Copied original DB ({os.path.getsize(original_db)} bytes) to {copy_db}")

        tables_before, counts_before, cols_before = get_db_stats(copy_db)
        print("\n[2/4] BEFORE MIGRATION:")
        for t, c in sorted(counts_before.items()):
            print(f"  - Table '{t}': {c} rows, {len(cols_before[t])} columns")

        # Run migration on the copy
        engine_copy = create_engine(f"sqlite:///{copy_db}")
        print("\n[3/4] Running migrations on copy...")
        run_migrations(engine_copy)
        engine_copy.dispose()

        tables_after, counts_after, cols_after = get_db_stats(copy_db)
        print("\n[4/4] AFTER MIGRATION:")
        for t, c in sorted(counts_after.items()):
            prev = counts_before.get(t, "NEW")
            print(f"  - Table '{t}': {c} rows (was: {prev}), {len(cols_after[t])} columns")

        # Assertions
        for t, count_before in counts_before.items():
            assert counts_after[t] == count_before, f"Row count changed for table {t}! Before: {count_before}, After: {counts_after[t]}"
        assert "practice_history" in tables_after, "practice_history table was not created!"
        assert "device_id" in cols_after["interview_sessions"], "device_id was not added to interview_sessions!"

        print("\n" + "=" * 80)
        print("MIGRATION COPY TEST PASSED: ALL EXISTING DATA PRESERVED & ADDITIVE SCHEMA CONFIRMED")
        print("=" * 80)

if __name__ == "__main__":
    main()
