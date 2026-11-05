# Voice Engine & Voice Selection Reference

> **Status**: Verified and benchmarked via `scripts/measure_voices.py`.
> **Production Default**: Kokoro ONNX `af_heart` (offline, embedded local model).
> **Subjective Evaluation**: Designating any voice as sounding 'natural' or 'authentic' is **NEEDS HUMAN**.

---

## 1. Discovered Edge-TTS Indian English (`en-IN`) Voices

The runtime environment queried Microsoft Edge-TTS voice catalogue dynamically via `edge_tts.list_voices()` filtering for locale `en-IN`:

| Voice ID | Gender | Locale | Description |
| :--- | :---: | :---: | :--- |
| `en-IN-NeerjaExpressiveNeural` | Female | `en-IN` | Microsoft Neerja Online (Natural) - English (India) (Preview) |
| `en-IN-NeerjaNeural` | Female | `en-IN` | Microsoft Neerja Online (Natural) - English (India) |
| `en-IN-PrabhatNeural` | Male | `en-IN` | Microsoft Prabhat Online (Natural) - English (India) |

---

## 2. Configuration & Style Presets

The voice system is fully configurable in `config.yaml` or via environment variables:
```yaml
tts:
  engine: kokoro        # {kokoro, edge}
  voice: af_heart       # e.g., af_heart, en-IN-NeerjaNeural, en-IN-PrabhatNeural
  style_preset: neutral # {neutral, warm}
  speed: 1.0
  model_type: fp32
```

### Style Preset Parameters
- **`neutral`** (Default):
  - Edge-TTS: `rate: +0%`, `pitch: +0Hz`
  - Kokoro-ONNX: `speed: 1.0` (unmodified speed)
- **`warm`**:
  - Edge-TTS: `rate: -4%`, `pitch: +2Hz` (slight relaxation of cadence and subtle warm pitch lift)
  - Kokoro-ONNX: `speed * 0.96` (~4% slower, more relaxed interview pace)

---

## 3. Objective Latency & Real-Time Factor (RTF) Benchmarks

*Tested across 5 standardized lines covering greeting, technical question, neutral ack, feedback, and metrics (3 runs each, 15 measurements per voice; network latency included for Edge).*

**Live Threshold**: Engines with first-chunk p95 <= 1.2 s are marked **live-ready**; engines with first-chunk p95 > 1.2 s are marked **too slow for live**.

| Voice Candidate | Engine | 1st Chunk p50 (ms) | 1st Chunk p95 (ms) | Mean Synth (s) | Mean Audio Dur (s) | Mean RTF | Live Status |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `af_heart` | `kokoro` | 1838.3 ms | 3388.4 ms | 1.89 s | 5.65 s | 0.35 | **too slow for live** |
| `en-IN-NeerjaNeural` | `edge` | 843.7 ms | 2537.7 ms | 1.73 s | 6.80 s | 0.31 | **too slow for live** |
| `en-IN-PrabhatNeural` | `edge` | 838.6 ms | 1404.9 ms | 1.35 s | 6.92 s | 0.26 | **too slow for live** |
| `en-IN-NeerjaExpressiveNeural` | `edge` | 848.4 ms | 2525.6 ms | 1.65 s | 6.60 s | 0.31 | **too slow for live** |

---

## 4. Line-by-Line Measurement Breakdown

| Voice | Line | Run | First Chunk (ms) | Total Synth (ms) | Audio Dur (s) | RTF |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| `af_heart` | line_1 (greeting) | 1 | 1582.9 | 1582.9 | 5.03 | 0.31 |
| `af_heart` | line_1 (greeting) | 2 | 1560.9 | 1560.9 | 5.03 | 0.31 |
| `af_heart` | line_1 (greeting) | 3 | 1629.8 | 1629.8 | 5.03 | 0.32 |
| `af_heart` | line_2 (planned_question) | 1 | 1830.2 | 1830.2 | 5.65 | 0.32 |
| `af_heart` | line_2 (planned_question) | 2 | 1838.3 | 1838.3 | 5.66 | 0.32 |
| `af_heart` | line_2 (planned_question) | 3 | 1875.1 | 1875.1 | 5.66 | 0.33 |
| `af_heart` | line_3 (acknowledgement) | 1 | 485.6 | 485.6 | 1.15 | 0.42 |
| `af_heart` | line_3 (acknowledgement) | 2 | 486.6 | 486.6 | 1.16 | 0.42 |
| `af_heart` | line_3 (acknowledgement) | 3 | 550.9 | 550.9 | 1.16 | 0.47 |
| `af_heart` | line_4 (positive_feedback) | 1 | 2090.2 | 2090.2 | 6.42 | 0.33 |
| `af_heart` | line_4 (positive_feedback) | 2 | 2074.7 | 2074.7 | 6.42 | 0.32 |
| `af_heart` | line_4 (positive_feedback) | 3 | 2135.1 | 2135.1 | 6.42 | 0.33 |
| `af_heart` | line_5 (numbers_metrics) | 1 | 3340.5 | 3340.5 | 9.98 | 0.33 |
| `af_heart` | line_5 (numbers_metrics) | 2 | 3374.2 | 3374.2 | 9.98 | 0.34 |
| `af_heart` | line_5 (numbers_metrics) | 3 | 3421.6 | 3421.6 | 9.98 | 0.34 |
| `en-IN-NeerjaNeural` | line_1 (greeting) | 1 | 1824.2 | 3572.9 | 7.22 | 0.49 |
| `en-IN-NeerjaNeural` | line_1 (greeting) | 2 | 853.7 | 1351.3 | 7.22 | 0.19 |
| `en-IN-NeerjaNeural` | line_1 (greeting) | 3 | 872.5 | 1359.0 | 7.22 | 0.19 |
| `en-IN-NeerjaNeural` | line_2 (planned_question) | 1 | 2342.3 | 3430.7 | 6.60 | 0.52 |
| `en-IN-NeerjaNeural` | line_2 (planned_question) | 2 | 873.0 | 1199.5 | 6.60 | 0.18 |
| `en-IN-NeerjaNeural` | line_2 (planned_question) | 3 | 840.6 | 1235.9 | 6.60 | 0.19 |
| `en-IN-NeerjaNeural` | line_3 (acknowledgement) | 1 | 824.8 | 1101.4 | 1.87 | 0.59 |
| `en-IN-NeerjaNeural` | line_3 (acknowledgement) | 2 | 740.9 | 1007.7 | 1.87 | 0.54 |
| `en-IN-NeerjaNeural` | line_3 (acknowledgement) | 3 | 790.0 | 1025.3 | 1.87 | 0.55 |
| `en-IN-NeerjaNeural` | line_4 (positive_feedback) | 1 | 880.6 | 1310.7 | 7.92 | 0.17 |
| `en-IN-NeerjaNeural` | line_4 (positive_feedback) | 2 | 768.0 | 1273.7 | 7.92 | 0.16 |
| `en-IN-NeerjaNeural` | line_4 (positive_feedback) | 3 | 843.7 | 1164.0 | 7.92 | 0.15 |
| `en-IN-NeerjaNeural` | line_5 (numbers_metrics) | 1 | 2993.6 | 4396.7 | 10.37 | 0.42 |
| `en-IN-NeerjaNeural` | line_5 (numbers_metrics) | 2 | 809.4 | 1227.3 | 10.37 | 0.12 |
| `en-IN-NeerjaNeural` | line_5 (numbers_metrics) | 3 | 808.8 | 1314.8 | 10.37 | 0.13 |
| `en-IN-PrabhatNeural` | line_1 (greeting) | 1 | 1033.0 | 1767.5 | 7.49 | 0.24 |
| `en-IN-PrabhatNeural` | line_1 (greeting) | 2 | 767.9 | 1107.6 | 7.49 | 0.15 |
| `en-IN-PrabhatNeural` | line_1 (greeting) | 3 | 838.6 | 1217.4 | 7.49 | 0.16 |
| `en-IN-PrabhatNeural` | line_2 (planned_question) | 1 | 1707.3 | 2155.3 | 6.48 | 0.33 |
| `en-IN-PrabhatNeural` | line_2 (planned_question) | 2 | 869.1 | 1201.0 | 6.48 | 0.19 |
| `en-IN-PrabhatNeural` | line_2 (planned_question) | 3 | 835.4 | 1262.6 | 6.48 | 0.19 |
| `en-IN-PrabhatNeural` | line_3 (acknowledgement) | 1 | 836.4 | 1087.7 | 1.87 | 0.58 |
| `en-IN-PrabhatNeural` | line_3 (acknowledgement) | 2 | 791.1 | 1048.7 | 1.87 | 0.56 |
| `en-IN-PrabhatNeural` | line_3 (acknowledgement) | 3 | 885.5 | 1182.9 | 1.87 | 0.63 |
| `en-IN-PrabhatNeural` | line_4 (positive_feedback) | 1 | 841.2 | 1270.4 | 7.80 | 0.16 |
| `en-IN-PrabhatNeural` | line_4 (positive_feedback) | 2 | 883.4 | 1483.7 | 7.80 | 0.19 |
| `en-IN-PrabhatNeural` | line_4 (positive_feedback) | 3 | 773.2 | 1137.3 | 7.80 | 0.15 |
| `en-IN-PrabhatNeural` | line_5 (numbers_metrics) | 1 | 1275.4 | 1761.5 | 10.94 | 0.16 |
| `en-IN-PrabhatNeural` | line_5 (numbers_metrics) | 2 | 784.3 | 1240.8 | 10.94 | 0.11 |
| `en-IN-PrabhatNeural` | line_5 (numbers_metrics) | 3 | 770.9 | 1281.2 | 10.94 | 0.12 |
| `en-IN-NeerjaExpressiveNeural` | line_1 (greeting) | 1 | 1498.6 | 2646.4 | 7.25 | 0.37 |
| `en-IN-NeerjaExpressiveNeural` | line_1 (greeting) | 2 | 822.6 | 1176.1 | 7.25 | 0.16 |
| `en-IN-NeerjaExpressiveNeural` | line_1 (greeting) | 3 | 785.3 | 1113.3 | 7.25 | 0.15 |
| `en-IN-NeerjaExpressiveNeural` | line_2 (planned_question) | 1 | 2624.8 | 3063.8 | 6.31 | 0.49 |
| `en-IN-NeerjaExpressiveNeural` | line_2 (planned_question) | 2 | 945.6 | 1387.4 | 6.31 | 0.22 |
| `en-IN-NeerjaExpressiveNeural` | line_2 (planned_question) | 3 | 2483.1 | 3003.7 | 6.31 | 0.48 |
| `en-IN-NeerjaExpressiveNeural` | line_3 (acknowledgement) | 1 | 840.2 | 1130.7 | 1.87 | 0.60 |
| `en-IN-NeerjaExpressiveNeural` | line_3 (acknowledgement) | 2 | 804.2 | 1062.2 | 1.87 | 0.57 |
| `en-IN-NeerjaExpressiveNeural` | line_3 (acknowledgement) | 3 | 811.8 | 1111.4 | 1.87 | 0.59 |
| `en-IN-NeerjaExpressiveNeural` | line_4 (positive_feedback) | 1 | 844.3 | 1211.6 | 7.75 | 0.16 |
| `en-IN-NeerjaExpressiveNeural` | line_4 (positive_feedback) | 2 | 871.7 | 1256.1 | 7.75 | 0.16 |
| `en-IN-NeerjaExpressiveNeural` | line_4 (positive_feedback) | 3 | 717.8 | 1083.9 | 7.75 | 0.14 |
| `en-IN-NeerjaExpressiveNeural` | line_5 (numbers_metrics) | 1 | 2254.2 | 2729.2 | 9.82 | 0.28 |
| `en-IN-NeerjaExpressiveNeural` | line_5 (numbers_metrics) | 2 | 891.2 | 1471.2 | 9.82 | 0.15 |
| `en-IN-NeerjaExpressiveNeural` | line_5 (numbers_metrics) | 3 | 848.4 | 1305.0 | 9.82 | 0.13 |

---

## 5. Human Evaluation Protocol

- Pre-generated static samples for blind listening are located in `data/tts_samples/previews/`.
- Preview endpoint: `/tts/preview/{voice}` (returns cached static audio with zero live synthesis).
- Final selection of candidate accent or preferred voice: **NEEDS HUMAN**.
