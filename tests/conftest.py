"""
tests/conftest.py
Global pytest fixtures and state guards for ai-interviewer.
"""

import os
import pytest
from dotenv import load_dotenv
from backend.llm.key_pool import reset_global_pools, _GLOBAL_POOLS
from backend.llm.rate_limiter import reset_rate_limiter
from backend.session_tracker import reset_session_tracker

# Preload baseline .env at pytest startup so load_settings() calls do not pollute per-test environment diffs
base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
default_env = os.path.join(base_dir, ".env")
if os.path.exists(default_env):
    load_dotenv(default_env, override=False)

@pytest.fixture(autouse=True)
def guard_global_state(request):
    """
    Asserts that tests leave global state clean and unpolluted.
    Checks:
      1. os.environ (excluding internal pytest variables) is restored.
      2. _GLOBAL_POOLS does not leak test/mock pools.
    """
    initial_env = {k: v for k, v in os.environ.items() if not k.startswith("PYTEST_") and not k.startswith("KMP_") and not k.startswith("OMP_")}
    reset_rate_limiter()
    reset_session_tracker()
    reset_global_pools()
    reset_session_tracker()

    yield

    # 1. Environment variable isolation check (excluding PYTEST_* variables set by pytest runner)
    current_env = {k: v for k, v in os.environ.items() if not k.startswith("PYTEST_") and not k.startswith("KMP_") and not k.startswith("OMP_")}
    env_diff = {k: current_env[k] for k in current_env if current_env.get(k) != initial_env.get(k)}
    env_diff.update({k: None for k in initial_env if k not in current_env})
    if env_diff:
        for k in list(os.environ.keys()):
            if not k.startswith("PYTEST_") and not k.startswith("KMP_") and not k.startswith("OMP_") and k not in initial_env:
                del os.environ[k]
        for k, v in initial_env.items():
            os.environ[k] = v
        pytest.fail(f"Test '{request.node.nodeid}' left os.environ modified: {env_diff}")

    # 2. Key pool isolation check: detect any mock key injection left in global registry
    leaked_mock = False
    leaked_details = []
    for p_name, pool in list(_GLOBAL_POOLS.items()):
        for slot in getattr(pool, "slots", []):
            if slot.api_key.startswith("secret_"):
                leaked_mock = True
                leaked_details.append(f"{p_name}:{slot.slot_id}")

    # Always reset global pools on teardown to guarantee complete test isolation
    reset_global_pools()
    reset_rate_limiter()
    reset_session_tracker()

    if leaked_mock:
        pytest.fail(f"Test '{request.node.nodeid}' leaked mock/test pools into global state: {leaked_details}")
