import os
import io
import re
import time
import logging
from typing import Optional, Union, Tuple
from dataclasses import dataclass
import numpy as np
import soundfile as sf
from backend.config import Settings, load_settings
from backend.llm.key_pool import KeyPool, get_key_pool

logger = logging.getLogger("ai_interviewer.stt")

# Sensible initial prompts for Whisper to guide vocabulary, accent, and script
PROMPT_INDIAN_ENGLISH = (
    "Interview conversation with Indian English vocabulary, tech stack terms, "
    "FastAPI, Python, Kubernetes, Redis, PostgreSQL, microservices, AWS, Docker."
)

PROMPT_HINGLISH_ROMAN = (
    "Hinglish interview conversation mixing Hindi and English in Roman script: "
    "jaise maine microservices deploy kiye, database queries optimize kiya, Redis caching use ki, "
    "aur bug solve kiya. Roman alphabet only."
)

def contains_devanagari(text: str) -> bool:
    """Checks whether the text contains characters from the Devanagari unicode block."""
    return bool(re.search(r"[\u0900-\u097F]", text))

@dataclass
class STTResult:
    transcript: str
    language: str
    requested_language: str
    is_speech_detected: bool
    latency_ms: float
    wait_time_s: float = 0.0      # Waiting for end of speech / duration
    encode_time_s: float = 0.0    # Buffer encoding & prep
    api_time_s: float = 0.0       # Groq Whisper API call
    error: Optional[str] = None
    retries_count: int = 0
    script: str = "latin"         # "latin" or "devanagari"
    segments: Optional[list] = None

class GroqSTTAdapter:
    def __init__(self, settings: Optional[Settings] = None, groq_pool: Optional[KeyPool] = None):
        self.settings = settings or load_settings()
        self.groq_pool = groq_pool or get_key_pool("groq", self.settings)
        self._groq_clients: Dict[str, Any] = {}

    def _get_groq_client(self, slot: str, api_key: str):
        if getattr(self, "_groq_client", None) is not None:
            return self._groq_client
        if slot not in self._groq_clients:
            from groq import Groq
            self._groq_clients[slot] = Groq(api_key=api_key, timeout=12.0)
        return self._groq_clients[slot]

    @property
    def groq_client(self):
        if getattr(self, "_groq_client", None) is not None:
            return self._groq_client
        slot, key = self.groq_pool.next_available_key()
        if slot and key:
            return self._get_groq_client(slot, key)
        from groq import Groq
        return Groq(api_key=self.settings.groq_api_key, timeout=12.0)

    @staticmethod
    def inspect_audio(audio_path_or_array: Union[str, np.ndarray], samplerate: int = 16000) -> Tuple[np.ndarray, float, float]:
        """Loads audio and computes peak and RMS levels."""
        if isinstance(audio_path_or_array, str):
            data, sr = sf.read(audio_path_or_array)
        else:
            data = audio_path_or_array

        if data.ndim > 1:
            data = np.mean(data, axis=1)

        data = data.astype(np.float32)
        if len(data) == 0:
            return data, 0.0, 0.0

        peak = float(np.max(np.abs(data)))
        rms = float(np.sqrt(np.mean(data ** 2)))
        return data, peak, rms

    def transcribe(
        self,
        audio_source: Union[str, np.ndarray, bytes],
        language: Optional[str] = None,
        samplerate: int = 16000,
        wait_time_s: float = 0.0,
        threshold_peak: float = 0.015,
        threshold_rms: float = 0.005,
        initial_prompt: Optional[str] = None,
        prefer_roman_hinglish: bool = True
    ) -> STTResult:
        """
        Transcribes audio using Groq Whisper with:
          1. Sensible vocabulary & script initial prompt conditioning.
          2. Roman vs Devanagari handling for Hinglish.
          3. Exponential backoff retry on API errors.
          4. Full latency instrumentation and language recording.
        """
        t0_encode = time.perf_counter()
        filename = "audio.wav"
        requested_lang = str(language or "en").lower().strip()

        if isinstance(audio_source, str):
            filename = os.path.basename(audio_source)
            if not os.path.exists(audio_source) or os.path.getsize(audio_source) == 0:
                encode_time = time.perf_counter() - t0_encode
                return STTResult(
                    transcript="",
                    language="none",
                    requested_language=requested_lang,
                    is_speech_detected=False,
                    latency_ms=0.0,
                    wait_time_s=wait_time_s,
                    encode_time_s=encode_time,
                    api_time_s=0.0,
                    error="no speech detected (file missing or empty)"
                )
            data, peak, rms = self.inspect_audio(audio_source)
            with open(audio_source, "rb") as f:
                wav_bytes = f.read()

        elif isinstance(audio_source, np.ndarray):
            data, peak, rms = self.inspect_audio(audio_source, samplerate)
            buf = io.BytesIO()
            sf.write(buf, data, samplerate, format="WAV")
            wav_bytes = buf.getvalue()

        elif isinstance(audio_source, bytes):
            wav_bytes = audio_source
            if len(wav_bytes) < 64:
                encode_time = time.perf_counter() - t0_encode
                return STTResult(
                    transcript="",
                    language="none",
                    requested_language=requested_lang,
                    is_speech_detected=False,
                    latency_ms=0.0,
                    wait_time_s=wait_time_s,
                    encode_time_s=encode_time,
                    api_time_s=0.0,
                    error="no speech detected (audio buffer empty or too short)"
                )
            
            try:
                if wav_bytes.startswith(b"RIFF"):
                    buf = io.BytesIO(wav_bytes)
                    data, sr = sf.read(buf)
                else:
                    # Raw PCM16 mono bytes (e.g. from VAD detector or microphone)
                    pcm = np.frombuffer(wav_bytes, dtype=np.int16)
                    data = pcm.astype(np.float32) / 32768.0
                    sr = samplerate
                    buf = io.BytesIO()
                    sf.write(buf, data, samplerate, format="WAV")
                    wav_bytes = buf.getvalue()
                data, peak, rms = self.inspect_audio(data, sr)
            except Exception as e:
                logger.warning("Audio parsing exception in STT transcribe: %s. Treating as empty audio.", e)
                encode_time = time.perf_counter() - t0_encode
                return STTResult(
                    transcript="",
                    language="none",
                    requested_language=requested_lang,
                    is_speech_detected=False,
                    latency_ms=0.0,
                    wait_time_s=wait_time_s,
                    encode_time_s=encode_time,
                    api_time_s=0.0,
                    error=f"audio decode error: {e}"
                )
        else:
            raise TypeError("Unsupported audio source type.")

        encode_time = time.perf_counter() - t0_encode

        # Silence / low volume pre-flight check
        effective_rms_floor = float(getattr(self.settings, "vad_energy_floor", 0.001))
        effective_thresh_rms = min(threshold_rms, effective_rms_floor)
        if len(data) == 0 or (peak < 0.005 and rms < effective_thresh_rms):
            return STTResult(
                transcript="",
                language="none",
                requested_language=requested_lang,
                is_speech_detected=False,
                latency_ms=encode_time * 1000,
                wait_time_s=wait_time_s,
                encode_time_s=encode_time,
                api_time_s=0.0,
                error="no speech detected (audio is silent or below threshold)"
            )

        # Configure Language & Initial Prompt
        target_model = self.settings.stt_model
        prompt_text = initial_prompt

        is_hinglish = (requested_lang in ("hi", "hinglish", "hindi"))
        
        # Build prompt conditioning if not explicitly passed
        if prompt_text is None:
            if is_hinglish and prefer_roman_hinglish:
                prompt_text = PROMPT_HINGLISH_ROMAN
            else:
                prompt_text = PROMPT_INDIAN_ENGLISH

        logger.info(
            "STT sending audio to Whisper: %d bytes (peak=%.4f, rms=%.5f, model=%s)",
            len(wav_bytes), peak, rms, target_model
        )
        kwargs = {
            "model": target_model,
            "file": (filename, wav_bytes),
            "response_format": "verbose_json"
        }

        # Whisper handles Roman Hinglish best when either prompt is provided without hard language lock
        # or when language is set appropriately
        if requested_lang in ("en", "english"):
            kwargs["language"] = "en"
        elif is_hinglish and not prefer_roman_hinglish:
            kwargs["language"] = "hi"

        if prompt_text:
            kwargs["prompt"] = prompt_text

        # API Call with Exponential Backoff Retry & Key Pool Rotation (Up to 3 attempts)
        last_error = None
        retries_count = 0
        rotations_count = 0
        api_time = 0.0
        attempted_slots = set()
        has_mock_client = getattr(self, "_groq_client", None) is not None

        for attempt in range(3):
            if has_mock_client:
                slot, api_key = "groq#1", "mock_key"
            else:
                slot, api_key = self.groq_pool.next_available_key()
                if not slot:
                    # Key pool slots may be cooling from chat LLM token limits (TPD).
                    # Since Whisper STT has a separate quota bucket, attempt with loaded slot.
                    if self.groq_pool.slots:
                        target = self.groq_pool.slots[attempt % len(self.groq_pool.slots)]
                        slot = target.slot_id
                        api_key = target.api_key
                    else:
                        logger.warning("Groq STT: All keys currently cooling down.")
                        break

            if attempt > 0 and slot not in attempted_slots:
                rotations_count += 1
            attempted_slots.add(slot)

            client = self._get_groq_client(slot, api_key)
            t0_api = time.perf_counter()
            try:
                resp = client.audio.transcriptions.create(**kwargs)
                api_time = time.perf_counter() - t0_api
                total_elapsed_ms = (encode_time + api_time) * 1000

                transcript_text = getattr(resp, "text", str(resp)).strip()
                detected_lang = getattr(resp, "language", requested_lang or "auto")

                segments_raw = getattr(resp, "segments", None)
                parsed_segments = []
                if segments_raw:
                    for s in segments_raw:
                        s_dict = s if isinstance(s, dict) else (s.model_dump() if hasattr(s, "model_dump") else getattr(s, "__dict__", {}))
                        parsed_segments.append({
                            "id": s_dict.get("id"),
                            "start": round(float(s_dict.get("start", 0.0) or 0.0), 2),
                            "end": round(float(s_dict.get("end", 0.0) or 0.0), 2),
                            "text": str(s_dict.get("text", "")).strip(),
                            "no_speech_prob": round(float(s_dict.get("no_speech_prob", 0.0) or 0.0), 4),
                            "avg_logprob": round(float(s_dict.get("avg_logprob", 0.0) or 0.0), 4),
                            "compression_ratio": round(float(s_dict.get("compression_ratio", 0.0) or 0.0), 2),
                        })
                    logger.info("STT Whisper segments count: %d", len(parsed_segments))
                    for ps in parsed_segments:
                        logger.info("  Segment [%.2fs - %.2fs]: text='%s', no_speech_prob=%.4f, avg_logprob=%.4f",
                                    ps["start"], ps["end"], ps["text"], ps["no_speech_prob"], ps["avg_logprob"])

                script_type = "devanagari" if contains_devanagari(transcript_text) else "latin"

                try:
                    from backend.db.call_logger import log_call
                    duration_s = max(1, int(len(data) / float(samplerate)))
                    log_call(
                        call_type="stt",
                        provider="groq",
                        model=target_model,
                        input_tokens=duration_s,
                        output_tokens=0,
                        latency_ms=total_elapsed_ms,
                        status="success",
                        key_slot=slot,
                        rotation_count=rotations_count
                    )
                except Exception:
                    pass

                return STTResult(
                    transcript=transcript_text,
                    language=detected_lang,
                    requested_language=requested_lang,
                    is_speech_detected=bool(transcript_text),
                    latency_ms=total_elapsed_ms,
                    wait_time_s=wait_time_s,
                    encode_time_s=encode_time,
                    api_time_s=api_time,
                    retries_count=retries_count,
                    script=script_type,
                    segments=parsed_segments
                )
            except Exception as e:
                api_time = time.perf_counter() - t0_api
                last_error = e
                retries_count += 1
                logger.warning("Groq STT attempt %d failed on slot %s: %s", attempt + 1, slot, e)
                is_429 = "429" in str(e) or "rate_limit" in str(e).lower()
                try:
                    from backend.db.call_logger import log_call
                    duration_s = max(1, int(len(data) / float(samplerate)))
                    log_call(
                        call_type="stt",
                        provider="groq",
                        model=target_model,
                        input_tokens=duration_s,
                        output_tokens=0,
                        latency_ms=(time.perf_counter() - t0_api) * 1000,
                        status="rate_limited" if is_429 else "error",
                        error_message=str(e),
                        key_slot=slot,
                        rotation_count=rotations_count,
                        estimated=1
                    )
                except Exception:
                    pass
                if is_429:
                    from backend.llm.client import parse_retry_after
                    wait_time = parse_retry_after(str(e))
                    self.groq_pool.mark_rate_limited(slot, retry_after_s=wait_time, error_message=str(e))
                    next_slot, _ = self.groq_pool.next_available_key()
                    if next_slot and next_slot not in attempted_slots:
                        logger.info("Groq STT 429 on %s. Rotating to slot %s", slot, next_slot)
                        continue
                if attempt < 2 and not is_429:
                    time.sleep(min(1.0, 0.5 * (attempt + 1)))

        # If all 3 attempts failed
        total_elapsed_ms = (encode_time + api_time) * 1000
        try:
            from backend.db.call_logger import log_call
            duration_s = max(1, int(len(data) / float(samplerate)))
            log_call(
                call_type="stt",
                provider="groq",
                model=target_model,
                input_tokens=duration_s,
                output_tokens=0,
                latency_ms=total_elapsed_ms,
                status="error",
                error_message=str(last_error)
            )
        except Exception:
            pass

        return STTResult(
            transcript="",
            language=requested_lang,
            requested_language=requested_lang,
            is_speech_detected=False,
            latency_ms=total_elapsed_ms,
            wait_time_s=wait_time_s,
            encode_time_s=encode_time,
            api_time_s=api_time,
            error=f"Groq STT API error after 3 attempts: {last_error}",
            retries_count=retries_count,
            script="latin"
        )
