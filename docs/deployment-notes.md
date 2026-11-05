# Production Deployment & Hosting Notes

This guide outlines essential operational considerations, infrastructure configuration, security requirements, and provider constraints necessary before hosting the AI Voice Mock-Interviewer application for multiple concurrent users.

---

## 1. Networking, Reverse Proxy & SSL/TLS (HTTPS & WSS)

In a multi-user deployment, the browser client **requires HTTPS** for microphone access (`navigator.mediaDevices.getUserMedia()` is blocked by modern browsers on non-localhost HTTP origins).

### 1.1 Reverse Proxy (Nginx Example)
Configure Nginx or Caddy to terminate SSL/TLS, route REST requests to port 8000, and handle WebSocket upgrade headers properly:

```nginx
server {
    listen 443 ssl http2;
    server_name interview.yourdomain.com;

    ssl_certificate /etc/letsencrypt/live/interview.yourdomain.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/interview.yourdomain.com/privkey.pem;
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_ciphers HIGH:!aNULL:!MD5;

    # Maximum WebSocket & request body upload size
    client_max_body_size 15M;

    # REST API endpoints
    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    # WebSocket Upgrade endpoint
    location /ws/ {
        proxy_pass http://127.0.0.1:8000/ws/;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_read_timeout 300s;
        proxy_send_timeout 300s;
    }
}
```

---

## 2. Environment Variables & Secret Handling

1. **Strict Key Isolation**:
   - Upstream API credentials (`GROQ_API_KEY`, `GROQ_API_KEY_2`, `GEMINI_API_KEY`, etc.) must be stored exclusively in a secure `.env` file or environment manager (e.g. AWS Secrets Manager, HashiCorp Vault, Kubernetes Secrets).
   - Never check `.env` into version control. Ensure `.env` is listed in `.gitignore` and `.dockerignore`.
2. **File Permissions**:
   - Ensure the `.env` file on host is readable only by the dedicated runtime user: `chmod 600 .env`.
3. **Secret Redaction**:
   - The application enforces automatic redaction filters across all loggers (`SecurityAndTraceLogFilter`), replacing any API key pattern or Bearer token with `[REDACTED]`.

---

## 3. Provider Rate Limits & Concurrency Ceilings

The system operates within strict upstream provider limits on Groq Cloud:

| Model | Purpose | Rate Limit | Daily Limit | Concurrency Impact |
| :--- | :--- | :---: | :---: | :--- |
| **`whisper-large-v3-turbo`** | Real-time STT | **20 RPM** | 2,000 RPD | **Hard system concurrency ceiling: 20 requests/minute**. |
| **`qwen/qwen3.8-27b`** | Primary Chat & Scoring | **30 RPM** | 1,000 RPD | Supports ~4–6 concurrent active interviews. |
| **`openai/gpt-oss-20b`** | Conversational Follow-up | **30 RPM** | 1,000 RPD | Dynamic fallback routing when primary is cooling. |
| **`openai/gpt-oss-120b`** | Final Evaluation Report | **30 RPM** | 1,000 RPD | Asynchronous post-interview generation. |

### Concurrency Ceiling Calculations
Because Whisper transcription is invoked once per candidate turn (and during speculative pause processing), **a single Groq API key cannot support more than 4–5 concurrent active interviews** without hitting the 20 RPM ceiling.

**Recommendations for Scale**:
1. Multi-key pool rotation: Configure `GROQ_API_KEY`, `GROQ_API_KEY_2`, and `GROQ_API_KEY_3` across distinct Groq organizations to linearly scale RPM capacity.
2. In-memory session concurrency cap: By default, the app caps each client IP / device to 3 concurrent sessions and 10 session starts per minute.

---

## 4. User Identity & Authentication Model

> [!WARNING]
> The current system uses an anonymous `device_id` (stored in browser `localStorage`) for practice history and progress tracking.
>
> - **`device_id` is NOT an authentication mechanism**: Any client possessing a given `device_id` UUID can retrieve its associated practice history and reports.
> - **No User Accounts / RBAC**: Before deploying to untrusted public environments, integrate an enterprise authentication layer (e.g. OAuth 2.0, OpenID Connect, Auth0, or Supabase Auth) to issue signed JWTs.
> - Map authenticated user IDs to the existing `organization_id` and `user_id` database columns.

---

## 5. Data Retention & Privacy Compliance (GDPR)

1. **Audio Retention Window**:
   - By default, candidate microphone audio recordings are deleted after 7 days (`retention.audio_days: 7`).
   - Run a daily cron job calling `backend.db.database.purge_expired_audit_audio()` to enforce the retention window.
2. **Right to Erasure (Hard Delete)**:
   - Candidates can trigger immediate data deletion using the `DELETE /api/session/{session_id}` or `DELETE /history/{session_id}` endpoints.
   - Hard deletion purges:
     - All database rows (session record, transcript turns, evaluation scores, practice history).
     - Recorded audio WAV files in `data/audio/`.
     - Generated markdown reports in `reports/`.
     - Execution tracer logs in `logs/session_*.log`.
3. **No PII in LLM Calls**:
   - The system redacts resume and job description candidate PII before logging and evaluator context injection.
