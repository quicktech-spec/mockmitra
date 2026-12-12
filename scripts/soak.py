"""
scripts/soak.py — 30 Concurrent WebSocket Interview Sessions Soak Test.

Simulates 30 concurrent WebSocket interview sessions running 6 turns each
(including cross questions and report generation) using offline fake providers
with small random delays (5-15ms).

Tracks and asserts against Prompt N2 thresholds:
  1. All 30 sessions complete cleanly (30 / 30)
  2. Event-loop max lag < 250 ms (50 ms heartbeat monitor)
  3. Memory growth < 80 MB (tracemalloc)
  4. SQLite locked errors == 0 ("database is locked")
  5. Unhandled exceptions == 0
"""

import sys
import os
import asyncio
import json
import time
import random
import tracemalloc
import sqlite3
import ssl
from concurrent.futures import ThreadPoolExecutor
from typing import Dict, Any, List, Optional
from unittest.mock import patch

# Ensure UTF-8 output on Windows consoles
if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
if sys.stderr and hasattr(sys.stderr, "reconfigure"):
    try:
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from backend.config import load_settings
from backend.ws_handler import InterviewWebSocketHandler
from backend.interview.engine import InterviewEngine
from backend.llm.client import MultiProviderLLMClient
from backend.interview.evaluator import PerAnswerEvaluator, InterviewEvaluator, EvaluationReport, ScoreBreakdown
from backend.db.database import SessionLocal, init_db, delete_session_data
from backend.audio.stt import STTResult
from backend.audio.acknowledgements import ACKNOWLEDGEMENT_PHRASES

init_db()

class SoakWebSocket:
    """Mock WebSocket for soak testing with async message queue."""
    def __init__(self, headers: Optional[Dict[str, str]] = None):
        self.headers = headers or {}
        self.incoming = asyncio.Queue()
        self.sent_messages = []
        self.client_state = type("State", (), {"name": "CONNECTED"})()

    async def send_text(self, text: str):
        payload = json.loads(text)
        self.sent_messages.append(payload)

    async def receive(self):
        return await self.incoming.get()

    async def wait_for_type(self, target_type: str, timeout: float = 12.0) -> Dict[str, Any]:
        """Waits until a message of target_type has been sent by handler."""
        t0 = time.perf_counter()
        while time.perf_counter() - t0 < timeout:
            for m in reversed(self.sent_messages):
                if m.get("type") == target_type:
                    return m
            await asyncio.sleep(0.01)
        raise TimeoutError(f"Timed out waiting for message type '{target_type}'. Messages: {self.sent_messages}")

class FakeSTTAdapter:
    def __init__(self):
        self.call_count = 0

    def transcribe(self, audio_bytes: bytes, language: str = "en") -> STTResult:
        time.sleep(random.uniform(0.003, 0.008))
        self.call_count += 1
        return STTResult(
            transcript=f"Candidate response describing technical architecture and implementation details for turn {self.call_count}.",
            language=language,
            requested_language=language,
            is_speech_detected=True,
            latency_ms=10.0
        )

class FakeTTSManager:
    def __init__(self, settings):
        self.settings = settings
        self.adapter = type("Adapter", (), {
            "synthesize_sentence_bytes": self._synth
        })()
        self._cache = {("Okay.", "en-IN-NeerjaNeural"): [b"fake_ack_wav"]}

    async def prewarm_acks(self, voice=None):
        pass

    async def _synth(self, text, voice, speed=1.0, *args, **kwargs):
        await asyncio.sleep(random.uniform(0.002, 0.005))
        return b"fake_wav_audio"

    async def stream_audio_for_text(self, text, voice=None, cancel_event=None, turn_id=None, question_id=None, start_sentence_idx=0, tracer=None):
        await asyncio.sleep(random.uniform(0.002, 0.005))
        yield {
            "type": "tts_audio_chunk",
            "turn_id": turn_id or 1,
            "question_id": question_id or "q_1",
            "voice": voice or "en-IN-NeerjaNeural",
            "audio_base64": "ZmFrZV93YXY=",
            "sentence_idx": start_sentence_idx,
            "sentence_text": text[:30],
            "is_last": True
        }

def _fake_llm_init(self, settings=None, **kwargs):
    self.settings = settings
    self.allow_long_backoff = False
    self.max_backoff_s = 1.0
    self.groq_pool = None
    self.gemini_pool = None
    self._groq_clients = {}
    self._gemini_clients = {}

def _fake_stream(self, messages, **kwargs):
    time.sleep(random.uniform(0.003, 0.008))
    return iter(["Could you elaborate on the trade-offs you made in this implementation?"])

def _fake_generate(self, messages, **kwargs):
    time.sleep(random.uniform(0.003, 0.008))
    return type("Resp", (), {
        "content": "Could you elaborate on the trade-offs you made in this implementation?"
    })()

def _fake_evaluate(self, role, level, question, answer, **kwargs):
    time.sleep(random.uniform(0.003, 0.008))
    return type("EvalRes", (), {
        "scores": type("Scores", (), {
            "relevance": 4.0,
            "depth_and_evidence": 4.0,
            "structure_and_clarity": 4.0,
            "professionalism": 4.0
        })(),
        "ideal_points_covered": ["good trade-off analysis"],
        "ideal_points_missed": [],
        "model_used": "qwen/qwen3.8-27b",
        "had_fallback": False,
        "had_429_retry": False
    })()

def _fake_report_evaluate(self, session_id, role, level, language, history, db_session, turns_summary, planned_questions, *args, **kwargs):
    time.sleep(random.uniform(0.005, 0.012))
    return EvaluationReport(
        session_id=session_id,
        role=role,
        level=level,
        language=language,
        headline_score_100=78.5,
        band="MID",
        scores=ScoreBreakdown(relevance=7.5, depth_and_evidence=8.0, structure_and_clarity=7.5, professionalism=8.5),
        scores_10={"relevance": 7.5, "depth_and_evidence": 8.0, "structure_and_clarity": 7.5, "professionalism": 8.5},
        coverage_summary="Covered 6 turns cleanly under soak load.",
        scored_turns_count=6,
        answered_count=6,
        total_planned_questions=6,
        answered_average_10=7.8,
        calculation_explanation="Computed average across 6 turns.",
        turns_summary=turns_summary,
        strengths=["Strong architectural reasoning", "Clear technical communication"],
        improvements=["Provide more metrics", "Clarify edge cases"],
        language_coaching=[]
    )

async def run_single_soak_session(session_idx: int, metrics: Dict[str, Any], settings: Any):
    session_id = f"soak_sess_{int(time.time()*1000)}_{session_idx:02d}"

    device_id = f"soak_device_{session_idx}"
    ws = SoakWebSocket(headers={"X-Device-ID": device_id, "x-device-id": device_id})
    fake_stt = FakeSTTAdapter()
    fake_tts = FakeTTSManager(settings)
    handler = InterviewWebSocketHandler(
        websocket=ws,
        session_id=session_id,
        settings=settings,
        stt_adapter=fake_stt,
        tts_manager=fake_tts
    )

    # Pre-cache acknowledgements so prewarm doesn't need to do any work
    for p in ACKNOWLEDGEMENT_PHRASES:
        handler.ack_manager._audio_cache[(p, "en-IN-NeerjaNeural")] = b"fake_ack_wav"
        handler.ack_manager._audio_cache[(p, "hi-IN-SwaraNeural")] = b"fake_ack_wav"
        handler.ack_manager._audio_cache[(p, "af_heart")] = b"fake_ack_wav"

    # Start handler loop in background
    run_task = asyncio.create_task(handler.run())
    await asyncio.sleep(0.001)

    try:
        # 1. Start Session
        ws.incoming.put_nowait({
            "type": "text",
            "text": json.dumps({
                "type": "start_session",
                "role": "Software Developer",
                "level": "1-3 years",
                "language": "English",
                "duration": "10 minutes",
                "total_main_questions": 6,
                "consent": True,
                "device_id": device_id
            })
        })

        await ws.wait_for_type("interviewer_caption", timeout=12.0)
        t_w = time.perf_counter()
        while handler.current_state != "listening" and time.perf_counter() - t_w < 5.0:
            await asyncio.sleep(0.01)

        # 2. Run 6 Turns (3 Main questions + 3 Cross questions)
        for turn_no in range(1, 7):
            cur_captions_count = len([m for m in ws.sent_messages if m.get("type") == "interviewer_caption"])

            # Candidate speaks fake audio chunks
            ws.incoming.put_nowait({
                "type": "bytes",
                "bytes": b"\x00\x00" * 800
            })
            await asyncio.sleep(random.uniform(0.005, 0.010))

            # Candidate finishes turn with Done button
            ws.incoming.put_nowait({
                "type": "text",
                "text": json.dumps({"type": "end_answer"})
            })

            # Wait for turn state transition back to listening with new caption
            t_turn_wait = time.perf_counter()
            turn_finished = False
            while time.perf_counter() - t_turn_wait < 12.0:
                new_captions = [m for m in ws.sent_messages if m.get("type") == "interviewer_caption"]
                if len(new_captions) > cur_captions_count and handler.current_state == "listening" and not handler.is_processing_turn:
                    turn_finished = True
                    break
                await asyncio.sleep(0.01)

            if not turn_finished:
                raise TimeoutError(f"Turn {turn_no} timed out waiting for state=listening and new caption (state={handler.current_state}, processing={handler.is_processing_turn})")

        # 3. End Interview
        ws.incoming.put_nowait({
            "type": "text",
            "text": json.dumps({"type": "end_interview"})
        })

        # Wait for report ready
        await ws.wait_for_type("report_ready", timeout=12.0)

        # Disconnect WS cleanly
        ws.incoming.put_nowait({"type": "websocket.disconnect"})
        await asyncio.wait_for(run_task, timeout=4.0)

        metrics["completed_sessions"] += 1

    except Exception as e:
        import traceback
        traceback.print_exc()
        err_msg = str(e).lower()
        if "database is locked" in err_msg or "locked" in err_msg:
            metrics["sqlite_lock_errors"] += 1
        metrics["unhandled_exceptions"] += 1
        raise
    finally:
        await asyncio.to_thread(delete_session_data, session_id)

async def main():
    import argparse
    parser = argparse.ArgumentParser(description="30 Concurrent WebSocket Sessions Soak Test")
    parser.add_argument("--sessions", type=int, default=30, help="Number of concurrent sessions (default: 30)")
    args, _ = parser.parse_known_args()
    num_sessions = args.sessions

    print("================================================================================")
    print(f"PROMPT N2: {num_sessions} CONCURRENT SESSIONS SOAK TEST EXECUTION")
    print("================================================================================\n")
    metrics = {
        "completed_sessions": 0,
        "sqlite_lock_errors": 0,
        "unhandled_exceptions": 0
    }

    loop = asyncio.get_running_loop()
    default_exec = ThreadPoolExecutor(max_workers=36, thread_name_prefix="soak_worker")
    loop.set_default_executor(default_exec)

    settings = load_settings()
    settings.speculative_start_s = 1.5
    if "--silence-s" in sys.argv:
        idx = sys.argv.index("--silence-s")
        if idx + 1 < len(sys.argv):
            settings.end_of_speech_silence_s = float(sys.argv[idx + 1])

    # Warm up dependencies, models, VAD and question banks before measurement
    _warmup_engine = InterviewEngine(session_id="warmup_dummy", role="Software Developer", level="1-3 years")
    _warmup_handler = InterviewWebSocketHandler(
        websocket=SoakWebSocket(),
        session_id="warmup_dummy",
        settings=settings,
        stt_adapter=FakeSTTAdapter(),
        tts_manager=FakeTTSManager(settings)
    )
    delete_session_data("warmup_dummy")

    cached_ssl = ssl.create_default_context()

    # 1. Start Memory Tracking (tracemalloc)
    tracemalloc.start()
    mem_start_bytes = tracemalloc.get_traced_memory()[0]

    # 2. Start Event Loop Heartbeat Monitor (every 50 ms)
    stop_heartbeat = asyncio.Event()
    max_lag_s = 0.0

    async def heartbeat_worker():
        nonlocal max_lag_s
        while not stop_heartbeat.is_set():
            t0 = time.perf_counter()
            try:
                await asyncio.sleep(0.050)
            except asyncio.CancelledError:
                break
            actual_elapsed = time.perf_counter() - t0
            lag = max(0.0, actual_elapsed - 0.050)
            if lag > max_lag_s:
                max_lag_s = lag

    t_start = time.perf_counter()

    # 3. Launch concurrent sessions with patched offline providers
    with patch("ssl.create_default_context", return_value=cached_ssl), \
         patch.object(MultiProviderLLMClient, "__init__", _fake_llm_init), \
         patch.object(MultiProviderLLMClient, "generate_stream", _fake_stream), \
         patch.object(MultiProviderLLMClient, "generate", _fake_generate), \
         patch.object(PerAnswerEvaluator, "evaluate_answer", _fake_evaluate), \
         patch.object(InterviewEvaluator, "evaluate", _fake_report_evaluate):
        hb_task = asyncio.create_task(heartbeat_worker())
        # Let heartbeat worker establish active periodic cadence before starting load
        await asyncio.sleep(0.055)

        tasks = [run_single_soak_session(i, metrics, settings) for i in range(num_sessions)]
        results = await asyncio.gather(*tasks, return_exceptions=True)

    t_total = time.perf_counter() - t_start

    # 4. Stop Heartbeat and Collect Memory
    stop_heartbeat.set()
    hb_task.cancel()
    try:
        await hb_task
    except asyncio.CancelledError:
        pass

    mem_end_bytes = tracemalloc.get_traced_memory()[0]
    mem_growth_mb = (mem_end_bytes - mem_start_bytes) / (1024.0 * 1024.0)
    tracemalloc.stop()

    max_lag_ms = max_lag_s * 1000.0

    # 5. Evaluate Thresholds
    pass_sessions = (metrics["completed_sessions"] == num_sessions)
    pass_lag = (max_lag_ms < 250.0)
    pass_mem = (mem_growth_mb < 80.0)
    pass_sqllock = (metrics["sqlite_lock_errors"] == 0)
    pass_exceptions = (metrics["unhandled_exceptions"] == 0)

    overall_pass = all([pass_sessions, pass_lag, pass_mem, pass_sqllock, pass_exceptions])

    print("================================================================================")
    print("SOAK TEST METRICS SUMMARY")
    print("================================================================================")
    print(f"Total Execution Time      : {t_total:.2f} s")
    print(f"Sessions Completed        : {metrics['completed_sessions']} / {num_sessions}  (Threshold: 30/30) -> {'PASS' if pass_sessions else 'FAIL'}")
    print(f"Event-Loop Max Lag        : {max_lag_ms:.2f} ms  (Threshold: < 250 ms) -> {'PASS' if pass_lag else 'FAIL'}")
    print(f"Memory Growth (tracemalloc): {mem_growth_mb:.2f} MB  (Threshold: < 80 MB) -> {'PASS' if pass_mem else 'FAIL'}")
    print(f"SQLite Locked Errors      : {metrics['sqlite_lock_errors']}  (Threshold: 0) -> {'PASS' if pass_sqllock else 'FAIL'}")
    print(f"Unhandled Exceptions      : {metrics['unhandled_exceptions']}  (Threshold: 0) -> {'PASS' if pass_exceptions else 'FAIL'}")
    print("--------------------------------------------------------------------------------")
    print(f"OVERALL SOAK STATUS       : {'PASS' if overall_pass else 'FAIL'}")
    print("================================================================================\n")

    sys.exit(0 if overall_pass else 1)

if __name__ == "__main__":
    asyncio.run(main())
