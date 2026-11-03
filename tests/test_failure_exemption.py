import pytest

def check_exchange_provider_failure(row_idx: int, call_logs_rows: list) -> bool:
    """
    V08 logic: A 'scoring unavailable' row passes ONLY if THAT exchange's own
    call_logs rows show a provider failure (429, timeout, 5xx) with [q_N] in error_message.
    A failure anywhere else in the session must NOT excuse it.
    """
    for call in call_logs_rows:
        call_id, call_type, call_status, err_msg = call
        err_str = (err_msg or "").lower()
        is_prov_fail = (
            call_status in ("rate_limited", "error")
            or "429" in err_str
            or "timeout" in err_str
            or any(f"50{c}" in err_str for c in range(5))
        )
        is_this_exchange = f"[q_{row_idx}]" in err_str or f"q_{row_idx}" in err_str
        if is_prov_fail and is_this_exchange:
            return True
    return False

def test_v08_negative_fixture_q1_failure_does_not_excuse_q2():
    """Negative fixture: Q1 had evaluator 429, Q2 unavailable with NO [q_2] failure -> MUST FAIL."""
    calls = [
        (1, "evaluator", "rate_limited", "[q_1] 429 Rate limit reached"),
        (2, "stt", "success", None),
        (3, "llm", "success", None)
    ]
    # Row Q2 has no [q_2] error in call_logs -> must not be excused
    assert check_exchange_provider_failure(row_idx=2, call_logs_rows=calls) is False

def test_v08_negative_fixture_untagged_evaluator_failure_does_not_excuse_q2():
    """Negative fixture: untagged evaluator failure elsewhere in session -> MUST FAIL."""
    calls = [
        (1, "evaluator", "error", "Generic evaluator error without question tag"),
    ]
    assert check_exchange_provider_failure(row_idx=2, call_logs_rows=calls) is False

def test_v08_positive_fixture_q2_failure_excuses_q2():
    """Positive fixture: Q2 has [q_2] 429 in error_message -> MUST PASS."""
    calls = [
        (1, "evaluator", "rate_limited", "[q_1] 429 Rate limit reached"),
        (2, "evaluator", "rate_limited", "[q_2] Rate limit 429: TPM exceeded"),
    ]
    assert check_exchange_provider_failure(row_idx=2, call_logs_rows=calls) is True
