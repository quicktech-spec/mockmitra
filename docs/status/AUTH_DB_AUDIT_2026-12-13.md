# Auth & Database Audit — 2026-12-13

## Part 1 — The Database Layer

- **1a:** `backend/db/database.py:11-24` uses **SQLAlchemy ORM** (`sqlalchemy==2.1.4`) with `create_engine(DATABASE_URL, connect_args={"check_same_thread": False, "timeout": 30})` and sets `PRAGMA journal_mode=WAL`, `PRAGMA synchronous=NORMAL`, `PRAGMA busy_timeout=30000` on connect.
- **1b (Tables & Row Counts):**
  - `call_logs`: `54`
  - `interview_evaluations`: `878`
  - `interview_sessions`: `1048`
  - `interview_turns`: `2448`
  - `otp_sessions`: `539`
  - `practice_history`: `1478`
  - `question_history`: `68218`
  - `user_resumes`: `100`
  - `users`: `368`
- **1c (SQLite-Specific Constructs in `backend/`):**
  - `PRAGMA`: `5` (`backend/db/database.py:22-24`, `backend/db/migrate.py:32, 143`)
  - `sqlite3.connect`: `0`
  - `AUTOINCREMENT`: `0`
  - `INSERT OR`: `0`
  - `datetime('now')`: `0`
  - `executescript`: `0`

## Part 2 — What Exists for Users & Login Today

- **2a:** Phone OTP login exists in `backend/auth.py` (`request_otp` at line `71`, `verify_otp` at line `108`) using `otp_sessions` and `pyjwt==2.15.1` JWT tokens, wired to `/auth/request-otp`, `/auth/verify-otp`, `/auth/me`, `/auth/logout`.
- **2d (Routes):**
  - Public/Device-ID: `/roles`, `/health`, `/tts/preview/{voice}`, `/api/session/start`, `/api/sessions`, `/api/session/{id}`, `/history/*`, `/ws/interview/{session_id}`
  - Auth/JWT: `/auth/me`, `/auth/logout`, `/dashboard`, `/resume/upload`, `/resume/me`

## Part 3 — Personal Data & Files

- **3a:** Personal data is stored in `users`, `user_resumes` (extracted text + metadata), `interview_turns` (transcripts), `interview_evaluations`, `practice_history`, and audio files on disk under `data/voice_session_turns/`.

## Part 4 — Tests & Tooling

- **4a:** `tests/conftest.py` isolates `pytest` to a temp DB via `AI_INTERVIEWER_DB_PATH` (`backend/db/database.py:11`).
- **4b (`requirements.txt`):** `sqlalchemy==2.1.4`, `google-genai==2.31.0`, `pyjwt==2.15.1` (no `psycopg`, `asyncpg`, or `alembic` installed yet).

## Part 5 — Open Questions for the Owner

1. Should `pytest` continue running against SQLite (fast local temp DB) or move to PostgreSQL?
2. Should we keep SQLAlchemy ORM (already used in `backend/db/database.py`) and add `alembic` for migrations?
3. When a guest user signs in with Google, should their prior `device_id` `practice_history` and `interview_sessions` be merged into their `user_id`?
4. What retention period should apply to `data/voice_session_turns/*.wav` audio files and `user_resumes`?
5. Should phone OTP remain alongside Google OAuth, or should Google OAuth replace phone OTP?
