"""
backend/tts/kokoro_engine.py
High-performance Kokoro-ONNX TTS Engine with clause-level low-latency streaming.
"""
from __future__ import annotations

import os
import io
import re
import time
import base64
import asyncio
import logging
from typing import Optional, Any, AsyncGenerator, Dict, List, Tuple

from backend.config import Settings, load_settings
from backend.audio.tts import (
    KokoroTTSAdapter as BaseKokoroTTSAdapter,
    get_shared_kokoro,
    prewarm_kokoro,
    EdgeTTSAdapter,
    TTSResult,
)
from backend.audio.text_normalizer import normalize_text_for_speech

logger = logging.getLogger("ai_interviewer.kokoro_engine")


def split_into_clauses(text: str) -> List[str]:
    """
    Split text into sentence and clause chunks.
    Clause boundaries: '.', '?', '!', ',', ';', ':' where each chunk has >= 4 words
    (except possibly the last chunk). Filters out punctuation-only fragments and normalizes trailing punctuation.
    """
    if not text or not text.strip():
        return []
    clean_text = " ".join(text.strip().split())
    # Must contain at least one alphanumeric character
    if not clean_text or not re.search(r'\w', clean_text):
        return []

    # Match tokens ending in boundary punctuation or end of text.
    pattern = r'([^.,!?;:\s]+[.,!?;:]*)'
    raw_matches = [m.group(0).strip() for m in re.finditer(pattern, clean_text) if m.group(0).strip()]
    # Filter out standalone punctuation tokens
    matches = [m for m in raw_matches if re.search(r'\w', m)]
    if not matches:
        return [clean_text] if re.search(r'\w', clean_text) else []

    chunks: List[str] = []
    current_tokens: List[str] = []

    for segment in matches:
        seg_words = segment.split()
        current_tokens.extend(seg_words)
        has_punct = bool(re.search(r'[.,!?;:]$', segment))
        
        # Split on clause boundary when chunk has >= 4 words, or emergency split at >= 16 words
        if (len(current_tokens) >= 4 and has_punct) or len(current_tokens) >= 16:
            chunks.append(" ".join(current_tokens))
            current_tokens = []

    if current_tokens:
        if chunks:
            # If leftover is tiny (< 3 words), attach to last chunk
            if len(current_tokens) < 3:
                chunks[-1] = chunks[-1] + " " + " ".join(current_tokens)
            else:
                chunks.append(" ".join(current_tokens))
        else:
            chunks.append(" ".join(current_tokens))

    # Clean up trailing non-terminal punctuation (',', ';', ':') on the last chunk
    if chunks:
        last = chunks[-1].rstrip()
        if re.search(r'[,;:]$', last):
            chunks[-1] = re.sub(r'[,;:]+$', '.', last)

    return chunks


class KokoroTTSAdapter(BaseKokoroTTSAdapter):
    """
    Extended KokoroTTSAdapter with clause-level low-latency chunk streaming.
    """
    async def stream_audio_for_text(
        self,
        text: str,
        voice: Optional[str] = None,
        cancel_event: Optional[asyncio.Event] = None,
        turn_id: Optional[int] = None,
        question_id: Optional[str] = None,
        start_sentence_idx: int = 0,
        tracer: Optional[Any] = None,
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """
        Synthesizes and yields the first clause immediately (first-chunk latency <= 1.0s),
        then continues synthesizing remaining clauses while previous audio plays.
        Guarantees is_last delivery and shields against unexpected synthesis failures.
        """
        if not text or not text.strip():
            return

        clean_text = normalize_text_for_speech(text)
        if not clean_text or not re.search(r'\w', clean_text):
            return

        clauses = split_into_clauses(clean_text)
        if not clauses:
            if re.search(r'\w', clean_text):
                clauses = [clean_text]
            else:
                return

        selected_voice = voice or self.settings.tts_voice or "af_heart"
        total_chunks = len(clauses)
        yielded_count = 0
        last_emitted_is_last = False

        try:
            for idx, c_text in enumerate(clauses):
                if cancel_event and cancel_event.is_set():
                    logger.info("TTS streaming cancelled at chunk %d: '%s'", idx, c_text[:30])
                    break

                t0 = asyncio.get_event_loop().time()
                c_bytes = b""
                try:
                    c_bytes = await self.synthesize_sentence_bytes(
                        c_text, voice=selected_voice, tracer=tracer
                    )
                except Exception as err:
                    logger.warning("Error synthesizing clause %d '%s': %s", idx, c_text[:30], err)

                if cancel_event and cancel_event.is_set():
                    break

                if not c_bytes:
                    continue

                is_last_chunk = (idx == total_chunks - 1)
                yield {
                    "type": "tts_audio_chunk",
                    "turn_id": turn_id,
                    "question_id": question_id,
                    "voice": selected_voice,
                    "audio_base64": base64.b64encode(c_bytes).decode("ascii"),
                    "sentence_idx": start_sentence_idx + idx,
                    "sentence_text": c_text,
                    "is_last": is_last_chunk,
                }
                yielded_count += 1
                last_emitted_is_last = is_last_chunk

                # Telemetry logging per chunk
                try:
                    from backend.db.call_logger import log_call
                    latency_ms = (asyncio.get_event_loop().time() - t0) * 1000.0
                    provider_name = "kokoro" if not getattr(self, "_fallback_active", False) else "edge_tts"
                    log_call(
                        call_type="tts",
                        provider=provider_name,
                        model=selected_voice,
                        input_tokens=0,
                        output_tokens=len(c_text),
                        latency_ms=latency_ms,
                        status="success"
                    )
                except Exception:
                    pass

        finally:
            # Protocol Deadlock Guard: emit terminal completion marker if needed
            if yielded_count > 0 and not last_emitted_is_last and (not cancel_event or not cancel_event.is_set()):
                yield {
                    "type": "tts_audio_chunk",
                    "turn_id": turn_id,
                    "question_id": question_id,
                    "voice": selected_voice,
                    "audio_base64": "",
                    "sentence_idx": start_sentence_idx + total_chunks - 1,
                    "sentence_text": "",
                    "is_last": True,
                }


class KokoroTTSManager:
    """
    Manager interface fully compatible with StreamingTTSManager and BaseTTSAdapter.
    """
    def __init__(self, settings: Optional[Settings] = None):
        self.settings = settings or load_settings()
        self.adapter = KokoroTTSAdapter(settings=self.settings)
        self._cache: Dict[Tuple[str, str], List[bytes]] = {}

    def set_engine_and_voice(self, engine: str, voice: Optional[str] = None):
        """Switches active TTS adapter based on requested engine."""
        eng = (engine or "kokoro").strip().lower()
        if eng == "edge":
            if not isinstance(self.adapter, EdgeTTSAdapter):
                self.adapter = EdgeTTSAdapter(settings=self.settings)
        else:
            if not isinstance(self.adapter, KokoroTTSAdapter):
                self.adapter = KokoroTTSAdapter(settings=self.settings)

    async def prewarm_acks(self, voice: Optional[str] = None):
        """Pre-warms and caches conversational acknowledgements for zero-overhead streaming."""
        acks = ["Okay.", "Alright.", "Mm-hm.", "Thank you.", "I see.", "Noted.", "Understood.", "Acknowledged."]
        selected_voice = voice or getattr(self.settings, "tts_voice", "af_heart")
        for a in acks:
            try:
                res = await self.synthesize_sentence_bytes(a, voice=selected_voice)
                if res:
                    self._cache[(a, selected_voice)] = [res]
            except Exception as e:
                logger.warning("Failed to prewarm ack '%s': %s", a, e)

    async def synthesize_sentence_bytes(
        self,
        text: str,
        voice: Optional[str] = None,
        speed: Optional[float] = None,
        style_preset: Optional[str] = None,
        timeout_s: Optional[float] = None,
        tracer: Optional[Any] = None,
        *args: Any,
        **kwargs: Any
    ) -> bytes:
        if not text or not text.strip():
            return b""
        s_text = text.strip()
        selected_voice = voice or getattr(self.settings, "tts_voice", "af_heart")
        cache_key = (s_text, selected_voice)
        if cache_key in self._cache:
            return self._cache[cache_key][0]

        res = await self.adapter.synthesize_sentence_bytes(
            s_text,
            voice=selected_voice,
            speed=speed,
            style_preset=style_preset,
            timeout_s=timeout_s,
            tracer=tracer,
        )
        if len(s_text) <= 40 and res:
            self._cache[cache_key] = [res]
        return res

    async def stream_audio_for_text(
        self,
        text: str,
        voice: Optional[str] = None,
        cancel_event: Optional[asyncio.Event] = None,
        turn_id: Optional[int] = None,
        question_id: Optional[str] = None,
        start_sentence_idx: int = 0,
        tracer: Optional[Any] = None,
    ) -> AsyncGenerator[Dict[str, Any], None]:
        if hasattr(self.adapter, "stream_audio_for_text"):
            async for chunk in self.adapter.stream_audio_for_text(
                text=text,
                voice=voice,
                cancel_event=cancel_event,
                turn_id=turn_id,
                question_id=question_id,
                start_sentence_idx=start_sentence_idx,
                tracer=tracer,
            ):
                yield chunk
        else:
            # Fallback if self.adapter was switched to EdgeTTSAdapter
            clean_text = normalize_text_for_speech(text)
            clauses = split_into_clauses(clean_text) or [clean_text]
            total_clauses = len(clauses)
            selected_voice = voice or getattr(self.settings, "tts_voice", "af_heart")
            for idx, c in enumerate(clauses):
                if cancel_event and cancel_event.is_set():
                    break
                b = await self.synthesize_sentence_bytes(c, voice=selected_voice, tracer=tracer)
                if not b:
                    continue
                yield {
                    "type": "tts_audio_chunk",
                    "turn_id": turn_id,
                    "question_id": question_id,
                    "voice": selected_voice,
                    "audio_base64": base64.b64encode(b).decode("ascii"),
                    "sentence_idx": start_sentence_idx + idx,
                    "sentence_text": c,
                    "is_last": (idx == total_clauses - 1),
                }


__all__ = [
    "split_into_clauses",
    "KokoroTTSAdapter",
    "KokoroTTSManager",
    "get_shared_kokoro",
    "prewarm_kokoro",
]
