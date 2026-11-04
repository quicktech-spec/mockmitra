import time
import re
import logging
from datetime import datetime, timezone, timedelta
from typing import Optional, Dict, Any, List
from sqlalchemy import func

logger = logging.getLogger(__name__)

# Redaction patterns for API keys and secrets
URL_KEY_PARAM_PATTERN = re.compile(
    r"([?&](?:[a-zA-Z0-9_\-]*?(?:key|token|secret|auth|bearer|password|credential))=)[a-zA-Z0-9_\-\._~]{8,}",
    re.IGNORECASE
)

SECRET_PATTERNS = [
    re.compile(r"gsk_[a-zA-Z0-9_\-]{16,}", re.IGNORECASE),
    re.compile(r"AIza[0-9A-Za-z_\-]{20,}", re.IGNORECASE),
    re.compile(r"Bearer\s+[a-zA-Z0-9_\-\._~]{16,}", re.IGNORECASE),
    re.compile(r"sk-[a-zA-Z0-9_\-]{16,}", re.IGNORECASE),
    re.compile(r"(?i)(?:[a-zA-Z0-9_\-]*?(?:api_key|apikey|bearer|secret|token|auth|groq_key|gemini_key))\s*[:=]\s*['\"]?[a-zA-Z0-9_\-\._~]{8,}['\"]?"),
]

def sanitize_text(text: Optional[str]) -> Optional[str]:
    """Redacts API keys and secrets from string before database logging."""
    if not text:
        return text
    clean = str(text)
    clean = URL_KEY_PARAM_PATTERN.sub(r"\g<1>[REDACTED_SECRET]", clean)
    for pattern in SECRET_PATTERNS:
        clean = pattern.sub("[REDACTED_SECRET]", clean)
    return clean

# Pricing Matrix per 1,000 units (Tokens, Audio Seconds, or TTS Chars)
# Source standard public rate estimates
PRICING_RATES = {
    # Groq LLMs (per 1k tokens)
    "qwen/qwen3.8-27b": {"input": 0.00020, "output": 0.00060},
    "openai/gpt-oss-120b": {"input": 0.00040, "output": 0.00120},
    "openai/gpt-oss-20b": {"input": 0.00010, "output": 0.00030},
    # Gemini (per 1k tokens)
    "gemini-3.5-flash-lite": {"input": 0.000075, "output": 0.00030},
    "gemini-2.5-flash": {"input": 0.000075, "output": 0.00030},
    "gemini-1.5-flash": {"input": 0.000075, "output": 0.00030},
    # Groq Whisper STT (per second of audio processed)
    "whisper-large-v3-turbo": {"per_unit": 0.000067}, # ~$0.004 / min
    "whisper-large-v3": {"per_unit": 0.000067},
    "distil-whisper": {"per_unit": 0.000033},
    # Edge-TTS (Free service / Azure-equivalent per 1k chars)
    "edge_tts": {"per_unit": 0.000016},
}

def calculate_estimated_cost(
    call_type: str,
    provider: str,
    model: str,
    input_tokens: int = 0,
    output_tokens: int = 0
) -> float:
    """Calculates estimated cost in USD based on model pricing matrix."""
    model_lower = model.lower()
    rates = PRICING_RATES.get(model_lower)

    if not rates:
        # Fallback to general provider rates
        if "qwen" in model_lower:
            rates = PRICING_RATES["qwen/qwen3.8-27b"]
        elif "120b" in model_lower:
            rates = PRICING_RATES["openai/gpt-oss-120b"]
        elif "gemini" in model_lower:
            rates = PRICING_RATES["gemini-2.5-flash"]
        elif "whisper" in model_lower or call_type == "stt":
            rates = PRICING_RATES["whisper-large-v3-turbo"]
        elif call_type == "tts":
            rates = PRICING_RATES["edge_tts"]
        else:
            rates = {"input": 0.00020, "output": 0.00060}

    if "input" in rates and "output" in rates:
        cost = (input_tokens / 1000.0 * rates["input"]) + (output_tokens / 1000.0 * rates["output"])
    elif "per_unit" in rates:
        # For STT: input_tokens represents audio duration in seconds
        # For TTS: output_tokens represents characters synthesized
        units = input_tokens if call_type == "stt" else (output_tokens / 1000.0)
        cost = units * rates["per_unit"]
    else:
        cost = 0.0

    return round(cost, 7)

def log_call(
    call_type: str,
    provider: str,
    model: str,
    input_tokens: int = 0,
    output_tokens: int = 0,
    latency_ms: float = 0.0,
    status: str = "success",
    error_message: Optional[str] = None,
    session_id: Optional[str] = None,
    organization_id: str = "default_org",
    user_id: str = "default_user",
    estimated_cost_usd: Optional[float] = None,
    key_slot: Optional[str] = None,
    rotation_count: int = 0,
    total_tokens: Optional[int] = None,
    reasoning_tokens: int = 0,
    estimated: int = 0
) -> int:
    """
    Persists call telemetry (tokens, latency, cost, status).
    Guarantees secrets and raw candidate text are NEVER logged.
    """
    from backend.db.database import SessionLocal
    from backend.db.models import CallLog

    input_tokens = int(input_tokens) if isinstance(input_tokens, (int, float)) else 0
    output_tokens = int(output_tokens) if isinstance(output_tokens, (int, float)) else 0
    reasoning_tokens = int(reasoning_tokens) if isinstance(reasoning_tokens, (int, float)) else 0

    if total_tokens is None or not isinstance(total_tokens, (int, float)):
        total_tokens = input_tokens + output_tokens
    else:
        total_tokens = int(total_tokens)
    if estimated_cost_usd is None:
        estimated_cost_usd = calculate_estimated_cost(
            call_type=call_type,
            provider=provider,
            model=model,
            input_tokens=input_tokens,
            output_tokens=output_tokens
        )

    clean_error = sanitize_text(error_message) if error_message else None

    db = SessionLocal()
    try:
        log_entry = CallLog(
            organization_id=organization_id,
            user_id=user_id,
            session_id=session_id,
            call_type=call_type,
            provider=provider,
            model=model,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            total_tokens=total_tokens,
            latency_ms=round(latency_ms, 2),
            estimated_cost_usd=estimated_cost_usd,
            status=status,
            error_message=clean_error,
            key_slot=key_slot,
            rotation_count=rotation_count,
            estimated=int(estimated)
        )
        db.add(log_entry)
        db.commit()
        db.refresh(log_entry)
        return log_entry.id
    except Exception as e:
        db.rollback()
        logger.warning("Failed to record call log: %s", e)
        return -1
    finally:
        db.close()

_TODAY_COST_CACHE: Dict[str, tuple] = {}

def get_today_cost(organization_id: Optional[str] = None) -> float:
    """Calculates total estimated cost for the current day (UTC). Cached for 2.0s under concurrency."""
    now_ts = time.time()
    cache_key = organization_id or "__all__"
    cached = _TODAY_COST_CACHE.get(cache_key)
    if cached and (now_ts - cached[1]) < 2.0:
        return cached[0]

    from backend.db.database import SessionLocal
    from backend.db.models import CallLog

    today_start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    db = SessionLocal()
    try:
        query = db.query(func.sum(CallLog.estimated_cost_usd)).filter(CallLog.created_at >= today_start)
        if organization_id:
            query = query.filter(CallLog.organization_id == organization_id)
        result = query.scalar()
        cost_val = float(result) if result else 0.0
        _TODAY_COST_CACHE[cache_key] = (cost_val, now_ts)
        return cost_val
    finally:
        db.close()

def get_usage_summary(
    organization_id: Optional[str] = None,
    days: int = 30
) -> List[Dict[str, Any]]:
    """Generates grouped usage report data across providers and models."""
    from backend.db.database import SessionLocal
    from backend.db.models import CallLog

    since = datetime.now(timezone.utc) - timedelta(days=days)
    db = SessionLocal()
    try:
        query = db.query(
            CallLog.provider,
            CallLog.model,
            CallLog.call_type,
            func.count(CallLog.id).label("total_calls"),
            func.sum(CallLog.input_tokens).label("total_input_tokens"),
            func.sum(CallLog.output_tokens).label("total_output_tokens"),
            func.sum(CallLog.total_tokens).label("total_tokens"),
            func.avg(CallLog.latency_ms).label("avg_latency_ms"),
            func.sum(CallLog.estimated_cost_usd).label("total_cost_usd")
        ).filter(CallLog.created_at >= since)

        if organization_id:
            query = query.filter(CallLog.organization_id == organization_id)

        rows = query.group_by(CallLog.provider, CallLog.model, CallLog.call_type).all()

        return [
            {
                "provider": r[0],
                "model": r[1],
                "call_type": r[2],
                "total_calls": r[3] or 0,
                "total_input_tokens": r[4] or 0,
                "total_output_tokens": r[5] or 0,
                "total_tokens": r[6] or 0,
                "avg_latency_ms": round(float(r[7] or 0.0), 2),
                "total_cost_usd": round(float(r[8] or 0.0), 6)
            }
            for r in rows
        ]
    finally:
        db.close()
