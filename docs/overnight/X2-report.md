# Prompt X2 Execution Report: Voice Engine Selection & Safety Fallback

**Timestamp**: 2026-11-05  
**Branch**: `overnight`  
**Repository**: `C:\Users\shubh\Documents\ai-interviewer`  
**Status**: All tasks completed successfully. Default engine remains Kokoro `af_heart`.

---

## 1. Summary of Changes

- **Configuration (`backend/config.py`, `config.yaml`)**:
  - Added and validated `tts_style_preset` (`neutral`, `warm`) and `tts_engine` (`kokoro`, `edge`).
  - Pinned default engine as `kokoro`, default voice as `af_heart`, and default style preset as `neutral`.
- **Edge-TTS Adapter & Fallback (`backend/audio/tts.py`, `backend/audio/streaming_tts.py`)**:
  - Implemented `EdgeTTSAdapter.synthesize_sentence_bytes` supporting `style_preset` tweaks (`warm`: rate `-4%`, pitch `+2Hz`; `neutral`: rate `+0%`, pitch `+0Hz`).
  - Added pure-Python / wheel audio decoding (via `soundfile` with embedded libsndfile and `miniaudio`) converting MP3 to standard 24 kHz 16-bit PCM WAV on Windows without external ffmpeg.
  - Implemented hard first-byte timeout (`1.5s` default) with automatic per-sentence fallback to Kokoro ONNX, logging engine, voice, first-chunk latency, and fallback state to the tracer.
  - Added runtime discovery `discover_en_in_voices()` and adapter factory `get_tts_adapter()`.
- **Acknowledgement Prewarming & Cache Invalidation (`backend/audio/acknowledgements.py`)**:
  - Updated `AcknowledgementManager` to pre-generate and cache all 8 neutral acks for active engine and voice at startup (`prewarm_active_acks`).
  - Added `invalidate_ack_cache(engine, voice)` clearing cached audio on voice or engine transition.
- **Voice Preview Endpoint & Startup (`backend/server.py`)**:
  - Added `/tts/preview/{voice}` endpoint serving cached static samples (`data/tts_samples/previews/`) with zero live synthesis.
  - Added async startup hook calling `prewarm_active_acks()`.
- **Session Voice Resolution & Safe Fallback (`backend/ws_handler.py`)**:
  - Handled `voice` in `handle_start_session`, safely falling back to default `af_heart` if unrecognized.
  - Dynamically configured `tts_manager` adapter and passed session engine to ack manager prewarming.
- **Frontend Voice Picker (`frontend/src/App.jsx`, `frontend/src/services/interviewWsClient.js`)**:
  - Added voice picker dropdown on Screen 1 with 4 voices (`af_heart`, `en-IN-NeerjaNeural`, `en-IN-PrabhatNeural`, `en-IN-NeerjaExpressiveNeural`).
  - Added "Preview Voice" button playing pre-cached sample audio.
  - Persisted voice selection in `localStorage` (`ai_interviewer_selected_voice`) and sent in `start_session` WebSocket payload.
- **Benchmark & Documentation (`scripts/measure_voices.py`, `docs/voices.md`)**:
  - Benchmarked 5 fixed lines across 3 runs each (15 runs per voice) for Kokoro and 3 Edge-TTS voices.
  - Generated `docs/voices.md` with runtime voice discovery, exact preset parameters, objective latency/RTF tables, and line breakdown.

---

## 2. Git Diff Stat

```
 backend/audio/acknowledgements.py          |  95 ++++++++--
 backend/audio/streaming_tts.py             |  21 ++-
 backend/audio/tts.py                       | 273 ++++++++++++++++++++++++++---
 backend/config.py                          |  22 ++-
 backend/server.py                          |  23 ++-
 backend/ws_handler.py                      |  48 +++--
 config.yaml                                |   1 +
 frontend/src/App.jsx                       |  76 ++++++++
 frontend/src/services/interviewWsClient.js |   2 +
 9 files changed, 503 insertions(+), 58 deletions(-)
```

---

## 3. Raw Verification Outputs

### 3.1 Baseline Offline Regression
```
pytest -m "not live and not e2e" --disable-socket --allow-hosts=127.0.0.1,localhost
316 passed, 30 deselected, 15 warnings in 63.24s
```

### 3.2 Runtime Discovery & Benchmark Execution (`scripts/measure_voices.py`)
```
[1/3] Discovering Edge-TTS en-IN voices...
  Discovered: en-IN-NeerjaExpressiveNeural (Female, en-IN)
  Discovered: en-IN-NeerjaNeural (Female, en-IN)
  Discovered: en-IN-PrabhatNeural (Male, en-IN)

[2/3] Running benchmark across 5 fixed lines (3 runs each)...

--- Testing Kokoro af_heart (Baseline) ---
  af_heart | greeting run 1: 1st=1582.9ms, synth=1582.9ms, dur=5.03s, rtf=0.31
  af_heart | greeting run 2: 1st=1560.9ms, synth=1560.9ms, dur=5.03s, rtf=0.31
  af_heart | greeting run 3: 1st=1629.8ms, synth=1629.8ms, dur=5.03s, rtf=0.32
  af_heart | planned_question run 1: 1st=1830.2ms, synth=1830.2ms, dur=5.65s, rtf=0.32
  af_heart | planned_question run 2: 1st=1838.3ms, synth=1838.3ms, dur=5.66s, rtf=0.32
  af_heart | planned_question run 3: 1st=1875.1ms, synth=1875.1ms, dur=5.66s, rtf=0.33
  af_heart | acknowledgement run 1: 1st=485.6ms, synth=485.6ms, dur=1.15s, rtf=0.42
  af_heart | acknowledgement run 2: 1st=486.6ms, synth=486.6ms, dur=1.16s, rtf=0.42
  af_heart | acknowledgement run 3: 1st=550.9ms, synth=550.9ms, dur=1.16s, rtf=0.47
  af_heart | positive_feedback run 1: 1st=2090.2ms, synth=2090.2ms, dur=6.42s, rtf=0.33
  af_heart | positive_feedback run 2: 1st=2074.7ms, synth=2074.7ms, dur=6.42s, rtf=0.32
  af_heart | positive_feedback run 3: 1st=2135.1ms, synth=2135.1ms, dur=6.42s, rtf=0.33
  af_heart | numbers_metrics run 1: 1st=3340.5ms, synth=3340.5ms, dur=9.98s, rtf=0.33
  af_heart | numbers_metrics run 2: 1st=3374.2ms, synth=3374.2ms, dur=9.98s, rtf=0.34
  af_heart | numbers_metrics run 3: 1st=3421.6ms, synth=3421.6ms, dur=9.98s, rtf=0.34

--- Testing Edge en-IN-NeerjaNeural ---
  en-IN-NeerjaNeural | greeting run 1: 1st=1824.2ms, synth=3572.9ms, dur=7.22s, rtf=0.49
  en-IN-NeerjaNeural | greeting run 2: 1st=853.7ms, synth=1351.3ms, dur=7.22s, rtf=0.19
  en-IN-NeerjaNeural | greeting run 3: 1st=872.5ms, synth=1359.0ms, dur=7.22s, rtf=0.19
  en-IN-NeerjaNeural | planned_question run 1: 1st=2342.3ms, synth=3430.7ms, dur=6.60s, rtf=0.52
  en-IN-NeerjaNeural | planned_question run 2: 1st=873.0ms, synth=1199.5ms, dur=6.60s, rtf=0.18
  en-IN-NeerjaNeural | planned_question run 3: 1st=840.6ms, synth=1235.9ms, dur=6.60s, rtf=0.19
  en-IN-NeerjaNeural | acknowledgement run 1: 1st=824.8ms, synth=1101.4ms, dur=1.87s, rtf=0.59
  en-IN-NeerjaNeural | acknowledgement run 2: 1st=740.9ms, synth=1007.7ms, dur=1.87s, rtf=0.54
  en-IN-NeerjaNeural | acknowledgement run 3: 1st=790.0ms, synth=1025.3ms, dur=1.87s, rtf=0.55
  en-IN-NeerjaNeural | positive_feedback run 1: 1st=880.6ms, synth=1310.7ms, dur=7.92s, rtf=0.17
  en-IN-NeerjaNeural | positive_feedback run 2: 1st=768.0ms, synth=1273.7ms, dur=7.92s, rtf=0.16
  en-IN-NeerjaNeural | positive_feedback run 3: 1st=843.7ms, synth=1164.0ms, dur=7.92s, rtf=0.15
  en-IN-NeerjaNeural | numbers_metrics run 1: 1st=2993.6ms, synth=4396.7ms, dur=10.37s, rtf=0.42
  en-IN-NeerjaNeural | numbers_metrics run 2: 1st=809.4ms, synth=1227.3ms, dur=10.37s, rtf=0.12
  en-IN-NeerjaNeural | numbers_metrics run 3: 1st=808.8ms, synth=1314.8ms, dur=10.37s, rtf=0.13

--- Testing Edge en-IN-PrabhatNeural ---
  en-IN-PrabhatNeural | greeting run 1: 1st=1033.0ms, synth=1767.5ms, dur=7.49s, rtf=0.24
  en-IN-PrabhatNeural | greeting run 2: 1st=767.9ms, synth=1107.6ms, dur=7.49s, rtf=0.15
  en-IN-PrabhatNeural | greeting run 3: 1st=838.6ms, synth=1217.4ms, dur=7.49s, rtf=0.16
  en-IN-PrabhatNeural | planned_question run 1: 1st=1707.3ms, synth=2155.3ms, dur=6.48s, rtf=0.33
  en-IN-PrabhatNeural | planned_question run 2: 1st=869.1ms, synth=1201.0ms, dur=6.48s, rtf=0.19
  en-IN-PrabhatNeural | planned_question run 3: 1st=835.4ms, synth=1262.6ms, dur=6.48s, rtf=0.19
  en-IN-PrabhatNeural | acknowledgement run 1: 1st=836.4ms, synth=1087.7ms, dur=1.87s, rtf=0.58
  en-IN-PrabhatNeural | acknowledgement run 2: 1st=791.1ms, synth=1048.7ms, dur=1.87s, rtf=0.56
  en-IN-PrabhatNeural | acknowledgement run 3: 1st=885.5ms, synth=1182.9ms, dur=1.87s, rtf=0.63
  en-IN-PrabhatNeural | positive_feedback run 1: 1st=841.2ms, synth=1270.4ms, dur=7.80s, rtf=0.16
  en-IN-PrabhatNeural | positive_feedback run 2: 1st=883.4ms, synth=1483.7ms, dur=7.80s, rtf=0.19
  en-IN-PrabhatNeural | positive_feedback run 3: 1st=773.2ms, synth=1137.3ms, dur=7.80s, rtf=0.15
  en-IN-PrabhatNeural | numbers_metrics run 1: 1st=1275.4ms, synth=1761.5ms, dur=10.94s, rtf=0.16
  en-IN-PrabhatNeural | numbers_metrics run 2: 1st=784.3ms, synth=1240.8ms, dur=10.94s, rtf=0.11
  en-IN-PrabhatNeural | numbers_metrics run 3: 1st=770.9ms, synth=1281.2ms, dur=10.94s, rtf=0.12

--- Testing Edge en-IN-NeerjaExpressiveNeural ---
  en-IN-NeerjaExpressiveNeural | greeting run 1: 1st=1498.6ms, synth=2646.4ms, dur=7.25s, rtf=0.37
  en-IN-NeerjaExpressiveNeural | greeting run 2: 1st=822.6ms, synth=1176.1ms, dur=7.25s, rtf=0.16
  en-IN-NeerjaExpressiveNeural | greeting run 3: 1st=785.3ms, synth=1113.3ms, dur=7.25s, rtf=0.15
  en-IN-NeerjaExpressiveNeural | planned_question run 1: 1st=2624.8ms, synth=3063.8ms, dur=6.31s, rtf=0.49
  en-IN-NeerjaExpressiveNeural | planned_question run 2: 1st=945.6ms, synth=1387.4ms, dur=6.31s, rtf=0.22
  en-IN-NeerjaExpressiveNeural | planned_question run 3: 1st=2483.1ms, synth=3003.7ms, dur=6.31s, rtf=0.48
  en-IN-NeerjaExpressiveNeural | acknowledgement run 1: 1st=840.2ms, synth=1130.7ms, dur=1.87s, rtf=0.60
  en-IN-NeerjaExpressiveNeural | acknowledgement run 2: 1st=804.2ms, synth=1062.2ms, dur=1.87s, rtf=0.57
  en-IN-NeerjaExpressiveNeural | acknowledgement run 3: 1st=811.8ms, synth=1111.4ms, dur=1.87s, rtf=0.59
  en-IN-NeerjaExpressiveNeural | positive_feedback run 1: 1st=844.3ms, synth=1211.6ms, dur=7.75s, rtf=0.16
  en-IN-NeerjaExpressiveNeural | positive_feedback run 2: 1st=871.7ms, synth=1256.1ms, dur=7.75s, rtf=0.16
  en-IN-NeerjaExpressiveNeural | positive_feedback run 3: 1st=717.8ms, synth=1083.9ms, dur=7.75s, rtf=0.14
  en-IN-NeerjaExpressiveNeural | numbers_metrics run 1: 1st=2254.2ms, synth=2729.2ms, dur=9.82s, rtf=0.28
  en-IN-NeerjaExpressiveNeural | numbers_metrics run 2: 1st=891.2ms, synth=1471.2ms, dur=9.82s, rtf=0.15
  en-IN-NeerjaExpressiveNeural | numbers_metrics run 3: 1st=848.4ms, synth=1305.0ms, dur=9.82s, rtf=0.13

Saved benchmark results to docs/voices.md
```

### 3.3 New Test Suite (`tests/test_voice_engine_config.py`)
```
============================= test session starts =============================
platform win32 -- Python 3.12.10, pytest-9.1.1, pluggy-1.7.0
rootdir: C:\Users\shubh\Documents\ai-interviewer
configfile: pytest.ini
plugins: anyio-4.15.1, platformdirs-4.14.3, socket-0.8.1
collected 11 items

tests\test_voice_engine_config.py ...........                            [100%]

============================= 11 passed in 9.94s ==============================
```

### 3.4 Existing TTS Test Suite Verification
```
============================= test session starts =============================
platform win32 -- Python 3.12.10, pytest-9.1.1, pluggy-1.7.0
rootdir: C:\Users\shubh\Documents\ai-interviewer
configfile: pytest.ini
plugins: anyio-4.15.1, platformdirs-4.14.3, socket-0.8.1
collected 7 items

tests\test_kokoro_tts.py ....                                            [ 57%]
tests\test_streaming_tts_interrupt.py ...                                [100%]

======================= 7 passed, 2 warnings in 26.02s ========================
```

### 3.5 Full Final Offline Regression Suite
```
pytest -m "not live and not e2e" --disable-socket --allow-hosts=127.0.0.1,localhost
========= 327 passed, 30 deselected, 14 warnings in 73.85s (0:01:13) ==========
```

---

## 4. Task Checklist

- [x] TASK 1 — Config & Runtime Discovery: PASS
- [x] TASK 2 — Edge Engine Adapter & Fallback: PASS
- [x] TASK 3 — Acks and Caches: PASS
- [x] TASK 4 — UI Voice Picker & Previews: PASS
- [x] TASK 5 — Latency / RTF Benchmarks & docs/voices.md: PASS
- [ ] Subjective Voice / Accent Naturalness: NEEDS HUMAN (listening and choosing)
