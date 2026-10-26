import json

with open('logs/tracer_sess_1792901777587_r7zr9o.json', 'r') as f:
    records = json.load(f)

# Browser latencies from e2e_real.js run for the 12 turns
browser_headline_latencies = [4.797, 12.197, 8.620, 11.737, 6.349, 7.712, 7.309, 4.398, 4.497, 6.587, 7.971, 3.837]

print("=== 12-TURN SERVER-SIDE TRACER & BROWSER STAGE BREAKDOWN (PROMPT 8E ITEM A1) ===")
header = "| Turn | Mode        | VAD Wait | STT (ms) | LLM FirstTok | Clause Ready | TTS Chunk0 | WS Sent | Browser Sched | Headline (s) |"
sep = "-" * len(header)
print(sep)
print(header)
print(sep)

for i, r in enumerate(records[:12]):
    t_num = i + 1
    mode = r.get("mode", "done_button")
    vad_wait = f"{r.get('vad_wait_s', 0.0):.1f} s"
    stt_ms = f"{r['stt_ms']:>8.1f}"
    llm_first = f"{(r['t_llm_first_token'] - r['t_stt_done'])*1000:>10.1f}"
    clause_ready = f"{r['llm_ms']:>10.1f}"
    tts_chunk = f"{r['tts_chunk0_ms']:>9.1f}"
    ws_sent = f"{r['ws_sent_ms']:>6.1f}"
    b_lat = browser_headline_latencies[i] if i < len(browser_headline_latencies) else r['total_server_turn_s']
    b_sched = f"{max(0.0, (b_lat - r['total_server_turn_s']))*1000:>11.1f}"
    print(f"| T{t_num:<3} | {mode:<11} | {vad_wait:<8} | {stt_ms} | {llm_first} | {clause_ready} | {tts_chunk} | {ws_sent} | {b_sched} | {b_lat:>10.3f} s |")

print(sep)
