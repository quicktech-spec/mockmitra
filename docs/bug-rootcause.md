# Root Cause Analysis: Real-Session Live-Flow Bugs (B1 – B5)

**Date & Time:** `2026-10-22 10:15:00 UTC`  
**Configuration Tested:** Role: `Customer Support` | Level: `1-3 years` | Language: `English` | Duration: `5 minutes`  
**Evidence Artifacts:**
- Screenshot: [`docs/screenshots/bug_reproduction_results.png`](file:///C:/Users/shubh/Documents/ai-interviewer/docs/screenshots/bug_reproduction_results.png)
- Raw Telemetry Dump: [`docs/bug_reproduction_data.json`](file:///C:/Users/shubh/Documents/ai-interviewer/docs/bug_reproduction_data.json)
- Live Browser Reproduction Script: [`frontend/scripts/reproduce_bugs_and_collect_evidence.js`](file:///C:/Users/shubh/Documents/ai-interviewer/frontend/scripts/reproduce_bugs_and_collect_evidence.js)

---

## 1. Executive Summary of Root Causes

| Bug ID | Description | Root Cause Mechanism | Evidence & Code Location |
|:---|:---|:---|:---|
| **B1** | Customer Support selected, but on-screen questions were about hiring/HR | 1. `backend/interview/planner.py` injects randomized `focus_angles`. Angle `"team mentorship, coaching, and onboarding junior members"` was injected for a junior 1-3 years support role.<br>2. In `backend/interview/engine.py` line 120, YAML fallback defaults to `sales_executive.yaml` when `customer_support.yaml` is absent. | [`backend/interview/planner.py:229`](file:///C:/Users/shubh/Documents/ai-interviewer/backend/interview/planner.py#L229)<br>User Session DB: `"Welcome! Given your interest in team growth, what specific onboarding technique do you believe is most impactful for new hires?"` |
| **B2** | Spoken question was Sales while screen showed Hiring question | Two decoupled question systems ran simultaneously:<br>1. Backend WebSocket streamed caption and Edge-TTS for the Planner's question.<br>2. Frontend `App.jsx` loaded `questionBank.js` which has NO `Customer Support` key and falls back to `Sales Executive`.<br>3. `App.jsx` called browser `window.speechSynthesis.speak()` with the Sales question, while the caption showed the backend question. | [`frontend/src/questionBank.js:150`](file:///C:/Users/shubh/Documents/ai-interviewer/frontend/src/questionBank.js#L150)<br>[`frontend/src/App.jsx:376`](file:///C:/Users/shubh/Documents/ai-interviewer/frontend/src/App.jsx#L376)<br>[`frontend/src/App.jsx:581`](file:///C:/Users/shubh/Documents/ai-interviewer/frontend/src/App.jsx#L581) |
| **B3** | Clicking "Done" did not advance the question | When "Done" was clicked without speech (or short silence), `backend/ws_handler.py` sent raw PCM bytes to `stt_adapter.transcribe()`, which crashed with `soundfile.read() Error: Format not recognised`. The backend caught this as `TURN_ERROR`, reverted to `listening`, and never advanced the question. | [`backend/ws_handler.py:325`](file:///C:/Users/shubh/Documents/ai-interviewer/backend/ws_handler.py#L325)<br>Live WS frame: `{ type: 'error', code: 'TURN_ERROR', message: 'Error opening BytesIO: Format not recognised.' }` |
| **B4** | Voice breaking up and switching from female to male mid-interview | Dual-audio collision:<br>1. Backend streamed Edge-TTS `en-IN-NeerjaNeural` (Female).<br>2. Frontend `App.jsx` called `window.speechSynthesis` (Desktop OS default voice on Windows: Microsoft David/Mark - Male).<br>3. Both audio players executed concurrently, causing `[AudioPlayer] EncodingError: Unable to decode audio data` and gender switching. | [`frontend/src/App.jsx:307`](file:///C:/Users/shubh/Documents/ai-interviewer/frontend/src/App.jsx#L307)<br>[`config.yaml:tts_voice_en`](file:///C:/Users/shubh/Documents/ai-interviewer/config.yaml)<br>Live Console: `[AudioPlayer] Error decoding audio chunk` |
| **B5** | Results showed 78.5/100 "based on 2 candidate responses" despite 0 answers | 1. Backend correctly evaluated 0 scorable answers and sent `scores: { overall: null, ... }`.<br>2. `App.jsx` line 1091 has hardcoded nullish fallback: `{evaluationReport?.scores?.overall ?? (recordedTurns.length > 0 ? '78.5' : '--')}`.<br>3. Tapping Done added 2 items to `recordedTurns`, triggering `'78.5'` and default dimension scores (`4.0, 3.8, 4.0, 4.2`).<br>4. Frontend never queried `GET /api/session/{sessionId}/report`. | [`frontend/src/App.jsx:1091`](file:///C:/Users/shubh/Documents/ai-interviewer/frontend/src/App.jsx#L1091)<br>[`frontend/src/App.jsx:1100`](file:///C:/Users/shubh/Documents/ai-interviewer/frontend/src/App.jsx#L1100)<br>Live DOM: `Results Overall Score: "78.5"` |

---

## 2. Evidence Collected

### A. Start-Session Payload
- **Frontend Sent (over WebSocket):**
```json
{
  "type": "start_session",
  "role": "Customer Support",
  "level": "1-3 years",
  "language": "English",
  "length": "5 minutes",
  "jd": "",
  "consent": true
}
```
- **Backend Received:**
  - `role`: `"Customer Support"`
  - `level`: `"1-3 years"`
  - `language`: `"English"`
  - `has_consent`: `True`
  - Session ID generated: `sess_1792644242762_04mlq5` (Reproduction) / `sess_1792643449627_km9eeg` (User's actual session).

### B. Planner Return & YAML Fallback Path
- In user session `sess_1792643449627_km9eeg`:
  - Planner model (`qwen/qwen3.8-27b`) succeeded, but was forced by prompt focus angle (`team mentorship, coaching, and onboarding junior members`) to generate:
    `"Welcome! Given your interest in team growth, what specific onboarding technique do you believe is most impactful for new hires?"`
- In `backend/interview/engine.py` line 119:
  - If YAML fallback is triggered: `data/questions/customer_support.yaml` does not exist.
  - Hardcoded fallback in `_load_question_bank`:
    ```python
    if not os.path.exists(yaml_path):
        yaml_path = os.path.join(base_dir, "data", "questions", "sales_executive.yaml")
    ```
    This caused any unknown role to load Sales Executive questions.
- In `frontend/src/questionBank.js` line 150:
  - `const roleBank = QUESTION_BANK[role] || QUESTION_BANK['Sales Executive'];`
  - Customer Support defaulted directly to Sales Executive in the frontend.

### C. Captions vs Spoken Audio per Turn
- **Turn 1 (Reproduction):**
  - Caption Sent by Backend: `"Welcome! What specific aspect of turning angry customers into loyal advocates excites you most about this role?"`
  - TTS Sent by Backend: Edge-TTS `en-IN-NeerjaNeural` (Female).
  - Spoken Audio Triggered by Frontend (`speakQuestion`):
    `"Hello! Welcome to the interview. Could you briefly summarize your sales background and the typical deal sizes you've managed?"` via `window.speechSynthesis` (Desktop OS Male Voice).
  - Result: Dual simultaneous speech playback.

### D. Audio Glitching & Voice Switching (B4)
- Backend uses `StreamingTTSManager` with `en-IN-NeerjaNeural`.
- Frontend `App.jsx` has its own redundant `speakQuestion()` method calling `window.speechSynthesis.speak()`.
- On Windows, `SpeechSynthesis` defaults to a local SAPI5 male voice ("Microsoft David" or "Microsoft Mark").
- When the frontend and backend both try to drive speech:
  1. The male voice speaks the Sales question.
  2. The female Edge-TTS voice streams MP3 chunks over WebSocket.
  3. The `AudioPlayer` fails to decode overlapping chunks: `[AudioPlayer] Error decoding audio chunk: EncodingError: Unable to decode audio data`.

### E. Done Button Stalling (B3)
- When user clicks "Done" after silence or without speaking:
  - Frontend sends `{ type: "end_answer" }`.
  - Backend retrieves audio from `vad_detector.get_audio_bytes()`.
  - If silence was recorded, the bytes are raw unheadered PCM or an empty buffer.
  - `stt_adapter.transcribe()` attempts to read it with `soundfile.read(io.BytesIO(audio_bytes))`.
  - `soundfile` raises: `Format not recognised`.
  - `ws_handler.py` catches exception as `TURN_ERROR` and resets state to `listening`.
  - Result: No turn advancement, no new question, no caption update. UI remains frozen on Question 1.

### F. Results Screen Stale Score 78.5 (B5)
- Session: `sess_1792644242762_04mlq5`
- Backend Evaluation on 0 candidate turns:
  ```json
  "scores": {
    "relevance": null,
    "depth_and_evidence": null,
    "structure_and_clarity": null,
    "professionalism": null,
    "overall": null
  }
  ```
- Database check: No row inserted into `interview_evaluations` because `evaluator.evaluate()` was called without passing `db_session`.
- Frontend DOM rendering:
  - Overall Score: `78.5` (from `App.jsx:1091`)
  - Coverage: `Score based on 1 candidate response(s)` (from `App.jsx:1085`)
  - Dimensions: `Relevance: 4.0`, `Depth: 3.8`, `Structure: 4.0`, `Professionalism: 4.2` (from `App.jsx:1100-1103`)
- Result: Candidate who said nothing received a passing score of 78.5/100 based on fabricated fallback constants.

---

## 3. Required Fix Architecture (F1 – F5)

1. **F1 Role Single Source of Truth:**
   - Eliminate hardcoded Sales Executive fallbacks in `questionBank.js` and `engine.py`.
   - Add dedicated `customer_support.yaml` question bank.
   - Filter `focus_angles` in `planner.py` to match the target seniority level (e.g. do not ask a 1-3 years candidate about onboarding or hiring).
   - If Planner fails: retry once, then load the role's YAML or build a role-specific general plan with the role name and role domain questions. Never load another role.
2. **F2 Turn Sync & Identification:**
   - Attach monotonic `turn_id` and `question_id` to every event (`interviewer_caption`, `tts_audio_chunk`, `state_change`, `question_meta`).
   - Server sources TTS text and caption from the exact same question object.
   - Frontend drops any audio or caption matching a stale `turn_id` and purges its playback queue on turn transition.
3. **F3 Resilient "Done" Button:**
   - Send `end_answer` with current `turn_id`.
   - UI immediately shows `Thinking`.
   - Server checks audio buffer: if empty or silent, responds with `"I didn't catch that, please answer again."`
   - If two empty answers occur consecutively, server marks the turn skipped and advances to next question. Never stay silent or throw `TURN_ERROR`.
4. **F4 Voice Consistency & Dual-Playback Removal:**
   - Completely remove `window.speechSynthesis` from the interview loop in `App.jsx`.
   - TTS audio must ONLY be generated and streamed by the backend Edge-TTS engine.
   - Store session voice in `InterviewSession` and keep it identical across all turns.
5. **F5 Results Screen Integrity:**
   - Fetch evaluation directly from `GET /api/session/{sessionId}/report`.
   - Remove hardcoded `78.5`, `4.0`, `3.8` fallbacks in `App.jsx`.
   - If `overall === null` or scorable turns == 0, render `"No answers were scored, so there is no score"` with no numerical score.
   - Pass `db` session to `evaluator.evaluate()` in `ws_handler.py` so database rows are properly persisted.
