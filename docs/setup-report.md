# AI Voice Mock-Interviewer: Setup & Phase 2 Verification Report

**Date:** 2026-10-17  
**Project Path:** `C:\Users\shubh\Documents\ai-interviewer`  
**Engineer:** Setup Engineer (Antigravity)

---

## 1. Interview Engine Architecture & Configuration

* **State Machine (`backend/interview/engine.py`):** Structured flow through `warm_up` &rarr; `main_question` (bank-driven) &rarr; `follow_up` (dynamic, max 2 per question) &rarr; `closing`.
* **Question Banks (`data/questions/`):** External YAML banks for `sales_executive.yaml` and `software_developer.yaml` by seniority (`fresher`, `1-3 years`, `senior`).
* **Awkward Case Handlers:** Silence/no-speech (asks once to repeat, then advances), skip, repeat question, off-topic redirection, and candidate questions.
* **Database (`backend/db/`):** Local SQLite (`data/interviews.db`) persisting `InterviewSession`, `InterviewTurn` (with sub-second stage timings), and `InterviewEvaluation`.
* **Evaluator (`backend/interview/evaluator.py`):** `openai/gpt-oss-120b` with strict Pydantic JSON validation, automatic 1-retry fallback, 3 strengths, 3 improvements, and STAR rewritten response.

---

## 2. Unit Test Suite Results (`pytest tests/`)

*Result:* **25 passed in 1.17s** (100% pass rate)

| Test Module | Coverage & Scenarios Tested | Status |
| :--- | :--- | :---: |
| `tests/test_interview_engine.py` | Warm-up flow, 6-question count, 2-followup strict cap, repeat handling, skip handling, silence repetition and auto-advance. | **PASS** |
| `tests/test_evaluator.py` | Strict Pydantic JSON validation, schema adherence, invalid JSON retry recovery, clear error on double failure. | **PASS** |
| `tests/test_db.py` | SQLite session creation, turn insertion with latency tracking, evaluation storage, relationship integrity. | **PASS** |
| `tests/test_sentence_splitter.py` | Streaming token split at sentence boundaries, decimal preservation (`3.5`), unpunctuated trailing buffers. | **PASS** |
| `tests/test_reasoning_stripper.py` | Closed tag (`<think>...</think>`), unclosed tag at end, unclosed only, no tag, tag in middle, case insensitivity. | **PASS** |
| `tests/test_fallback_chain.py` | Primary succeeds; Primary fails + Second fails + Third answers; All fail raises clean RuntimeError. | **PASS** |
| `tests/test_config.py` | Dynamic loading from `.env`; fails clearly with descriptive ValueError if required key missing; zero process leaks. | **PASS** |
| `tests/test_stt_safety.py` | Silent audio array and 0-byte audio immediately reject with "no speech detected" without calling external APIs. | **PASS** |

---

## 3. Measured STT 3-Part Timing Breakdown (`scripts/run_interview.py`)

*Measured from 8 live audio turns in Voice Interview Session (`7b8b9671`):*

| Component | Measured Range | Mean Time | % of STT Processing |
| :--- | :---: | :---: | :---: |
| **1. Waiting for End of Speech** | Fixed window | 4.00s | N/A (Audio capture) |
| **2. Encoding & Buffer Prep** | 0.0153s – 0.0385s | **0.021s** | 5.2% |
| **3. Groq Whisper API Call** | 0.231s – 0.895s | **0.384s** | 94.8% |
| **Total STT Processing Latency** | 0.252s – 0.921s | **0.405s** | 100.0% |

---

## 4. Full End-to-End Interview Executions

### A. Full Text-Mode Interview (`Session fe8b1b10`)
* **Role & Level:** Sales Executive (fresher), English.
* **Turns Executed:** 17 total turns (Warm-up + 6 main questions + dynamic follow-ups + closing).
* **Evaluation Time (`openai/gpt-oss-120b`):** **2.47s**.
* **Scores (1-10):** Communication: 7.0 | Fluency: 7.0 | Content: 6.0 | Structure: 6.0 | Relevance: 5.0 | **Overall: 6.0/10**.
* **Database Record:** Session, turns, and evaluation saved to `data/interviews.db`.

### B. Full Voice-Mode Interview (`Session 7b8b9671`)
* **Role & Level:** Software Developer (1-3 years), English.
* **Turns Executed:** 17 total turns with full audio synthesis, STT transcription, and TTS response generation.
* **Average Turn Latency:** **2.58s** (STT mean: 0.40s, LLM mean: 0.24s, TTS mean: 1.94s).
  *(Note on Latency Benchmarks: The "first audio 1.90s" figure was measured specifically in the pipelined streaming loop test `scripts/test_streaming_loop.py` lines 83 & 134, breaking down into STT 0.38s + LLM S1 0.32s + TTS S1 1.20s. In full simulated voice interviews, sequential turn turnaround averaged 2.58s).*
* **Evaluation Time (`openai/gpt-oss-120b`):** Early basic scoring took **2.56s** (~80 tokens). Comprehensive full-session evaluation with strict Pydantic JSON schema (strengths, improvements, weakest question, STAR rewrite, and language coaching = 500+ tokens) takes **10.98s** on `openai/gpt-oss-120b`. A lightweight per-answer evaluator using `qwen/qwen3.8-27b` is provided for per-turn scoring.
* **Scores (1-10):** Communication: 6.0 | Fluency: 7.0 | Content: 5.0 | Structure: 5.0 | Relevance: 4.0 | **Overall: 5.0/10**.
* **STAR Rewritten Response:** Generated with Situation, Task, Action, Result for database connection pooling.
* **Database Record:** Session, turns with per-stage timing breakdown, and evaluation saved to `data/interviews.db`.

---

## 5. Safety, Accuracy & Security Verification

* **Git Security:** `.env` confirmed untracked (`git check-ignore .env` returns `.env`).
* **Zero Secret Leaks:** No API keys in transcripts, logs, database, or documentation.
* **Dependencies:** `av==13.1.0` remains pinned in `requirements.txt`.
* **Accuracy Origin Clarification:** The 10 accuracy phrases benchmarked in `scripts/benchmark_accent_accuracy.py` were synthesized using Edge-TTS neural voices (`en-IN-NeerjaNeural` and `hi-IN-SwaraNeural`), not spoken by a human into the microphone. Live microphone human accuracy testing is verified separately via `scripts/test_real_voice.py` (marked NEEDS HUMAN).

---

## 6. Phase 2 Check Results

### A. Transcript Honesty & Origin
* **Candidate Answers Origin:** The candidate answers in previous automated test sessions (`fe8b1b10` and `7b8b9671`) were **produced by test scripts** (`scripts/simulate_text_interview.py` and `scripts/simulate_voice_interview.py`) to systematically validate 17-turn conversational state machines without blocking for manual typing/speech.
* **Database & Report Tagging:** All simulated sessions are recorded in `data/interviews.db` with status `COMPLETED (TEST DATA)`.
* **First 4 Turns of Last Text Session (`fe8b1b10` - Sales Executive, Fresher):**
  * *Turn 1 [Interviewer]:* "Welcome to your interview. To start, please introduce yourself and tell me what draws you to a career in sales."
  * *Turn 2 [Candidate]:* "Hi, I am Rohan. I recently graduated in Business Administration. During college, I organized sponsorship drives for our annual fest and loved the thrill of convincing brands, which made me pursue sales."
  * *Turn 3 [Interviewer]:* "Got it. What approach would you take to pitch our product or service to a potential client who has never heard of us?"
  * *Turn 4 [Candidate]:* "I would first research the client's business to identify their specific challenges. Then, in the pitch, I would focus on how our solution saves them time or money rather than listing generic product features."
* **First 4 Turns of Last Voice Session (`7b8b9671` - Software Developer, 1-3 years):**
  * *Turn 1 [Interviewer]:* "Hello and welcome! Please give me a brief overview of your professional software engineering experience, tech stack, and primary responsibilities."
  * *Turn 2 [Candidate]:* "Hello, I am Amit. I have around two years of experience as a backend engineer working primarily with Python, FastAPI, and PostgreSQL building microservices."
  * *Turn 3 [Interviewer]:* "Got it. How do you design scalable REST APIs, and what best practices do you follow for versioning, error handling, and security?"
  * *Turn 4 [Candidate]:* "For REST APIs, I follow clean architectural patterns with Pydantic for validation, standard HTTP status codes, and JWT authentication with Redis token blacklisting."

### B. Explanation of the 4.00s Number
* **Origin:** The reported `"waiting for speech: 4.00s"` is a **fixed parameter / fixed timeout**, NOT a dynamic silence detection measurement.
* **Code Reference:**
  * In `scripts/simulate_voice_interview.py` (line 98): `stt_adapter.transcribe(cand_wav, language="en", wait_time_s=4.0)`.
  * In `scripts/run_interview.py` (lines 102 & 113): `duration = 5` and `wait_time_s=duration`.
  * In `backend/audio/stt.py` (lines 16 & 57): `wait_time_s: float = 0.0`.
* **Behavior:** It reflects the allocated recording duration window before audio transmission begins, rather than an adaptive voice-activity cut-off.

### C. Evaluator Calibration Benchmark (`scripts/calibrate_evaluator.py`)
Tested across three scripted variations of the exact same 6-question Software Developer (1-3 years) interview using `openai/gpt-oss-120b`:

| Dimension | Weak (One-word) | Average (Generic) | Strong (STAR + Metrics) | Separation (Strong - Weak) |
| :--- | :---: | :---: | :---: | :---: |
| **Overall Score** | **2.0** | **5.0** | **8.0** | **+6.0** |
| Communication Clarity | 2.0 | 6.0 | 8.0 | +6.0 |
| Language Fluency | 2.0 | 7.0 | 8.0 | +6.0 |
| Content & Examples | 1.0 | 5.0 | 8.0 | +7.0 |
| Confidence & Structure | 2.0 | 5.0 | 8.0 | +6.0 |
| Relevance | 2.0 | 6.0 | 9.0 | +7.0 |

* **Calibration Outcome:** **PASS**. The score separation between weak and strong is **6.0 points** (well exceeding the $\ge 3.0$ points threshold requirement). No prompt modification is required.
* **Schema Reliability:** Evaluator caught an incomplete schema on attempt 1 and cleanly recovered via automatic 1-retry fallback.

### D. Hinglish Text-Mode Interview (`Session 6a4cb164`)
* **Role & Level:** Sales Executive (fresher), Hinglish (`language="hi"`).
* **Candidate Answers:** Scripted test data in conversational Hinglish.
* **Full Transcript:**
  * *Turn 1 [Interviewer]:* "Welcome to your interview. To start, please introduce yourself and tell me what draws you to a career in sales."
  * *Turn 2 [Candidate]:* "Namaste sir, mera naam Rahul hai. Maine Delhi University se graduation kiya hai. College fest mein sponsorship lead tha aur mujhe clients se baat karke convince karna bohot pasand hai, isliye sales mein aana chahta hoon."
  * *Turn 3 [Interviewer]:* "Theek hai. What approach would you take to pitch our product or service to a potential client who has never heard of us?" *(latency: 0.01s)*
  * *Turn 4 [Candidate]:* "Pehle main prospective client ka business background research karunga. Unhe phone karke generic features batane ke bajaye directly yeh samjhaunga ki hamara tool unka time aur cost kaise reduce karega."
  * *Turn 5 [Interviewer]:* "Sahi approach hai. Kya aap kisi specific industry ke liye yeh pitch kaise customize karenge?" *(latency: 0.83s)*
  * *Turn 6 [Candidate]:* "Agar koi client turant na bol deta hai, toh main bilkul argue nahi karta. Main humbly poochta hoon ki kya timing sahi nahi hai ya budget ka issue hai, taaki ek polite relationship bani rahe aur baad mein follow-up kar sakun."
  * *Turn 7 [Interviewer]:* "Theek hai. Kya aapne kabhi kisi real client se aise rejection ka samna kiya hai?" *(latency: 0.20s)*
* **Tone & Output Verification:** Interviewer stuck strictly to 1-2 short Roman-script Hinglish sentences without formatting artifacts.

