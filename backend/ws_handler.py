import json
import base64
import asyncio
import logging
from typing import Optional, Dict, Any
from fastapi import WebSocket, WebSocketDisconnect

from backend.config import Settings, load_settings
from backend.audio.vad import StreamingVADDetector
from backend.audio.stt import GroqSTTAdapter
from backend.audio.streaming_tts import StreamingTTSManager
from backend.interview.engine import InterviewEngine
from backend.interview.evaluator import InterviewEvaluator
from backend.interview.reporter import save_session_report
from backend.db.database import delete_session_data, SessionLocal
from backend.db.models import InterviewSession

logger = logging.getLogger("ai_interviewer.ws")

class InterviewWebSocketHandler:
    def __init__(self, websocket: WebSocket, session_id: str, settings: Optional[Settings] = None):
        self.ws = websocket
        self.session_id = session_id
        self.settings = settings or load_settings()
        
        self.engine: Optional[InterviewEngine] = None
        self.vad_detector = StreamingVADDetector(settings=self.settings)
        self.stt_adapter = GroqSTTAdapter(settings=self.settings)
        self.tts_manager = StreamingTTSManager(settings=self.settings)
        
        self.has_consent: bool = False
        self.current_state: str = "idle"
        self.question_no: int = 0
        self.total_questions: int = 5
        self.current_tts_task: Optional[asyncio.Task] = None
        self.tts_cancel_event: Optional[asyncio.Event] = None
        self.is_processing_turn: bool = False
        self.role: str = "Software Developer"
        self.level: str = "1-3 years"
        self.language: str = "English"

    async def send_json(self, data: Dict[str, Any]):
        try:
            await self.ws.send_text(json.dumps(data))
        except Exception as e:
            logger.warning("Failed to send WS frame to %s: %s", self.session_id, e)

    async def set_state(self, new_state: str):
        self.current_state = new_state
        await self.send_json({"type": "state_change", "state": new_state})

    async def speak_text(self, text: str, voice: Optional[str] = None):
        """Streams TTS sentence-by-sentence with cancellation support."""
        if self.current_state != "speaking":
            await self.set_state("speaking")
        self.tts_cancel_event = asyncio.Event()
        
        try:
            async for chunk in self.tts_manager.stream_audio_for_text(
                text=text,
                voice=voice,
                cancel_event=self.tts_cancel_event
            ):
                if self.tts_cancel_event.is_set():
                    logger.info("Speech playback cancelled for session %s", self.session_id)
                    break
                await self.send_json(chunk)
        except asyncio.CancelledError:
            logger.info("Speech playback cancelled cleanly via CancelledError for session %s", self.session_id)
        finally:
            if not self.tts_cancel_event.is_set():
                # Once finished speaking, return to listening for candidate
                await self.set_state("listening")
                self.vad_detector.reset()

    async def handle_interrupt(self):
        """Immediately stops TTS streaming within <300ms."""
        if self.current_state == "speaking" and self.tts_cancel_event:
            self.tts_cancel_event.set()
            if self.current_tts_task and not self.current_tts_task.done():
                self.current_tts_task.cancel()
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
        self.role = payload.get("role", "Software Developer")
        self.level = payload.get("level", "1-3 years")
        self.language = payload.get("language", "English")
        self.organization_id = payload.get("organization_id", "default_org")
        self.user_id = payload.get("user_id", "default_user")
        length = payload.get("length", "5 minutes")

        # Check input limits
        if len(self.role) > self.settings.max_role_length:
            await self.send_json({
                "type": "error",
                "code": "INVALID_INPUT",
                "message": f"Target role exceeds maximum allowed length of {self.settings.max_role_length} characters."
            })
            return
        jd = payload.get("jd", "")
        if jd and len(jd) > self.settings.max_jd_length:
            await self.send_json({
                "type": "error",
                "code": "INVALID_INPUT",
                "message": f"Job description exceeds maximum allowed length of {self.settings.max_jd_length} characters."
            })
            return

        # Daily Cost Cap Check
        from backend.db.call_logger import get_today_cost
        today_spend = get_today_cost()
        if today_spend >= self.settings.daily_cost_cap_usd:
            await self.send_json({
                "type": "error",
                "code": "COST_CAP_EXCEEDED",
                "message": f"Daily cost limit reached (${today_spend:.2f} / ${self.settings.daily_cost_cap_usd:.2f}). New sessions are temporarily suspended."
            })
            return

        # Persist session to SQLite DB
        db = SessionLocal()
        try:
            sess_record = InterviewSession(
                id=self.session_id,
                organization_id=self.organization_id,
                user_id=self.user_id,
                role=self.role,
                level=self.level,
                language="hi" if "hi" in self.language.lower() else "en",
                status="IN_PROGRESS"
            )
            db.merge(sess_record)
            db.commit()
        except Exception as e:
            db.rollback()
        finally:
            db.close()

        total_main_questions = payload.get("total_main_questions")
        self.engine = InterviewEngine(
            session_id=self.session_id,
            role=self.role,
            level=self.level,
            language="hi" if "hi" in self.language.lower() else "en",
            length=length,
            total_main_questions=total_main_questions,
            debug=True,
            settings=self.settings,
            organization_id=self.organization_id,
            user_id=self.user_id
        )

        # Kick off warm-up question
        self.question_no = 1
        warmup_q = self.engine.start_interview()

        await self.set_state("speaking")
        await self.send_json({
            "type": "question_meta",
            "question_no": self.question_no,
            "total_questions": len(self.engine.main_questions) + 2,
            "difficulty": self.engine.current_difficulty
        })
        await self.send_json({
            "type": "interviewer_caption",
            "text": warmup_q,
            "final": True
        })

        # Start streaming TTS task
        self.current_tts_task = asyncio.create_task(self.speak_text(warmup_q))

    async def process_candidate_speech(self, audio_bytes: bytes):
        """Processes candidate voice answer after VAD end-of-speech detection."""
        if not self.has_consent:
            await self.send_json({"type": "error", "code": "CONSENT_REQUIRED", "message": "Consent required."})
            return

        if self.is_processing_turn:
            return

        self.is_processing_turn = True
        await self.set_state("thinking")

        try:
            # 1. Transcribe audio with Groq Whisper
            lang_code = "hi" if "hi" in self.language.lower() else "en"
            stt_res = self.stt_adapter.transcribe(audio_bytes, language=lang_code)
            candidate_text = stt_res.transcript.strip()
            if len(candidate_text) > self.settings.max_candidate_answer_chars:
                logger.warning("Clamping candidate text from %d to %d chars", len(candidate_text), self.settings.max_candidate_answer_chars)
                candidate_text = candidate_text[:self.settings.max_candidate_answer_chars]

            await self.send_json({
                "type": "candidate_caption",
                "text": candidate_text,
                "final": True
            })

            # 2. Advance interview turn in engine
            reply, is_done = self.engine.process_candidate_turn(candidate_text)
            self.question_no += 1

            await self.send_json({
                "type": "question_meta",
                "question_no": self.question_no,
                "total_questions": len(self.engine.main_questions) + 2,
                "difficulty": self.engine.current_difficulty
            })

            await self.send_json({
                "type": "interviewer_caption",
                "text": reply,
                "final": True
            })

            # 3. Stream reply via TTS
            await self.speak_text(reply)

            if is_done:
                await self.handle_end_interview()

        except Exception as e:
            logger.error("Turn processing error: %s", e)
            await self.send_json({"type": "error", "code": "TURN_ERROR", "message": str(e)})
            await self.set_state("listening")
        finally:
            self.is_processing_turn = False
            self.vad_detector.reset()

    async def handle_end_interview(self):
        """Compiles final evaluation and saves markdown report."""
        await self.set_state("thinking")
        evaluator = InterviewEvaluator(settings=self.settings)
        report = evaluator.evaluate(
            session_id=self.session_id,
            role=self.role,
            level=self.level,
            language="hi" if "hi" in self.language.lower() else "en",
            history=self.engine.history if self.engine else []
        )
        report_path = save_session_report(
            session_id=self.session_id,
            role=self.role,
            level=self.level,
            language=self.language,
            report=report,
            turns_summary=self.engine.decisions_history if self.engine else []
        )
        await self.send_json({
            "type": "report_ready",
            "session_id": self.session_id,
            "report_path": report_path,
            "scores": report.scores.model_dump()
        })
        await self.set_state("idle")

    async def handle_delete_data(self):
        """Purges session data per Task 5 requirements."""
        res = delete_session_data(self.session_id)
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

                if "bytes" in message and message["bytes"]:
                    # Binary PCM16 audio chunk from microphone
                    chunk = message["bytes"]
                    if self.current_state in ("listening", "idle"):
                        res = self.vad_detector.process_chunk(chunk)
                        if res.end_detected and res.state in ("completed", "max_duration"):
                            audio_to_transcribe = self.vad_detector.get_audio_bytes()
                            asyncio.create_task(self.process_candidate_speech(audio_to_transcribe))

                elif "text" in message and message["text"]:
                    raw_text = message["text"]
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
                            res = self.vad_detector.process_chunk(chunk)
                            if res.end_detected and res.state in ("completed", "max_duration"):
                                audio_to_transcribe = self.vad_detector.get_audio_bytes()
                                asyncio.create_task(self.process_candidate_speech(audio_to_transcribe))
                        except Exception as e:
                            await self.send_json({"type": "error", "code": "INVALID_AUDIO", "message": str(e)})
                    elif msg_type == "interrupt":
                        await self.handle_interrupt()
                    elif msg_type == "end_answer":
                        # Force finish answer
                        audio_to_transcribe = self.vad_detector.get_audio_bytes()
                        if audio_to_transcribe:
                            asyncio.create_task(self.process_candidate_speech(audio_to_transcribe))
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

        except WebSocketDisconnect:
            logger.info("WebSocket disconnected for session %s", self.session_id)
        except Exception as e:
            logger.error("Unexpected error in WS loop for session %s: %s", self.session_id, e)
