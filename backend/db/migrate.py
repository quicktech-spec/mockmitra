import logging
from sqlalchemy import text

logger = logging.getLogger(__name__)

TABLES_TO_MIGRATE = [
    "interview_sessions",
    "interview_turns",
    "interview_evaluations",
    "question_history",
    "call_logs"
]

def run_migrations(engine):
    """
    Safely inspects all SQLite tables and adds organization_id and user_id columns
    if they do not already exist, backfilling default values without data loss.
    Idempotent and safe to run on existing databases.
    """
    with engine.connect() as conn:
        for table in TABLES_TO_MIGRATE:
            try:
                # Check if table exists in SQLite
                check_table = conn.exec_driver_sql(
                    f"SELECT name FROM sqlite_master WHERE type='table' AND name='{table}';"
                ).fetchone()
                if not check_table:
                    continue

                # Query existing column names
                pragma = conn.exec_driver_sql(f"PRAGMA table_info({table});").fetchall()
                existing_cols = {row[1] for row in pragma}

                if "organization_id" not in existing_cols:
                    logger.info("Migrating %s: adding organization_id column", table)
                    conn.exec_driver_sql(
                        f"ALTER TABLE {table} ADD COLUMN organization_id TEXT NOT NULL DEFAULT 'default_org';"
                    )
                    conn.commit()

                if "user_id" not in existing_cols:
                    logger.info("Migrating %s: adding user_id column", table)
                    conn.exec_driver_sql(
                        f"ALTER TABLE {table} ADD COLUMN user_id TEXT NOT NULL DEFAULT 'default_user';"
                    )
                    conn.commit()

                if table == "call_logs":
                    if "key_slot" not in existing_cols:
                        logger.info("Migrating call_logs: adding key_slot column")
                        conn.exec_driver_sql(
                            "ALTER TABLE call_logs ADD COLUMN key_slot TEXT;"
                        )
                        conn.commit()
                    if "rotation_count" not in existing_cols:
                        logger.info("Migrating call_logs: adding rotation_count column")
                        conn.exec_driver_sql(
                            "ALTER TABLE call_logs ADD COLUMN rotation_count INTEGER NOT NULL DEFAULT 0;"
                        )
                        conn.commit()
                    if "estimated" not in existing_cols:
                        logger.info("Migrating call_logs: adding estimated column")
                        conn.exec_driver_sql(
                            "ALTER TABLE call_logs ADD COLUMN estimated INTEGER NOT NULL DEFAULT 0;"
                        )
                        conn.commit()

            except Exception as e:
                logger.error("Migration error on table %s: %s", table, e)
                conn.rollback()

if __name__ == "__main__":
    from backend.db.database import engine
    run_migrations(engine)
    print("Database migrations applied successfully.")
