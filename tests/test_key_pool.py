import time
import logging
import threading
from backend.llm.key_pool import (
    KeyPool,
    KeySlot,
    extract_org_id,
    hash_org_id,
    is_daily_limit_message
)

def test_rotation_order():
    """Verifies that next_available_key rotates across available keys in round-robin order."""
    slots = [
        KeySlot("groq#1", "key_alpha"),
        KeySlot("groq#2", "key_beta"),
        KeySlot("groq#3", "key_gamma"),
    ]
    pool = KeyPool(provider="groq", slots=slots)

    # 1. Round robin sequence
    slot, key = pool.next_available_key()
    assert slot == "groq#1" and key == "key_alpha"

    slot, key = pool.next_available_key()
    assert slot == "groq#2" and key == "key_beta"

    slot, key = pool.next_available_key()
    assert slot == "groq#3" and key == "key_gamma"

    # 2. Wraps around
    slot, key = pool.next_available_key()
    assert slot == "groq#1" and key == "key_alpha"

def test_cooldown_expiry_and_skipping():
    """Verifies that cooling keys are skipped, and become available once clock advances."""
    current_time = 1000.0
    def mock_clock():
        return current_time

    slots = [
        KeySlot("groq#1", "key_alpha"),
        KeySlot("groq#2", "key_beta"),
    ]
    pool = KeyPool(provider="groq", slots=slots, clock=mock_clock)

    # Cool down groq#1 for 30s
    pool.mark_rate_limited("groq#1", retry_after_s=30.0, scope="per_minute")
    assert pool.is_cooling("groq#1") is True
    assert pool.is_cooling("groq#2") is False

    # Calling next_available_key skips groq#1 and returns groq#2
    slot, key = pool.next_available_key()
    assert slot == "groq#2" and key == "key_beta"

    slot, key = pool.next_available_key()
    assert slot == "groq#2" and key == "key_beta"

    # Advance clock past cooldown
    current_time = 1035.0
    assert pool.is_cooling("groq#1") is False

    # groq#1 is now available again
    slot, key = pool.next_available_key()
    assert slot in ("groq#1", "groq#2")

def test_daily_vs_per_minute_cooldown():
    """Verifies that daily limits (TPD/RPD) cool down until retry_after or UTC midnight, while per-minute limits are capped at 60s."""
    current_time = 1700000000.0  # Unix timestamp
    def mock_clock():
        return current_time

    slots = [
        KeySlot("groq#1", "key_alpha"),
        KeySlot("groq#2", "key_beta"),
        KeySlot("groq#3", "key_gamma"),
    ]
    pool = KeyPool(provider="groq", slots=slots, clock=mock_clock)

    # 1. Per-minute limit with 120s requested -> capped at 60s
    pool.mark_rate_limited("groq#1", retry_after_s=120.0, scope="per_minute")
    target_1 = next(s for s in pool.slots if s.slot_id == "groq#1")
    assert target_1.cooldown_until == current_time + 60.0
    assert target_1.cooldown_reason == "per_minute_limit"

    # 2. Daily limit (TPD) with explicit retry_after_s=326.0s -> uses 326.0s
    daily_error = (
        "Rate limit reached for model `qwen/qwen3.8-27b` in organization `org_test1` "
        "on tokens per day (TPD): Limit 200000, Used 199817. Please try again in 5m26s."
    )
    pool.mark_rate_limited("groq#2", retry_after_s=326.0, error_message=daily_error)
    target_2 = next(s for s in pool.slots if s.slot_id == "groq#2")
    assert target_2.cooldown_until == current_time + 326.0
    assert target_2.cooldown_reason == "daily_limit"

    # 3. Daily limit without explicit retry_after -> cools until next UTC midnight
    pool.mark_rate_limited("groq#3", scope="daily")
    target_3 = next(s for s in pool.slots if s.slot_id == "groq#3")
    assert target_3.cooldown_until > current_time + 3600.0  # At least until midnight
    assert target_3.cooldown_reason == "daily_limit"

def test_same_org_detection_and_warning(caplog):
    """Verifies that two Groq keys with the same organization ID trigger the required warning and register shared org."""
    slots = [
        KeySlot("groq#1", "key_alpha"),
        KeySlot("groq#2", "key_beta"),
    ]
    pool = KeyPool(provider="groq", slots=slots)

    err1 = "Rate limit reached in organization `org_shared_12345` on tokens per day (TPD)"
    err2 = "Rate limit reached in organization `org_shared_12345` on tokens per day (TPD)"

    with caplog.at_level(logging.WARNING):
        pool.mark_rate_limited("groq#1", retry_after_s=10.0, error_message=err1)
        assert len(pool.shared_org_slots) == 0  # Only one key recorded so far

        pool.mark_rate_limited("groq#2", retry_after_s=10.0, error_message=err2)
        assert pool.shared_org_slots == {"groq#1", "groq#2"}

    # Assert exact warning logged
    expected_warning = "keys groq#1 and groq#2 share one organization limit; rotation will not add daily capacity"
    assert expected_warning in caplog.text

    # Verify health status exposes shared slots without secrets
    health = pool.get_health_status()
    assert health["has_shared_org"] is True
    assert health["shared_slots"] == ["groq#1", "groq#2"]

def test_thread_safety_20_threads():
    """Verifies concurrent access and rotations across 20 simultaneous threads without race condition or deadlocks."""
    slots = [KeySlot(f"groq#{i}", f"key_{i}") for i in range(1, 6)]
    pool = KeyPool(provider="groq", slots=slots)

    acquired_slots = []
    lock = threading.Lock()

    def worker():
        for _ in range(50):
            slot, key = pool.next_available_key()
            if slot:
                with lock:
                    acquired_slots.append(slot)
            # Randomly mark rate limited occasionally
            if slot == "groq#3":
                pool.mark_rate_limited("groq#3", retry_after_s=0.01)

    threads = [threading.Thread(target=worker) for _ in range(20)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    # All 20 threads completed successfully
    assert len(acquired_slots) > 500

def test_no_key_text_ever_in_logs(caplog):
    """Verifies that no key string or secret pattern ever appears in log messages."""
    fake_secret_key = "gsk_" + "super_secret_test_key_xyz9876543210"
    fake_second_key = "gsk_" + "second_secret_key_abcdef123456"
    slots = [
        KeySlot("groq#1", fake_secret_key),
        KeySlot("groq#2", fake_second_key)
    ]
    pool = KeyPool(provider="groq", slots=slots)

    with caplog.at_level(logging.DEBUG):
        pool.mark_rate_limited("groq#1", retry_after_s=5.0, error_message="organization org_sec123 TPD limit")
        pool.mark_rate_limited("groq#2", retry_after_s=5.0, error_message="organization org_sec123 TPD limit")
        pool.mark_failed("groq#1")
        pool.next_available_key()
        pool.get_health_status()

    # Assert fake secret key is completely absent from all emitted logs
    assert fake_secret_key not in caplog.text
    assert fake_second_key not in caplog.text
