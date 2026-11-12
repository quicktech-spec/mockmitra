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
    Safely inspects all SQLite tables and adds organization_id, user_id, device_id columns
    if they do not already exist, backfilling default values without data loss, and creates
    practice_history table additively.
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

                if table == "interview_sessions":
                    if "device_id" not in existing_cols:
                        logger.info("Migrating interview_sessions: adding device_id column")
                        conn.exec_driver_sql(
                            "ALTER TABLE interview_sessions ADD COLUMN device_id TEXT DEFAULT 'anonymous';"
                        )
                        conn.commit()
                    if "resume_id" not in existing_cols:
                        logger.info("Migrating interview_sessions: adding resume_id column")
                        conn.exec_driver_sql("ALTER TABLE interview_sessions ADD COLUMN resume_id TEXT;")
                        conn.commit()

                if table == "interview_turns":
                    if "speech_seconds" not in existing_cols:
                        logger.info("Migrating interview_turns: adding speech_seconds column")
                        conn.exec_driver_sql("ALTER TABLE interview_turns ADD COLUMN speech_seconds REAL DEFAULT 0.0;")
                        conn.commit()
                    if "total_seconds" not in existing_cols:
                        logger.info("Migrating interview_turns: adding total_seconds column")
                        conn.exec_driver_sql("ALTER TABLE interview_turns ADD COLUMN total_seconds REAL DEFAULT 0.0;")
                        conn.commit()
                    if "word_count" not in existing_cols:
                        logger.info("Migrating interview_turns: adding word_count column")
                        conn.exec_driver_sql("ALTER TABLE interview_turns ADD COLUMN word_count INTEGER DEFAULT 0;")
                        conn.commit()
                    if "thinking_time_s" not in existing_cols:
                        logger.info("Migrating interview_turns: adding thinking_time_s column")
                        conn.exec_driver_sql("ALTER TABLE interview_turns ADD COLUMN thinking_time_s REAL DEFAULT 0.0;")
                        conn.commit()
                    if "longest_pause_s" not in existing_cols:
                        logger.info("Migrating interview_turns: adding longest_pause_s column")
                        conn.exec_driver_sql("ALTER TABLE interview_turns ADD COLUMN longest_pause_s REAL DEFAULT 0.0;")
                        conn.commit()
                    if "segments" not in existing_cols:
                        logger.info("Migrating interview_turns: adding segments column")
                        conn.exec_driver_sql("ALTER TABLE interview_turns ADD COLUMN segments JSON DEFAULT '[]';")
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


        # Additive creation of users and otp_sessions tables (FEATURE-1)
        try:
            conn.exec_driver_sql("""
            CREATE TABLE IF NOT EXISTS users (
                id TEXT PRIMARY KEY,
                phone TEXT UNIQUE,
                email TEXT UNIQUE,
                name TEXT,
                created_at TEXT,
                last_login TEXT,
                device_id TEXT
            );
            """)
            conn.exec_driver_sql("CREATE INDEX IF NOT EXISTS ix_users_phone ON users(phone);")
            conn.exec_driver_sql("CREATE INDEX IF NOT EXISTS ix_users_device_id ON users(device_id);")

            conn.exec_driver_sql("""
            CREATE TABLE IF NOT EXISTS otp_sessions (
                id TEXT PRIMARY KEY,
                phone TEXT,
                otp_code TEXT,
                expires_at TEXT,
                used INTEGER DEFAULT 0,
                created_at TEXT
            );
            """)
            conn.exec_driver_sql("CREATE INDEX IF NOT EXISTS ix_otp_sessions_phone ON otp_sessions(phone);")

            # Check if practice_history has user_id column
            check_ph = conn.exec_driver_sql("SELECT name FROM sqlite_master WHERE type='table' AND name='practice_history';").fetchone()
            if check_ph:
                pragma_ph = conn.exec_driver_sql("PRAGMA table_info(practice_history);").fetchall()
                existing_ph_cols = {row[1] for row in pragma_ph}
                if "user_id" not in existing_ph_cols:
                    conn.exec_driver_sql("ALTER TABLE practice_history ADD COLUMN user_id TEXT;")
                    conn.exec_driver_sql("CREATE INDEX IF NOT EXISTS ix_practice_history_user_id ON practice_history(user_id);")
            conn.commit()
        except Exception as e:
            logger.error("Error creating users/otp_sessions tables: %s", e)
            conn.rollback()

        # Additive creation of practice_history table
        try:
            conn.exec_driver_sql("""
            CREATE TABLE IF NOT EXISTS practice_history (
                session_id TEXT PRIMARY KEY,
                device_id TEXT NOT NULL,
                date_utc TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                role TEXT NOT NULL,
                difficulty_mode TEXT NOT NULL DEFAULT 'adaptive',
                n_planned INTEGER DEFAULT 0,
                n_answered INTEGER DEFAULT 0,
                headline REAL DEFAULT 0.0,
                provisional INTEGER DEFAULT 0,
                relevance REAL DEFAULT 0.0,
                depth_and_evidence REAL DEFAULT 0.0,
                structure_and_clarity REAL DEFAULT 0.0,
                professionalism REAL DEFAULT 0.0,
                per_question_scores JSON NOT NULL DEFAULT '[]',
                report_markdown TEXT NOT NULL DEFAULT ''
            );
            """)
            conn.exec_driver_sql("CREATE INDEX IF NOT EXISTS ix_practice_history_device_id ON practice_history(device_id);")
            conn.exec_driver_sql("CREATE INDEX IF NOT EXISTS ix_practice_history_date_utc ON practice_history(date_utc);")
            conn.commit()
        except Exception as e:
            logger.error("Error creating practice_history table: %s", e)
            conn.rollback()


        # Additive creation of user_resumes table (FEATURE-2)
        try:
            conn.exec_driver_sql("""
            CREATE TABLE IF NOT EXISTS user_resumes (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                filename TEXT,
                raw_text TEXT,
                parsed_json TEXT,
                uploaded_at TEXT,
                is_active INTEGER DEFAULT 1
            );
            """)
            conn.exec_driver_sql("CREATE INDEX IF NOT EXISTS ix_user_resumes_user_id ON user_resumes(user_id);")
            conn.exec_driver_sql("CREATE INDEX IF NOT EXISTS ix_user_resumes_is_active ON user_resumes(is_active);")
            conn.commit()
        except Exception as e:
            logger.error("Error creating user_resumes table: %s", e)
            conn.rollback()

if __name__ == "__main__":
    from backend.db.database import engine
    run_migrations(engine)
    print("Database migrations applied successfully.")
