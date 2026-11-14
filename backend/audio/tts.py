import os
import re
import io
import time
import asyncio
import logging
from abc import ABC, abstractmethod
from typing import Optional, Any, Dict, List, Tuple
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
    async def synthesize_sentence_bytes(
        self,
        text: str,
        voice: Optional[str] = None,
        speed: Optional[float] = None,
        style_preset: Optional[str] = None,
        timeout_s: Optional[float] = None,
        tracer: Optional[Any] = None
    ) -> bytes:
        """Synthesizes a single sentence to raw audio bytes (PCM WAV)."""
        pass

class EdgeTTSAdapter(BaseTTSAdapter):
    """
    Sentence-level Edge-TTS synthesis adapter with compressed MP3 -> PCM WAV decoding,
    configurable first-byte timeout (default 1.5s), and automatic sentence-level fallback to Kokoro.
    """
    def __init__(self, settings: Optional[Settings] = None, kokoro_fallback: Optional[Any] = None):
        self.settings = settings or load_settings()
        self._kokoro_fallback = kokoro_fallback
        self.first_byte_timeout_s: float = 1.5
        self._force_timeout: bool = False
        self._force_fail: bool = False

    def select_voice(self, text: str, requested_voice: Optional[str] = None) -> str:
        """
        Selects appropriate voice:
        - If explicitly requested, use that voice (mapping any Kokoro voice names to equivalent Edge voices).
        - If text contains Devanagari script or Hindi phrasing, use hi-IN-SwaraNeural.
        - Default to en-IN-NeerjaNeural.
        """
        req = (requested_voice or "").strip()
        if req:
            # Map Kokoro voice names to Edge voices if passed to Edge adapter
            if req == "af_heart" or req.startswith("af_") or req.startswith("bf_"):
                return "en-IN-NeerjaNeural"
            if req.startswith("am_") or req.startswith("bm_"):
                return "en-IN-PrabhatNeural"
            return req

        if re.search(r"[\u0900-\u097F]", text):
            return self.settings.tts_voice_hi

        return getattr(self.settings, "tts_voice_en", "en-IN-NeerjaNeural")

    def _decode_mp3_to_pcm_wav(self, mp3_bytes: bytes) -> bytes:
        """Decodes MP3 bytes into 24 kHz 16-bit PCM WAV bytes without requiring ffmpeg."""
        import soundfile as sf
        try:
            data, sr = sf.read(io.BytesIO(mp3_bytes))
            bio = io.BytesIO()
            sf.write(bio, data, sr, format="WAV", subtype="PCM_16")
            return bio.getvalue()
        except Exception:
            import miniaudio
            decoded = miniaudio.mp3_read_s16(mp3_bytes)
            bio = io.BytesIO()
            sf.write(bio, decoded.samples, decoded.sample_rate, format="WAV", subtype="PCM_16")
            return bio.getvalue()

    async def _fallback_to_kokoro(
        self,
        text: str,
        speed: Optional[float] = None,
        reason: str = "error",
        elapsed_ms: float = 0.0,
        voice: Optional[str] = None,
        selected_voice: Optional[str] = None
    ) -> bytes:
        """Invokes Kokoro ONNX fallback for the sentence to guarantee candidate hears audio."""
        logger.warning(
            "[EdgeTTS] Fallback to Kokoro engaged for sentence '%s' (reason: %s, elapsed: %.1fms)",
            text[:30], reason, elapsed_ms
        )
        try:
            from backend.db.call_logger import log_call
            log_call(
                call_type="tts",
                provider="edge_tts",
                model=voice or getattr(self.settings, "tts_voice", "en-IN-NeerjaNeural"),
                input_tokens=0,
                output_tokens=len(text.strip()),
                latency_ms=elapsed_ms,
                status="fallback_to_kokoro",
                error=reason
            )
        except Exception:
            pass

        if self._kokoro_fallback is None:
            self._kokoro_fallback = KokoroTTSAdapter(settings=self.settings)

        _v = (voice or selected_voice or "").lower()
        _kokoro_voice = "am_michael" if "prabhat" in _v else "af_heart"
        return await self._kokoro_fallback.synthesize_sentence_bytes(
            text, voice=_kokoro_voice, speed=speed
        )

    async def synthesize_sentence_bytes(
        self,
        text: str,
        voice: Optional[str] = None,
        speed: Optional[float] = None,
        style_preset: Optional[str] = None,
        timeout_s: Optional[float] = None,
        tracer: Optional[Any] = None
    ) -> bytes:
        if not text or not text.strip():
            return b""

        s_text = text.strip()
        selected_voice = self.select_voice(s_text, voice)
        preset = (style_preset or getattr(self.settings, "tts_style_preset", "neutral") or "neutral").lower()
        effective_timeout = timeout_s if timeout_s is not None else self.first_byte_timeout_s

        # Style preset rate & pitch tweaks:
        # warm: rate -4%, pitch +2Hz
        # neutral: rate +0%, pitch +0Hz
        if preset == "warm":
            rate_str = "-4%"
            pitch_str = "+2Hz"
        else:
            rate_str = "+0%"
            pitch_str = "+0Hz"

        if speed and abs(speed - 1.0) > 0.05:
            base_pct = -4 if preset == "warm" else 0
            speed_pct = int((speed - 1.0) * 100)
            net_pct = base_pct + speed_pct
            rate_str = f"+{net_pct}%" if net_pct >= 0 else f"{net_pct}%"

        # Test hooks for timeout & failure fallback verification
        if self._force_timeout:
            if tracer:
                try:
                    tracer.log_event("TTS_SYNTHESIS", {"engine": "edge", "voice": selected_voice, "first_chunk_ms": 1500.0, "fallback": True, "fallback_engine": "kokoro", "reason": "simulated_first_byte_timeout"})
                except Exception:
                    pass
            return await self._fallback_to_kokoro(s_text, speed, "simulated_first_byte_timeout", 1500.0, selected_voice)
        if self._force_fail:
            if tracer:
                try:
                    tracer.log_event("TTS_SYNTHESIS", {"engine": "edge", "voice": selected_voice, "first_chunk_ms": 50.0, "fallback": True, "fallback_engine": "kokoro", "reason": "simulated_engine_failure"})
                except Exception:
                    pass
            return await self._fallback_to_kokoro(s_text, speed, "simulated_engine_failure", 50.0, selected_voice)

        t0 = time.perf_counter()
        first_chunk_ms: Optional[float] = None
        mp3_chunks: list[bytes] = []

        communicate = edge_tts.Communicate(s_text, selected_voice, rate=rate_str, pitch=pitch_str)

        async def _stream_collector():
            nonlocal first_chunk_ms
            async for chunk in communicate.stream():
                if chunk.get("type") == "audio":
                    data = chunk.get("data", b"")
                    if data:
                        if first_chunk_ms is None:
                            first_chunk_ms = (time.perf_counter() - t0) * 1000.0
                        mp3_chunks.append(data)

        try:
            # Enforce hard first-byte timeout (default 1.5s)
            await asyncio.wait_for(_stream_collector(), timeout=effective_timeout)
        except (asyncio.TimeoutError, Exception) as err:
            err_reason = "first_byte_timeout" if isinstance(err, asyncio.TimeoutError) else str(err)
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            if tracer:
                try:
                    tracer.log_event("TTS_SYNTHESIS", {
                        "engine": "edge",
                        "voice": selected_voice,
                        "first_chunk_ms": round(elapsed_ms, 2),
                        "fallback": True,
                        "fallback_engine": "kokoro",
                        "reason": err_reason
                    })
                except Exception:
                    pass
            return await self._fallback_to_kokoro(s_text, speed, err_reason, elapsed_ms, selected_voice)

        if not mp3_chunks:
            return await self._fallback_to_kokoro(s_text, speed, "empty_audio", (time.perf_counter() - t0) * 1000.0, selected_voice)

        mp3_bytes = b"".join(mp3_chunks)
        try:
            wav_bytes = self._decode_mp3_to_pcm_wav(mp3_bytes)
        except Exception as dec_err:
            return await self._fallback_to_kokoro(s_text, speed, f"decode_error: {dec_err}", (time.perf_counter() - t0) * 1000.0, selected_voice)

        try:
            from backend.db.call_logger import log_call
            log_call(
                call_type="tts",
                provider="edge_tts",
                model=selected_voice,
                input_tokens=0,
                output_tokens=len(s_text),
                latency_ms=first_chunk_ms or ((time.perf_counter() - t0) * 1000.0),
                status="success"
            )
        except Exception:
            pass

        if tracer:
            try:
                tracer.log_event("TTS_SYNTHESIS", {
                    "engine": "edge",
                    "voice": selected_voice,
                    "first_chunk_ms": round(first_chunk_ms or ((time.perf_counter() - t0) * 1000.0), 2),
                    "fallback": False
                })
            except Exception:
                pass

        return wav_bytes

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
        speed: Optional[float] = None,
        style_preset: Optional[str] = None,
        timeout_s: Optional[float] = None,
        tracer: Optional[Any] = None
    ) -> bytes:
        if not text or not text.strip():
            return b""
        s_text = text.strip()
        target_voice = voice or self.settings.tts_voice
        base_speed = speed if speed is not None else self.settings.tts_speed
        preset = (style_preset or getattr(self.settings, "tts_style_preset", "neutral") or "neutral").lower()

        # Warm style preset: slightly more relaxed pace (speed * 0.96)
        if preset == "warm":
            target_speed = round(base_speed * 0.96, 3)
        else:
            target_speed = base_speed

        # 1. Routing for Hinglish / Hindi to maintain natural pronunciation
        if self.is_hinglish_or_hindi(s_text):
            edge_voice = self.get_fallback_voice(target_voice, is_hindi=True)
            return await self._edge_adapter.synthesize_sentence_bytes(s_text, voice=edge_voice, speed=target_speed, style_preset=preset)

        # 2. Session fallback check: if Kokoro previously failed in this session, stay on Edge-TTS
        if self._fallback_active or self._force_fail:
            fallback_voice = self.get_fallback_voice(target_voice, is_hindi=False)
            if not self._fallback_logged:
                logger.warning(
                    "[TTS Fallback] Kokoro failed: active fallback engaged. Falling back to Edge-TTS (%s) for session.",
                    fallback_voice
                )
                self._fallback_logged = True
            return await self._edge_adapter.synthesize_sentence_bytes(s_text, voice=fallback_voice, speed=target_speed, style_preset=preset)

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
            return await self._edge_adapter.synthesize_sentence_bytes(s_text, voice=fallback_voice, speed=target_speed, style_preset=preset)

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

async def discover_en_in_voices() -> list[dict]:
    """Discovers available Edge-TTS en-IN voices at runtime."""
    try:
        voices = await edge_tts.list_voices()
        en_in = [
            {
                "voice_id": v["ShortName"],
                "gender": v.get("Gender", "Unknown"),
                "locale": v.get("Locale", "en-IN"),
                "name": v.get("FriendlyName", v["ShortName"])
            }
            for v in voices
            if "en-IN" in v.get("Locale", "")
        ]
        return sorted(en_in, key=lambda x: x["voice_id"])
    except Exception as e:
        logger.warning("Could not discover runtime Edge-TTS voices: %s", e)
        return [
            {"voice_id": "en-IN-NeerjaExpressiveNeural", "gender": "Female", "locale": "en-IN", "name": "Microsoft Neerja Online (Natural) - English (India) (Preview)"},
            {"voice_id": "en-IN-NeerjaNeural", "gender": "Female", "locale": "en-IN", "name": "Microsoft Neerja Online (Natural) - English (India)"},
            {"voice_id": "en-IN-PrabhatNeural", "gender": "Male", "locale": "en-IN", "name": "Microsoft Prabhat Online (Natural) - English (India)"}
        ]

def get_tts_adapter(settings: Optional[Settings] = None, engine: Optional[str] = None) -> BaseTTSAdapter:
    """Factory creating active TTS adapter based on settings or explicit engine override."""
    s = settings or load_settings()
    eng = (engine or getattr(s, "tts_engine", "kokoro") or "kokoro").strip().lower()
    if eng == "edge":
        return EdgeTTSAdapter(settings=s)
    return KokoroTTSAdapter(settings=s)
