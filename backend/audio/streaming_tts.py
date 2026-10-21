import asyncio
import base64
import logging
from typing import Optional, AsyncGenerator, Dict, Any, List
import edge_tts
from backend.config import Settings, load_settings
from backend.audio.tts import EdgeTTSAdapter
from backend.llm.sentence_splitter import stream_sentences

logger = logging.getLogger("ai_interviewer.streaming_tts")

class StreamingTTSManager:
    """
    Manages sentence-by-sentence streaming TTS synthesis and low-latency interruption.
    """
    def __init__(self, settings: Optional[Settings] = None):
        self.settings = settings or load_settings()
        self.adapter = EdgeTTSAdapter(settings=self.settings)
        self._cache: Dict[tuple, List[bytes]] = {}

    async def prewarm_acks(self, voice: Optional[str] = None):
        """Pre-warms and caches short conversational acknowledgements for zero-overhead streaming."""
        acks = ["Understood.", "Got it.", "I see.", "Interesting.", "Fair point."]
        for a in acks:
            async for _ in self.stream_audio_for_text(a, voice=voice):
                pass

    async def stream_audio_for_text(
        self,
        text: str,
        voice: Optional[str] = None,
        cancel_event: Optional[asyncio.Event] = None
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """
        Splits text into sentences, synthesizes audio sentence-by-sentence,
        and streams audio frames. Checks cancel_event on every frame for immediate (<300ms) cutoff.
        """
        sentences: List[str] = list(stream_sentences([text]))
        if not sentences:
            sentences = [text.strip()] if text.strip() else []

        total_sentences = len(sentences)
        selected_voice = self.adapter.select_voice(text, requested_voice=voice)

        for idx, sentence in enumerate(sentences):
            if cancel_event and cancel_event.is_set():
                logger.info("Streaming TTS cancelled before sentence %d: '%s'", idx, sentence[:30])
                break

            s_text = sentence.strip()
            if not s_text:
                continue

            cache_key = (s_text, selected_voice)
            if cache_key in self._cache:
                for raw_data in self._cache[cache_key]:
                    if cancel_event and cancel_event.is_set():
                        return
                    yield {
                        "type": "tts_audio_chunk",
                        "audio_base64": base64.b64encode(raw_data).decode("ascii"),
                        "sentence_idx": idx,
                        "sentence_text": s_text,
                        "is_last": (idx == total_sentences - 1)
                    }
                continue

            try:
                t0_sentence = asyncio.get_event_loop().time()
                communicate = edge_tts.Communicate(s_text, selected_voice)
                sentence_audio_accum = bytearray()
                chunks_to_cache = []

                async for chunk in communicate.stream():
                    if cancel_event and cancel_event.is_set():
                        logger.info("Streaming TTS interrupted mid-sentence %d", idx)
                        return

                    if chunk.get("type") == "audio":
                        raw_data = chunk.get("data", b"")
                        if raw_data:
                            sentence_audio_accum.extend(raw_data)
                            chunks_to_cache.append(raw_data)
                            yield {
                                "type": "tts_audio_chunk",
                                "audio_base64": base64.b64encode(raw_data).decode("ascii"),
                                "sentence_idx": idx,
                                "sentence_text": s_text,
                                "is_last": (idx == total_sentences - 1)
                            }

                if len(s_text) <= 40 and chunks_to_cache:
                    self._cache[cache_key] = chunks_to_cache

                sentence_latency_ms = (asyncio.get_event_loop().time() - t0_sentence) * 1000
                try:
                    from backend.db.call_logger import log_call
                    log_call(
                        call_type="tts",
                        provider="edge_tts",
                        model=selected_voice,
                        input_tokens=0,
                        output_tokens=len(s_text),
                        latency_ms=sentence_latency_ms,
                        status="success"
                    )
                except Exception:
                    pass
            except Exception as e:
                logger.warning("Error synthesizing sentence '%s': %s", s_text[:30], e)
                continue
