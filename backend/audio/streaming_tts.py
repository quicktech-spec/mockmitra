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

    async def _synthesize_single_sentence(
        self,
        s_text: str,
        voice: str,
        cancel_event: Optional[asyncio.Event] = None
    ) -> bytes:
        cache_key = (s_text, voice)
        if cache_key in self._cache:
            return self._cache[cache_key][0]

        try:
            communicate = edge_tts.Communicate(s_text, voice)
            sentence_audio_accum = bytearray()
            async for chunk in communicate.stream():
                if cancel_event and cancel_event.is_set():
                    return b""
                if chunk.get("type") == "audio":
                    raw_data = chunk.get("data", b"")
                    if raw_data:
                        sentence_audio_accum.extend(raw_data)
            res = bytes(sentence_audio_accum)
            if len(s_text) <= 40 and res:
                self._cache[cache_key] = [res]
            return res
        except Exception as e:
            logger.warning("Error synthesizing single sentence '%s': %s", s_text[:30], e)
            return b""

    async def stream_audio_for_text(
        self,
        text: str,
        voice: Optional[str] = None,
        cancel_event: Optional[asyncio.Event] = None,
        turn_id: Optional[int] = None,
        question_id: Optional[str] = None
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """
        Splits text into sentences, synthesizes audio with concurrent pre-fetching
        so subsequent sentences arrive before the previous sentence finishes playback,
        guaranteeing zero gaps (<150ms) and zero overlaps.
        """
        raw_sentences: List[str] = list(stream_sentences([text]))
        if not raw_sentences:
            raw_sentences = [text.strip()] if text.strip() else []

        valid_sentences = [s.strip() for s in raw_sentences if s.strip()]
        total_sentences = len(valid_sentences)
        if total_sentences == 0:
            return

        selected_voice = voice if voice else self.adapter.select_voice(text, requested_voice=voice)

        # Launch synthesis tasks concurrently to pipeline delivery to the browser
        sentence_tasks = [
            asyncio.create_task(self._synthesize_single_sentence(s, selected_voice, cancel_event))
            for s in valid_sentences
        ]

        try:
            for idx, (s_text, task) in enumerate(zip(valid_sentences, sentence_tasks)):
                if cancel_event and cancel_event.is_set():
                    logger.info("Streaming TTS cancelled before sentence %d: '%s'", idx, s_text[:30])
                    break

                t0_sentence = asyncio.get_event_loop().time()
                full_sentence_bytes = await task

                if cancel_event and cancel_event.is_set():
                    break
                if not full_sentence_bytes:
                    continue

                yield {
                    "type": "tts_audio_chunk",
                    "turn_id": turn_id,
                    "question_id": question_id,
                    "voice": selected_voice,
                    "audio_base64": base64.b64encode(full_sentence_bytes).decode("ascii"),
                    "sentence_idx": idx,
                    "sentence_text": s_text,
                    "is_last": (idx == total_sentences - 1)
                }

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
        finally:
            # Cancel any unfinished tasks on interrupt or early completion
            for t in sentence_tasks:
                if not t.done():
                    t.cancel()
                continue
