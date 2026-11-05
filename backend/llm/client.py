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
        is_live: bool = True,
        call_type: str = "llm",
        session_id: Optional[str] = None
    ) -> str:
        """Calls Groq with key rotation across key pool on 429 and quota enforcement."""
        # 1. Skip immediately without sleeping if daily budget is exhausted
        if self.limiter.is_daily_budget_exhausted(model):
            logger.warning("Daily budget exhausted for Groq model %s. Skipping immediately.", model)
            raise Exception(f"Rate limit: client daily budget exhausted for {model}")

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

            # Determine request params for reasoning vs standard models
            extra_kwargs = {}
            if "gpt-oss" in model.lower():
                extra_kwargs["reasoning_format"] = "parsed"
                extra_kwargs["reasoning_effort"] = "low"
                call_max_tokens = max(150, max_tokens + 50)
            else:
                extra_kwargs["reasoning_format"] = "hidden"
                call_max_tokens = max_tokens

            t0 = time.perf_counter()
            try:
                try:
                    resp = client.chat.completions.create(
                        model=model,
                        messages=messages,
                        temperature=temperature,
                        max_tokens=call_max_tokens,
                        **extra_kwargs
                    )
                except Exception as call_err:
                    if any(k in str(call_err).lower() for k in ["reasoning", "unexpected", "parameter", "extra"]) or isinstance(call_err, TypeError):
                        resp = client.chat.completions.create(
                            model=model,
                            messages=messages,
                            temperature=temperature,
                            max_tokens=call_max_tokens,
                        )
                    else:
                        raise call_err

                content = resp.choices[0].message.content or ""
                clean_content = strip_reasoning(content).strip()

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

                if not clean_content:
                    if not has_mock_client:
                        self.limiter.record_usage("groq", model, slot, max(0, tot_tok - est_tokens))
                    log_call(
                        call_type=call_type,
                        provider="groq",
                        model=model,
                        input_tokens=p_tok,
                        output_tokens=c_tok,
                        total_tokens=tot_tok,
                        reasoning_tokens=r_tok,
                        latency_ms=latency_ms,
                        status="error",
                        error_message="empty content",
                        key_slot=slot,
                        rotation_count=rotations,
                        estimated=0,
                        session_id=session_id
                    )
                    raise ValueError("empty content")

                if not has_mock_client:
                    self.limiter.record_usage("groq", model, slot, max(0, tot_tok - est_tokens))
                log_call(
                    call_type=call_type,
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
                    estimated=0,
                    session_id=session_id
                )
                return clean_content
            except Exception as e:
                if "empty content" in str(e):
                    raise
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
                    call_type=call_type,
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
                    estimated=is_est,
                    session_id=session_id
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
        max_backoff_s: Optional[float] = None,
        call_type: str = "llm",
        session_id: Optional[str] = None
    ) -> str:
        """Calls Google Gemini with key rotation across key pool on 429 and quota enforcement."""
        if self.limiter.is_daily_budget_exhausted(model):
            logger.warning("Daily budget exhausted for Gemini model %s. Skipping immediately.", model)
            raise Exception(f"Rate limit: client daily budget exhausted for {model}")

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
                clean_content = strip_reasoning(content).strip()
                latency_ms = (time.perf_counter() - t0) * 1000
                p_tok = getattr(getattr(response, "usage_metadata", None), "prompt_token_count", 0) or 0
                c_tok = getattr(getattr(response, "usage_metadata", None), "candidates_token_count", 0) or 0

                if not clean_content:
                    log_call(
                        call_type=call_type,
                        provider="gemini",
                        model=model,
                        input_tokens=p_tok,
                        output_tokens=c_tok,
                        latency_ms=latency_ms,
                        status="error",
                        error_message="empty content",
                        key_slot=slot,
                        rotation_count=rotations,
                        session_id=session_id
                    )
                    raise ValueError("empty content")

                log_call(
                    call_type=call_type,
                    provider="gemini",
                    model=model,
                    input_tokens=p_tok,
                    output_tokens=c_tok,
                    latency_ms=latency_ms,
                    status="success",
                    key_slot=slot,
                    rotation_count=rotations,
                    session_id=session_id
                )
                return clean_content
            except Exception as e:
                if "empty content" in str(e):
                    raise
                latency_ms = (time.perf_counter() - t0) * 1000
                is_429 = "429" in str(e) or "RESOURCE_EXHAUSTED" in str(e)
                last_error = e
                log_call(
                    call_type=call_type,
                    provider="gemini",
                    model=model,
                    latency_ms=latency_ms,
                    status="rate_limited" if is_429 else "error",
                    error_message=str(e),
                    key_slot=slot,
                    rotation_count=rotations,
                    session_id=session_id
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
        is_live: bool = True,
        call_type: Optional[str] = None,
        session_id: Optional[str] = None
    ) -> LLMResponse:
        """
        Executes non-streaming generation following the configured routing chain:
        - If call_type is provided and in settings.routing: follows routing list for that call_type.
        - Otherwise follows default chain: live_chat_model -> fallback_chat_model -> gemini_fallback_model.
        """
        routes = []
        if call_type and hasattr(self.settings, "routing") and isinstance(self.settings.routing, dict):
            routes = self.settings.routing.get(call_type, [])

        if not routes:
            routes = [
                {"provider": "groq", "model": self.settings.live_chat_model},
                {"provider": "groq", "model": self.settings.fallback_chat_model},
                {"provider": "gemini", "model": self.settings.gemini_fallback_model},
            ]

        errors = []
        for idx, route in enumerate(routes):
            provider = (route.get("provider") or "groq").lower().strip()
            model = (route.get("model") or "").strip()
            if not model:
                continue

            # 1. Skip immediately without sleeping if daily budget is exhausted
            if self.limiter.is_daily_budget_exhausted(model):
                logger.warning("Daily budget exhausted for %s (%s). Skipping immediately in fallback chain.", model, call_type or "default")
                errors.append(f"{model}: daily budget exhausted")
                continue

            # 2. Live path: check rolling headroom; if wait > 1.0s on all keys, skip without sleep
            t0 = time.perf_counter()
            try:
                if provider == "groq":
                    logger.info("Attempting route (%s, #%d): %s on Groq", call_type or "default", idx, model)
                    raw_reply = self._call_groq(
                        model=model,
                        messages=messages,
                        temperature=temperature,
                        max_tokens=max_tokens,
                        allow_long_backoff=allow_long_backoff,
                        max_backoff_s=max_backoff_s,
                        is_live=is_live,
                        call_type=call_type or "llm",
                        session_id=session_id
                    )
                    clean_reply = strip_reasoning(raw_reply)
                    if not clean_reply.strip():
                        raise ValueError(f"Empty response from {model}")
                    latency = (time.perf_counter() - t0) * 1000
                    provider_name = "Groq (Fallback)" if idx > 0 else "Groq"
                    logger.info("Answered by Groq model: %s (%.1f ms)", model, latency)
                    return LLMResponse(content=clean_reply, provider=provider_name, model=model, latency_ms=latency)

                elif provider == "gemini":
                    logger.info("Attempting route (%s, #%d): %s on Gemini", call_type or "default", idx, model)
                    full_prompt = "\n".join([f"{m.get('role', 'user').capitalize()}: {m.get('content', '')}" for m in messages])
                    raw_reply = self._call_gemini(
                        model=model,
                        prompt=full_prompt,
                        allow_long_backoff=allow_long_backoff,
                        max_backoff_s=max_backoff_s,
                        call_type=call_type or "llm",
                        session_id=session_id
                    )
                    clean_reply = strip_reasoning(raw_reply)
                    if not clean_reply.strip():
                        raise ValueError(f"Empty response from {model}")
                    latency = (time.perf_counter() - t0) * 1000
                    logger.info("Answered by Gemini model: %s (%.1f ms)", model, latency)
                    return LLMResponse(content=clean_reply, provider="Google Gemini", model=model, latency_ms=latency)

            except Exception as e:
                err_msg = f"Model {model} ({provider}) failed: {type(e).__name__} - {e}"
                logger.warning(err_msg)
                errors.append(err_msg)
                continue

        raise RuntimeError(f"All LLM providers in fallback chain failed for '{call_type or 'default'}': {'; '.join(errors)}")

    async def agenerate(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.3,
        max_tokens: int = 350,
        allow_long_backoff: Optional[bool] = None,
        max_backoff_s: Optional[float] = None,
        is_live: bool = True,
        call_type: str = "cross_question",
        session_id: Optional[str] = None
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
            is_live=is_live,
            call_type=call_type,
            session_id=session_id
        )

    def generate_stream(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.3,
        max_tokens: int = 100,
        call_type: Optional[str] = None
    ) -> Generator[str, None, None]:
        """
        Streams token chunks following the routing chain for call_type.
        Suppresses reasoning tokens or uses parsed reasoning format for gpt-oss models.
        Skips models whose daily budget is exhausted.
        Falls back to subsequent models in chain if streaming fails.
        """
        routes = []
        if call_type and hasattr(self.settings, "routing") and isinstance(self.settings.routing, dict):
            routes = self.settings.routing.get(call_type, [])

        if not routes:
            routes = [
                {"provider": "groq", "model": self.settings.live_chat_model},
                {"provider": "groq", "model": self.settings.fallback_chat_model},
            ]

        for route in routes:
            provider = (route.get("provider") or "groq").lower().strip()
            model = (route.get("model") or "").strip()
            if not model:
                continue

            if self.limiter.is_daily_budget_exhausted(model):
                logger.warning("Daily budget exhausted for %s in stream. Skipping.", model)
                continue

            if provider == "groq":
                try:
                    slot, api_key = self.groq_pool.next_available_key()
                    client = self._get_groq_client(slot, api_key) if slot else self.groq_client

                    extra_kwargs = {}
                    if "gpt-oss" in model.lower():
                        extra_kwargs["reasoning_format"] = "parsed"
                        extra_kwargs["reasoning_effort"] = "low"
                        stream_max_tokens = max(150, max_tokens + 50)
                    else:
                        extra_kwargs["reasoning_format"] = "hidden"
                        stream_max_tokens = max_tokens

                    try:
                        stream = client.chat.completions.create(
                            model=model,
                            messages=messages,
                            temperature=temperature,
                            max_tokens=stream_max_tokens,
                            stream=True,
                            **extra_kwargs
                        )
                    except Exception as stream_err:
                        if any(k in str(stream_err).lower() for k in ["reasoning", "unexpected"]):
                            stream = client.chat.completions.create(
                                model=model,
                                messages=messages,
                                temperature=temperature,
                                max_tokens=stream_max_tokens,
                                stream=True
                            )
                        else:
                            raise stream_err

                    yielded_any = False
                    for chunk in stream:
                        if chunk.choices and chunk.choices[0].delta and chunk.choices[0].delta.content:
                            yielded_any = True
                            yield chunk.choices[0].delta.content
                    if yielded_any:
                        return
                except Exception as e:
                    logger.warning("Streaming from %s failed: %s. Trying next route...", model, e)
                    continue

        # Fallback to non-streaming response if all streaming attempts fail
        logger.warning("All streaming routes failed for %s. Falling back to non-streaming.", call_type)
        resp = self.generate(messages, temperature=temperature, max_tokens=max_tokens, call_type=call_type)
        yield resp.content
