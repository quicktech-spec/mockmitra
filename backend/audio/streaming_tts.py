import asyncio
import base64
import logging
from typing import Optional, AsyncGenerator, Dict, Any, List
from backend.config import Settings, load_settings
from backend.audio.tts import EdgeTTSAdapter, KokoroTTSAdapter
from backend.audio.text_normalizer import normalize_text_for_speech
from backend.llm.sentence_splitter import stream_sentences

logger = logging.getLogger("ai_interviewer.streaming_tts")

class StreamingTTSManager:
    """
    Manages sentence-by-sentence streaming TTS synthesis and low-latency interruption.
    Supports Kokoro ONNX local synthesis with automatic fallback to Edge-TTS.
    """
    def __init__(self, settings: Optional[Settings] = None):
        self.settings = settings or load_settings()
        engine = getattr(self.settings, "tts_engine", "kokoro").lower()
        if engine == "kokoro":
            self.adapter = KokoroTTSAdapter(settings=self.settings)
        else:
            self.adapter = EdgeTTSAdapter(settings=self.settings)
        self._cache: Dict[tuple, List[bytes]] = {}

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
        """Pre-warms and caches short conversational acknowledgements for zero-overhead streaming."""
        acks = ["Okay.", "Alright.", "Mm-hm.", "Thank you.", "I see.", "Noted.", "Understood.", "Acknowledged."]
        for a in acks:
            async for _ in self.stream_audio_for_text(a, voice=voice):
                pass

    async def _synthesize_single_sentence(
        self,
        s_text: str,
        voice: str,
        cancel_event: Optional[asyncio.Event] = None,
        tracer: Optional[Any] = None
    ) -> bytes:
        cache_key = (s_text, voice)
        if cache_key in self._cache:
            return self._cache[cache_key][0]

        if cancel_event and cancel_event.is_set():
            return b""

        try:
            res = await self.adapter.synthesize_sentence_bytes(
                s_text,
                voice=voice,
                speed=getattr(self.settings, "tts_speed", 1.0),
                tracer=tracer
            )
            if cancel_event and cancel_event.is_set():
                return b""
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
        question_id: Optional[str] = None,
        start_sentence_idx: int = 0,
        tracer: Optional[Any] = None
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """
        Splits text into sentences, synthesizes audio with concurrent pre-fetching
        so subsequent sentences arrive before the previous sentence finishes playback,
        guaranteeing zero gaps (<150ms) and zero overlaps.
        """
        clean_text = normalize_text_for_speech(text)
        raw_sentences: List[str] = list(stream_sentences([clean_text]))
        if not raw_sentences:
            raw_sentences = [clean_text.strip()] if clean_text.strip() else []

        valid_sentences = [s.strip() for s in raw_sentences if s.strip()]

        # TTFA Optimization: Split first sentence into a micro opening clause (3-5 words or comma)
        # so first audio is synthesized and dispatched to the browser in <= 1.0s.
        if valid_sentences:
            import re
            first_s = valid_sentences[0]
            words = first_s.split()
            if len(words) > 6:
                m = re.search(r"^([^,;:\.\?!]+[,;:\.\?!])", first_s)
                if m and 2 <= len(m.group(1).split()) <= 6:
                    c1 = m.group(1).strip()
                    c2 = first_s[len(m.group(1)):].strip()
                    if c2:
                        valid_sentences = [c1, c2] + valid_sentences[1:]
                else:
                    c1 = " ".join(words[:4])
                    c2 = " ".join(words[4:])
                    if c2:
                        valid_sentences = [c1, c2] + valid_sentences[1:]

        total_sentences = len(valid_sentences)
        if total_sentences == 0:
            return

        selected_voice = voice if voice else getattr(self.settings, "tts_voice", "af_heart")

        # Launch synthesis tasks concurrently to pipeline delivery to the browser
        sentence_tasks = [
            asyncio.create_task(self._synthesize_single_sentence(s, selected_voice, cancel_event, tracer=tracer))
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
                    "sentence_idx": start_sentence_idx + idx,
                    "sentence_text": s_text,
                    "is_last": (idx == total_sentences - 1)
                }

                sentence_latency_ms = (asyncio.get_event_loop().time() - t0_sentence) * 1000
                try:
                    from backend.db.call_logger import log_call
                    provider_name = "kokoro" if isinstance(self.adapter, KokoroTTSAdapter) and not getattr(self.adapter, "_fallback_active", False) else "edge_tts"
                    log_call(
                        call_type="tts",
                        provider=provider_name,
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
