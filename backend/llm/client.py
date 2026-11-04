from backend.llm.rate_limiter import get_rate_limiter, ClientSideRateLimiter
import time
import re
import asyncio
import logging
from typing import List, Dict, Any, Optional, Generator, Tuple
from dataclasses import dataclass
from backend.config import Settings, load_settings
from backend.llm.reasoning import strip_reasoning
from backend.llm.key_pool import KeyPool, get_key_pool
from backend.db.call_logger import log_call

logger = logging.getLogger("ai_interviewer.llm")

def parse_retry_after(err_str: str) -> float:
    """Parses retry delay in seconds from error strings (e.g. 'try again in 1m30s' or 'retry after 20 seconds')."""
    m = re.search(r"(?:try again|retry) in (?:(\d+)m)?([\d\.]+)s", err_str, re.IGNORECASE)
    if m:
        m_min = float(m.group(1)) if m.group(1) else 0.0
        m_sec = float(m.group(2)) if m.group(2) else 0.0
        return (m_min * 60.0) + m_sec
    m_sec_only = re.search(r"retry after (\d+) seconds", err_str, re.IGNORECASE)
    if m_sec_only:
        return float(m_sec_only.group(1))
    return 1.0

@dataclass
class LLMResponse:
    content: str
    provider: str
    model: str
    latency_ms: float

class MultiProviderLLMClient:
    def __init__(
        self,
        settings: Optional[Settings] = None,
        allow_long_backoff: bool = False,
        max_backoff_s: float = 1.0,
        groq_pool: Optional[KeyPool] = None,
        gemini_pool: Optional[KeyPool] = None,
        limiter: Optional[ClientSideRateLimiter] = None
    ):
        self.settings = settings or load_settings()
        self.allow_long_backoff = allow_long_backoff
        self.max_backoff_s = max_backoff_s
        self.groq_pool = groq_pool or get_key_pool("groq", self.settings)
        self.gemini_pool = gemini_pool or get_key_pool("gemini", self.settings)
        self.limiter = limiter or get_rate_limiter(self.settings)
        self._groq_clients: Dict[str, Any] = {}
        self._gemini_clients: Dict[str, Any] = {}

    def _get_groq_client(self, slot: str, api_key: str):
        if getattr(self, "_groq_client", None) is not None:
            return self._groq_client
        if slot not in self._groq_clients:
            from groq import Groq
            self._groq_clients[slot] = Groq(api_key=api_key, timeout=6.0, max_retries=0)
        return self._groq_clients[slot]

    @property
    def groq_client(self):
        if getattr(self, "_groq_client", None) is not None:
            return self._groq_client
        slot, key = self.groq_pool.next_available_key()
        if slot and key:
            return self._get_groq_client(slot, key)
        from groq import Groq
        return Groq(api_key=self.settings.groq_api_key, timeout=6.0, max_retries=0)

    def _get_gemini_client(self, slot: str, api_key: str):
        if getattr(self, "_gemini_client", None) is not None:
            return self._gemini_client
        if slot not in self._gemini_clients:
            from google import genai
            from google.genai import types
            timeout_ms = int(getattr(self.settings, "gemini_timeout_s", 3.0) * 1000)
            self._gemini_clients[slot] = genai.Client(
                api_key=api_key,
                http_options=types.HttpOptions(timeout=timeout_ms)
            )
        return self._gemini_clients[slot]

    @property
    def gemini_client(self):
        if getattr(self, "_gemini_client", None) is not None:
            return self._gemini_client
        slot, key = self.gemini_pool.next_available_key()
        if slot and key:
            return self._get_gemini_client(slot, key)
        if self.settings.gemini_api_key:
            from google import genai
            from google.genai import types
            timeout_ms = int(getattr(self.settings, "gemini_timeout_s", 3.0) * 1000)
            return genai.Client(
                api_key=self.settings.gemini_api_key,
                http_options=types.HttpOptions(timeout=timeout_ms)
            )
        return None

    def _call_groq(
        self,
        model: str,
        messages: List[Dict[str, str]],
        temperature: float = 0.3,
        max_tokens: int = 350,
        allow_long_backoff: Optional[bool] = None,
        max_backoff_s: Optional[float] = None,
        is_live: bool = True
    ) -> str:
        """Calls Groq with key rotation across key pool on 429."""
        long_backoff = self.allow_long_backoff if allow_long_backoff is None else allow_long_backoff
        max_sleep = self.max_backoff_s if max_backoff_s is None else max_backoff_s

        attempted_slots = set()
        rotations = 0
        last_error = None
        has_mock_client = getattr(self, "_groq_client", None) is not None
        est_tokens = max(1, sum(len(m.get("content", "")) for m in messages) // 4) + max_tokens

        while True:
            if has_mock_client:
                slot, api_key = "groq#1", "mock_key"
            else:
                slot, api_key = self.groq_pool.next_available_key()
                if not slot or slot in attempted_slots:
                    if last_error:
                        raise last_error
                    raise ValueError("No active Groq API keys available.")

            attempted_slots.add(slot)

            # Client-side rate-limit protection per provider/model/key
            if not has_mock_client:
                if is_live:
                    acquired = self.limiter.acquire_live("groq", model, slot, est_tokens, max_wait_s=1.0)
                    if not acquired:
                        next_slot, _ = self.groq_pool.next_available_key()
                        if next_slot and next_slot not in attempted_slots and self.limiter.can_acquire("groq", model, next_slot, est_tokens):
                            rotations += 1
                            continue
                        logger.warning("Groq rolling token budget exhausted for %s on all keys. Falling back immediately.", model)
                        raise Exception(f"Rate limit: client rolling token budget exhausted for {model}")
                else:
                    self.limiter.acquire_evaluator("groq", model, slot, est_tokens)

            client = self._get_groq_client(slot, api_key)

            t0 = time.perf_counter()
            try:
                try:
                    resp = client.chat.completions.create(
                        model=model,
                        messages=messages,
                        temperature=temperature,
                        max_tokens=max_tokens,
                        reasoning_format="hidden",
                    )
                except TypeError:
                    # Fallback if reasoning_format parameter is not accepted by older endpoints
                    resp = client.chat.completions.create(
                        model=model,
                        messages=messages,
                        temperature=temperature,
                        max_tokens=max_tokens,
                    )
                content = resp.choices[0].message.content or ""
                latency_ms = (time.perf_counter() - t0) * 1000
                u = getattr(resp, "usage", None)
                p_tok = getattr(u, "prompt_tokens", 0) or 0
                c_tok = getattr(u, "completion_tokens", 0) or 0
                tot_tok = getattr(u, "total_tokens", None)
                details = getattr(u, "completion_tokens_details", None)
                r_tok = getattr(details, "reasoning_tokens", 0) or 0
                p_tok = int(p_tok) if isinstance(p_tok, (int, float)) else 0
                c_tok = int(c_tok) if isinstance(c_tok, (int, float)) else 0
                r_tok = int(r_tok) if isinstance(r_tok, (int, float)) else 0
                tot_tok = int(tot_tok) if isinstance(tot_tok, (int, float)) else (p_tok + c_tok + r_tok)
                if not has_mock_client:
                    self.limiter.record_usage("groq", model, slot, max(0, tot_tok - est_tokens))
                log_call(
                    call_type="llm",
                    provider="groq",
                    model=model,
                    input_tokens=p_tok,
                    output_tokens=c_tok,
                    total_tokens=tot_tok,
                    reasoning_tokens=r_tok,
                    latency_ms=latency_ms,
                    status="success",
                    key_slot=slot,
                    rotation_count=rotations,
                    estimated=0
                )
                return content
            except Exception as e:
                latency_ms = (time.perf_counter() - t0) * 1000
                is_429 = "429" in str(e) or "rate_limit" in str(e).lower()
                last_error = e
                u = getattr(e, "usage", None)
                p_tok = getattr(u, "prompt_tokens", 0) or 0
                c_tok = getattr(u, "completion_tokens", 0) or 0
                if p_tok or c_tok:
                    in_tok, out_tok, is_est = p_tok, c_tok, 0
                else:
                    in_tok, out_tok, is_est = est_tokens, 0, 1
                log_call(
                    call_type="llm",
                    provider="groq",
                    model=model,
                    input_tokens=in_tok,
                    output_tokens=out_tok,
                    total_tokens=in_tok + out_tok,
                    latency_ms=latency_ms,
                    status="rate_limited" if is_429 else "error",
                    error_message=str(e),
                    key_slot=slot,
                    rotation_count=rotations,
                    estimated=is_est
                )
                if is_429:
                    wait_time = parse_retry_after(str(e))
                    self.groq_pool.mark_rate_limited(slot, retry_after_s=wait_time, error_message=str(e))

                    # Check if next key in pool is available
                    next_slot, _ = self.groq_pool.next_available_key()
                    if next_slot and next_slot not in attempted_slots:
                        logger.info("Groq 429 on %s. Rotating to %s for model %s", slot, next_slot, model)
                        rotations += 1
                        continue

                    # If no other key is ready:
                    if long_backoff:
                        logger.warning("Groq 429 in batch/test mode. Waiting %.1fs...", wait_time)
                        time.sleep(wait_time)
                        continue
                    elif wait_time <= max_sleep:
                        sleep_s = min(1.0, wait_time)
                        logger.warning("Groq 429 short backoff (%.2fs <= %.1fs). Retrying once...", sleep_s, max_sleep)
                        time.sleep(sleep_s)
                        continue
                    else:
                        logger.warning(
                            "Groq 429 on %s and no alternative key ready (wait %.1fs > %.1fs). Falling back immediately to next provider.",
                            slot, wait_time, max_sleep
                        )
                        raise
                raise

    def _call_gemini(
        self,
        model: str,
        prompt: str,
        allow_long_backoff: Optional[bool] = None,
        max_backoff_s: Optional[float] = None
    ) -> str:
        """Calls Google Gemini with key rotation across key pool on 429."""
        long_backoff = self.allow_long_backoff if allow_long_backoff is None else allow_long_backoff
        max_sleep = self.max_backoff_s if max_backoff_s is None else max_backoff_s

        attempted_slots = set()
        rotations = 0
        last_error = None
        has_mock_gemini = getattr(self, "_gemini_client", None) is not None

        while True:
            if has_mock_gemini:
                slot, api_key = "gemini#1", "mock_key"
            else:
                slot, api_key = self.gemini_pool.next_available_key()
                if not slot or slot in attempted_slots:
                    if last_error:
                        raise last_error
                    raise ValueError("No active Gemini API keys available.")

            attempted_slots.add(slot)
            client = self._get_gemini_client(slot, api_key)

            t0 = time.perf_counter()
            try:
                response = client.models.generate_content(
                    model=model,
                    contents=prompt
                )
                content = response.text or ""
                latency_ms = (time.perf_counter() - t0) * 1000
                p_tok = getattr(getattr(response, "usage_metadata", None), "prompt_token_count", 0) or 0
                c_tok = getattr(getattr(response, "usage_metadata", None), "candidates_token_count", 0) or 0
                log_call(
                    call_type="llm",
                    provider="gemini",
                    model=model,
                    input_tokens=p_tok,
                    output_tokens=c_tok,
                    latency_ms=latency_ms,
                    status="success",
                    key_slot=slot,
                    rotation_count=rotations
                )
                return content
            except Exception as e:
                latency_ms = (time.perf_counter() - t0) * 1000
                is_429 = "429" in str(e) or "RESOURCE_EXHAUSTED" in str(e)
                last_error = e
                log_call(
                    call_type="llm",
                    provider="gemini",
                    model=model,
                    latency_ms=latency_ms,
                    status="rate_limited" if is_429 else "error",
                    error_message=str(e),
                    key_slot=slot,
                    rotation_count=rotations
                )
                if is_429:
                    wait_time = parse_retry_after(str(e))
                    self.gemini_pool.mark_rate_limited(slot, retry_after_s=wait_time, error_message=str(e))

                    next_slot, _ = self.gemini_pool.next_available_key()
                    if next_slot and next_slot not in attempted_slots:
                        logger.info("Gemini 429 on %s. Rotating to %s for model %s", slot, next_slot, model)
                        rotations += 1
                        continue

                    if long_backoff:
                        logger.warning("Gemini 429 in batch/test mode. Waiting %.1fs...", wait_time)
                        time.sleep(wait_time)
                        continue
                    elif wait_time <= max_sleep:
                        sleep_s = min(1.0, wait_time)
                        logger.warning("Gemini 429 short backoff (%.2fs <= %.1fs). Retrying once...", sleep_s, max_sleep)
                        time.sleep(sleep_s)
                        continue
                    else:
                        logger.warning(
                            "Gemini 429 on %s and no alternative key ready (wait %.1fs > %.1fs). Raising for immediate provider fallback.",
                            slot, wait_time, max_sleep
                        )
                        raise
                raise

    def generate(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.3,
        max_tokens: int = 350,
        allow_long_backoff: Optional[bool] = None,
        max_backoff_s: Optional[float] = None,
        is_live: bool = True
    ) -> LLMResponse:
        """
        Executes non-streaming generation following the fallback chain:
        1. Primary Groq model (e.g. qwen/qwen3.8-27b)
        2. Fallback Groq model (e.g. openai/gpt-oss-20b)
        3. Fallback Gemini model (e.g. gemini-3.8-flash)
        """
        errors = []

        # 1. Primary Groq Model
        primary_model = self.settings.live_chat_model
        t0 = time.perf_counter()
        try:
            raw_reply = self._call_groq(
                primary_model,
                messages,
                temperature,
                max_tokens=max_tokens,
                allow_long_backoff=allow_long_backoff,
                max_backoff_s=max_backoff_s,
                is_live=is_live
            )
            clean_reply = strip_reasoning(raw_reply)
            if not clean_reply.strip():
                raise ValueError(f"Empty response from {primary_model}")
            latency = (time.perf_counter() - t0) * 1000
            logger.info("Answered by primary Groq model: %s (%.1f ms)", primary_model, latency)
            return LLMResponse(content=clean_reply, provider="Groq", model=primary_model, latency_ms=latency)
        except Exception as e:
            err_msg = f"Primary Groq model ({primary_model}) failed: {type(e).__name__} - {e}"
            logger.warning(err_msg)
            errors.append(err_msg)

        # 2. Secondary Groq Model
        fallback_groq_model = self.settings.fallback_chat_model
        t0 = time.perf_counter()
        try:
            logger.info("Falling back to secondary Groq model: %s", fallback_groq_model)
            raw_reply = self._call_groq(
                fallback_groq_model,
                messages,
                temperature,
                max_tokens=max_tokens,
                allow_long_backoff=allow_long_backoff,
                max_backoff_s=max_backoff_s,
                is_live=is_live
            )
            clean_reply = strip_reasoning(raw_reply)
            if not clean_reply.strip():
                raise ValueError(f"Empty response from {fallback_groq_model}")
            latency = (time.perf_counter() - t0) * 1000
            logger.info("Answered by fallback Groq model: %s (%.1f ms)", fallback_groq_model, latency)
            return LLMResponse(content=clean_reply, provider="Groq (Fallback)", model=fallback_groq_model, latency_ms=latency)
        except Exception as e:
            err_msg = f"Secondary Groq model ({fallback_groq_model}) failed: {type(e).__name__} - {e}"
            logger.warning(err_msg)
            errors.append(err_msg)

        # 3. Gemini Fallback
        gemini_model = self.settings.gemini_fallback_model
        t0 = time.perf_counter()
        try:
            logger.info("Falling back to Google Gemini model: %s", gemini_model)
            full_prompt = "\n".join([f"{m.get('role', 'user').capitalize()}: {m.get('content', '')}" for m in messages])
            raw_reply = self._call_gemini(
                gemini_model,
                full_prompt,
                allow_long_backoff=allow_long_backoff,
                max_backoff_s=max_backoff_s
            )
            clean_reply = strip_reasoning(raw_reply)
            latency = (time.perf_counter() - t0) * 1000
            logger.info("Answered by Google Gemini model: %s (%.1f ms)", gemini_model, latency)
            return LLMResponse(content=clean_reply, provider="Google Gemini", model=gemini_model, latency_ms=latency)
        except Exception as e:
            err_msg = f"Gemini fallback model ({gemini_model}) failed: {type(e).__name__} - {e}"
            logger.warning(err_msg)
            errors.append(err_msg)

        raise RuntimeError(f"All LLM providers in fallback chain failed: {'; '.join(errors)}")

    async def agenerate(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.3,
        max_tokens: int = 350,
        allow_long_backoff: Optional[bool] = None,
        max_backoff_s: Optional[float] = None,
        is_live: bool = True
    ) -> LLMResponse:
        """
        Asynchronously executes generation using asyncio.to_thread for synchronous SDK calls,
        ensuring any thread sleep never blocks the asyncio event loop.
        """
        return await asyncio.to_thread(
            self.generate,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            allow_long_backoff=allow_long_backoff,
            max_backoff_s=max_backoff_s,
            is_live=is_live
        )

    def generate_stream(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.3,
        max_tokens: int = 100
    ) -> Generator[str, None, None]:
        """
        Streams token chunks from primary Groq model with reasoning suppressed.
        Falls back to secondary Groq or Gemini if streaming encounters an error.
        """
        try:
            stream = self.groq_client.chat.completions.create(
                model=self.settings.live_chat_model,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
                stream=True,
                reasoning_format="hidden"
            )
            for chunk in stream:
                if chunk.choices and chunk.choices[0].delta and chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content
            return
        except Exception as e:
            logger.warning("Streaming from primary %s failed: %s. Trying fallback...", self.settings.live_chat_model, e)

        try:
            stream = self.groq_client.chat.completions.create(
                model=self.settings.fallback_chat_model,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
                stream=True,
                reasoning_format="hidden"
            )
            for chunk in stream:
                if chunk.choices and chunk.choices[0].delta and chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content
            return
        except Exception as e:
            logger.warning("Streaming from secondary %s failed: %s. Falling back to non-streaming.", self.settings.fallback_chat_model, e)

        # Fallback to non-streaming response if streaming fails
        resp = self.generate(messages, temperature=temperature)
        yield resp.content
