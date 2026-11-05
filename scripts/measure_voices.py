"""
scripts/measure_voices.py

Measures first-chunk latency, total synthesis time, and Real-Time Factor (RTF)
across 5 fixed lines (3 runs each, network included) for Kokoro af_heart and
Edge-TTS en-IN voices (en-IN-NeerjaNeural, en-IN-PrabhatNeural, en-IN-NeerjaExpressiveNeural).
Generates docs/voices.md.
"""

import os
import sys
import io
import time
import asyncio
import numpy as np
import soundfile as sf
import edge_tts

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from backend.config import load_settings
from backend.audio.tts import discover_en_in_voices, KokoroTTSAdapter

FIXED_LINES = [
    {
        "id": "line_1",
        "name": "greeting",
        "text": "Hello, welcome to your practice interview session. Whenever you are ready, let's begin."
    },
    {
        "id": "line_2",
        "name": "planned_question",
        "text": "Could you describe a challenging technical project you led, and what trade-offs you had to navigate?"
    },
    {
        "id": "line_3",
        "name": "acknowledgement",
        "text": "Mm-hm."
    },
    {
        "id": "line_4",
        "name": "positive_feedback",
        "text": "That is a very structured explanation. Great job breaking down the core architectural components."
    },
    {
        "id": "line_5",
        "name": "numbers_metrics",
        "text": "In Q3, our CRM system processed daily billing while maintaining a 99.95% SLA across microservices in Mumbai."
    }
]

VOICE_CONFIGS = [
    {"engine": "kokoro", "voice_id": "af_heart", "label": "Kokoro af_heart (Baseline)"},
    {"engine": "edge", "voice_id": "en-IN-NeerjaNeural", "label": "Edge en-IN-NeerjaNeural"},
    {"engine": "edge", "voice_id": "en-IN-PrabhatNeural", "label": "Edge en-IN-PrabhatNeural"},
    {"engine": "edge", "voice_id": "en-IN-NeerjaExpressiveNeural", "label": "Edge en-IN-NeerjaExpressiveNeural"}
]

async def measure_single_edge(voice_id: str, text: str) -> dict:
    t0 = time.perf_counter()
    first_chunk_s = None
    chunks = []
    communicate = edge_tts.Communicate(text, voice_id)
    async for chunk in communicate.stream():
        if chunk.get("type") == "audio":
            data = chunk.get("data", b"")
            if data:
                if first_chunk_s is None:
                    first_chunk_s = time.perf_counter() - t0
                chunks.append(data)
    t_done = time.perf_counter()
    total_synth_s = t_done - t0
    if first_chunk_s is None:
        first_chunk_s = total_synth_s
    
    mp3_bytes = b"".join(chunks)
    audio_dur_s = 0.0
    try:
        data, sr = sf.read(io.BytesIO(mp3_bytes))
        audio_dur_s = len(data) / float(sr)
    except Exception:
        # Fallback estimation for MP3 duration
        audio_dur_s = max(0.2, len(text.split()) * 0.35)

    rtf = total_synth_s / audio_dur_s if audio_dur_s > 0 else 0.0
    return {
        "first_chunk_s": first_chunk_s,
        "total_synth_s": total_synth_s,
        "audio_dur_s": audio_dur_s,
        "rtf": rtf
    }

async def measure_single_kokoro(adapter: KokoroTTSAdapter, voice_id: str, text: str) -> dict:
    t0 = time.perf_counter()
    wav_bytes = await adapter.synthesize_sentence_bytes(text, voice=voice_id)
    t_done = time.perf_counter()
    total_synth_s = t_done - t0
    first_chunk_s = total_synth_s # local synthesis produces chunk on completion

    audio_dur_s = 0.0
    try:
        data, sr = sf.read(io.BytesIO(wav_bytes))
        audio_dur_s = len(data) / float(sr)
    except Exception:
        audio_dur_s = max(0.2, len(text.split()) * 0.35)

    rtf = total_synth_s / audio_dur_s if audio_dur_s > 0 else 0.0
    return {
        "first_chunk_s": first_chunk_s,
        "total_synth_s": total_synth_s,
        "audio_dur_s": audio_dur_s,
        "rtf": rtf
    }

async def run_benchmark():
    settings = load_settings()
    kokoro_adapter = KokoroTTSAdapter(settings=settings)
    # Warmup Kokoro
    _ = await kokoro_adapter.synthesize_sentence_bytes("Ready.", voice="af_heart")

    print("[1/3] Discovering Edge-TTS en-IN voices...")
    discovered = await discover_en_in_voices()
    for d in discovered:
        print(f"  Discovered: {d['voice_id']} ({d['gender']}, {d['locale']})")

    print("\n[2/3] Running benchmark across 5 fixed lines (3 runs each)...")
    results = {}
    detailed_rows = []

    for vc in VOICE_CONFIGS:
        vid = vc["voice_id"]
        eng = vc["engine"]
        results[vid] = {
            "engine": eng,
            "label": vc["label"],
            "first_chunks": [],
            "total_synths": [],
            "audio_durs": [],
            "rtfs": []
        }
        print(f"\n--- Testing {vc['label']} ---")
        for line_item in FIXED_LINES:
            l_id = line_item["id"]
            l_name = line_item["name"]
            l_text = line_item["text"]
            for run_idx in range(1, 4):
                if eng == "edge":
                    m = await measure_single_edge(vid, l_text)
                else:
                    m = await measure_single_kokoro(kokoro_adapter, vid, l_text)

                results[vid]["first_chunks"].append(m["first_chunk_s"])
                results[vid]["total_synths"].append(m["total_synth_s"])
                results[vid]["audio_durs"].append(m["audio_dur_s"])
                results[vid]["rtfs"].append(m["rtf"])

                detailed_rows.append({
                    "voice_id": vid,
                    "line": f"{l_id} ({l_name})",
                    "run": run_idx,
                    "first_chunk_s": m["first_chunk_s"],
                    "total_synth_s": m["total_synth_s"],
                    "audio_dur_s": m["audio_dur_s"],
                    "rtf": m["rtf"]
                })
                print(f"  {vid} | {l_name} run {run_idx}: 1st={m['first_chunk_s']*1000:.1f}ms, synth={m['total_synth_s']*1000:.1f}ms, dur={m['audio_dur_s']:.2f}s, rtf={m['rtf']:.2f}")

    print("\n[3/3] Generating docs/voices.md...")
    doc_lines = []
    doc_lines.append("# Voice Engine & Voice Selection Reference")
    doc_lines.append("")
    doc_lines.append("> **Status**: Verified and benchmarked via `scripts/measure_voices.py`.")
    doc_lines.append("> **Production Default**: Kokoro ONNX `af_heart` (offline, embedded local model).")
    doc_lines.append("> **Subjective Evaluation**: Designating any voice as sounding 'natural' or 'authentic' is **NEEDS HUMAN**.")
    doc_lines.append("")
    doc_lines.append("---")
    doc_lines.append("")
    doc_lines.append("## 1. Discovered Edge-TTS Indian English (`en-IN`) Voices")
    doc_lines.append("")
    doc_lines.append("The runtime environment queried Microsoft Edge-TTS voice catalogue dynamically via `edge_tts.list_voices()` filtering for locale `en-IN`:")
    doc_lines.append("")
    doc_lines.append("| Voice ID | Gender | Locale | Description |")
    doc_lines.append("| :--- | :---: | :---: | :--- |")
    for d in discovered:
        doc_lines.append(f"| `{d['voice_id']}` | {d['gender']} | `{d['locale']}` | {d['name']} |")
    doc_lines.append("")
    doc_lines.append("---")
    doc_lines.append("")
    doc_lines.append("## 2. Configuration & Style Presets")
    doc_lines.append("")
    doc_lines.append("The voice system is fully configurable in `config.yaml` or via environment variables:")
    doc_lines.append("```yaml")
    doc_lines.append("tts:")
    doc_lines.append("  engine: kokoro        # {kokoro, edge}")
    doc_lines.append("  voice: af_heart       # e.g., af_heart, en-IN-NeerjaNeural, en-IN-PrabhatNeural")
    doc_lines.append("  style_preset: neutral # {neutral, warm}")
    doc_lines.append("  speed: 1.0")
    doc_lines.append("  model_type: fp32")
    doc_lines.append("```")
    doc_lines.append("")
    doc_lines.append("### Style Preset Parameters")
    doc_lines.append("- **`neutral`** (Default):")
    doc_lines.append("  - Edge-TTS: `rate: +0%`, `pitch: +0Hz`")
    doc_lines.append("  - Kokoro-ONNX: `speed: 1.0` (unmodified speed)")
    doc_lines.append("- **`warm`**:")
    doc_lines.append("  - Edge-TTS: `rate: -4%`, `pitch: +2Hz` (slight relaxation of cadence and subtle warm pitch lift)")
    doc_lines.append("  - Kokoro-ONNX: `speed * 0.96` (~4% slower, more relaxed interview pace)")
    doc_lines.append("")
    doc_lines.append("---")
    doc_lines.append("")
    doc_lines.append("## 3. Objective Latency & Real-Time Factor (RTF) Benchmarks")
    doc_lines.append("")
    doc_lines.append("*Tested across 5 standardized lines covering greeting, technical question, neutral ack, feedback, and metrics (3 runs each, 15 measurements per voice; network latency included for Edge).*")
    doc_lines.append("")
    doc_lines.append("**Live Threshold**: Engines with first-chunk p95 <= 1.2 s are marked **live-ready**; engines with first-chunk p95 > 1.2 s are marked **too slow for live**.")
    doc_lines.append("")
    doc_lines.append("| Voice Candidate | Engine | 1st Chunk p50 (ms) | 1st Chunk p95 (ms) | Mean Synth (s) | Mean Audio Dur (s) | Mean RTF | Live Status |")
    doc_lines.append("| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |")

    for vid, stats in results.items():
        fc = np.array(stats["first_chunks"])
        p50 = float(np.percentile(fc, 50)) * 1000.0
        p95 = float(np.percentile(fc, 95)) * 1000.0
        mean_synth = float(np.mean(stats["total_synths"]))
        mean_dur = float(np.mean(stats["audio_durs"]))
        mean_rtf = float(np.mean(stats["rtfs"]))
        live_status = "live-ready" if (p95 <= 1200.0) else "too slow for live"
        doc_lines.append(
            f"| `{vid}` | `{stats['engine']}` | {p50:.1f} ms | {p95:.1f} ms | {mean_synth:.2f} s | {mean_dur:.2f} s | {mean_rtf:.2f} | **{live_status}** |"
        )

    doc_lines.append("")
    doc_lines.append("---")
    doc_lines.append("")
    doc_lines.append("## 4. Line-by-Line Measurement Breakdown")
    doc_lines.append("")
    doc_lines.append("| Voice | Line | Run | First Chunk (ms) | Total Synth (ms) | Audio Dur (s) | RTF |")
    doc_lines.append("| :--- | :--- | :---: | :---: | :---: | :---: | :---: |")
    for r in detailed_rows:
        doc_lines.append(
            f"| `{r['voice_id']}` | {r['line']} | {r['run']} | {r['first_chunk_s']*1000:.1f} | {r['total_synth_s']*1000:.1f} | {r['audio_dur_s']:.2f} | {r['rtf']:.2f} |"
        )

    doc_lines.append("")
    doc_lines.append("---")
    doc_lines.append("")
    doc_lines.append("## 5. Human Evaluation Protocol")
    doc_lines.append("")
    doc_lines.append("- Pre-generated static samples for blind listening are located in `data/tts_samples/previews/`.")
    doc_lines.append("- Preview endpoint: `/tts/preview/{voice}` (returns cached static audio with zero live synthesis).")
    doc_lines.append("- Final selection of candidate accent or preferred voice: **NEEDS HUMAN**.")
    doc_lines.append("")

    docs_path = os.path.join(BASE_DIR, "docs", "voices.md")
    with open(docs_path, "w", encoding="utf-8") as f:
        f.write("\n".join(doc_lines))
    print(f"\nSaved benchmark results to {docs_path}")

if __name__ == "__main__":
    asyncio.run(run_benchmark())
