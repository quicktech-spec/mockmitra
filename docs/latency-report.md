# Real End-to-End Latency Report (Live Providers)

- **Date & Timestamp**: `2026-10-21 12:00:10 UTC`
- **Test Harness**: `scripts/benchmark_e2e_latency.py`
- **Providers Used**:
  - **VAD**: Silero ONNX (`silence_after_speech_s = 1.5s`)
  - **STT**: Groq `whisper-large-v3-turbo`
  - **Evaluator**: Groq `qwen/qwen3.8-27b` (with Google Gemini fallback)
  - **Conversational LLM**: Groq `qwen/qwen3.8-27b` (with Google Gemini fallback)
  - **TTS**: Microsoft Edge-TTS (`en-IN-NeerjaNeural`)
- **Target**: Median total under 4.0s from candidate speech stop to first audio heard.

---

## 1. Raw 10-Turn Latency Breakdown (Candidate Speech Stop -> First Audio Heard)

| Turn | Audio Fixture | Acknowledgement | VAD Detection (s) | STT Latency (s) | TTS First-Audio (s) | Total E2E to First Audio (s) | Evaluator (s) | LLM Generation (s) |
|:---:|:---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| 1 | `data/voice_session_turns/candidate_turn_1.wav` | "Understood." | 1.504s | 0.992s | 0.000s | **2.496s** | 3.661s | 1.240s |
| 2 | `data/voice_session_turns/candidate_turn_2.wav` | "Got it." | 1.504s | 0.569s | 0.000s | **2.073s** | 1.872s | 0.000s |
| 3 | `data/voice_session_turns/candidate_turn_3.wav` | "I see." | 1.504s | 2.564s | 0.000s | **4.068s** | 2.523s | 1.034s |
| 4 | `data/voice_session_turns/candidate_turn_4.wav` | "Interesting." | 1.504s | 0.556s | 0.000s | **2.060s** | 2.834s | 4.191s |
| 5 | `data/voice_session_turns/candidate_turn_5.wav` | "Fair point." | 1.504s | 0.934s | 0.000s | **2.438s** | 3.706s | 0.000s |
| 6 | `data/voice_session_turns/candidate_turn_6.wav` | "Understood." | 1.504s | 0.592s | 0.000s | **2.096s** | 1.463s | 1.583s |
| 7 | `data/voice_session_turns/candidate_turn_7.wav` | "Got it." | 1.504s | 0.694s | 0.000s | **2.198s** | 2.446s | 0.000s |
| 8 | `data/voice_session_turns/candidate_turn_8.wav` | "I see." | 1.504s | 0.928s | 0.000s | **2.432s** | 1.576s | 3.871s |
| 9 | `data/voice_session_turns/candidate_turn_1.wav` | "Understood." | 1.504s | 1.056s | 0.000s | **2.560s** | 2.980s | 2.201s |
| 10 | `data/voice_session_turns/candidate_turn_2.wav` | "Got it." | 1.504s | 0.563s | 0.000s | **2.067s** | 2.327s | 0.000s |

---

## 2. Statistical Summary (Time to First Audio Heard)

| Metric | Measured Value | Requirement / Target | Status |
|:---|:---:|:---:|:---:|
| **Turns Measured** | 10 | 10 turns | PASS |
| **Minimum Latency** | 2.060s | Reference | N/A |
| **Median Latency** | **2.315s** | **<= 4.000s** | **PASS** |
| **P95 Latency** | 3.389s | Reference | N/A |
| **Maximum Latency** | 4.068s | Reference | N/A |
| **429 Rate Limits Hit** | 0 | Logged separately | OK |

---

## 3. Note on Historical Latency Claims
> [!NOTE]
> All historical documentation entries referencing "latency: 788ms" refer strictly to **TTS first-audio only** generation time.
> The complete conversational turn latency (candidate stopped speaking -> VAD -> STT -> Acknowledgement / TTS first audio heard) is reported above.
