# API Reference: REST Endpoints & WebSocket Protocols

This document provides a comprehensive contract reference for all REST endpoints and real-time WebSocket messages supported by the AI Voice Mock-Interviewer backend.

---

## 1. REST Endpoints

### 1.1 Health & Telemetry

#### `GET /health`
Returns system status, active models, key pool health, uptime, and daily token budget usage.
- **Request Headers**: None required.
- **Response**: `200 OK`
```json
{
  "status": "healthy",
  "app_version": "2.1.0",
  "git_commit": "5d81cb2",
  "uptime": 142.5,
  "vad_backend": "silero_onnx",
  "stt_model": "whisper-large-v3-turbo",
  "live_chat_model": "qwen/qwen3.8-27b",
  "key_pools": {
    "groq": {
      "keys_loaded": 2,
      "keys_cooling": 0,
      "cooling_slots": [],
      "has_shared_org": false,
      "shared_slots": []
    }
  },
  "daily_budgets": {
    "qwen/qwen3.8-27b": {
      "tokens_used": 9838,
      "tokens_budget": 170000,
      "tokens_limit": 200000,
      "tokens_pct": 5.8,
      "requests_used": 37,
      "requests_limit": 1000,
      "status": "ok",
      "is_exhausted": false
    }
  },
  "per_model_budget_usage": {
    "qwen/qwen3.8-27b": {
      "tokens_used": 9838,
      "tokens_budget": 170000,
      "tokens_limit": 200000,
      "tokens_pct": 5.8,
      "requests_used": 37,
      "requests_limit": 1000,
      "status": "ok",
      "is_exhausted": false
    }
  }
}
```

---

### 1.2 Roles & Voices

#### `GET /roles` and `GET /api/roles`
Returns all registered role question banks (both production and draft banks).
- **Response**: `200 OK`
```json
{
  "roles": [
    {
      "id": "software_developer",
      "display_name": "Software Developer",
      "bank_file": "software_developer.yaml",
      "is_draft": false,
      "total_questions": 18
    },
    {
      "id": "accountant",
      "display_name": "Accountant / Finance Executive",
      "bank_file": "accountant.yaml",
      "is_draft": true,
      "total_questions": 18
    }
  ]
}
```

#### `GET /tts/preview/{voice}` and `GET /api/tts/preview/{voice}`
Serves pre-generated static audio preview samples (zero live synthesis).
- **Path Parameter**: `voice` (e.g. `af_heart`, `en-IN-NeerjaNeural`, `en-IN-PrabhatNeural`).
- **Response**: `200 OK` with `Content-Type: audio/wav` or `audio/mpeg`. `404 Not Found` if sample does not exist.

#### `GET /listen`
Redirects directly to static preview listening page (`/samples/listen.html`).
- **Response**: `307 Temporary Redirect` -> `/samples/listen.html`.

---

### 1.3 Interview Session Management

#### `POST /api/session/start`
Validates candidate consent, role selection, input length limits, and initiates a new interview session.
- **Rate Limit**: Maximum 10 session starts per minute per IP. Returns `429 Too Many Requests` if exceeded.
- **Concurrency Limit**: Maximum 3 concurrent active sessions per `device_id` or IP. Returns `429 Too Many Requests` if exceeded.
- **Request Body**:
```json
{
  "role": "Software Developer",
  "level": "1-3 years",
  "language": "English",
  "length": "5 minutes",
  "difficulty": "adaptive",
  "consent": true,
  "device_id": "anon-device-uuid-1234",
  "organization_id": "default_org",
  "user_id": "default_user",
  "jd": "Optional job description up to 6000 chars",
  "resume": "Optional candidate resume up to 6000 chars"
}
```
- **Response**: `200 OK`
```json
{
  "session_id": "sess_a1b2c3d4e5f6",
  "role": "Software Developer",
  "level": "1-3 years",
  "difficulty": "adaptive",
  "organization_id": "default_org",
  "user_id": "default_user",
  "ws_url": "/ws/interview/sess_a1b2c3d4e5f6"
}
```

#### `GET /api/sessions`
Lists interview sessions for a given organization ID.
- **Query Parameters**: `org_id` (default: `"default_org"`).
- **Response**: `200 OK` with list of sessions.

#### `GET /api/session/{session_id}`
Retrieves session metadata, turns, and evaluation.
- **Path Parameter**: `session_id`.
- **Query Parameters**: `org_id` (optional).
- **Response**: `200 OK` with session details. `404 Not Found` if not found.

#### `GET /api/session/{session_id}/report`
Retrieves markdown report and structured evaluation data.
- **Path Parameter**: `session_id`.
- **Response**: `200 OK` with `report_markdown` and `evaluation` object.

#### `DELETE /api/session/{session_id}`
Purges all database records, audio files, and trace logs for the session.
- **Path Parameter**: `session_id`.
- **Response**: `200 OK` with status `"success"`.

---

### 1.4 Practice History & Progress Insights

#### `GET /history` and `GET /api/history`
Lists practice interview history for an anonymous `device_id` (paginated, newest first).
- **Query Parameters**:
  - `device_id` (required, string)
  - `limit` (optional, 1..50, default: 50)
  - `offset` (optional, default: 0)
  - `role` (optional, string filter)
- **Response**: `200 OK` with array of practice summary records.

#### `GET /history/insights` and `GET /api/history/insights`
Computes deterministic multi-session progress insights and category trajectories.
- **Query Parameters**:
  - `device_id` (required, string)
  - `role` (optional, string filter)
- **Response**: `200 OK` with overall headline delta, per-dimension trends, and strengths.

#### `GET /history/{session_id}` and `GET /api/history/{session_id}`
Retrieves practice summary and markdown report for a single session belonging to `device_id`.
- **Path Parameter**: `session_id`.
- **Query Parameter**: `device_id` (required).
- **Response**: `200 OK`. Returns `404 Not Found` if session does not belong to device.

#### `DELETE /history/{session_id}` and `DELETE /api/history/{session_id}`
Permanently purges practice record, audio, transcript turns, and report for `session_id`.
- **Path Parameter**: `session_id`.
- **Query Parameter**: `device_id` (required).
- **Response**: `200 OK` with status `"success"`.

---

### 1.5 User Authentication & Dashboard (FEATURE-1)

#### `POST /auth/request-otp` and `POST /api/auth/request-otp`
Requests a 6-digit OTP for phone-based India-first authentication.
- **Request Body**: `{"phone": "+91XXXXXXXXXX"}`
- **Response**: `200 OK` on success, `400 Bad Request` on invalid format.

#### `POST /auth/verify-otp` and `POST /api/auth/verify-otp`
Verifies candidate's 6-digit OTP and generates a 30-day JWT access token.
- **Request Body**: `{"phone": "+91XXXXXXXXXX", "otp": "123456", "name": "Optional Name"}`
- **Response**: `200 OK` with `{token: JWT, user_id, name, phone}`, `401 Unauthorized` if invalid or expired.

#### `GET /auth/me` and `GET /api/auth/me`
Retrieves authenticated candidate profile.
- **Headers**: `Authorization: Bearer <token>`
- **Response**: `200 OK` with `{id, user_id, phone, name, email, created_at, last_login}`, `401 Unauthorized` if token missing or invalid.

#### `POST /auth/logout` and `POST /api/auth/logout`
Logs out candidate and invalidates session.
- **Response**: `200 OK` with status `"success"`.

#### `GET /dashboard` and `GET /api/dashboard`
Returns comprehensive dashboard data for authenticated user: user stats, recent 5 sessions with score badges, chronological score trend, and role breakdown.
- **Headers**: `Authorization: Bearer <token>`
- **Response**: `200 OK` with `{user: {name, phone, total_interviews, avg_score}, recent_sessions: [...], score_trend: [...], role_breakdown: [...]}`, `401 Unauthorized` if unauthenticated.

---

### 1.6 Resume Management & Personalization (FEATURE-2)

#### `POST /resume/upload` and `POST /api/resume/upload`
Uploads a candidate resume (PDF or DOCX, max 5MB), extracts raw text, parses experience/skills via LLM into structured JSON, and activates the resume.
- **Headers**: `Authorization: Bearer <token>`
- **Request Body**: `multipart/form-data` with `file`.
- **Response**: `200 OK` with `{id, filename, raw_text, raw_text_length, parsed_json}`, `400 Bad Request` if file too large (>5MB) or invalid format.

#### `GET /resume/me` and `GET /api/resume/me`
Retrieves authenticated candidate's active parsed resume.
- **Headers**: `Authorization: Bearer <token>`
- **Response**: `200 OK` with `{id, filename, uploaded_at, parsed_json}`, `404 Not Found` if no active resume found.

---

## 2. WebSocket Protocol (`/ws/interview/{session_id}`)

### 2.1 Connection Constraints & Limits
- **Path**: `/ws/interview/{session_id}`
- **Maximum Text Message Size**: 10 MB (`max_ws_message_bytes`). Oversize messages receive `MESSAGE_TOO_LARGE` error.
- **Maximum Audio Chunk Size**: 512 KB (`max_audio_chunk_bytes`). Oversize chunks receive `CHUNK_TOO_LARGE` error.
- **Maximum Concurrent Sessions**: 3 concurrent sessions per `device_id`. 4th session receives `CONCURRENT_LIMIT_REACHED` error.

---

### 2.2 Client-to-Server Messages

#### 1. `start_session`
Sent once upon WebSocket connection to configure session parameters.
```json
{
  "type": "start_session",
  "role": "Software Developer",
  "level": "1-3 years",
  "language": "English",
  "length": "5 minutes",
  "difficulty": "adaptive",
  "voice": "af_heart",
  "device_id": "anon-uuid-5678",
  "consent": true,
  "resume": "Optional candidate resume text up to 6000 chars",
  "jd": "Optional job description up to 6000 chars"
}
```

#### 2. Binary Audio Chunk
Raw 16-bit PCM binary frame at 16,000 Hz, mono (typically 512–2048 samples). Streamed directly from microphone AudioContext when state is `listening`.

#### 3. Base64 Audio Chunk (`audio_chunk`)
Alternative JSON transport for audio:
```json
{
  "type": "audio_chunk",
  "data": "<base64_encoded_pcm16_bytes>"
}
```

#### 4. `user_done`
Emitted when candidate presses the "Done" button before the 4.0s VAD silence timeout expires.
```json
{
  "type": "user_done"
}
```

#### 5. `client_turn_metrics`
Telemetry sent by client reporting actual browser audio playback start timestamp:
```json
{
  "type": "client_turn_metrics",
  "turn_id": 1,
  "t_first_audio_scheduled": 1792400123.456,
  "headline_latency": 1.482
}
```

#### 6. `end_interview`
Signals manual termination of the interview; triggers report generation.
```json
{
  "type": "end_interview"
}
```

#### 7. `delete_data`
Requests immediate hard purge of all session data:
```json
{
  "type": "delete_data"
}
```

---

### 2.3 Server-to-Client Messages

#### 1. `state_change`
Notifies client of interviewer state machine transitions: `idle`, `speaking`, `listening`, `thinking`.
```json
{
  "type": "state_change",
  "state": "listening",
  "turn_id": 1,
  "question_id": "q_1"
}
```

#### 2. `vad_pause` and `vad_resume`
Transmits candidate speech pauses or resumption indicators:
```json
{
  "type": "vad_pause",
  "turn_id": 1,
  "hint": "Still listening... press Done to continue now"
}
```

#### 3. `interviewer_reply`
Transmits text transcript of the interviewer's spoken response:
```json
{
  "type": "interviewer_reply",
  "turn_id": 1,
  "question_id": "q_1",
  "text": "What steps do you take to troubleshoot latency spikes in PostgreSQL?",
  "final": true
}
```

#### 4. `tts_audio_chunk`
Streams synthesized sentence audio for browser playback:
```json
{
  "type": "tts_audio_chunk",
  "turn_id": 1,
  "question_id": "q_1",
  "voice": "af_heart",
  "audio_base64": "<base64_wav_bytes>",
  "sentence_idx": 1,
  "sentence_text": "What steps do you take to troubleshoot latency spikes?",
  "is_ack": false,
  "is_last": true
}
```

#### 5. `report_ready`
Emitted upon completion of interview scoring with full evaluation results:
```json
{
  "type": "report_ready",
  "session_id": "sess_a1b2c3d4e5f6",
  "scores": {
    "overall": 84.5,
    "relevance": 85.0,
    "depth_and_evidence": 82.0,
    "structure_and_clarity": 88.0,
    "professionalism": 85.0
  },
  "scores_10": {
    "relevance": 8.5,
    "depth_and_evidence": 8.2,
    "structure_and_clarity": 8.8,
    "professionalism": 8.5
  },
  "coverage_summary": "Answered 4 of 5 planned questions.",
  "strengths": ["Clear STAR structure", "Specific metric citations"],
  "improvements": ["Elaborate on edge-case recovery strategies"]
}
```

#### 6. `error`
Standardized error format emitted when limits are exceeded or malformed inputs are received:
```json
{
  "type": "error",
  "code": "CHUNK_TOO_LARGE | MESSAGE_TOO_LARGE | CONCURRENT_LIMIT_REACHED | INVALID_INPUT",
  "message": "Human-readable descriptive error explanation."
}
```
