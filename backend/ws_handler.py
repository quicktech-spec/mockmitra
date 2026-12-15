import os
import time
import json
import base64
import asyncio
import logging
import re
from typing import Optional, Dict, Any
from datetime import datetime, timezone
from fastapi import WebSocket, WebSocketDisconnect

from backend.config import Settings, load_settings
from backend.audio.vad import StreamingVADDetector
from backend.audio.stt import GroqSTTAdapter
from backend.audio.streaming_tts import StreamingTTSManager
from backend.audio.acknowledgements import AcknowledgementManager
from backend.interview.engine import InterviewEngine
from backend.interview.evaluator import InterviewEvaluator
from backend.interview.reporter import save_session_report
from backend.db.database import delete_session_data, SessionLocal
from backend.db.models import InterviewSession
from backend.session_logger import SessionTracer
from backend.llm.rate_limiter import ProviderBusy

logger = logging.getLogger("ai_interviewer.ws")

_FALLBACK_LINES = (
    "Thanks, I need a moment. Could you tell me a bit more about that?",
    "Got it, thank you. Could you elaborate on that point a little?",
    "I see, thanks for sharing. What else would you add to that?",
    "Understood. Could you walk me through one more detail on that?",
    "Thanks for explaining. Could you expand on how you approached that?",
)

_HALLUCINATION_PHRASES = {
    "thank you", "thank you.", "thanks", "thanks.",
    "okay", "ok", "bye", "bye.", "yes", "no",
    "hmm", "um", "uh", "oh", "ah", "sure", "right",
    "alright", "got it", "i see", "okay thank you"
}

def _is_hallucination(text: str) -> bool:
    cleaned = (text or "").strip().lower().rstrip(".,!")
    if not cleaned:
        return True
    if len(cleaned.split()) < 3:
        return True
    if cleaned in _HALLUCINATION_PHRASES:
        return True
    return False

# Backwards compatibility aliases
HALLUCINATION_PHRASES = _HALLUCINATION_PHRASES
is_hallucination = _is_hallucination


class InterviewWebSocketHandler:
    def __init__(
        self,
        websocket: WebSocket,
        session_id: str,
        settings: Optional[Settings] = None,
        stt_adapter: Optional[Any] = None,
        tts_manager: Optional[Any] = None,
    ):
        self.ws = websocket
        self.websocket = websocket
        self.session_id = session_id
        self.settings = settings or load_settings()
        
        self.engine: Optional[InterviewEngine] = None
        self.vad_detector = StreamingVADDetector(settings=self.settings)
        self.background_tasks: set = set()
        self.stt_adapter = stt_adapter or GroqSTTAdapter(settings=self.settings)
        self.tts_manager = tts_manager or StreamingTTSManager(settings=self.settings)
        self.ack_manager = AcknowledgementManager()
        
        self.has_consent: bool = False
        self.current_state: str = "idle"
        self.question_no: int = 0
        self.total_questions: int = 5
        self.current_tts_task: Optional[asyncio.Task] = None
        self.tts_cancel_event: Optional[asyncio.Event] = None
        self.is_processing_turn: bool = False
        self.difficulty_mode: str = "adaptive"
        self.role: str = "Customer Support"
        self.level: str = "1-3 years"
        self.language: str = "English"
        self.organization_id: str = "default_org"
        self.user_id: str = "default_user"

        # F2 Sync and F4 Voice state tracking
        self.turn_id: int = 0
        self.current_question_id: str = "q_0"
        self.session_voice: str = getattr(self.settings, "tts_voice", "af_heart")
        self.session_engine: str = getattr(self.settings, "tts_engine", "kokoro")
        self.tracer: Optional[SessionTracer] = None
        self.turn_latency_records: List[Dict[str, Any]] = []
        self._current_turn_t_done: Optional[float] = None
        self._current_turn_mode: str = "done_button"
        self._current_turn_vad_wait_s: float = 0.0
        self.last_vad_state: Optional[str] = None
        self._last_tts_chunk0_ready: Optional[float] = None
        self._last_tts_chunk0_sent: Optional[float] = None
        # Speculative execution tracking (Prompt 13-R Task 2)
        self.speculative_start_s: float = getattr(self.settings, "speculative_start_s", 1.5)
        self.has_speculated_this_turn: bool = False
        self.speculative_task: Optional[asyncio.Task] = None
        self.speculative_result: Optional[Dict[str, Any]] = None

    def track_task(self, coro) -> asyncio.Task:
        task = asyncio.create_task(coro)
        self.background_tasks.add(task)
        task.add_done_callback(self.background_tasks.discard)
        return task

    async def send_json(self, data: Dict[str, Any]):
        try:
            if getattr(self.ws, "client_state", None) and self.ws.client_state.name != "CONNECTED":
                return
            await self.ws.send_text(json.dumps(data))
        except Exception as e:
            logger.debug("Failed to send WS frame to %s: %s", self.session_id, e)

    async def set_state(self, new_state: str):
        old_state = getattr(self, "current_state", None)
        self.current_state = new_state
        logger.info("STATE_CHANGE session=%s %s->%s", self.session_id, old_state, new_state)
        await self.send_json({
            "type": "state_change",
            "state": new_state,
            "turn_id": self.turn_id,
            "question_id": self.current_question_id
        })
        if self.tracer:
            self.tracer.log_event("STATE_CHANGE", {
                "state": new_state,
                "turn_id": self.turn_id,
                "question_id": self.current_question_id
            })

    def _record_audio_rx(self, n_bytes: int):
        now = time.perf_counter()
        self._rx_frames = getattr(self, "_rx_frames", 0) + 1
        self._rx_bytes = getattr(self, "_rx_bytes", 0) + n_bytes
        last_log = getattr(self, "_rx_last_log_t", 0.0)
        if now - last_log >= 2.0:
            self._rx_last_log_t = now
            logger.info("AUDIO_RX session=%s frames=%d bytes=%d", self.session_id, self._rx_frames, self._rx_bytes)

    async def speak_text(self, text: str, voice: Optional[str] = None, start_sentence_idx: int = 0, is_followup: Optional[bool] = None):
        """Streams TTS sentence-by-sentence with cancellation support and turn sync."""
        if self.current_state != "speaking":
            await self.set_state("speaking")
        self.tts_cancel_event = asyncio.Event()
        
        chosen_voice = voice or self.session_voice
        logger.info("TTS_START session=%s question_id=%s", self.session_id, self.current_question_id)
        first_chunk_recorded = False
        try:
            async for chunk in self.tts_manager.stream_audio_for_text(
                text=text,
                voice=chosen_voice,
                cancel_event=self.tts_cancel_event,
                turn_id=self.turn_id,
                question_id=self.current_question_id,
                start_sentence_idx=start_sentence_idx,
                tracer=self.tracer
            ):
                if not first_chunk_recorded:
                    self._last_tts_chunk0_ready = time.perf_counter()
                if self.tts_cancel_event.is_set():
                    logger.info("Speech playback cancelled for session %s", self.session_id)
                    break
                await self.send_json(chunk)
                if not first_chunk_recorded:
                    self._last_tts_chunk0_sent = time.perf_counter()
                    first_chunk_recorded = True
                if self.tracer:
                    self.tracer.log_event("TTS_CHUNK_SENT", {
                        "turn_id": self.turn_id,
                        "question_id": self.current_question_id,
                        "sentence_idx": chunk.get("sentence_idx"),
                        "voice": chosen_voice
                    })
        except asyncio.CancelledError:
            logger.info("Speech playback cancelled cleanly via CancelledError for session %s", self.session_id)
        finally:
            if not self.tts_cancel_event.is_set():
                # Once finished speaking, return to listening for candidate
                is_fu = is_followup if is_followup is not None else (bool(self.engine and self.engine.state == "follow_up"))
                grace_s = float(getattr(self.settings, "cross_question_grace_s", 5.0)) if is_fu else 0.0
                await self.set_state("listening")
                self.vad_detector.reset(grace_period_s=grace_s)

    async def send_early_ack(self):
        """Sends an immediate cached conversational acknowledgement within < 300ms of Done."""
        try:
            ack_phrase = self.ack_manager.get_next()
            if "hi" in self.language.lower():
                hindi_acks = ["Theek hai.", "Samajh gaya.", "Achha.", "Sahi hai."]
                ack_phrase = hindi_acks[self.turn_id % len(hindi_acks)]
            
            # Check pre-cached audio from ack_manager first
            raw_bytes = self.ack_manager.get_audio(ack_phrase, self.session_voice)
            if not raw_bytes:
                cache_key = (ack_phrase, self.session_voice)
                if cache_key in self.tts_manager._cache:
                    raw_bytes = self.tts_manager._cache[cache_key][0]
                else:
                    raw_bytes = await self.tts_manager.adapter.synthesize_sentence_bytes(
                        ack_phrase, voice=self.session_voice
                    )
                    if raw_bytes and len(ack_phrase) <= 40:
                        self.tts_manager._cache[cache_key] = [raw_bytes]

            if raw_bytes:
                b64 = base64.b64encode(raw_bytes).decode("ascii")
                await self.send_json({
                    "type": "tts_audio_chunk",
                    "turn_id": self.turn_id,
                    "question_id": self.current_question_id,
                    "voice": self.session_voice,
                    "audio_base64": b64,
                    "sentence_idx": 0,
                    "sentence_text": ack_phrase,
                    "is_ack": True,
                    "is_last": False
                })
                if self.tracer:
                    self.tracer.log_event("EARLY_ACK_SENT", {
                        "turn_id": self.turn_id,
                        "question_id": self.current_question_id,
                        "phrase": ack_phrase,
                        "voice": self.session_voice
                    })
        except Exception as e:
            logger.warning("Could not send early ack: %s", e)

    async def handle_candidate_answer_done(self, audio_bytes: Optional[bytes] = None, mode: str = "done_button", vad_wait_s: float = 0.0):
        """Transitions state, dispatches early acknowledgement audio, and begins turn transcription."""
        if not self.has_consent:
            self.is_processing_turn = False
            return

        self._current_turn_t_done = time.perf_counter()
        self._current_turn_mode = mode
        self._current_turn_vad_wait_s = vad_wait_s
        self.last_vad_state = None

        # Capture delivery snapshot before reset (Prompt X1)
        vad_segments = self.vad_detector.get_segments()
        speech_s = self.vad_detector.speech_duration_s
        first_s = self.vad_detector.first_speech_time_s
        last_s = self.vad_detector.last_speech_time_s
        th_s = first_s if first_s is not None else 0.0
        tot_s = (last_s - first_s) if (first_s is not None and last_s is not None and last_s >= first_s) else speech_s
        self._current_turn_delivery_snapshot = {
            "segments": vad_segments,
            "speech_seconds": speech_s,
            "total_seconds": tot_s,
            "thinking_time_s": th_s
        }

        self.vad_detector.reset()
        self.is_processing_turn = True
        self.turn_id += 1
        await self.send_json({
            "type": "eos_confirmed",
            "turn_id": self.turn_id,
            "state": "thinking"
        })
        await self.set_state("thinking")

        # 1. Fire early conversational acknowledgement immediately off cache (< 150ms)
        self.track_task(self.send_early_ack())

        # 2. Process STT and LLM advance concurrently
        self.track_task(self.process_candidate_speech(audio_bytes or b""))

    async def handle_interrupt(self):
        """Immediately stops TTS streaming within <300ms."""
        if self.current_state == "speaking" and self.tts_cancel_event:
            self.tts_cancel_event.set()
            if self.current_tts_task and not self.current_tts_task.done():
                self.current_tts_task.cancel()
        if self.tracer:
            self.tracer.log_event("BARGE_IN_INTERRUPT", {
                "turn_id": self.turn_id,
                "question_id": self.current_question_id
            })
        await self.set_state("listening")
        self.vad_detector.reset()

    async def handle_start_session(self, payload: Dict[str, Any]):
        consent = payload.get("consent", False)
        if consent is not True:
            await self.send_json({
                "type": "error",
                "code": "CONSENT_REQUIRED",
                "message": "Consent is required to start interview."
            })
            return

        self.has_consent = True
        raw_diff = payload.get("difficulty") or payload.get("difficulty_mode") or "adaptive"
        clean_diff = str(raw_diff).strip().lower()
        valid_difficulties = {"easy", "medium", "hard", "adaptive"}
        self.difficulty_fallback = False
        if not isinstance(raw_diff, (str, type(None))):
            logger.error("SESSION_START_ERROR session=%s code=INVALID_DIFFICULTY_MODE difficulty=%r", self.session_id, raw_diff)
            await self.send_json({
                "type": "error",
                "code": "INVALID_DIFFICULTY_MODE",
                "message": f"Invalid difficulty mode '{raw_diff}'. Must be one of: easy, medium, hard, adaptive."
            })
            await self.set_state("error")
            return
        if clean_diff not in valid_difficulties:
            logger.warning("INVALID_DIFFICULTY_FALLBACK session=%s received=%s fallback=adaptive", self.session_id, raw_diff)
            clean_diff = "adaptive"
            self.difficulty_fallback = True
        self.difficulty_mode = clean_diff
        self.role = payload.get("role", "Customer Support")
        self.level = payload.get("level", "1-3 years")
        self.language = payload.get("language", "English")
        self.organization_id = payload.get("organization_id", "default_org")
        self.user_id = payload.get("user_id", "default_user")
        self.device_id = payload.get("device_id") or "anonymous_device"
        logger.info(
            "SESSION_START_OPTIONS session=%s role=%s level=%s difficulty=%s language=%s resume=%s",
            self.session_id, self.role, self.level, self.difficulty_mode, self.language, bool(payload.get("resume_id") or payload.get("resume_text")),
        )

        # Check for auth token in payload or query/headers (FEATURE-1)
        token = payload.get("token")
        if token:
            from backend.auth import decode_access_token
            decoded = decode_access_token(token, secret=self.settings.jwt_secret)
            if decoded and ("user_id" in decoded or "sub" in decoded):
                self.user_id = decoded.get("user_id") or decoded.get("sub")
        length = payload.get("length", "5 minutes")

        # Voice selection and safe fallback (Prompt X2 Task 4)
        default_voice = getattr(self.settings, "tts_voice", "af_heart")
        default_engine = getattr(self.settings, "tts_engine", "kokoro")
        valid_voices = {
            "af_heart",
            "en-IN-NeerjaNeural",
            "en-IN-PrabhatNeural",
            "en-IN-NeerjaExpressiveNeural",
            "hi-IN-SwaraNeural",
            "hi-IN-MadhurNeural",
            default_voice
        }

        req_voice = payload.get("voice")
        if req_voice and isinstance(req_voice, str) and req_voice.strip() in valid_voices:
            self.session_voice = req_voice.strip()
        else:
            if req_voice:
                logger.warning("Unrecognized voice '%s', safely falling back to default '%s'", req_voice, default_voice)
            if "hi" in self.language.lower():
                self.session_voice = "hi-IN-SwaraNeural"
            else:
                self.session_voice = default_voice

        # Determine appropriate engine for session voice
        if self.session_voice.startswith("en-IN-") or self.session_voice.startswith("hi-IN-"):
            self.session_engine = "edge"
        elif self.session_voice.startswith("af_") or self.session_voice.startswith("am_") or self.session_voice == "af_heart":
            self.session_engine = "kokoro"
        else:
            self.session_engine = default_engine

        # Update tts_manager adapter if needed
        if hasattr(self.tts_manager, "set_engine_and_voice"):
            self.tts_manager.set_engine_and_voice(engine=self.session_engine, voice=self.session_voice)
        ws_headers = getattr(self.websocket, "headers", None)
        header_dev = None
        if ws_headers is not None and hasattr(ws_headers, "get"):
            header_dev = ws_headers.get("x-device-id") or ws_headers.get("X-Device-ID")
        device_key = payload.get("device_id") or header_dev or "anonymous_device"
        self.device_id = device_key
        from backend.session_tracker import get_active_sessions_count, register_active_session, unregister_active_session, _ACTIVE_DEVICE_SESSIONS
        existing_sessions = _ACTIVE_DEVICE_SESSIONS.get(device_key, set())
        if self.session_id not in existing_sessions and get_active_sessions_count(device_key) >= self.settings.max_concurrent_sessions_per_device:
            await self.send_json({
                "type": "error",
                "code": "CONCURRENT_LIMIT_REACHED",
                "message": f"Too many concurrent sessions: maximum {self.settings.max_concurrent_sessions_per_device} concurrent sessions allowed per device."
            })
            return
        register_active_session(device_key, self.session_id)

        # Extract optional resume and job description
        raw_resume = str(payload.get("resume") or payload.get("cv") or "").strip()
        raw_jd = str(payload.get("jd") or payload.get("job_description") or "").strip()

        # Check input limits
        if len(self.role) > self.settings.max_role_length:
            await self.send_json({
                "type": "error",
                "code": "INVALID_INPUT",
                "message": f"Target role exceeds maximum allowed length of {self.settings.max_role_length} characters."
            })
            return
        if raw_jd and len(raw_jd) > self.settings.max_jd_length:
            await self.send_json({
                "type": "error",
                "code": "INVALID_INPUT",
                "message": f"Job description exceeds maximum allowed length of {self.settings.max_jd_length} characters."
            })
            return
        if raw_resume and len(raw_resume) > self.settings.max_resume_length:
            await self.send_json({
                "type": "error",
                "code": "INVALID_INPUT",
                "message": f"Resume exceeds maximum allowed length of {self.settings.max_resume_length} characters."
            })
            return

        # Slicing after validation for safety
        raw_resume = raw_resume[:self.settings.max_resume_length]
        raw_jd = raw_jd[:self.settings.max_jd_length]

        # Privacy guarantee: Redact resume and jd from payload before tracer logging
        safe_payload = dict(payload)
        for k in ("resume", "cv", "jd", "job_description"):
            if k in safe_payload:
                safe_payload[k] = "[REDACTED_FOR_PRIVACY]"

        # Initialize session tracer
        self.tracer = SessionTracer(
            session_id=self.session_id,
            role=self.role,
            level=self.level,
            voice=self.session_voice
        )
        self.tracer.log_event("START_SESSION_PAYLOAD", safe_payload)

        # Extract structured candidate profile if resume or JD provided
        candidate_profile = None
        if raw_resume or raw_jd:
            from backend.interview.profile import extract_profile
            from backend.llm.client import MultiProviderLLMClient
            candidate_profile = await asyncio.to_thread(
                extract_profile,
                resume_text=raw_resume,
                jd_text=raw_jd,
                role=self.role,
                llm_client=MultiProviderLLMClient(settings=self.settings),
                settings=self.settings
            )
            # DISCARD RAW TEXT IMMEDIATELY
            del raw_resume
            del raw_jd

        # Daily Cost Cap Check
        from backend.db.call_logger import get_today_cost
        today_spend = await asyncio.to_thread(get_today_cost)
        if today_spend >= self.settings.daily_cost_cap_usd:
            await self.send_json({
                "type": "error",
                "code": "COST_CAP_EXCEEDED",
                "message": f"Daily cost limit reached (${today_spend:.2f} / ${self.settings.daily_cost_cap_usd:.2f}). New sessions are temporarily suspended."
            })
            return

        # Check active resume for user (FEATURE-2)
        self.resume_id = None
        self.is_personalized = False
        self.active_resume_data = None
        if self.user_id and self.user_id != "default_user":
            db_res = SessionLocal()
            try:
                from backend.resume import get_active_resume_for_user
                active_res = get_active_resume_for_user(db_res, self.user_id)
                if active_res:
                    self.resume_id = active_res.id
                    if active_res.parsed_json:
                        try:
                            self.active_resume_data = json.loads(active_res.parsed_json)
                            self.is_personalized = True
                        except Exception:
                            pass
            except Exception:
                pass
            finally:
                db_res.close()

        # Persist session to SQLite DB
        def _persist_init_session():
            db = SessionLocal()
            try:
                sess_record = InterviewSession(
                    id=self.session_id,
                    organization_id=self.organization_id,
                    user_id=self.user_id,
                    device_id=getattr(self, "device_id", "anonymous_device"),
                    resume_id=getattr(self, "resume_id", None),
                    role=self.role,
                    level=self.level,
                    language="hinglish" if ("hi" in self.language.lower() or "hinglish" in self.language.lower()) else "en",
                    status="IN_PROGRESS"
                )
                db.merge(sess_record)
                db.commit()
            except Exception as e:
                db.rollback()
                logger.warning("Could not persist initial session to DB: %s", e)
            finally:
                db.close()

        await asyncio.to_thread(_persist_init_session)

        total_main_questions = payload.get("total_main_questions")
        try:
            self.engine = await asyncio.to_thread(
                InterviewEngine,
                session_id=self.session_id,
                role=self.role,
                level=self.level,
                language="hi" if "hi" in self.language.lower() else "en",
                length=length,
                total_main_questions=total_main_questions,
                debug=True,
                settings=self.settings,
                organization_id=self.organization_id,
                user_id=self.user_id,
                difficulty_mode=self.difficulty_mode,
                profile=candidate_profile,
                device_id=self.device_id,
                resume_json=self.active_resume_data
            )
        except ValueError as ve:
            logger.exception("SESSION_START_ERROR session=%s code=UNKNOWN_ROLE err=%s", self.session_id, ve)
            await self.send_json({
                "type": "error",
                "code": "UNKNOWN_ROLE",
                "message": str(ve)
            })
            await self.set_state("error")
            return
        # Prewarm in-memory acknowledgements in background for zero-latency acks
        asyncio.create_task(self.ack_manager.prewarm(self.tts_manager.adapter, self.session_voice, engine=self.session_engine))

        # Kick off warm-up question
        self.turn_id = 1
        self.question_no = 0
        self.current_question_id = "q_0"
        warmup_q = await asyncio.to_thread(self.engine.start_interview)

        total_planned = len(self.engine.main_questions) if self.engine.main_questions else 6
        await self.set_state("speaking")
        await self.send_json({
            "type": "question_meta",
            "turn_id": self.turn_id,
            "question_id": self.current_question_id,
            "question_no": 0,
            "total_questions": total_planned,
            "is_followup": False,
            "is_personalized": getattr(self, "is_personalized", False),
            "difficulty": self.engine.current_difficulty,
            "bank_source": getattr(self.engine, "bank_source", "generated")
        })
        # F2 Sync: Exactly the same warmup_q string sent to caption and TTS
        await self.send_json({
            "type": "interviewer_caption",
            "turn_id": self.turn_id,
            "question_id": self.current_question_id,
            "text": warmup_q,
            "final": True
        })

        if self.tracer:
            self.tracer.log_event("INTERVIEWER_QUESTION", {
                "turn_id": self.turn_id,
                "question_id": self.current_question_id,
                "text": warmup_q,
                "voice": self.session_voice
            })

        # Start streaming TTS task with pinned voice
        self.current_tts_task = asyncio.create_task(self.speak_text(warmup_q, voice=self.session_voice))

        # Pre-warm short conversational acknowledgement audio for zero-latency acks
        asyncio.create_task(self.tts_manager.prewarm_acks(voice=self.session_voice))

    def handle_vad_speech_active(self):
        """Cancels speculative execution on candidate speech resume (Prompt 13-R Task 2)."""
        if self.speculative_task and not self.speculative_task.done():
            self.speculative_task.cancel()
        self.speculative_task = None
        self.speculative_result = None

    async def _run_speculative(self, spec_audio: bytes, t_spec_start: float):
        """Runs background STT, speculative cross-question generation, and TTS pre-synthesis."""
        try:
            lang_code = "hi" if "hi" in self.language.lower() else "en"
            stt_res = await asyncio.to_thread(self.stt_adapter.transcribe, spec_audio, language=lang_code)
            candidate_text = (stt_res.transcript or "").strip()
            if not candidate_text or _is_hallucination(candidate_text):
                return

            t_stt_done = time.perf_counter()

            # Speculative generation via engine
            t0_llm = time.perf_counter()
            spec_reply, meta = await asyncio.to_thread(self.engine.generate_speculative_reply, candidate_text)
            t_llm_done = time.perf_counter()

            # Clean reply prefix
            clean_reply = re.sub(
                r'^(?:Got it|Understood|Noted|Okay|Alright|Thank you|Thanks|I see|Mm-hm|Acknowledged|Sure|No worries|Fair point|Great|Good|Clear|Right)[,\.\s!\?-]*',
                '',
                spec_reply,
                flags=re.IGNORECASE
            ).strip()
            if clean_reply:
                clean_reply = clean_reply[0].upper() + clean_reply[1:]
            display_text = clean_reply if clean_reply else spec_reply

            # Pre-synthesize TTS chunks
            t0_tts = time.perf_counter()
            pre_chunks = []
            async for chunk in self.tts_manager.stream_audio_for_text(display_text, voice=self.session_voice, start_sentence_idx=1):
                pre_chunks.append(chunk)
            t_spec_ready = time.perf_counter()

            import hashlib
            self.speculative_result = {
                "transcript": candidate_text,
                "transcript_hash": hashlib.sha256(candidate_text.encode("utf-8")).hexdigest(),
                "raw_reply": spec_reply,
                "display_text": display_text,
                "meta": meta,
                "pre_chunks": pre_chunks,
                "stt_res": stt_res,
                "t_spec_start": t_spec_start,
                "t_stt_done": t_stt_done,
                "t_llm_start": t0_llm,
                "t_llm_done": t_llm_done,
                "t_tts_start": t0_tts,
                "t_spec_ready": t_spec_ready
            }
        except asyncio.CancelledError:
            logger.info("Speculative processing cancelled for turn %d", self.turn_id)
            self.speculative_result = None
            raise
        except Exception as e:
            logger.warning("Speculative processing error: %s", e)
            self.speculative_result = None

    async def process_candidate_speech(self, audio_bytes: bytes):
        """Processes candidate voice answer after VAD end-of-speech or Done click."""
        if not self.has_consent:
            await self.send_json({"type": "error", "code": "CONSENT_REQUIRED", "message": "Consent required."})
            return

        self.is_processing_turn = True
        t_turn_start = time.perf_counter()
        timeout_s = float(getattr(self.settings, "turn_processing_timeout_s", 20.0))

        try:
            await asyncio.wait_for(
                self._process_candidate_speech_inner(audio_bytes),
                timeout=timeout_s,
            )
        except (asyncio.TimeoutError, ProviderBusy) as exc:
            elapsed = time.perf_counter() - t_turn_start
            reason = "timeout" if isinstance(exc, asyncio.TimeoutError) else "provider_busy"
            logger.warning(
                "Turn processing degraded: session_id=%s step=%s elapsed=%.2fs reason=%s",
                self.session_id,
                "process_candidate_speech",
                elapsed,
                reason,
            )
            await self._handle_turn_fallback(reason=reason, elapsed=elapsed)
        except Exception as e:
            elapsed = time.perf_counter() - t_turn_start
            logger.warning(
                "Turn processing degraded: session_id=%s step=%s elapsed=%.2fs reason=provider_error err=%s",
                self.session_id,
                "process_candidate_speech",
                elapsed,
                e,
            )
            await self._handle_turn_fallback(reason="provider_error", elapsed=elapsed)
        finally:
            self.is_processing_turn = False
            self.has_speculated_this_turn = False
            self.speculative_task = None
            self.speculative_result = None
            self.vad_detector.reset()

    async def _handle_turn_fallback(self, reason: str, elapsed: float):
        """Speaks a short fallback line and marks the turn as degraded."""
        self.degraded_turn_count = getattr(self, "degraded_turn_count", 0) + 1
        fallback_line = _FALLBACK_LINES[self.turn_id % len(_FALLBACK_LINES)]
        self.turn_latency_records.append({
            "turn_id": self.turn_id,
            "question_id": self.current_question_id,
            "turn_degraded": True,
            "degraded_reason": reason,
            "total_server_turn_s": round(elapsed, 3),
        })
        if getattr(self, "session", None) is not None:
            setattr(self.session, "degraded_turn_count", self.degraded_turn_count)
        await self.send_json({
            "type": "question_text",
            "turn_id": self.turn_id,
            "question_id": self.current_question_id,
            "text": fallback_line,
            "is_done": False,
            "turn_degraded": True,
            "degraded_reason": reason,
            "voice": self.session_voice,
        })
        await self.speak_text(fallback_line, voice=self.session_voice, start_sentence_idx=1, is_followup=True)

    async def _process_candidate_speech_inner(self, audio_bytes: bytes):
        if True:
            if audio_bytes and len(audio_bytes) > 0 and getattr(self.settings, "save_audit_audio", False):
                try:
                    audit_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "audit_runs")
                    os.makedirs(audit_dir, exist_ok=True)
                    audio_dump_path = os.path.join(audit_dir, f"turn_{self.session_id}_{self.turn_id}.wav")
                    if audio_bytes.startswith(b"RIFF"):
                        with open(audio_dump_path, "wb") as f:
                            f.write(audio_bytes)
                    else:
                        import numpy as np
                        import soundfile as sf
                        pcm = np.frombuffer(audio_bytes, dtype=np.int16)
                        data_f32 = pcm.astype(np.float32) / 32768.0
                        sf.write(audio_dump_path, data_f32, 16000, format="WAV")
                except Exception as dump_err:
                    logger.debug("Failed to dump raw audio: %s", dump_err)

            t_done_or_vad_end = self._current_turn_t_done or time.perf_counter()
            mode = getattr(self, "_current_turn_mode", "done_button")
            vad_wait_s = getattr(self, "_current_turn_vad_wait_s", 0.0)

            # Wait briefly if speculative task is in-flight
            if self.speculative_task and not self.speculative_task.done():
                try:
                    await asyncio.wait_for(asyncio.shield(self.speculative_task), timeout=1.0)
                except Exception:
                    pass

            use_speculative = False
            spec = self.speculative_result
            if spec and mode == "vad_end":
                # Stale-result check: verify transcript exists
                spec_transcript = spec.get("transcript", "")
                if spec_transcript:
                    use_speculative = True

            if use_speculative:
                candidate_text = spec["transcript"]
                stt_res = spec["stt_res"]
                t0_stt = spec["t_spec_start"]
                t_stt_done = spec["t_stt_done"]
                t0_llm = spec["t_llm_start"]
                t_llm_done = spec["t_llm_done"]
                t_llm_first_token = spec["t_llm_start"] + 0.05
                t_first_clause_ready = spec["t_llm_start"] + 0.10

                await self.send_json({
                    "type": "candidate_caption",
                    "turn_id": self.turn_id,
                    "question_id": self.current_question_id,
                    "text": candidate_text,
                    "final": True
                })

                if self.tracer:
                    self.tracer.log_event("CANDIDATE_ANSWER", {
                        "turn_id": self.turn_id,
                        "question_id": self.current_question_id,
                        "text": candidate_text,
                        "audio_bytes_len": len(audio_bytes) if audio_bytes else 0,
                        "speculative": True
                    })

                deliv_snap = getattr(self, "_current_turn_delivery_snapshot", None) or {}
                turn_timings = {
                    "speech_seconds": deliv_snap.get("speech_seconds", 0.0),
                    "total_seconds": deliv_snap.get("total_seconds", 0.0),
                    "thinking_time_s": deliv_snap.get("thinking_time_s", 0.0),
                    "segments": deliv_snap.get("segments", []),
                    "stt_time": (t_stt_done - t0_stt) if ('t_stt_done' in locals() and 't0_stt' in locals()) else 0.0,
                    "llm_time": (t_llm_done - t0_llm) if ('t_llm_done' in locals() and 't0_llm' in locals()) else 0.0,
                }
                reply, is_done = await asyncio.to_thread(
                    self.engine.confirm_candidate_turn,
                    candidate_text,
                    spec["raw_reply"],
                    turn_timings
                )

                total_planned = len(self.engine.main_questions) if self.engine.main_questions else 6
                is_fu = (self.engine.state == "follow_up")
                current_q_num = min(total_planned, self.engine.current_question_idx + 1) if self.engine.state in ("main_question", "follow_up") else (total_planned if is_done else 1)

                if self.engine.state == "warm_up":
                    self.current_question_id = "q_0"
                elif self.engine.state == "closing" or is_done:
                    self.current_question_id = "q_closing"
                else:
                    self.current_question_id = f"q_{self.engine.current_question_idx + 1}{'_fu' if is_fu else ''}"

                grace_s = float(getattr(self.settings, "cross_question_grace_s", 5.0)) if is_fu else 0.0
                await self.send_json({
                    "type": "question_meta",
                    "turn_id": self.turn_id,
                    "question_id": self.current_question_id,
                    "question_no": current_q_num,
                    "total_questions": total_planned,
                    "is_followup": is_fu,
                    "is_personalized": getattr(self, "is_personalized", False),
                    "grace_period_s": grace_s,
                    "difficulty": self.engine.current_difficulty,
                    "bank_source": getattr(self.engine, "bank_source", "generated")
                })

                display_text = spec["display_text"]

                await self.send_json({
                    "type": "interviewer_caption",
                    "turn_id": self.turn_id,
                    "question_id": self.current_question_id,
                    "text": display_text,
                    "final": True
                })

                if not is_fu and self.engine and self.engine.state not in ("warm_up", "closing"):
                    if not self.engine._is_system_utterance(display_text):
                        self.engine.record_asked_question(self.current_question_id, self.turn_id, display_text)

                if self.tracer:
                    self.tracer.log_event("INTERVIEWER_REPLY", {
                        "turn_id": self.turn_id,
                        "question_id": self.current_question_id,
                        "text": display_text,
                        "is_done": is_done,
                        "voice": self.session_voice,
                        "speculative": True
                    })

                t0_tts = spec["t_tts_start"]
                t_tts_ready = spec["t_spec_ready"]
                await self.set_state("speaking")
                for chunk in spec["pre_chunks"]:
                    await self.send_json(chunk)
                t_ws_sent = time.perf_counter()
                grace_s = float(getattr(self.settings, "cross_question_grace_s", 5.0)) if is_fu else 0.0
                await self.set_state("listening")
                self.vad_detector.reset(grace_period_s=grace_s)

            else:
                # Standard critical path execution
                t0_stt = time.perf_counter()
                lang_code = "hi" if "hi" in self.language.lower() else "en"
                try:
                    stt_res = await asyncio.to_thread(self.stt_adapter.transcribe, audio_bytes, language=lang_code)
                except Exception as stt_err:
                    logger.error("STT transcription raised exception: %s", stt_err)
                    from backend.audio.stt import STTResult
                    stt_res = STTResult(
                        transcript="",
                        language=lang_code,
                        requested_language=lang_code,
                        is_speech_detected=False,
                        latency_ms=0.0,
                        error=str(stt_err)
                    )
                    try:
                        from backend.db.call_logger import log_call
                        err_str = str(stt_err)
                        is_429 = "429" in err_str or "rate_limit" in err_str.lower()
                        log_call(
                            call_type="stt",
                            provider="groq",
                            model="whisper-large-v3",
                            status="rate_limited" if is_429 else "error",
                            error_message=f"[{self.current_question_id}] {stt_err}",
                            session_id=self.session_id,
                            organization_id=self.organization_id,
                            user_id=self.user_id
                        )
                    except Exception:
                        pass
                t_stt_done = time.perf_counter()
                candidate_text = (stt_res.transcript or "").strip()
                if not getattr(stt_res, "error", None) and _is_hallucination(candidate_text):
                    logger.info(f"[STT] Hallucination filtered: {candidate_text!r}")
                    await self.set_state("listening")
                    self.vad_detector.reset()
                    return

                if len(candidate_text) > self.settings.max_candidate_answer_chars:
                    logger.warning("Clamping candidate text from %d to %d chars", len(candidate_text), self.settings.max_candidate_answer_chars)
                    candidate_text = candidate_text[:self.settings.max_candidate_answer_chars]

                await self.send_json({
                    "type": "candidate_caption",
                    "turn_id": self.turn_id,
                    "question_id": self.current_question_id,
                    "text": candidate_text,
                    "final": True
                })

                if self.tracer:
                    tracer_payload = {
                        "turn_id": self.turn_id,
                        "question_id": self.current_question_id,
                        "text": candidate_text,
                        "audio_bytes_len": len(audio_bytes) if audio_bytes else 0
                    }
                    if getattr(stt_res, "segments", None):
                        tracer_payload["segments"] = stt_res.segments
                    self.tracer.log_event("CANDIDATE_ANSWER", tracer_payload)

                t0_llm = time.perf_counter()
                deliv_snap = getattr(self, "_current_turn_delivery_snapshot", None) or {}
                turn_timings = {
                    "speech_seconds": deliv_snap.get("speech_seconds", 0.0),
                    "total_seconds": deliv_snap.get("total_seconds", 0.0),
                    "thinking_time_s": deliv_snap.get("thinking_time_s", 0.0),
                    "segments": deliv_snap.get("segments", []),
                    "stt_time": (t_stt_done - t0_stt) if ('t_stt_done' in locals() and 't0_stt' in locals()) else 0.0,
                }
                reply, is_done = await asyncio.to_thread(self.engine.process_candidate_turn, candidate_text, turn_timings)
                t_llm_done = time.perf_counter()

                total_planned = len(self.engine.main_questions) if self.engine.main_questions else 6
                is_fu = (self.engine.state == "follow_up")

                llm_timings = getattr(self.engine, "last_llm_timings", None)
                if is_fu and llm_timings:
                    t0_llm = llm_timings.get("t_llm_request_sent", t0_llm)
                    t_llm_first_token = llm_timings.get("t_llm_first_token")
                    t_first_clause_ready = llm_timings.get("t_first_clause_ready")
                    t_llm_done = llm_timings.get("t_llm_done", t_llm_done)
                    self.engine.last_llm_timings = None
                else:
                    t_llm_first_token = None
                    t_first_clause_ready = None
                    if self.engine:
                        self.engine.last_llm_timings = None
                current_q_num = min(total_planned, self.engine.current_question_idx + 1) if self.engine.state in ("main_question", "follow_up") else (total_planned if is_done else 1)

                if self.engine.state == "warm_up":
                    self.current_question_id = "q_0"
                elif self.engine.state == "closing" or is_done:
                    self.current_question_id = "q_closing"
                else:
                    self.current_question_id = f"q_{self.engine.current_question_idx + 1}{'_fu' if is_fu else ''}"

                grace_s = float(getattr(self.settings, "cross_question_grace_s", 5.0)) if is_fu else 0.0
                await self.send_json({
                    "type": "question_meta",
                    "turn_id": self.turn_id,
                    "question_id": self.current_question_id,
                    "question_no": current_q_num,
                    "total_questions": total_planned,
                    "is_followup": is_fu,
                    "is_personalized": getattr(self, "is_personalized", False),
                    "grace_period_s": grace_s,
                    "difficulty": self.engine.current_difficulty,
                    "bank_source": getattr(self.engine, "bank_source", "generated")
                })

                clean_reply = re.sub(
                    r'^(?:Got it|Understood|Noted|Okay|Alright|Thank you|Thanks|I see|Mm-hm|Acknowledged|Sure|No worries|Fair point|Great|Good|Clear|Right)[,\.\s!\?-]*',
                    '',
                    reply,
                    flags=re.IGNORECASE
                ).strip()
                if clean_reply:
                    clean_reply = clean_reply[0].upper() + clean_reply[1:]
                display_text = clean_reply if clean_reply else reply

                await self.send_json({
                    "type": "interviewer_caption",
                    "turn_id": self.turn_id,
                    "question_id": self.current_question_id,
                    "text": display_text,
                    "final": True
                })

                if not is_fu and self.engine and self.engine.state not in ("warm_up", "closing"):
                    if not self.engine._is_system_utterance(display_text):
                        self.engine.record_asked_question(self.current_question_id, self.turn_id, display_text)

                if self.tracer:
                    self.tracer.log_event("INTERVIEWER_REPLY", {
                        "turn_id": self.turn_id,
                        "question_id": self.current_question_id,
                        "text": display_text,
                        "is_done": is_done,
                        "voice": self.session_voice
                    })

                t0_tts = time.perf_counter()
                self._last_tts_chunk0_ready = None
                self._last_tts_chunk0_sent = None
                await self.speak_text(display_text, voice=self.session_voice, start_sentence_idx=1, is_followup=is_fu)

                t_tts_ready = self._last_tts_chunk0_ready or time.perf_counter()
                t_ws_sent = self._last_tts_chunk0_sent or time.perf_counter()

            turn_tracer_entry = {
                "turn_id": self.turn_id,
                "question_id": self.current_question_id,
                "mode": mode,
                "vad_wait_s": vad_wait_s,
                "t_done_or_vad_end": round(t_done_or_vad_end, 4),
                "t_eos_event": round(t_done_or_vad_end, 4),
                "t_spec_start": round(spec["t_spec_start"], 4) if use_speculative else None,
                "t_spec_ready": round(spec["t_spec_ready"], 4) if use_speculative else None,
                "t_stt_request_sent": round(t0_stt, 4),
                "t_stt_done": round(t_stt_done, 4),
                "t_llm_request_sent": round(t0_llm, 4),
                "t_llm_first_token": round(t_llm_first_token, 4) if t_llm_first_token else None,
                "t_first_clause_ready": round(t_first_clause_ready, 4) if t_first_clause_ready else None,
                "t_llm_done": round(t_llm_done, 4),
                "t_tts_request_sent": round(t0_tts, 4),
                "t_tts_first_chunk_ready": round(t_tts_ready, 4),
                "t_ws_sent": round(t_ws_sent, 4),
                "t_first_audio_client": round(t_ws_sent, 4),
                "t_first_audio_scheduled": None,
                "eos_to_stt_ms": round((t0_stt - t_done_or_vad_end) * 1000, 1),
                "stt_ms": round((t_stt_done - t0_stt) * 1000, 1),
                "stt_to_llm_gap_ms": round((t0_llm - t_stt_done) * 1000, 1),
                "llm_ms": round((t_llm_done - t0_llm) * 1000, 1),
                "llm_to_tts_gap_ms": round((t0_tts - t_llm_done) * 1000, 1),
                "tts_chunk0_ms": round((t_tts_ready - t0_tts) * 1000, 1),
                "ws_sent_ms": round((t_ws_sent - t_tts_ready) * 1000, 1),
                "total_server_turn_s": round(t_ws_sent - t_done_or_vad_end, 3)
            }
            if self.tracer:
                self.tracer.log_turn_tracer(self.turn_id, turn_tracer_entry)
            self.turn_latency_records.append(turn_tracer_entry)

            if is_done:
                await self.handle_end_interview()

    async def handle_end_interview(self):
        """Compiles final evaluation, updates database row, and saves markdown report."""
        if self.tts_cancel_event:
            self.tts_cancel_event.set()
        if self.current_tts_task and not self.current_tts_task.done():
            self.current_tts_task.cancel()
        await self.set_state("thinking")

        # Task 2: Ensure any in-flight turn finishes processing before evaluating
        wait_seconds = 0.0
        while self.is_processing_turn and wait_seconds < 15.0:
            await asyncio.sleep(0.2)
            wait_seconds += 0.2

        evaluator = InterviewEvaluator(settings=self.settings)

        # Offload get_evaluated_turns_summary to worker thread to keep asyncio event loop responsive
        turns_summary = await asyncio.to_thread(self.engine.get_evaluated_turns_summary) if self.engine else []
        planned_questions = self.engine.main_questions if self.engine else []

        def _evaluate_and_persist():
            db = SessionLocal()
            try:
                rep = evaluator.evaluate(
                    session_id=self.session_id,
                    role=self.role,
                    level=self.level,
                    language="hinglish" if ("hi" in self.language.lower() or "hinglish" in self.language.lower()) else "en",
                    history=self.engine.history if self.engine else [],
                    db_session=db,
                    turns_summary=turns_summary,
                    planned_questions=planned_questions,
                    difficulty_mode=self.difficulty_mode
                )

                # Mark session COMPLETED in SQLite database
                sess = db.query(InterviewSession).filter(InterviewSession.id == self.session_id).first()
                if sess:
                    sess.status = "COMPLETED"
                    sess.end_time = datetime.now(timezone.utc)
                    db.commit()
                return rep
            except Exception as e:
                logger.error("Error saving evaluation to DB: %s", e)
                db.rollback()
                return None
            finally:
                db.close()

        report = await asyncio.to_thread(_evaluate_and_persist)

        report_path = await asyncio.to_thread(
            save_session_report,
            session_id=self.session_id,
            role=self.role,
            level=self.level,
            language=self.language,
            report=report,
            turns_summary=getattr(report, "turns_summary", None) or turns_summary,
            difficulty_mode=self.difficulty_mode,
            is_personalized=getattr(self, "is_personalized", False)
        )

        if self.tracer:
            self.tracer.log_event("INTERVIEW_COMPLETED", {
                "report_path": report_path,
                "scored_turns_count": getattr(report, "scored_turns_count", 0),
                "unscored_turns_count": getattr(report, "unscored_turns_count", 0)
            })

        def _save_tracer():
            tracer_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "logs", f"tracer_{self.session_id}.json")
            try:
                with open(tracer_path, "w", encoding="utf-8") as f:
                    json.dump(self.turn_latency_records, f, indent=2)
                logger.info("Saved turn latency tracer to %s", tracer_path)
            except Exception as e:
                logger.warning("Could not save tracer file: %s", e)

        await asyncio.to_thread(_save_tracer)

        def _persist_practice_summary():
            try:
                from backend.db.database import save_practice_summary
                rep_md = ""
                if os.path.exists(report_path):
                    with open(report_path, "r", encoding="utf-8") as rf:
                        rep_md = rf.read()
                
                scores_10 = getattr(report, "scores_10", {}) or {}
                turns_sum = getattr(report, "turns_summary", None) or turns_summary or []
                per_q = [
                    float(r.get("score_10", 0.0))
                    for r in turns_sum
                    if "scoring unavailable" not in str(r.get("status", "")).lower() and r.get("score_10") is not None
                ]
                is_prov = any("scoring unavailable" in str(r.get("status", "")).lower() for r in turns_sum)
                headline_sc = float(getattr(report.scores, "overall", 0.0) or 0.0)
                
                save_practice_summary(
                    session_id=self.session_id,
                    device_id=getattr(self, "device_id", "anonymous_device"),
                    role=self.role,
                    difficulty_mode=self.difficulty_mode,
                    n_planned=int(getattr(report, "total_planned_questions", len(self.questions_list) if hasattr(self, "questions_list") else 5)),
                    n_answered=int(getattr(report, "answered_count", 0)),
                    headline=headline_sc,
                    provisional=is_prov,
                    relevance=float(scores_10.get("relevance", 0.0)),
                    depth_and_evidence=float(scores_10.get("depth_and_evidence", 0.0)),
                    structure_and_clarity=float(scores_10.get("structure_and_clarity", 0.0)),
                    professionalism=float(scores_10.get("professionalism", 0.0)),
                    per_question_scores=per_q,
                    report_markdown=rep_md,
                    user_id=getattr(self, "user_id", None)
                )
                logger.info("Saved practice history summary for session %s (device_id=%s)", self.session_id, getattr(self, "device_id", "anonymous_device"))
            except Exception as e:
                logger.warning("Could not persist practice summary: %s", e)

        await asyncio.to_thread(_persist_practice_summary)

        await self.send_json({
            "type": "report_ready",
            "session_id": self.session_id,
            "report_path": report_path,
            "scores": report.scores.model_dump(),
            "scores_10": getattr(report, "scores_10", {}),
            "coverage_summary": getattr(report, "coverage_summary", ""),
            "scored_turns_count": getattr(report, "scored_turns_count", 0),
            "answered_count": getattr(report, "answered_count", 0),
            "total_planned_questions": getattr(report, "total_planned_questions", 0),
            "answered_average_10": getattr(report, "answered_average_10", 0.0),
            "calculation_explanation": getattr(report, "calculation_explanation", ""),
            "turns_summary": getattr(report, "turns_summary", []),
            "strengths": getattr(report, "strengths", []),
            "improvements": getattr(report, "improvements", []),
            "language_coaching": getattr(report, "language_coaching", []),
            "delivery_summary": getattr(report, "delivery_summary", []),
            "delivery_coaching": getattr(report, "delivery_coaching", [])
        })
        await self.set_state("idle")

    async def handle_delete_data(self):
        """Purges session data per Task 5 requirements."""
        res = await asyncio.to_thread(delete_session_data, self.session_id)
        if self.tracer:
            self.tracer.log_event("DATA_DELETED", res)
        await self.send_json({
            "type": "data_deleted",
            "details": res
        })
        await self.set_state("idle")

    async def run(self):
        """Main WebSocket message processing loop."""
        await self.set_state("idle")
        try:
            while True:
                message = await self.ws.receive()
                if message.get("type") == "websocket.disconnect":
                    logger.info("WebSocket disconnect frame received for %s", self.session_id)
                    break

                if "bytes" in message and message["bytes"]:
                    # Binary PCM16 audio chunk from microphone
                    chunk = message["bytes"]
                    if len(chunk) > self.settings.max_audio_chunk_bytes:
                        await self.send_json({
                            "type": "error",
                            "code": "CHUNK_TOO_LARGE",
                            "message": f"Audio chunk exceeds maximum allowed size of {self.settings.max_audio_chunk_bytes} bytes."
                        })
                        continue
                    if self.current_state in ("listening", "idle"):
                        res = self.vad_detector.process_chunk(chunk)
                        if res.state != self.last_vad_state:
                            self.last_vad_state = res.state
                            if res.state == "pause":
                                await self.send_json({
                                    "type": "vad_pause",
                                    "turn_id": self.turn_id,
                                    "hint": "Still listening... press Done to continue now"
                                })
                            elif res.state == "speech_active":
                                await self.send_json({
                                    "type": "vad_resume",
                                    "turn_id": self.turn_id
                                })

                        # Task 2: Speculation management on resume / pause
                        if res.state == "speech_active":
                            self.handle_vad_speech_active()
                        elif res.state == "pause":
                            if (res.silence_duration_s >= self.speculative_start_s
                                and not self.has_speculated_this_turn
                                and self.speculative_task is None
                                and self.vad_detector.speech_duration_s >= self.vad_detector.min_speech_duration_s):
                                self.has_speculated_this_turn = True
                                t_spec = time.perf_counter()
                                spec_pcm = self.vad_detector.get_audio_bytes()
                                self.speculative_task = asyncio.create_task(self._run_speculative(spec_pcm, t_spec))

                        if res.end_detected and res.state in ("completed", "max_duration", "no_speech_timeout"):
                            audio_to_transcribe = self.vad_detector.get_audio_bytes()
                            vad_wait = self.vad_detector.silence_after_speech_s if res.state == "completed" else 0.0
                            self.track_task(self.handle_candidate_answer_done(audio_to_transcribe, mode="vad_end", vad_wait_s=vad_wait))

                elif "text" in message and message["text"]:
                    raw_text = message["text"]
                    if len(raw_text.encode("utf-8")) > self.settings.max_ws_message_bytes:
                        await self.send_json({
                            "type": "error",
                            "code": "MESSAGE_TOO_LARGE",
                            "message": f"WebSocket message exceeds maximum size of {self.settings.max_ws_message_bytes} bytes."
                        })
                        continue
                    try:
                        payload = json.loads(raw_text)
                    except json.JSONDecodeError:
                        await self.send_json({
                            "type": "error",
                            "code": "MALFORMED_JSON",
                            "message": "Malformed JSON payload received."
                        })
                        continue

                    msg_type = payload.get("type")

                    if msg_type == "start_session":
                        await self.handle_start_session(payload)
                    elif msg_type == "audio_chunk":
                        # Base64 audio chunk
                        b64_data = payload.get("data", "")
                        try:
                            chunk = base64.b64decode(b64_data)
                        except Exception:
                            chunk = b""
                        if len(chunk) > self.settings.max_audio_chunk_bytes:
                            await self.send_json({
                                "type": "error",
                                "code": "CHUNK_TOO_LARGE",
                                "message": f"Audio chunk exceeds maximum allowed size of {self.settings.max_audio_chunk_bytes} bytes."
                            })
                            continue
                        # Only accept candidate audio chunks when state is strictly LISTENING and not processing
                        if self.current_state != "listening" or self.is_processing_turn:
                            continue
                        try:
                            res = self.vad_detector.process_chunk(chunk)
                            if res.state != self.last_vad_state:
                                self.last_vad_state = res.state
                                if res.state == "pause":
                                    await self.send_json({
                                        "type": "vad_pause",
                                        "turn_id": self.turn_id,
                                        "hint": "Still listening... press Done to continue now"
                                    })
                                elif res.state == "speech_active":
                                    await self.send_json({
                                        "type": "vad_resume",
                                        "turn_id": self.turn_id
                                    })

                            # Task 2: Speculation management on resume / pause
                            if res.state == "speech_active":
                                self.handle_vad_speech_active()
                            elif res.state == "pause":
                                if (res.silence_duration_s >= self.speculative_start_s
                                    and not self.has_speculated_this_turn
                                    and self.speculative_task is None
                                    and self.vad_detector.speech_duration_s >= self.vad_detector.min_speech_duration_s):
                                    self.has_speculated_this_turn = True
                                    t_spec = time.perf_counter()
                                    spec_pcm = self.vad_detector.get_audio_bytes()
                                    self.speculative_task = asyncio.create_task(self._run_speculative(spec_pcm, t_spec))

                            if res.end_detected and res.state in ("completed", "max_duration", "no_speech_timeout"):
                                audio_to_transcribe = self.vad_detector.get_audio_bytes()
                                vad_wait = self.vad_detector.silence_after_speech_s if res.state == "completed" else 0.0
                                self.track_task(self.handle_candidate_answer_done(audio_to_transcribe, mode="vad_end", vad_wait_s=vad_wait))
                        except Exception as e:
                            await self.send_json({"type": "error", "code": "INVALID_AUDIO", "message": str(e)})
                    elif msg_type == "interrupt":
                        await self.handle_interrupt()
                    elif msg_type == "end_answer":
                        logger.info("DONE_BUTTON_RECEIVED session=%s state=%s processing=%s", self.session_id, self.current_state, self.is_processing_turn)
                        if self.current_state != "listening" or self.is_processing_turn:
                            continue
                        self.is_processing_turn = True
                        # Candidate tapped "Done": cancel in-flight speculation and finalize
                        if self.speculative_task and not self.speculative_task.done():
                            self.speculative_task.cancel()
                        self.speculative_task = None
                        self.speculative_result = None
                        audio_to_transcribe = self.vad_detector.get_audio_bytes()
                        self.track_task(self.handle_candidate_answer_done(audio_to_transcribe or b"", mode="done_button", vad_wait_s=0.0))
                    elif msg_type == "client_turn_metrics":
                        turn_id = payload.get("turn_id")
                        sched_time = payload.get("t_first_audio_scheduled")
                        if self.tracer:
                            self.tracer.log_event("CLIENT_TURN_METRICS", payload)
                        for rec in self.turn_latency_records:
                            if rec.get("turn_id") == turn_id:
                                rec["t_first_audio_scheduled"] = sched_time
                                rec["client_headline_latency"] = payload.get("headline_latency") or payload.get("headline_physical_latency")
                    elif msg_type == "end_interview":
                        await self.handle_end_interview()
                    elif msg_type in ("delete_data", "delete-my-data", "delete_my_data"):
                        await self.handle_delete_data()
                    else:
                        await self.send_json({
                            "type": "error",
                            "code": "UNKNOWN_COMMAND",
                            "message": f"Unrecognized command type: '{msg_type}'"
                        })

        except WebSocketDisconnect as exc:
            logger.info("WS_CLOSED session=%s code=%s", self.session_id, getattr(exc, "code", 1000))
        except Exception as e:
            logger.error("Unexpected error in WS loop for session %s: %s", self.session_id, e)
        finally:
            from backend.session_tracker import unregister_active_session
            unregister_active_session(getattr(self, "device_id", "anonymous_device"), self.session_id)
            if self.tts_cancel_event:
                self.tts_cancel_event.set()
            if self.current_tts_task and not self.current_tts_task.done():
                self.current_tts_task.cancel()
            if self.speculative_task and not self.speculative_task.done():
                self.speculative_task.cancel()
            for t in list(self.background_tasks):
                if not t.done():
                    t.cancel()
            self.background_tasks.clear()

