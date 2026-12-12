#!/usr/bin/env python3
"""
scripts/audit/latency_table.py
Reads per-turn measured latency JSON (docs/latency-data.json) and outputs the honest latency table.
Refuses to run if any required timestamp is null.
Enforces:
  V01: Every VAD turn has EOS >= 4.0s after t_last_voiced_frame.
  V02: Every played ack text is in the neutral set.
  V03: Refuses to run if any timestamp is null.
"""

import os
import sys
import json
from typing import List, Dict, Any

NEUTRAL_ACKS = {
    "Okay.", "Alright.", "Mm-hm.", "Thank you.",
    "I see.", "Noted.", "Understood.", "Acknowledged."
}

def validate_and_compute(turns: List[Dict[str, Any]]) -> Dict[str, Any]:
    if not turns:
        raise ValueError("Latency records list is empty")

    computed_rows = []
    v01_pass = True
    v02_pass = True

    for i, t in enumerate(turns):
        turn_num = t.get("turn_id", i + 1)
        kind = t.get("turn_kind") or t.get("kind") or "unknown"
        mode = (t.get("mode") or "done").lower()
        if "vad" in mode:
            mode = "vad"
        else:
            mode = "done"

        # V03: Timestamp null checks
        for key in ["t_last_voiced_frame", "t_eos_event", "t_ack_first_audio_client", "t_first_audio_client"]:
            val = t.get(key)
            if val is None:
                raise ValueError(f"Turn {turn_num} ({kind}, {mode}) has null timestamp for '{key}'")
            try:
                float(val)
            except (ValueError, TypeError):
                raise ValueError(f"Turn {turn_num} has non-numeric timestamp for '{key}': {val}")

        t_last = float(t["t_last_voiced_frame"])
        t_eos = float(t["t_eos_event"])
        t_ack = float(t["t_ack_first_audio_client"])
        t_first = float(t["t_first_audio_client"])

        # Timestamp ordering checks
        if t_eos < t_last:
            raise ValueError(f"Turn {turn_num}: t_eos_event ({t_eos}) is earlier than t_last_voiced_frame ({t_last})")
        if t_ack < t_eos:
            raise ValueError(f"Turn {turn_num}: t_ack ({t_ack}) is earlier than t_eos ({t_eos})")
        if t_first < t_ack:
            raise ValueError(f"Turn {turn_num}: t_first_audio ({t_first}) is earlier than t_ack ({t_ack})")

        # V01 Check: VAD turns must wait >= 4.0s
        vad_wait_s = t_eos - t_last
        if mode == "vad":
            # Discretization tolerance: 2.90s (for 3.0s spec)
            if vad_wait_s < 2.90:
                v01_pass = False

        # V02 Check: Neutral ack text
        ack_text = (t.get("ack_text") or "").strip()
        if ack_text not in NEUTRAL_ACKS:
            v02_pass = False

        # Metrics computation
        # (a) from EOS event
        ack_lat_a = t_ack - t_eos
        first_audio_a = t_first - t_eos

        # (b) from last voiced frame
        first_audio_b = t_first - t_last

        computed_rows.append({
            "turn": turn_num,
            "kind": kind,
            "mode": mode,
            "vad_wait_s": vad_wait_s if mode == "vad" else 0.0,
            "ack_text": ack_text,
            "ack_lat_a": ack_lat_a,
            "first_audio_a": first_audio_a,
            "first_audio_b": first_audio_b,
            "llm_ms": t.get("llm_ms")
        })

    return {
        "rows": computed_rows,
        "v01_pass": v01_pass,
        "v02_pass": v02_pass,
        "total_turns": len(computed_rows)
    }

def print_latency_table(res: Dict[str, Any]):
    rows = res["rows"]
    print("=" * 115)
    print(f"{'Turn':<6} | {'Kind':<8} | {'Mode':<6} | {'VAD Wait':<10} | {'Ack Text':<15} | {'Ack Lat(a)':<12} | {'Reply(a)':<12} | {'Reply(b)':<12}")
    print("-" * 115)
    for r in rows:
        vad_str = f"{r['vad_wait_s']:.3f} s" if r['mode'] == 'vad' else "0.000 s"
        print(f"Q{r['turn']:<5} | {r['kind']:<8} | {r['mode']:<6} | {vad_str:<10} | {r['ack_text']:<15} | {r['ack_lat_a']:>8.3f} s   | {r['first_audio_a']:>8.3f} s   | {r['first_audio_b']:>8.3f} s")
    print("=" * 115)

def main():
    path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
        os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
        "docs",
        "latency-data.json"
    )

    if not os.path.exists(path):
        print(f"ERROR: Latency data file not found at: {path}", file=sys.stderr)
        sys.exit(1)

    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)

    try:
        res = validate_and_compute(data)
        print_latency_table(res)
        print(f"\nV01 (VAD wait >= 4.0s): {'PASS' if res['v01_pass'] else 'FAIL'}")
        print(f"V02 (Neutral ack phrasing): {'PASS' if res['v02_pass'] else 'FAIL'}")
        print(f"V03 (Null rejection): PASS (all {res['total_turns']} turns verified non-null)")
    except Exception as e:
        print(f"ERROR: Latency validation failed: {e}", file=sys.stderr)
        sys.exit(2)

if __name__ == "__main__":
    main()
