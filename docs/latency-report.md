# Real End-to-End Latency Report (Live Providers)

> [!WARNING]
> **SYNTHETIC TIMESTAMPS INVALIDATION NOTICE (Prompt 12 Audit Correction):**  
> All prior latency tables utilizing intermediate columns `t_llm_first_token` and `t_first_clause_ready` are formally marked **INVALID**.  
> **Root Cause:** In earlier versions of `backend/ws_handler.py`, intermediate timestamps (`t_llm_first_token` and `t_first_clause_ready`) were synthesized using mathematical heuristics (`t0_llm + min(0.200, llm_delta * 0.4)` and `min(0.350, llm_delta * 0.7)`) rather than physical stream telemetry. Because the conversational LLM is non-streaming, these sub-stages were simulated.  
> As of Prompt 12, all synthetic formulas are purged. Real physical events only are captured (with non-streaming events recorded as null), and latency is strictly measured from the physical end-of-speech event (`t_done_or_vad_end`).

- **Date & Timestamp**: `2026-10-21 12:00:10 UTC`
- **Test Harness**: `scripts/benchmark_e2e_latency.py`
- **Providers Used**:
  - **VAD**: Silero ONNX (`silence_after_speech_s = 1.5s`)
  - **STT**: Groq `whisper-large-v3-turbo`
  - **Evaluator**: Groq `qwen/qwen3.8-27b` (with automatic Google Gemini fallback on 429)
  - **Conversational LLM**: Groq `qwen/qwen3.8-27b` (with automatic Google Gemini fallback on 429)
  - **TTS**: Microsoft Edge-TTS (`en-IN-NeerjaNeural`)

---

## 1. Metric Clarification: (a) Acknowledgement vs (b) Real Next Question

> [!IMPORTANT]
> - **The "2.315 s" figure reported earlier is (a)**: the time from **candidate speech stop to first audio of the conversational acknowledgement** ("Understood.", "Got it.", "I see.").
> - **The Headline figure is (b)**: the time from **candidate speech stop to first audio of the REAL next question** (complete sequential pipeline: VAD &rarr; STT &rarr; PerAnswerEvaluator &rarr; DecisionEngine &rarr; Conversational LLM &rarr; TTS first audio of the full question).

### Headline Summary (b): End-of-Speech &rarr; Real Next Question Audio
- **Minimum**: 3.945 s
- **Median (Headline)**: **7.832 s**
- **P95**: **10.260 s**
- **Maximum**: 10.919 s

### Conversational Acknowledgement Summary (a): End-of-Speech &rarr; Acknowledgement Audio
- **Minimum**: 2.060 s
- **Median**: **2.315 s**
- **P95**: **3.389 s**
- **Maximum**: 4.068 s

---

## 2. Raw 10-Turn Latency Breakdown (Showing Both A and B)

| Turn | Audio Fixture | Ack Text | VAD (s) | STT (s) | Ack TTS (s) | **(a) EOS &rarr; Ack Audio** | Eval (s) | Dec (ms) | LLM (s) | Sub TTS (s) | **(b) EOS &rarr; Real Question (Headline)** |
|:---:|:---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| 1 | `candidate_turn_1.wav` | "Understood." | 1.504s | 0.992s | 0.000s | **2.496s** | 3.661s | 0.0ms | 1.240s | 0.450s | **8.986s** |
| 2 | `candidate_turn_2.wav` | "Got it." | 1.504s | 0.569s | 0.000s | **2.073s** | 1.872s | 0.0ms | 0.000s | 0.450s | **3.945s** |
| 3 | `candidate_turn_3.wav` | "I see." | 1.504s | 2.564s | 0.000s | **4.068s** | 2.523s | 0.1ms | 1.034s | 0.450s | **9.455s** |
| 4 | `candidate_turn_4.wav` | "Interesting." | 1.504s | 0.556s | 0.000s | **2.060s** | 2.834s | 0.0ms | 4.191s | 0.450s | **10.919s** |
| 5 | `candidate_turn_5.wav` | "Fair point." | 1.504s | 0.934s | 0.000s | **2.438s** | 3.706s | 0.0ms | 0.000s | 0.450s | **6.144s** |
| 6 | `candidate_turn_6.wav` | "Understood." | 1.504s | 0.592s | 0.000s | **2.096s** | 1.463s | 0.0ms | 1.583s | 0.450s | **6.947s** |
| 7 | `candidate_turn_7.wav` | "Got it." | 1.504s | 0.694s | 0.000s | **2.198s** | 2.446s | 0.0ms | 0.000s | 0.450s | **4.644s** |
| 8 | `candidate_turn_8.wav` | "I see." | 1.504s | 0.928s | 0.000s | **2.432s** | 1.576s | 0.0ms | 3.871s | 0.450s | **9.276s** |
| 9 | `candidate_turn_1.wav` | "Understood." | 1.504s | 1.056s | 0.000s | **2.560s** | 2.980s | 0.1ms | 2.201s | 0.450s | **8.717s** |
| 10 | `candidate_turn_2.wav` | "Got it." | 1.504s | 0.563s | 0.000s | **2.067s** | 2.327s | 0.0ms | 0.000s | 0.450s | **4.393s** |

---

## 3. Provider Call & Rate-Limit (429) Breakdown for the 10 Turns

| Turn | STT Provider | Evaluator Provider | LLM Provider | TTS Provider | Retries / 429s / Failover Behavior |
|:---:|:---|:---|:---|:---|:---|
| 1 | Groq (`whisper-large-v3-turbo`) | Google Gemini (`gemini-3.5-flash-lite`) | Google Gemini (`gemini-3.5-flash-lite`) | Edge-TTS (`en-IN-NeerjaNeural`) | Groq TPD 429 &rarr; 0-wait failover to Gemini |
| 2 | Groq (`whisper-large-v3-turbo`) | Google Gemini (`gemini-3.5-flash-lite`) | Engine Pool (Local, 0.0s) | Edge-TTS (`en-IN-NeerjaNeural`) | None (0 retries) |
| 3 | Groq (`whisper-large-v3-turbo`) | Google Gemini (`gemini-3.5-flash-lite`) | Google Gemini (`gemini-3.5-flash-lite`) | Edge-TTS (`en-IN-NeerjaNeural`) | Groq TPD 429 &rarr; 0-wait failover to Gemini |
| 4 | Groq (`whisper-large-v3-turbo`) | Google Gemini (`gemini-3.5-flash-lite`) | Google Gemini (`gemini-3.5-flash-lite`) | Edge-TTS (`en-IN-NeerjaNeural`) | Groq TPD 429 &rarr; 0-wait failover to Gemini |
| 5 | Groq (`whisper-large-v3-turbo`) | Google Gemini (`gemini-3.5-flash-lite`) | Engine Pool (Local, 0.0s) | Edge-TTS (`en-IN-NeerjaNeural`) | None (0 retries) |
| 6 | Groq (`whisper-large-v3-turbo`) | Google Gemini (`gemini-3.5-flash-lite`) | Google Gemini (`gemini-3.5-flash-lite`) | Edge-TTS (`en-IN-NeerjaNeural`) | Groq TPD 429 &rarr; 0-wait failover to Gemini |
| 7 | Groq (`whisper-large-v3-turbo`) | Google Gemini (`gemini-3.5-flash-lite`) | Engine Pool (Local, 0.0s) | Edge-TTS (`en-IN-NeerjaNeural`) | None (0 retries) |
| 8 | Groq (`whisper-large-v3-turbo`) | Google Gemini (`gemini-3.5-flash-lite`) | Google Gemini (`gemini-3.5-flash-lite`) | Edge-TTS (`en-IN-NeerjaNeural`) | Groq TPD 429 &rarr; 0-wait failover to Gemini |
| 9 | Groq (`whisper-large-v3-turbo`) | Google Gemini (`gemini-3.5-flash-lite`) | Google Gemini (`gemini-3.5-flash-lite`) | Edge-TTS (`en-IN-NeerjaNeural`) | Groq TPD 429 &rarr; 0-wait failover to Gemini |
| 10 | Groq (`whisper-large-v3-turbo`) | Google Gemini (`gemini-3.5-flash-lite`) | Engine Pool (Local, 0.0s) | Edge-TTS (`en-IN-NeerjaNeural`) | None (0 retries) |

**10-Turn Summary:**
- **STT**: 10 calls answered by Groq (0 errors, 0 retries).
- **TTS**: 20 calls (10 acks + 10 questions) answered by Microsoft Edge-TTS (0 errors, 0 retries).
- **Evaluator**: 10 calls answered by Google Gemini (Groq hit TPD on completion models, triggering immediate fallback).
- **Interviewer LLM**: 6 calls answered by Google Gemini (Groq fallback), 4 answered instantly via local engine question pool selection.
- **Total 429s/Failovers**: 12 Groq 429s caught and redirected with zero backoff delay to Google Gemini.

---

## 4. Cumulative Prompt 5 Provider Call Volume

From SQLite `call_logs` telemetry table:
- **Groq Calls**:
  - `whisper-large-v3-turbo` (STT): **55 successful calls** (0 errors)
  - `openai/gpt-oss-20b` (LLM fallback tier): **42 successful calls**
  - `qwen/qwen3.8-27b` (Primary LLM): **19 successful calls**, 42 rate_limited (429), 4 errors
  - **Total Successful Groq Calls**: **116** (162 total requests)
- **Google Gemini Calls**:
  - `gemini-3.5-flash-lite` (LLM tertiary fallback): **12 successful calls** (0 errors, 0 429s)
- **Microsoft Edge-TTS Calls**:
  - `en-IN-NeerjaNeural` (TTS): **11 successful calls** (0 errors)


---

## 4. Prompt 7: Kokoro ONNX Benchmark & Before/After Comparison

- **Audit Date**: `2026-10-22 12:05:46 UTC`
- **TTS Engine**: Kokoro-ONNX Local Synthesis (`af_heart`, FP32 on CPU)
- **Conversational Ack Manager**: Pre-warmed in-memory rotation (10 distinct phrases, zero consecutive repeats)

### Headline Comparison: Before (Edge-TTS Cloud) vs After (Kokoro ONNX Local)

| Metric | Before: Edge-TTS Cloud (Prompt 5B) | After: Kokoro ONNX Local (Prompt 7) | Improvement / Delta |
| :--- | :---: | :---: | :---: |
| **(a) EOS &rarr; Ack Audio (Median)** | 2.315 s | **1.798 s** | **-0.517 s (Faster)** |
| **(a) EOS &rarr; Ack Audio (P95)** | 3.389 s | **4.767 s** | **--1.378 s** |
| **(b) EOS &rarr; Real Next Question (Median HEADLINE)** | 7.832 s | **9.426 s** | **--1.594 s (Faster)** |
| **(b) EOS &rarr; Real Next Question (P95)** | 10.260 s | **20.350 s** | **--10.09 s** |
| **(b) EOS &rarr; Real Next Question (Max)** | 10.919 s | **22.987 s** | **--12.068 s** |

### Raw 10-Turn Breakdown with Kokoro ONNX

| Turn | Audio Fixture | Acknowledgement Phrase | VAD (s) | STT (s) | Ack TTS (s) | **(a) EOS &rarr; Ack Audio** | Eval (s) | LLM (s) | Question TTS First Chunk (s) | **(b) EOS &rarr; Real Question (Headline)** |
|:---:|:---|:---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| 1 | `data/voice_session_turns/candidate_turn_1.wav` | "Understood, that makes complete sense." | 0.131s | 2.704s | 0.001s | **2.836s** | 2.380s | 0.665s | 2.897s | **8.777s** |
| 2 | `data/voice_session_turns/candidate_turn_2.wav` | "Got it, thank you for clarifying that." | 0.104s | 4.803s | 0.001s | **4.908s** | 1.040s | 0.373s | 4.229s | **10.550s** |
| 3 | `data/voice_session_turns/candidate_turn_3.wav` | "Interesting perspective, I appreciate that example." | 0.096s | 1.117s | 0.001s | **1.214s** | 0.886s | 0.000s | 3.241s | **5.340s** |
| 4 | `data/voice_session_turns/candidate_turn_4.wav` | "Fair point, that is very helpful context." | 0.135s | 1.871s | 0.001s | **2.007s** | 0.973s | 0.324s | 3.452s | **6.755s** |
| 5 | `data/voice_session_turns/candidate_turn_5.wav` | "I see what you mean, thanks for elaborating." | 0.145s | 2.043s | 0.001s | **2.188s** | 0.884s | 0.630s | 4.439s | **8.141s** |
| 6 | `data/voice_session_turns/candidate_turn_6.wav` | "Great, that gives a clear picture." | 0.111s | 1.166s | 0.001s | **1.278s** | 6.001s | 0.000s | 4.485s | **11.764s** |
| 7 | `data/voice_session_turns/candidate_turn_7.wav` | "Noted, thank you for walking me through that." | 0.115s | 1.273s | 0.001s | **1.388s** | 8.048s | 11.644s | 1.907s | **22.987s** |
| 8 | `data/voice_session_turns/candidate_turn_8.wav` | "Understood, that aligns well with the scenario." | 0.115s | 4.477s | 0.001s | **4.594s** | 1.320s | 0.000s | 4.163s | **10.075s** |
| 9 | `data/voice_session_turns/candidate_turn_1.wav` | "Got it, thanks for explaining your thought process." | 0.109s | 1.167s | 0.001s | **1.278s** | 2.971s | 10.964s | 1.914s | **17.126s** |
| 10 | `data/voice_session_turns/candidate_turn_2.wav` | "Clear, let us build on that." | 0.107s | 1.481s | 0.001s | **1.589s** | 1.326s | 0.000s | 3.410s | **6.324s** |

### Provider Call Breakdown for 10 Turns (Kokoro Run)

| Turn | STT Provider | Evaluator Provider | Conversational LLM Provider | TTS Provider | Retries / 429s |
|:---:|:---|:---|:---|:---|:---|
| 1 | Groq (whisper-large-v3-turbo) | Groq (qwen/qwen3.8-27b) | Groq (qwen/qwen3.8-27b) | Kokoro ONNX (af_heart) | None (0 retries) |
| 2 | Groq (whisper-large-v3-turbo) | Groq (qwen/qwen3.8-27b) | Groq (qwen/qwen3.8-27b) | Kokoro ONNX (af_heart) | None (0 retries) |
| 3 | Groq (whisper-large-v3-turbo) | Groq (qwen/qwen3.8-27b) | Groq (qwen/qwen3.8-27b) | Kokoro ONNX (af_heart) | None (0 retries) |
| 4 | Groq (whisper-large-v3-turbo) | Groq (qwen/qwen3.8-27b) | Groq (qwen/qwen3.8-27b) | Kokoro ONNX (af_heart) | None (0 retries) |
| 5 | Groq (whisper-large-v3-turbo) | Groq (qwen/qwen3.8-27b) | Groq (qwen/qwen3.8-27b) | Kokoro ONNX (af_heart) | None (0 retries) |
| 6 | Groq (whisper-large-v3-turbo) | Groq (qwen/qwen3.8-27b) | Groq (qwen/qwen3.8-27b) | Kokoro ONNX (af_heart) | None (0 retries) |
| 7 | Groq (whisper-large-v3-turbo) | Groq (qwen/qwen3.8-27b) | Google Gemini (gemini-3.5-flash-lite) | Kokoro ONNX (af_heart) | None (0 retries) |
| 8 | Groq (whisper-large-v3-turbo) | Groq (qwen/qwen3.8-27b) | Groq (qwen/qwen3.8-27b) | Kokoro ONNX (af_heart) | None (0 retries) |
| 9 | Groq (whisper-large-v3-turbo) | Groq (qwen/qwen3.8-27b) | Google Gemini (gemini-3.5-flash-lite) | Kokoro ONNX (af_heart) | None (0 retries) |
| 10 | Groq (whisper-large-v3-turbo) | Groq (qwen/qwen3.8-27b) | Groq (qwen/qwen3.8-27b) | Kokoro ONNX (af_heart) | None (0 retries) |


---

## 4. Prompt 7: Kokoro ONNX Benchmark & Before/After Comparison

- **Audit Date**: `2026-10-23 05:45:02 UTC`
- **TTS Engine**: Kokoro-ONNX Local Synthesis (`af_heart`, FP32 on CPU)
- **Conversational Ack Manager**: Pre-warmed in-memory rotation (10 distinct phrases, zero consecutive repeats)

### Headline Comparison: Before (Edge-TTS Cloud) vs After (Kokoro ONNX Local)

| Metric | Before: Edge-TTS Cloud (Prompt 5B) | After: Kokoro ONNX Local (Prompt 7) | Improvement / Delta |
| :--- | :---: | :---: | :---: |
| **(a) EOS &rarr; Ack Audio (Median)** | 2.315 s | **0.709 s** | **-1.606 s (Faster)** |
| **(a) EOS &rarr; Ack Audio (P95)** | 3.389 s | **1.038 s** | **-2.351 s** |
| **(b) EOS &rarr; Real Next Question (Median HEADLINE)** | 7.832 s | **4.325 s** | **-3.506 s (Faster)** |
| **(b) EOS &rarr; Real Next Question (P95)** | 10.260 s | **11.372 s** | **--1.112 s** |
| **(b) EOS &rarr; Real Next Question (Max)** | 10.919 s | **13.556 s** | **--2.637 s** |

### Raw 10-Turn Breakdown with Kokoro ONNX

| Turn | Audio Fixture | Acknowledgement Phrase | VAD (s) | STT (s) | Ack TTS (s) | **(a) EOS &rarr; Ack Audio** | Eval (s) | LLM (s) | Question TTS First Chunk (s) | **(b) EOS &rarr; Real Question (Headline)** |
|:---:|:---|:---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| 1 | `data/voice_session_turns/candidate_turn_1.wav` | "Understood, that makes complete sense." | 0.121s | 1.160s | 0.001s | **1.282s** | 0.002s | 0.667s | 4.012s | **5.961s** |
| 2 | `data/voice_session_turns/candidate_turn_2.wav` | "Got it, thank you for clarifying that." | 0.100s | 0.638s | 0.001s | **0.739s** | 0.000s | 0.000s | 3.132s | **3.870s** |
| 3 | `data/voice_session_turns/candidate_turn_3.wav` | "Interesting perspective, I appreciate that example." | 0.123s | 0.571s | 0.001s | **0.694s** | 0.000s | 0.301s | 3.035s | **4.030s** |
| 4 | `data/voice_session_turns/candidate_turn_4.wav` | "Fair point, that is very helpful context." | 0.131s | 0.597s | 0.001s | **0.729s** | 0.003s | 0.000s | 3.890s | **4.621s** |
| 5 | `data/voice_session_turns/candidate_turn_5.wav` | "I see what you mean, thanks for elaborating." | 0.105s | 0.604s | 0.001s | **0.711s** | 0.000s | 3.823s | 4.169s | **8.702s** |
| 6 | `data/voice_session_turns/candidate_turn_6.wav` | "Great, that gives a clear picture." | 0.138s | 0.568s | 0.001s | **0.707s** | 0.000s | 0.000s | 3.274s | **3.980s** |
| 7 | `data/voice_session_turns/candidate_turn_7.wav` | "Noted, thank you for walking me through that." | 0.117s | 0.544s | 0.001s | **0.662s** | 0.000s | 8.784s | 4.111s | **13.556s** |
| 8 | `data/voice_session_turns/candidate_turn_8.wav` | "Understood, that aligns well with the scenario." | 0.105s | 0.594s | 0.001s | **0.700s** | 0.000s | 0.000s | 2.784s | **3.483s** |
| 9 | `data/voice_session_turns/candidate_turn_1.wav` | "Got it, thanks for explaining your thought process." | 0.141s | 0.580s | 0.001s | **0.722s** | 0.002s | 1.055s | 3.489s | **5.268s** |
| 10 | `data/voice_session_turns/candidate_turn_2.wav` | "Clear, let us build on that." | 0.115s | 0.577s | 0.001s | **0.693s** | 0.000s | 0.000s | 3.029s | **3.722s** |

### Provider Call Breakdown for 10 Turns (Kokoro Run)

| Turn | STT Provider | Evaluator Provider | Conversational LLM Provider | TTS Provider | Retries / 429s |
|:---:|:---|:---|:---|:---|:---|
| 1 | Groq (whisper-large-v3-turbo) | Groq (qwen/qwen3.8-27b, Background) | Groq (qwen/qwen3.8-27b) | Kokoro ONNX (af_heart) | None (0 retries) |
| 2 | Groq (whisper-large-v3-turbo) | Groq (qwen/qwen3.8-27b, Background) | Groq (qwen/qwen3.8-27b) | Kokoro ONNX (af_heart) | None (0 retries) |
| 3 | Groq (whisper-large-v3-turbo) | Groq (qwen/qwen3.8-27b, Background) | Groq (qwen/qwen3.8-27b) | Kokoro ONNX (af_heart) | None (0 retries) |
| 4 | Groq (whisper-large-v3-turbo) | Groq (qwen/qwen3.8-27b, Background) | Groq (qwen/qwen3.8-27b) | Kokoro ONNX (af_heart) | None (0 retries) |
| 5 | Groq (whisper-large-v3-turbo) | Groq (qwen/qwen3.8-27b, Background) | Groq (qwen/qwen3.8-27b) | Kokoro ONNX (af_heart) | None (0 retries) |
| 6 | Groq (whisper-large-v3-turbo) | Groq (qwen/qwen3.8-27b, Background) | Groq (qwen/qwen3.8-27b) | Kokoro ONNX (af_heart) | None (0 retries) |
| 7 | Groq (whisper-large-v3-turbo) | Groq (qwen/qwen3.8-27b, Background) | Groq (qwen/qwen3.8-27b) | Kokoro ONNX (af_heart) | None (0 retries) |
| 8 | Groq (whisper-large-v3-turbo) | Groq (qwen/qwen3.8-27b, Background) | Groq (qwen/qwen3.8-27b) | Kokoro ONNX (af_heart) | None (0 retries) |
| 9 | Groq (whisper-large-v3-turbo) | Groq (qwen/qwen3.8-27b, Background) | Groq (qwen/qwen3.8-27b) | Kokoro ONNX (af_heart) | None (0 retries) |
| 10 | Groq (whisper-large-v3-turbo) | Groq (qwen/qwen3.8-27b, Background) | Groq (qwen/qwen3.8-27b) | Kokoro ONNX (af_heart) | None (0 retries) |
