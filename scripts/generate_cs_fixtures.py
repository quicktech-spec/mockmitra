"""
scripts/generate_cs_fixtures.py

Generates 4 role-appropriate synthetic Customer Support answers using Kokoro ONNX:
- cs_strong.wav: Strong, structured customer support response (active listening, log analysis, ownership, SLA follow-up)
- cs_mediocre.wav: Mediocre response (generic apologies, lacks concrete troubleshooting steps)
- cs_weak.wav: Weak response (unhelpful, dismissive of customer)
- cs_offtopic.wav: Completely off-topic response (discussing unrelated personal hobbies)

Labeled as synthetic fixtures per AGENTS.md Rule 13.
"""

import os
import sys
import asyncio

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from backend.config import load_settings
from backend.audio.tts import KokoroTTSAdapter

FIXTURES = {
    "cs_strong.wav": (
        "When handling an upset customer, I listen actively without interrupting, validate their frustration, and take complete ownership. "
        "I check our ticket history and system logs to identify the root cause, provide a transparent resolution timeline, and follow up within one hour."
    ),
    "cs_mediocre.wav": (
        "I apologize to the customer for the inconvenience and tell them I will try my best to help them. "
        "I check their account in the dashboard, and if it is too difficult I escalate the ticket to my supervisor."
    ),
    "cs_weak.wav": (
        "I don't know, customers are angry all the time so I just tell them company policy says no refunds and ask them to call back later."
    ),
    "cs_offtopic.wav": (
        "On weekends I really enjoy playing cricket with my friends in the park and cooking Italian pasta for dinner."
    )
}

async def generate():
    settings = load_settings()
    adapter = KokoroTTSAdapter(settings=settings)
    out_dir = os.path.join(project_root, "data", "voice_fixtures", "customer_support")
    os.makedirs(out_dir, exist_ok=True)

    print("Generating Customer Support synthetic voice fixtures with Kokoro-ONNX (af_heart)...")
    for filename, text in FIXTURES.items():
        out_path = os.path.join(out_dir, filename)
        print(f"\n[Synthesizing] {filename}...")
        res = await adapter.synthesize(text, voice="af_heart", output_path=out_path)
        print(f"[OK] Saved: {out_path} ({res.file_size_bytes} bytes, latency: {res.latency_ms:.1f}ms)")
        print(f"  Text: \"{text[:70]}...\"")

    print("\n[OK] All 4 Customer Support fixtures generated successfully.")

if __name__ == "__main__":
    asyncio.run(generate())
