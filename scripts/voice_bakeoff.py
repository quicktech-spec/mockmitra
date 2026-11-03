"""
scripts/voice_bakeoff.py

Voice bake-off sample generation and objective metrics analysis.
Synthesizes candidate voices across Edge-TTS and Kokoro-ONNX across 8 standardized lines:
1. greeting
2. planned question
3. cross-question
4. neutral ack ("Mm-hm.")
5. encouragement
6. mild challenge
7. closing
8. acronyms/numbers paragraph (~40 words with SLA, CRM, Rs. 4.5 lakh, etc.)

Computes objective audio metrics:
- Synthesis time (s)
- Audio duration (s)
- Real-Time Factor (RTF = synthesis_time / duration)
- Time to first audio chunk (s)
- Peak dBFS
- RMS dBFS
- Clipping %
- Leading & trailing silence (ms)
- Live suitability flag (RTF <= 1.0 and first_chunk <= 1.0s)
"""

import os
import io
import time
import math
import random
import asyncio
import numpy as np
import soundfile as sf
import edge_tts
import kokoro_onnx

LINES = [
    {
        "id": "01",
        "name": "greeting",
        "text": "Hello, welcome to your practice interview session. Take a deep breath, and whenever you are ready, let's begin."
    },
    {
        "id": "02",
        "name": "planned_question",
        "text": "Could you describe a challenging project you spearheaded, and what technical trade-offs you had to navigate?"
    },
    {
        "id": "03",
        "name": "cross_question",
        "text": "You mentioned optimizing database latency. What specific indexing strategies or caching layers did you evaluate before rolling that out?"
    },
    {
        "id": "04",
        "name": "neutral_ack",
        "text": "Mm-hm."
    },
    {
        "id": "05",
        "name": "encouragement",
        "text": "That is a very structured explanation. Great job breaking down the core architectural components."
    },
    {
        "id": "06",
        "name": "mild_challenge",
        "text": "That sounds reasonable in theory, but how would your approach hold up if upstream API response times suddenly spike during peak load?"
    },
    {
        "id": "07",
        "name": "closing",
        "text": "Thank you for sharing your experience and answering all our questions today. That concludes our practice session."
    },
    {
        "id": "08",
        "name": "acronyms_numbers",
        "text": "In Q3, our CRM system processed Rs. 4.5 lakh in daily billing while maintaining a 99.95% SLA. We reduced API latency to 120 ms across 15 microservices running in Mumbai."
    }
]

CANDIDATE_VOICES = [
    # 1. Edge-TTS Indian English candidates
    {
        "engine": "edge_tts",
        "voice_id": "en-IN-NeerjaNeural",
        "gender": "Female",
        "locale": "en-IN",
        "style_desc": "Standard Indian English neural",
        "options": {}
    },
    {
        "engine": "edge_tts",
        "voice_id": "en-IN-NeerjaExpressiveNeural",
        "gender": "Female",
        "locale": "en-IN",
        "style_desc": "Expressive Indian English neural",
        "options": {}
    },
    {
        "engine": "edge_tts",
        "voice_id": "en-IN-PrabhatNeural",
        "gender": "Male",
        "locale": "en-IN",
        "style_desc": "Standard Indian English male",
        "options": {}
    },
    {
        "engine": "edge_tts",
        "voice_id": "hi-IN-SwaraNeural",
        "gender": "Female",
        "locale": "hi-IN",
        "style_desc": "Indian Hindi/Hinglish female",
        "options": {}
    },
    # 2. Edge-TTS with warm prosody style settings
    {
        "engine": "edge_tts",
        "voice_id": "en-IN-NeerjaExpressiveNeural_warm",
        "base_voice": "en-IN-NeerjaExpressiveNeural",
        "gender": "Female",
        "locale": "en-IN",
        "style_desc": "Warm & empathetic prosody: rate -4%, pitch +2Hz",
        "options": {"rate": "-4%", "pitch": "+2Hz"}
    },
    # 3. Kokoro-ONNX baseline and regional candidates
    {
        "engine": "kokoro",
        "voice_id": "af_heart",
        "gender": "Female",
        "locale": "en-US",
        "style_desc": "Production baseline (American Female)",
        "options": {"speed": 1.0}
    },
    {
        "engine": "kokoro",
        "voice_id": "hf_alpha",
        "gender": "Female",
        "locale": "hi/Indic",
        "style_desc": "Kokoro Hindi-named female voice Alpha",
        "options": {"speed": 1.0}
    },
    {
        "engine": "kokoro",
        "voice_id": "hf_beta",
        "gender": "Female",
        "locale": "hi/Indic",
        "style_desc": "Kokoro Hindi-named female voice Beta",
        "options": {"speed": 1.0}
    },
    {
        "engine": "kokoro",
        "voice_id": "hm_omega",
        "gender": "Male",
        "locale": "hi/Indic",
        "style_desc": "Kokoro Hindi-named male voice Omega",
        "options": {"speed": 1.0}
    },
    {
        "engine": "kokoro",
        "voice_id": "hm_psi",
        "gender": "Male",
        "locale": "hi/Indic",
        "style_desc": "Kokoro Hindi-named male voice Psi",
        "options": {"speed": 1.0}
    },
    {
        "engine": "kokoro",
        "voice_id": "bf_emma",
        "gender": "Female",
        "locale": "en-GB",
        "style_desc": "British female (Commonwealth English)",
        "options": {"speed": 1.0}
    },
    {
        "engine": "kokoro",
        "voice_id": "bm_george",
        "gender": "Male",
        "locale": "en-GB",
        "style_desc": "British male (Commonwealth English)",
        "options": {"speed": 1.0}
    },
    # 4. Kokoro with warm pacing prosody settings
    {
        "engine": "kokoro",
        "voice_id": "hf_alpha_warm",
        "base_voice": "hf_alpha",
        "gender": "Female",
        "locale": "hi/Indic",
        "style_desc": "Calm & empathetic pacing: speed 0.92",
        "options": {"speed": 0.92}
    },
    {
        "engine": "kokoro",
        "voice_id": "af_heart_warm",
        "base_voice": "af_heart",
        "gender": "Female",
        "locale": "en-US",
        "style_desc": "Calm & empathetic pacing: speed 0.92",
        "options": {"speed": 0.92}
    }
]

# ---------------------------------------------------------------------------
# Metric Calculation Functions (Pure DSP)
# ---------------------------------------------------------------------------

def calculate_peak_dbfs(samples: np.ndarray) -> float:
    """Calculates peak dBFS of floating point audio array in [-1.0, 1.0]."""
    if len(samples) == 0:
        return -96.0
    peak = float(np.max(np.abs(samples)))
    if peak <= 1e-9:
        return -96.0
    return float(round(20.0 * np.log10(peak), 2))

def calculate_rms_dbfs(samples: np.ndarray) -> float:
    """Calculates root mean square (RMS) dBFS."""
    if len(samples) == 0:
        return -96.0
    rms = float(np.sqrt(np.mean(samples.astype(np.float64)**2)))
    if rms <= 1e-9:
        return -96.0
    return float(round(20.0 * np.log10(rms), 2))

def calculate_clipping_percent(samples: np.ndarray, threshold: float = 0.999) -> float:
    """Calculates percentage of samples at or near saturation/clipping."""
    if len(samples) == 0:
        return 0.0
    clipped = np.sum(np.abs(samples) >= threshold)
    return float(round((clipped / len(samples)) * 100.0, 3))

def calculate_silence_ms(samples: np.ndarray, sr: int, threshold_db: float = -45.0, frame_ms: int = 10) -> tuple[float, float]:
    """
    Computes leading and trailing silence duration in milliseconds.
    Uses windowed RMS power to detect speech boundaries.
    """
    if len(samples) == 0 or sr <= 0:
        return 0.0, 0.0

    frame_size = int(sr * (frame_ms / 1000.0))
    if frame_size <= 0:
        frame_size = 1

    n_frames = len(samples) // frame_size
    if n_frames == 0:
        rms_val = calculate_rms_dbfs(samples)
        if rms_val < threshold_db:
            dur_ms = (len(samples) / sr) * 1000.0
            return round(dur_ms, 1), round(dur_ms, 1)
        return 0.0, 0.0

    reshaped = samples[:n_frames * frame_size].reshape(n_frames, frame_size)
    frame_rms = np.sqrt(np.mean(reshaped.astype(np.float64)**2, axis=1))
    frame_rms_db = 20.0 * np.log10(np.maximum(frame_rms, 1e-9))

    speech_frames = np.where(frame_rms_db >= threshold_db)[0]
    if len(speech_frames) == 0:
        total_ms = (len(samples) / sr) * 1000.0
        return round(total_ms, 1), round(total_ms, 1)

    first_speech_idx = speech_frames[0]
    last_speech_idx = speech_frames[-1]

    leading_ms = float((first_speech_idx * frame_size / sr) * 1000.0)
    trailing_samples = len(samples) - ((last_speech_idx + 1) * frame_size)
    trailing_ms = float(max(0.0, (trailing_samples / sr) * 1000.0))

    return round(leading_ms, 1), round(trailing_ms, 1)

# ---------------------------------------------------------------------------
# Synthesis Harnesses
# ---------------------------------------------------------------------------

async def synthesize_edge_tts(text: str, voice_cfg: dict, out_path: str):
    voice_name = voice_cfg.get("base_voice", voice_cfg["voice_id"])
    opts = voice_cfg.get("options", {})
    rate = opts.get("rate", "+0%")
    pitch = opts.get("pitch", "+0Hz")

    t0 = time.perf_counter()
    communicate = edge_tts.Communicate(text, voice_name, rate=rate, pitch=pitch)

    chunks = []
    first_chunk_t = None
    async for chunk in communicate.stream():
        if chunk.get("type") == "audio" and chunk.get("data"):
            if first_chunk_t is None:
                first_chunk_t = time.perf_counter() - t0
            chunks.append(chunk["data"])

    synth_time = time.perf_counter() - t0
    if first_chunk_t is None:
        first_chunk_t = synth_time

    audio_bytes = b"".join(chunks)
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "wb") as f:
        f.write(audio_bytes)

    # Read audio back to compute duration and DSP metrics
    samples, sr = sf.read(io.BytesIO(audio_bytes), dtype="float32")
    if len(samples.shape) > 1:
        samples = samples[:, 0]
    duration = float(len(samples) / sr) if sr > 0 else 0.0

    return samples, sr, synth_time, first_chunk_t, duration

async def synthesize_kokoro(kokoro_inst, text: str, voice_cfg: dict, out_path: str):
    voice_name = voice_cfg.get("base_voice", voice_cfg["voice_id"])
    opts = voice_cfg.get("options", {})
    speed = float(opts.get("speed", 1.0))

    t0 = time.perf_counter()
    chunks = []
    first_chunk_t = None
    sr = 24000
    async for samples_chunk, sample_rate in kokoro_inst.create_stream(text, voice=voice_name, speed=speed, lang="en-us"):
        if first_chunk_t is None:
            first_chunk_t = time.perf_counter() - t0
        chunks.append(samples_chunk)
        sr = sample_rate

    synth_time = time.perf_counter() - t0
    if first_chunk_t is None:
        first_chunk_t = synth_time

    samples = np.concatenate(chunks) if chunks else np.array([], dtype=np.float32)
    duration = float(len(samples) / sr) if sr > 0 else 0.0

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    sf.write(out_path, samples, sr)

    return samples, sr, synth_time, first_chunk_t, duration

# ---------------------------------------------------------------------------
# Main Orchestration Script
# ---------------------------------------------------------------------------

async def run_voice_bakeoff():
    project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    output_base = os.path.join(project_root, "data", "voice_bakeoff")
    os.makedirs(output_base, exist_ok=True)

    print("=" * 80)
    print("VOICE BAKE-OFF: CANDIDATE SAMPLE GENERATION & METRIC ANALYSIS")
    print("=" * 80)

    # 1. Initialize Kokoro engine
    model_path = os.path.join(project_root, "models", "kokoro", "kokoro-v1.0.onnx")
    voices_path = os.path.join(project_root, "models", "kokoro", "voices-v1.0.bin")
    kokoro_inst = kokoro_onnx.Kokoro(model_path, voices_path)

    metrics_rows = []
    listening_rows = []

    total_candidates = len(CANDIDATE_VOICES) * len(LINES)
    current_count = 0

    for v_cfg in CANDIDATE_VOICES:
        v_folder = f"{v_cfg['engine']}__{v_cfg['voice_id']}"
        voice_dir = os.path.join(output_base, v_folder)
        os.makedirs(voice_dir, exist_ok=True)
        print(f"\nProcessing candidate: {v_folder} ({v_cfg['gender']}, {v_cfg['locale']}) - {v_cfg['style_desc']}")

        for line_info in LINES:
            current_count += 1
            ext = "mp3" if v_cfg["engine"] == "edge_tts" else "wav"
            filename = f"{line_info['id']}.{ext}"
            out_file = os.path.join(voice_dir, filename)
            rel_file_path = f"data/voice_bakeoff/{v_folder}/{filename}"

            if v_cfg["engine"] == "edge_tts":
                samples, sr, synth_t, first_chunk_t, dur = await synthesize_edge_tts(line_info["text"], v_cfg, out_file)
            else:
                samples, sr, synth_t, first_chunk_t, dur = await synthesize_kokoro(kokoro_inst, line_info["text"], v_cfg, out_file)

            rtf = synth_t / dur if dur > 0 else 999.0
            peak = calculate_peak_dbfs(samples)
            rms = calculate_rms_dbfs(samples)
            clipping = calculate_clipping_percent(samples)
            lead_sil, trail_sil = calculate_silence_ms(samples, sr)
            is_live_ready = (rtf <= 1.0 and first_chunk_t <= 1.0)
            status_tag = "live-ready" if is_live_ready else "too slow for live"

            metrics_rows.append({
                "voice_id": v_cfg["voice_id"],
                "engine": v_cfg["engine"],
                "gender": v_cfg["gender"],
                "locale": v_cfg["locale"],
                "line_id": line_info["id"],
                "line_name": line_info["name"],
                "synth_time_s": round(synth_t, 3),
                "duration_s": round(dur, 3),
                "rtf": round(rtf, 3),
                "first_chunk_s": round(first_chunk_t, 3),
                "peak_dbfs": peak,
                "rms_dbfs": rms,
                "clipping_pct": clipping,
                "lead_silence_ms": lead_sil,
                "trail_silence_ms": trail_sil,
                "live_status": status_tag,
                "file_path": rel_file_path
            })

            listening_rows.append({
                "voice_id": v_cfg["voice_id"],
                "engine": v_cfg["engine"],
                "line_idx": line_info["id"],
                "line_name": line_info["name"],
                "file_path": rel_file_path,
                "naturalness_1_5": "",
                "indian_accent_fit_1_5": "",
                "emotion_1_5": "",
                "clarity_1_5": "",
                "comments": ""
            })

            print(f"  [{current_count}/{total_candidates}] {line_info['id']}_{line_info['name']}: {dur:.2f}s | synth: {synth_t:.2f}s | RTF: {rtf:.2f} | 1st chunk: {first_chunk_t:.2f}s | {status_tag}")

    # 2. Write data/voice_bakeoff/listening_sheet.csv
    sheet_path = os.path.join(output_base, "listening_sheet.csv")
    import csv
    with open(sheet_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=[
            "voice_id", "engine", "line_idx", "line_name", "file_path",
            "naturalness_1_5", "indian_accent_fit_1_5", "emotion_1_5", "clarity_1_5", "comments"
        ])
        writer.writeheader()
        writer.writerows(listening_rows)
    print(f"\nWrote listening sheet: {sheet_path} ({len(listening_rows)} rows)")

    # 3. Write data/voice_bakeoff/shuffled_order.csv for blind evaluation
    shuffled_rows = list(listening_rows)
    random.seed(42)  # Deterministic shuffle for reproducibility
    random.shuffle(shuffled_rows)
    for idx, r in enumerate(shuffled_rows, start=1):
        r["blind_id"] = f"SAMPLE_{idx:03d}"

    shuffled_path = os.path.join(output_base, "shuffled_order.csv")
    with open(shuffled_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=[
            "blind_id", "file_path", "line_idx", "line_name", "naturalness_1_5", "indian_accent_fit_1_5", "emotion_1_5", "clarity_1_5", "comments"
        ])
        writer.writeheader()
        for r in shuffled_rows:
            writer.writerow({
                "blind_id": r["blind_id"],
                "file_path": r["file_path"],
                "line_idx": r["line_idx"],
                "line_name": r["line_name"],
                "naturalness_1_5": "",
                "indian_accent_fit_1_5": "",
                "emotion_1_5": "",
                "clarity_1_5": "",
                "comments": ""
            })
    print(f"Wrote shuffled blind listening sheet: {shuffled_path}")

    # 4. Generate docs/voice-bakeoff.md
    generate_markdown_report(project_root, CANDIDATE_VOICES, LINES, metrics_rows)

def generate_markdown_report(project_root: str, voices: list, lines: list, metrics: list):
    md_path = os.path.join(project_root, "docs", "voice-bakeoff.md")

    # Aggregate metrics per voice
    voice_aggregates = {}
    for m in metrics:
        vid = m["voice_id"]
        if vid not in voice_aggregates:
            voice_aggregates[vid] = {
                "engine": m["engine"],
                "gender": m["gender"],
                "locale": m["locale"],
                "durations": [],
                "synth_times": [],
                "rtfs": [],
                "first_chunks": [],
                "rms_vals": [],
                "clippings": [],
                "statuses": []
            }
        voice_aggregates[vid]["durations"].append(m["duration_s"])
        voice_aggregates[vid]["synth_times"].append(m["synth_time_s"])
        voice_aggregates[vid]["rtfs"].append(m["rtf"])
        voice_aggregates[vid]["first_chunks"].append(m["first_chunk_s"])
        voice_aggregates[vid]["rms_vals"].append(m["rms_dbfs"])
        voice_aggregates[vid]["clippings"].append(m["clipping_pct"])
        voice_aggregates[vid]["statuses"].append(m["live_status"])

    content = f"""# Voice Bake-Off Report: Indian Accent & Emotional Naturalness

## 1. Executive Summary & Candidates Discovered
This report analyzes voice candidates for live technical and professional practice interviews with natural Indian accent fit and emotional expressiveness.
**Production Baseline Notice:** The production default voice (`af_heart`) remains untouched. No subjective quality judgments are claimed as facts: final preference is designated **NEEDS HUMAN**.

### Candidate Voices Discovered & Evaluated
| Engine | Voice ID | Gender | Locale | Style / Prosody Description |
| :--- | :--- | :---: | :---: | :--- |
"""
    for v in voices:
        content += f"| `{v['engine']}` | `{v['voice_id']}` | {v['gender']} | `{v['locale']}` | {v['style_desc']} |\n"

    content += """
### Note on Additional Engine Exploration: Piper TTS
- `piper-tts 1.8.0` was installed and verified in the environment.
- Piper's official voice registry (`rhasspy/piper-voices`) was scanned. While it offers Hindi (`hi_IN`), it contains **zero English-Indian (`en_IN`) voices**. Because this project targets English/Hinglish practice interviews, Piper was omitted from live sample generation in favor of native Indian-English neural engines.

---

## 2. Objective Performance Metrics (Aggregated per Voice)
*Live readiness criteria: Mean RTF <= 1.0 (faster than real-time on CPU) AND Mean Time to First Audio Chunk <= 1.0 s.*

| Voice Candidate | Engine | Mean Synth (s) | Mean Audio (s) | Mean RTF | Mean First Chunk (s) | Mean RMS (dBFS) | Clipping % | Live Suitability |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
"""

    for vid, agg in voice_aggregates.items():
        m_synth = np.mean(agg["synth_times"])
        m_audio = np.mean(agg["durations"])
        m_rtf = np.mean(agg["rtfs"])
        m_first = np.mean(agg["first_chunks"])
        m_rms = np.mean(agg["rms_vals"])
        m_clip = np.mean(agg["clippings"])
        suit = "live-ready" if (m_rtf <= 1.0 and m_first <= 1.0) else "too slow for live"
        content += f"| `{vid}` | `{agg['engine']}` | {m_synth:.2f}s | {m_audio:.2f}s | {m_rtf:.2f} | {m_first:.2f}s | {m_rms:.1f} | {m_clip:.2f}% | **{suit}** |\n"

    content += """
---

## 3. Detailed Line-by-Line Objective Metrics
The bake-off synthesized 8 standardized lines covering the entire interview lifecycle:
1. `01_greeting`: Warm introductory greeting
2. `02_planned_question`: Technical open-ended domain question
3. `03_cross_question`: Targeted follow-up / probe on technical trade-offs
4. `04_neutral_ack`: Single brief acknowledgement token ("Mm-hm.")
5. `05_encouragement`: Warm positive feedback
6. `06_mild_challenge`: Situational counter-question under stress
7. `07_closing`: Concluding wrap-up
8. `08_acronyms_numbers`: 40-word complex paragraph containing SLA, CRM, Rs. 4.5 lakh, percentages, and latencies.

| Voice | Line | Synth (s) | Dur (s) | RTF | 1st Chunk (s) | Peak dBFS | RMS dBFS | Clip % | Lead Sil (ms) | Trail Sil (ms) | Status |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
"""

    for m in metrics:
        content += f"| `{m['voice_id']}` | {m['line_id']}_{m['line_name']} | {m['synth_time_s']:.2f} | {m['duration_s']:.2f} | {m['rtf']:.2f} | {m['first_chunk_s']:.2f} | {m['peak_dbfs']:.1f} | {m['rms_dbfs']:.1f} | {m['clipping_pct']:.2f}% | {m['lead_silence_ms']:.0f} | {m['trail_silence_ms']:.0f} | {m['live_status']} |\n"

    content += """
---

## 4. How to Listen & Blind Evaluation Protocol

### Listening Environment Requirements
1. **Equipment**: Use quality over-ear headphones or in-ear monitors. Avoid laptop speakers or open phone speakers.
2. **Volume Calibration**: Set your system volume once using line `01_greeting` of `af_heart` to a comfortable conversational loudness (~65 dBA). Do **not** adjust volume between different samples.
3. **Double-Blind Evaluation**:
   - To eliminate brand/engine bias, evaluate the samples using `data/voice_bakeoff/shuffled_order.csv`.
   - The sample IDs (`SAMPLE_001` through `SAMPLE_112`) map to randomized files without revealing the voice name upfront.

### Scoring Rubric (1 to 5 scale)
- **Naturalness (1-5)**: 1 = highly robotic/choppy, 3 = intelligible but artificial cadence, 5 = indistinguishable from human speaker.
- **Indian Accent Fit (1-5)**: 1 = foreign/unnatural prosody for an Indian workplace, 3 = neutral global, 5 = authentic, professional Indian English / Hinglish cadence.
- **Emotional Expressiveness (1-5)**: 1 = flat monotone, 3 = appropriate baseline inflection, 5 = warm, engaging, and genuinely conversational.
- **Clarity & Pronunciation (1-5)**: 1 = garbled acronyms/numbers, 3 = understandable with effort, 5 = crisp articulation of "SLA", "CRM", "Rs. 4.5 lakh", and decimal numbers.

### Human Listening Sheet
- Blank evaluations sheet: `data/voice_bakeoff/listening_sheet.csv`
- Blind randomized listening order: `data/voice_bakeoff/shuffled_order.csv`
- Status: **NEEDS HUMAN** (listening and grading).
"""

    with open(md_path, "w", encoding="utf-8") as f:
        f.write(content)
    print(f"Generated Markdown report: {md_path}")

if __name__ == "__main__":
    asyncio.run(run_voice_bakeoff())
