import os
import json
import numpy as np

def analyze_tracers():
    logs_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "logs")
    tracer_files = [
        "tracer_sess_1793242042803_zlgvy8.json",
        "tracer_sess_1793242127173_7ttf71.json",
        "tracer_sess_1792901777587_r7zr9o.json"
    ]
    
    all_turns = []
    for tf in tracer_files:
        path = os.path.join(logs_dir, tf)
        if os.path.exists(path):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if isinstance(data, list):
                        all_turns.extend(data)
            except Exception as e:
                print(f"Error reading {tf}: {e}")

    print(f"Loaded {len(all_turns)} turn tracer records.")
    
    # Analyze stages
    stt_times = [t.get("stt_ms", 0.0) for t in all_turns if t.get("stt_ms") is not None]
    llm_times = [t.get("llm_ms", 0.0) for t in all_turns if t.get("llm_ms") is not None]
    tts_chunk0_times = [t.get("tts_chunk0_ms", 0.0) for t in all_turns if t.get("tts_chunk0_ms") is not None]
    total_server_times = [t.get("total_server_turn_s", 0.0) * 1000.0 for t in all_turns if t.get("total_server_turn_s") is not None]
    vad_wait_times = [t.get("vad_wait_s", 0.0) * 1000.0 for t in all_turns if t.get("vad_wait_s") is not None]

    print("\n================================================================================")
    print("STAGE LATENCY SUMMARY (OVER REAL-BROWSER TURNS)")
    print("================================================================================")
    for name, vals in [
        ("VAD Wait Time (ms)", vad_wait_times),
        ("STT Transcription (ms)", stt_times),
        ("LLM Reply Generation (ms)", llm_times),
        ("TTS First Chunk Ready (ms)", tts_chunk0_times),
        ("Total Server Latency (ms)", total_server_times)
    ]:
        if vals:
            med = np.median(vals)
            p95 = np.percentile(vals, 95)
            min_v = np.min(vals)
            max_v = np.max(vals)
            print(f"{name:<30} | Median: {med:7.1f} ms | p95: {p95:7.1f} ms | Min: {min_v:7.1f} ms | Max: {max_v:7.1f} ms")

    # Mode breakdown: Done Button vs VAD End
    done_turns = [t for t in all_turns if t.get("mode") == "done_button"]
    vad_turns = [t for t in all_turns if t.get("mode") == "vad_end"]
    print(f"\nMode Breakdown: {len(done_turns)} Done Button turns, {len(vad_turns)} VAD End turns.")
    if done_turns:
        done_totals = [t.get("total_server_turn_s", 0.0) * 1000.0 for t in done_turns]
        print(f"Done Button Turns: Median = {np.median(done_totals):.1f} ms, p95 = {np.percentile(done_totals, 95):.1f} ms")
    if vad_turns:
        vad_totals = [t.get("total_server_turn_s", 0.0) * 1000.0 for t in vad_turns]
        from backend.config import load_settings
        silence_s = getattr(load_settings().vad, "end_of_speech_silence_s", 4.0)
        print(f"VAD End Turns:     Median = {np.median(vad_totals):.1f} ms, p95 = {np.percentile(vad_totals, 95):.1f} ms (plus {silence_s:.1f}s silence wait)")

if __name__ == "__main__":
    analyze_tracers()
