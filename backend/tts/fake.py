"""
Fake TTS Manager for offline testing and simulations.
"""

import asyncio
import random
from typing import Optional, Any, AsyncGenerator, Dict

class FakeTTSManager:
    def __init__(self, settings: Optional[Any] = None):
        self.settings = settings
        self.adapter = type("Adapter", (), {
            "synthesize_sentence_bytes": self._synth
        })()
        self._cache: Dict[tuple, list] = {("Okay.", "en-IN-NeerjaNeural"): [b"fake_ack_wav"]}

    async def prewarm_acks(self, voice: Optional[str] = None):
        pass

    async def _synth(self, text: str, voice: str, speed: float = 1.0, *args: Any, **kwargs: Any):
        await asyncio.sleep(random.uniform(0.002, 0.005))
        return b"fake_wav_audio"

    async def stream_audio_for_text(
        self,
        text: str,
        voice: Optional[str] = None,
        cancel_event: Optional[Any] = None,
        turn_id: Optional[int] = None,
        question_id: Optional[str] = None,
        start_sentence_idx: int = 0,
        tracer: Optional[Any] = None
    ) -> AsyncGenerator[Dict[str, Any], None]:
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
