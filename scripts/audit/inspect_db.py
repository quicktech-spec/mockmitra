import sqlite3
import os

db_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "data", "interviews.db")
print(f"Opening DB: {db_path}")

con = sqlite3.connect(db_path)
cur = con.cursor()
tables = [r[0] for r in cur.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name;").fetchall()]
print(f"Found {len(tables)} tables: {tables}\n")

for t in tables:
    count = cur.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
    cols = [c[1] for c in cur.execute(f"PRAGMA table_info({t})").fetchall()]
    print(f"Table '{t}' ({count} rows):")
    print(f"  Columns: {', '.join(cols)}")

con.close()
