import os
import re
import time
import asyncio
from abc import ABC, abstractmethod
from typing import Optional
from dataclasses import dataclass
import edge_tts
from backend.config import Settings, load_settings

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
