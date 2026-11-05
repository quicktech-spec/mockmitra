# Practice History & Progress Tracking

**Version:** 1.0.0 (Prompt O2)  
**Status:** Implemented (Offline & Additive)

---

## 1. Overview
The Practice History & Progress Tracking system enables candidates to practise mock interviews repeatedly, view past performance evaluation reports, delete old sessions, and track their score progression over time.

> [!WARNING]
> **Authentication Notice:**  
> In the current version, there are **no user accounts or passwords**. A candidate's browser session is identified solely by an anonymous `device_id` (a random UUID kept in browser `localStorage`).  
> **This is NOT secure multi-user authentication.** Clearing browser data or cache will reset a candidate's local practice history. A malicious user with access to the browser's `localStorage` or device ID could view or delete that device's sessions. Full OAuth / JWT user authentication will replace this mechanism in a future release.

---

## 2. Architecture & Data Model

### 2.1 Database Schema (`practice_history`)
Every finished interview persists a compact summary row in the `practice_history` SQLite table:

| Column | Type | Description |
|:-------|:-----|:------------|
| `session_id` | TEXT PK | Unique interview session UUID |
| `device_id` | TEXT (INDEX) | Anonymous browser device UUID |
| `date_utc` | TIMESTAMP (INDEX) | Timestamp in UTC |
| `role` | TEXT | Target job role |
| `difficulty_mode` | TEXT | Difficulty mode (`easy`, `medium`, `hard`, `adaptive`) |
| `n_planned` | INTEGER | Number of planned questions |
| `n_answered` | INTEGER | Number of questions answered by candidate |
| `headline` | REAL | Overall composite score (0 – 100) |
| `provisional` | INTEGER | 1 if score is provisional, 0 if verified |
| `relevance` | REAL | Relevance dimension score (0 – 10 scale) |
| `depth_and_evidence` | REAL | Depth & Evidence dimension score (0 – 10 scale) |
| `structure_and_clarity` | REAL | Structure & Clarity dimension score (0 – 10 scale) |
| `professionalism` | REAL | Professionalism dimension score (0 – 10 scale) |
| `per_question_scores` | JSON | Array of question scores on the 0 – 10 scale |
| `report_markdown` | TEXT | Verbatim Markdown assessment report |

---

## 3. REST API Specification

### 3.1 List Attempts
- **Endpoint:** `GET /history?device_id={uuid}&limit=50&offset=0`
- **Description:** Returns practice attempts for the specified `device_id`, ordered newest first.
- **Paging:** Maximum limit 50, optional `offset` and `role` filter.
- **Security:** Strictly isolated by `device_id`. Other devices' records are inaccessible.

### 3.2 Progress Insights
- **Endpoint:** `GET /history/insights?device_id={uuid}&role={optional_role}`
- **Description:** Deterministic comparison (zero LLM calls) comparing latest attempt to previous attempt and personal best attempt:
  - Headline score delta vs previous attempt
  - Headline score delta vs best attempt
  - Best-improved evaluation dimension (with tie handling)
  - Weakest evaluation dimension in latest attempt (with tie handling)
  - Total attempts counter
  - If exactly 1 attempt: zero comparison lines (no "vs previous", no "vs best")
  - If provisional: explicitly notes `(provisional)` on affected scores and deltas.

### 3.3 Get Full Report
- **Endpoint:** `GET /history/{session_id}?device_id={uuid}`
- **Description:** Retrieves the complete practice summary and verbatim Markdown assessment report.
- **Security:** If `session_id` does not belong to `device_id` or does not exist, returns `HTTP 404 Not Found` (never 403 with details).

### 3.4 Delete Session
- **Endpoint:** `DELETE /history/{session_id}?device_id={uuid}`
- **Description:** Permanently purges all traces of the session:
  - Practice summary row (`practice_history`)
  - Session and turn records (`interview_sessions`, `interview_turns`)
  - Evaluation record (`interview_evaluations`)
  - On-disk Markdown report file (`reports/session_{session_id}.md`)
  - On-disk audit audio files (`data/audit_runs/turn_{session_id}_*.wav`, `data/voice_session_turns/`)
- **Security:** If `session_id` does not match `device_id` or does not exist, returns `HTTP 404 Not Found` (never 403 with details).

---

## 4. Frontend "My Practice" Screen
- **Access:** Direct button `📊 My Practice` on the Start Screen.
- **Trend Visualization:** Lightweight inline-SVG trend chart (zero heavy external charting dependencies) rendering headline score trajectory and per-dimension scores.
- **Responsiveness:** Validated on 390px mobile screens with zero horizontal overflow.
- **Accessibility:** Full ARIA labels for assistive technologies and keyboard navigation.
