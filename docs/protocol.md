# Real-Time Voice WebSocket Protocol Specification

## 1. Overview
The AI Mock-Interviewer backend provides real-time, low-latency, full-duplex conversational voice interaction over WebSockets using FastAPI.

- **WebSocket URL:** `ws://localhost:8000/ws/interview/{session_id}`
- **Audio Format:** 16,000 Hz, 16-bit Linear PCM, Single-channel (Mono), Little-endian.
- **Framing:** 20ms to 50ms chunks (typically 30ms = 480 samples = 960 bytes).
- **Control & Event Messages:** JSON-encoded text frames.

---

## 2. Inbound Client Messages (Client -> Server)

### 2.1 `start_session`
Initializes the interview plan and kicks off the warm-up question.
```json
{
  "type": "start_session",
  "role": "Software Developer",
  "level": "1-3 years",
  "language": "English",
  "length": "5 minutes",
  "jd": "Optional job description text...",
  "organization_id": "org_default",
  "user_id": "usr_candidate_1",
  "consent": true
}
```
*Note:*
- If `consent` is missing or `false`, the server rejects the session immediately with error code `CONSENT_REQUIRED`.
- `organization_id` defaults to `"default_org"` and `user_id` defaults to `"anonymous_user"` if omitted.
- Maximum character limits: `role` $\le 100$, `jd` $\le 5000$. Exceeding inputs are rejected with `INPUT_TOO_LONG`.
- If the organization has reached `daily_cost_cap_usd` in `config.yaml`, the server rejects the session with `DAILY_COST_CAP_EXCEEDED`.

### 2.2 Audio Stream (Binary Frame or JSON)
Audio chunks can be transmitted in two formats:
1. **Raw Binary Frame (Preferred):** Raw PCM16 bytes sent directly as a WebSocket binary frame.
2. **JSON Frame:**
```json
{
  "type": "audio_chunk",
  "data": "<base64_encoded_pcm16_bytes>"
}
```

### 2.3 `end_answer`
Manually forces end-of-speech detection without waiting for the 1.5s VAD silence window.
```json
{
  "type": "end_answer"
}
```

### 2.4 `interrupt`
Signals that the user started speaking or clicked interrupt while the AI interviewer is speaking. The server ceases audio streaming in $< 300$ ms.
```json
{
  "type": "interrupt"
}
```

### 2.5 `end_interview`
Gracefully wraps up the session early, triggers comprehensive final evaluation, and generates `reports/session_<id>.md`.
```json
{
  "type": "end_interview"
}
```

### 2.6 `delete_data`
Purges all database records, turns, evaluations, questions, and generated markdown reports associated with this session.
```json
{
  "type": "delete_data"
}
```

---

## 3. Outbound Server Events (Server -> Client)

### 3.1 `state_change`
Synchronizes the 5 visual interface states (`idle`, `listening`, `thinking`, `speaking`, `error`).
```json
{
  "type": "state_change",
  "state": "speaking"
}
```

### 3.2 `question_meta`
Metadata regarding current question index, total expected questions, and current difficulty level.
```json
{
  "type": "question_meta",
  "question_no": 1,
  "total_questions": 5,
  "difficulty": 2
}
```

### 3.3 `candidate_caption`
Transcribed speech recognized by Groq Whisper STT.
```json
{
  "type": "candidate_caption",
  "text": "I implement client-side exponential backoff with Redis queueing.",
  "final": true
}
```

### 3.4 `interviewer_caption`
The interviewer's spoken response or follow-up question.
```json
{
  "type": "interviewer_caption",
  "text": "Got it. How do you handle cache invalidation in that Redis setup?",
  "final": true
}
```

### 3.5 `tts_audio_chunk`
Synthesized speech audio chunks streamed sentence-by-sentence.
```json
{
  "type": "tts_audio_chunk",
  "turn_id": 1,
  "question_id": "q_1",
  "voice": "af_heart",
  "audio_base64": "<base64_audio_chunk>",
  "sentence_idx": 0,
  "sentence_text": "Welcome to your interview today.",
  "is_last": false
}
```
*Note on Audio Formats:* `audio_base64` carries standard 24 kHz 16-bit mono PCM WAV (when generated via Kokoro-ONNX local synthesis) or MP3 (when using cloud Edge-TTS fallback). Both formats are natively decoded by the browser client via Web Audio API `AudioContext.decodeAudioData(arrayBuffer)` with sub-millisecond decode latency and zero transcoding overhead.

### 3.6 `report_ready`
Notifies client that final evaluation and markdown report have been compiled.
```json
{
  "type": "report_ready",
  "session_id": "session_12345",
  "report_path": "reports/session_session_12345.md",
  "scores": {
    "relevance": 4.5,
    "depth_and_evidence": 4.0,
    "structure_and_clarity": 4.0,
    "professionalism": 4.0,
    "overall": 82.5
  }
}
```

### 3.7 `error`
Standardized error notifications.
```json
{
  "type": "error",
  "code": "DAILY_COST_CAP_EXCEEDED",
  "message": "Daily cost cap of $5.00 exceeded ($5.23 spent today). New sessions are paused until tomorrow."
}
```

Standard Error Codes:
- `CONSENT_REQUIRED`: Candidate consent was not granted.
- `INPUT_TOO_LONG`: `role` or `jd` exceeds allowed maximum length.
- `DAILY_COST_CAP_EXCEEDED`: Organization or global daily spend cap reached.
- `MALFORMED_JSON`: Inbound payload could not be parsed.
- `SESSION_NOT_FOUND`: Referenced session ID does not exist or belongs to another organization.

---

## 4. State Transition Lifecycle
```
[Client Connects] 
       │
       ▼
[IDLE] ──(start_session with consent:true)──> [SPEAKING (Warm-up Q)]
                                                    │
                                             (TTS finished)
                                                    │
                                                    ▼
                                            [LISTENING (Mic/VAD)]
                                                    │
                                          (Speech + 1.5s silence)
                                                    │
                                                    ▼
                                            [THINKING (STT & LLM)]
                                                    │
                                          (Engine decision ready)
                                                    │
                                                    ▼
                                            [SPEAKING (Streaming TTS)]
                                             │               │
                                   (Interrupt)               (Sentence done)
                                             │               │
                                             └───────┬───────┘
                                                     ▼
                                            [LISTENING / COMPLETED]
```
