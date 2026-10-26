import os
import re
import io
import time
import asyncio
import logging
from abc import ABC, abstractmethod
from typing import Optional
from dataclasses import dataclass
import soundfile as sf
import edge_tts
from backend.config import Settings, load_settings

logger = logging.getLogger("ai_interviewer.tts")

@dataclass
class TTSResult:
    audio_path: str
    voice: str
    latency_ms: float
    file_size_bytes: int

class BaseTTSAdapter(ABC):
    @abstractmethod
    async def synthesize(self, text: str, voice: Optional[str] = None, output_path: Optional[str] = None) -> TTSResult:
        """Synthesizes text into speech and saves to output_path."""
        pass

    @abstractmethod
    async def synthesize_sentence_bytes(self, text: str, voice: Optional[str] = None, speed: Optional[float] = None) -> bytes:
        """Synthesizes a single sentence to raw audio bytes (WAV or MP3)."""
        pass

class EdgeTTSAdapter(BaseTTSAdapter):
    def __init__(self, settings: Optional[Settings] = None):
        self.settings = settings or load_settings()

    def select_voice(self, text: str, requested_voice: Optional[str] = None) -> str:
        """
        Selects appropriate Indian voice:
        - If explicitly requested, use that voice.
        - If text contains Devanagari script or Hindi phrasing, use hi-IN-SwaraNeural.
        - Default to en-IN-NeerjaNeural.
        """
        if requested_voice:
            return requested_voice

        # Check for Devanagari unicode range (\u0900-\u097F)
        if re.search(r"[\u0900-\u097F]", text):
            return self.settings.tts_voice_hi

        return self.settings.tts_voice_en

    async def synthesize_sentence_bytes(self, text: str, voice: Optional[str] = None, speed: Optional[float] = None) -> bytes:
        if not text or not text.strip():
            return b""
        selected_voice = self.select_voice(text, voice)
        rate_str = "+0%"
        if speed and abs(speed - 1.0) > 0.05:
            pct = int((speed - 1.0) * 100)
            rate_str = f"+{pct}%" if pct >= 0 else f"{pct}%"

        communicate = edge_tts.Communicate(text.strip(), selected_voice, rate=rate_str)
        buf = bytearray()
        async for chunk in communicate.stream():
            if chunk.get("type") == "audio":
                data = chunk.get("data", b"")
                if data:
                    buf.extend(data)
        return bytes(buf)

    async def synthesize(self, text: str, voice: Optional[str] = None, output_path: Optional[str] = None) -> TTSResult:
        if not text or not text.strip():
            raise ValueError("Cannot synthesize empty text.")

        selected_voice = self.select_voice(text, voice)
        
        if not output_path:
            base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
            output_path = os.path.join(base_dir, "data", f"tts_output_{int(time.time()*1000)}.mp3")

        os.makedirs(os.path.dirname(output_path), exist_ok=True)

        t0 = time.perf_counter()
        communicate = edge_tts.Communicate(text.strip(), selected_voice)
        await communicate.save(output_path)
        latency = (time.perf_counter() - t0) * 1000

        try:
            from backend.db.call_logger import log_call
            log_call(
                call_type="tts",
                provider="edge_tts",
                model=selected_voice,
                input_tokens=0,
                output_tokens=len(text.strip()),
                latency_ms=latency,
                status="success"
            )
        except Exception:
            pass

        file_size = os.path.getsize(output_path) if os.path.exists(output_path) else 0

        return TTSResult(
            audio_path=output_path,
            voice=selected_voice,
            latency_ms=latency,
            file_size_bytes=file_size
        )

_SHARED_KOKORO_INSTANCES = {}

def get_shared_kokoro(model_path: str, voices_path: str):
    key = (model_path, voices_path)
    if key not in _SHARED_KOKORO_INSTANCES:
        from kokoro_onnx import Kokoro
        _SHARED_KOKORO_INSTANCES[key] = Kokoro(model_path, voices_path)
    return _SHARED_KOKORO_INSTANCES[key]

def prewarm_kokoro(settings: Optional[Settings] = None):
    try:
        adapter = KokoroTTSAdapter(settings=settings)
        # Prewarm ONNX inference graph with a short phrase
        _ = adapter.kokoro.create("Ready.", voice="af_heart", speed=1.0, lang="en-us")
        logger.info("Kokoro ONNX engine pre-warmed successfully.")
    except Exception as e:
        logger.warning(f"Failed to prewarm Kokoro ONNX: {e}")

class KokoroTTSAdapter(BaseTTSAdapter):
    """
    Sentence-by-sentence streaming TTS adapter running Kokoro-ONNX locally.
    Outputs standard 24 kHz 16-bit PCM WAV bytes natively decodable by browser Web Audio API.
    Provides automatic fallback to same-gender Edge-TTS voice on failure,
    and routes Roman-script Hinglish / Hindi to natural same-gender Edge-TTS voices.
    """
    HINGLISH_WORDS = {
        "aap", "aapne", "aapka", "aapki", "kaise", "kya", "kyun", "kab", "kaha",
        "tha", "thi", "hoga", "hogi", "hoge", "hai", "hain", "nahi",
        "karna", "karo", "kijiye", "bataiye", "samjhiye", "accha", "bahut", "theek",
        "baare", "mein", "lekin", "pichhle", "shuru", "kripya", "dhanyavaad", "namaste"
    }

    def __init__(self, settings: Optional[Settings] = None, model_path: Optional[str] = None):
        self.settings = settings or load_settings()
        base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        if getattr(self.settings, "tts_model_type", "fp32") == "int8":
            default_model = os.path.join(base_dir, "models", "kokoro", "kokoro-v1.0.int8.onnx")
        else:
            default_model = os.path.join(base_dir, "models", "kokoro", "kokoro-v1.0.onnx")
        self.model_path = model_path or default_model
        self.voices_path = os.path.join(base_dir, "models", "kokoro", "voices-v1.0.bin")
        self._kokoro = None
        self._edge_adapter = EdgeTTSAdapter(settings=self.settings)
        self._fallback_active = False
        self._fallback_logged = False
        self._force_fail = False  # For test suites verifying fallback

    @property
    def kokoro(self):
        if self._kokoro is None:
            self._kokoro = get_shared_kokoro(self.model_path, self.voices_path)
        return self._kokoro

    def get_gender(self, voice: Optional[str] = None) -> str:
        """Determines voice gender: 'female' or 'male'."""
        v = (voice or self.settings.tts_voice or "").lower()
        if v.startswith("am_") or v.startswith("bm_") or v.startswith("hm_") or "prabhat" in v or "madhur" in v:
            return "male"
        return "female"

    def get_fallback_voice(self, voice: Optional[str] = None, is_hindi: bool = False) -> str:
        """Maps any Kokoro voice to a same-gender Edge-TTS voice."""
        gender = self.get_gender(voice)
        if gender == "male":
            return "hi-IN-MadhurNeural" if is_hindi else "en-IN-PrabhatNeural"
        else:
            return "hi-IN-SwaraNeural" if is_hindi else "en-IN-NeerjaNeural"

    def is_hinglish_or_hindi(self, text: str) -> bool:
        """Returns True if text contains Devanagari script or Romanized Hinglish vocabulary."""
        if re.search(r"[\u0900-\u097F]", text):
            return True
        tokens = set(re.findall(r"\b[a-zA-Z]+\b", text.lower()))
        matched = tokens.intersection(self.HINGLISH_WORDS)
        return len(matched) >= 2 or (len(matched) == 1 and any(w in {"aapne", "aapka", "aapki", "bataiye", "kijiye", "pichhle", "namaste", "dhanyavaad"} for w in matched))

    async def synthesize_sentence_bytes(
        self,
        text: str,
        voice: Optional[str] = None,
        speed: Optional[float] = None
    ) -> bytes:
        if not text or not text.strip():
            return b""
        s_text = text.strip()
        target_voice = voice or self.settings.tts_voice
        target_speed = speed if speed is not None else self.settings.tts_speed

        # 1. Routing for Hinglish / Hindi to maintain natural pronunciation
        if self.is_hinglish_or_hindi(s_text):
            edge_voice = self.get_fallback_voice(target_voice, is_hindi=True)
            return await self._edge_adapter.synthesize_sentence_bytes(s_text, voice=edge_voice, speed=target_speed)

        # 2. Session fallback check: if Kokoro previously failed in this session, stay on Edge-TTS
        if self._fallback_active or self._force_fail:
            fallback_voice = self.get_fallback_voice(target_voice, is_hindi=False)
            if not self._fallback_logged:
                logger.warning(
                    "[TTS Fallback] Kokoro failed: active fallback engaged. Falling back to Edge-TTS (%s) for session.",
                    fallback_voice
                )
                self._fallback_logged = True
            return await self._edge_adapter.synthesize_sentence_bytes(s_text, voice=fallback_voice, speed=target_speed)

        # 3. Primary Kokoro ONNX local synthesis (offloaded to thread to avoid event loop stalls)
        try:
            lang = "en-gb" if target_voice.startswith("bm_") else "en-us"
            def _run_kokoro():
                samples, sr = self.kokoro.create(s_text, voice=target_voice, speed=target_speed, lang=lang)
                bio = io.BytesIO()
                sf.write(bio, samples, sr, format="WAV", subtype="PCM_16")
                return bio.getvalue()

            return await asyncio.to_thread(_run_kokoro)
        except Exception as e:
            fallback_voice = self.get_fallback_voice(target_voice, is_hindi=False)
            if not self._fallback_logged:
                logger.warning(
                    "[TTS Fallback] Kokoro failed: %s. Falling back to Edge-TTS (%s) for session.",
                    e,
                    fallback_voice
                )
                self._fallback_logged = True
            self._fallback_active = True
            return await self._edge_adapter.synthesize_sentence_bytes(s_text, voice=fallback_voice, speed=target_speed)

    async def synthesize(self, text: str, voice: Optional[str] = None, output_path: Optional[str] = None) -> TTSResult:
        if not text or not text.strip():
            raise ValueError("Cannot synthesize empty text.")

        t0 = time.perf_counter()
        target_voice = voice or self.settings.tts_voice
        wav_bytes = await self.synthesize_sentence_bytes(text, voice=target_voice)
        latency = (time.perf_counter() - t0) * 1000

        if not output_path:
            base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
            ext = ".wav" if wav_bytes.startswith(b"RIFF") else ".mp3"
            output_path = os.path.join(base_dir, "data", f"tts_output_{int(time.time()*1000)}{ext}")

        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        with open(output_path, "wb") as f:
            f.write(wav_bytes)

        file_size = len(wav_bytes)
        used_voice = self.get_fallback_voice(target_voice) if self._fallback_active else target_voice

        try:
            from backend.db.call_logger import log_call
            log_call(
                call_type="tts",
                provider="kokoro" if not self._fallback_active else "edge_tts",
                model=used_voice,
                input_tokens=0,
                output_tokens=len(text.strip()),
                latency_ms=latency,
                status="success"
            )
        except Exception:
            pass

        return TTSResult(
            audio_path=output_path,
            voice=used_voice,
            latency_ms=latency,
            file_size_bytes=file_size
        )
