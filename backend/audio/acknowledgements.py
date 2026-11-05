import logging
from typing import List, Dict, Optional, Any
import random

logger = logging.getLogger("ai_interviewer.acknowledgements")

ACKNOWLEDGEMENT_PHRASES = [
    "Okay.",
    "Alright.",
    "Mm-hm.",
    "Thank you.",
    "I see.",
    "Noted.",
    "Understood.",
    "Acknowledged."
]

_SHARED_ACK_AUDIO_CACHE: Dict[tuple, bytes] = {}

def invalidate_ack_cache(engine: Optional[str] = None, voice: Optional[str] = None):
    """Invalidates the in-memory acknowledgement audio cache for a given engine/voice or all."""
    global _SHARED_ACK_AUDIO_CACHE
    if not engine and not voice:
        _SHARED_ACK_AUDIO_CACHE.clear()
        logger.info("[AckCache] Cleared all cached acknowledgement audio.")
        return

    edge_prefixes = ("en-IN-", "hi-IN-")
    kokoro_prefixes = ("af_", "am_", "bf_", "bm_", "hf_", "hm_")

    to_remove = []
    for k in list(_SHARED_ACK_AUDIO_CACHE.keys()):
        # Check explicit engine key
        if engine:
            if len(k) == 3 and k[0] == engine:
                to_remove.append(k)
                continue
            if engine == "edge" and any(any(str(part).startswith(p) for p in edge_prefixes) for part in k):
                to_remove.append(k)
                continue
            if engine == "kokoro" and any(any(str(part).startswith(p) for p in kokoro_prefixes) for part in k):
                to_remove.append(k)
                continue

        if voice and any(part == voice for part in k):
            to_remove.append(k)

    for k in to_remove:
        _SHARED_ACK_AUDIO_CACHE.pop(k, None)
    logger.info("[AckCache] Invalidated %d cached acknowledgement items for engine='%s', voice='%s'.", len(to_remove), engine, voice)

class AcknowledgementManager:
    """
    Manages varied, non-repeating conversational acknowledgements
    played immediately after candidate finishes speaking while scoring runs.
    """
    def __init__(self, phrases: Optional[List[str]] = None):
        self.phrases = phrases or list(ACKNOWLEDGEMENT_PHRASES)
        self.last_phrase: Optional[str] = None
        self._index: int = 0
        self._audio_cache: Dict[tuple, bytes] = _SHARED_ACK_AUDIO_CACHE

    def invalidate_cache(self, engine: Optional[str] = None, voice: Optional[str] = None):
        """Invalidates cache entries for specified engine/voice or globally."""
        invalidate_ack_cache(engine=engine, voice=voice)

    def get_next(self) -> str:
        """
        Returns the next varied acknowledgement phrase, guaranteeing
        that the same phrase is NEVER returned twice in a row.
        """
        # Cycle through phrases with rotation
        candidate = self.phrases[self._index % len(self.phrases)]
        if candidate == self.last_phrase:
            # Advance one further to prevent identical back-to-back phrase
            self._index += 1
            candidate = self.phrases[self._index % len(self.phrases)]

        self.last_phrase = candidate
        self._index += 1
        return candidate

    async def prewarm(
        self,
        tts_adapter,
        voice: Optional[str] = None,
        engine: Optional[str] = None,
        speed: Optional[float] = None,
        style_preset: Optional[str] = None
    ):
        """Pre-generates in-memory audio for all 8 neutral acknowledgement phrases in active engine+voice."""
        v = voice or "default"
        eng = engine or "active"
        for phrase in self.phrases:
            k3 = (eng, v, phrase)
            k2 = (v, phrase)
            k_legacy = (phrase, v)
            if k3 not in self._audio_cache and k2 not in self._audio_cache:
                try:
                    audio_bytes = await tts_adapter.synthesize_sentence_bytes(
                        phrase, voice=voice, speed=speed, style_preset=style_preset
                    )
                    if audio_bytes:
                        self._audio_cache[k3] = audio_bytes
                        self._audio_cache[k2] = audio_bytes
                        self._audio_cache[k_legacy] = audio_bytes
                except Exception as e:
                    logger.warning("Could not prewarm ack '%s': %s", phrase, e)

    def get_audio(self, phrase: str, voice: str, engine: Optional[str] = None) -> Optional[bytes]:
        """Returns pre-cached audio bytes if available for the given phrase, voice and engine."""
        if engine:
            hit = self._audio_cache.get((engine, voice, phrase))
            if hit:
                return hit
        return (
            self._audio_cache.get((voice, phrase))
            or self._audio_cache.get((phrase, voice))
            or self._audio_cache.get(("active", voice, phrase))
        )

async def prewarm_active_acks(settings: Optional[Any] = None, tts_adapter: Optional[Any] = None):
    """Pre-warms and caches all 8 neutral acks for the ACTIVE engine and voice at startup."""
    from backend.config import load_settings
    from backend.audio.tts import get_tts_adapter
    s = settings or load_settings()
    adapter = tts_adapter or get_tts_adapter(s)
    mgr = AcknowledgementManager()
    await mgr.prewarm(
        adapter,
        engine=s.tts_engine,
        voice=s.tts_voice,
        speed=s.tts_speed,
        style_preset=getattr(s, "tts_style_preset", "neutral")
    )
    logger.info("Successfully prewarmed 8 neutral acks for active engine='%s', voice='%s'", s.tts_engine, s.tts_voice)
