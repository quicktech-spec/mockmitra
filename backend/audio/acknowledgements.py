import logging
from typing import List, Dict, Optional
import random

logger = logging.getLogger("ai_interviewer.acknowledgements")

ACKNOWLEDGEMENT_PHRASES = [
    "Understood, that makes complete sense.",
    "Got it, thank you for clarifying that.",
    "Interesting perspective, I appreciate that example.",
    "Fair point, that is very helpful context.",
    "I see what you mean, thanks for elaborating.",
    "Great, that gives a clear picture.",
    "Noted, thank you for walking me through that.",
    "Understood, that aligns well with the scenario.",
    "Got it, thanks for explaining your thought process.",
    "Clear, let us build on that."
]

class AcknowledgementManager:
    """
    Manages varied, non-repeating conversational acknowledgements
    played immediately after candidate finishes speaking while scoring runs.
    """
    def __init__(self, phrases: Optional[List[str]] = None):
        self.phrases = phrases or list(ACKNOWLEDGEMENT_PHRASES)
        self.last_phrase: Optional[str] = None
        self._index: int = 0
        self._audio_cache: Dict[tuple, bytes] = {}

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

    async def prewarm(self, tts_adapter, voice: str):
        """Pre-generates in-memory audio for all acknowledgement phrases in the session voice."""
        for phrase in self.phrases:
            key = (phrase, voice)
            if key not in self._audio_cache:
                try:
                    audio_bytes = await tts_adapter.synthesize_sentence_bytes(phrase, voice=voice)
                    if audio_bytes:
                        self._audio_cache[key] = audio_bytes
                except Exception as e:
                    logger.warning("Could not prewarm ack '%s': %s", phrase, e)

    def get_audio(self, phrase: str, voice: str) -> Optional[bytes]:
        """Returns pre-cached audio bytes if available."""
        return self._audio_cache.get((phrase, voice))
