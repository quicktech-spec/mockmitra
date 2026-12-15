# Voice Pipeline Diagnostic (2026-12-15)

## Part 1: Evidence from Failed Session `sess_1797327691411_0urd6y`
- `logs/tracer_sess_1797327691411_0urd6y.json`: `[]`
- `logs/app.log` (2026-12-15 15:00-15:12):
  ```
  2026-12-15 15:11:58,268 INFO ai_interviewer.evaluator Session sess_1797327691411_0urd6y has 0 scorable turns. Returning safe 0/100 default.
  2026-12-15 15:11:58,355 INFO ai_interviewer.ws Saved turn latency tracer to C:\Users\shubh\Documents\ai-interviewer\logs\tracer_sess_1797327691411_0urd6y.json
  2026-12-15 15:11:58,377 INFO ai_interviewer.ws Saved practice history summary for session sess_1797327691411_0urd6y (device_id=anonymous_device)
  ```
- `data/interviews.db` (`mode=ro`):
  - `interview_sessions`: `[]`
  - `interview_turns` count: `0`
- `"0 scorable turns"` source: `backend/interview/evaluator.py:1376`
- State changes (`backend/ws_handler.py:125-134`): `set_state` logs to `self.tracer.log_event("STATE_CHANGE", ...)` (`logs/tracer_<session_id>.json`), **not** to `logger.info` (`logs/app.log`).

## Part 2: Voice Protocol Map
- `frontend/src/App.jsx:803,1062`: `navigator.mediaDevices.getUserMedia({ audio: true })`
- `frontend/src/App.jsx:806-807,1065-1066,1312-1313`: `window.AudioContext || window.webkitAudioContext`
- `backend/ws_handler.py:140`: `speak_text(...)` -> sends `tts_audio_chunk` (`ws_handler.py:208`) and `question_text` (`ws_handler.py:690`)
- `backend/ws_handler.py:1205,1279`: `self.vad_detector.process_chunk(chunk)` -> `handle_candidate_answer_done(..., mode="vad_end")` (`ws_handler.py:1236,1310`)
- `backend/ws_handler.py:1325`: `end_answer` ("Done" button) -> `handle_candidate_answer_done(..., mode="done_button", vad_wait_s=0.0)`
- `backend/ws_handler.py:579,846`: `self.stt_adapter.transcribe(...)`

## Part 3 & 4: Automated Chromium E2E (Fake Mic)
- `S1-S12`: **NOT MEASURED** — `playwright` is not installed in `.venv` (`ModuleNotFoundError: No module named 'playwright'`) and `npx.ps1` is blocked by PowerShell ExecutionPolicy.
- Existing 16 kHz WAV fixtures found in `data/accuracy_benchmarks/en_sample_1.wav`..`en_sample_5.wav`.

## Part 5: Owner Environment Checks
- Windows `AudioEndpoint` (`OK` status):
  - `Microphone Array (Intel® Smart Sound Technology for Digital Microphones)` (`OK`)
  - `Speakers (Realtek(R) Audio)` (`OK`)
- Backend was started with `--host 0.0.0.0 --port 8000`; frontend was started with `--host 0.0.0.0 --port 5173` and accessed at `http://localhost:5173/` (secure context for `getUserMedia`).
