import os
import glob
import yaml
import re
import pytest
from backend.interview.engine import InterviewEngine

ACK_PREFIX_PATTERN = re.compile(
    r'^(?:Got it|Understood|Noted|Okay|Alright|Thank you|Thanks|I see|Mm-hm|Acknowledged|Sure|Fair point|Great|Good|Clear|Right|Theek hai)[,\.\s!\?-]+',
    re.IGNORECASE
)

def test_question_banks_have_no_ack_phrase_prefix():
    """V14: Asserts that no question in any bank file starts with an acknowledgement phrase."""
    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    bank_files = glob.glob(os.path.join(repo_root, "data", "questions", "*.yaml"))
    assert len(bank_files) > 0, "No question bank files found"

    for file_path in bank_files:
        with open(file_path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f)
        levels = data.get("levels", {})
        for lvl_name, lvl_data in levels.items():
            if not isinstance(lvl_data, dict):
                continue
            warmup = lvl_data.get("warm_up", "")
            if warmup:
                assert not ACK_PREFIX_PATTERN.match(warmup), (
                    f"Warmup in {os.path.basename(file_path)} [{lvl_name}] starts with ack: '{warmup}'"
                )
            for q in lvl_data.get("main_questions", []):
                assert not ACK_PREFIX_PATTERN.match(q), (
                    f"Question in {os.path.basename(file_path)} [{lvl_name}] starts with ack: '{q}'"
                )

def test_engine_bridge_builder_has_no_ack_prefix():
    """V14: Asserts that the engine never prepends an ack phrase when advancing to questions."""
    engine = InterviewEngine(session_id="test_ack_duplication", role="Customer Support", level="1-3 years")
    # Mock LLM generation for offline socket isolation
    engine.llm_client.generate_stream = lambda *a, **kw: iter(["How did you prioritize the incident with the team?"])
    engine.llm_client.generate = lambda *a, **kw: type("Resp", (), {"content": "How did you prioritize the incident with the team?"})()
    
    # Mock evaluator methods to prevent background thread network calls
    mock_eval_res = type("EvalResult", (), {
        "scores": type("S", (), {"relevance": 4.0, "depth_and_evidence": 4.0, "structure_and_clarity": 4.0, "professionalism": 4.0})(),
        "evidence": {},
        "ideal_points_covered": [],
        "ideal_points_missed": [],
        "latency_s": 0.1,
        "model_used": "mock",
        "had_fallback": False,
        "had_429_retry": False
    })()
    engine.evaluator.evaluate_answer = lambda *a, **kw: mock_eval_res
    engine.evaluator.evaluate_turn = lambda *a, **kw: mock_eval_res

    # 1. Warm-up
    wu = engine.start_interview()
    assert not ACK_PREFIX_PATTERN.match(wu), f"Warm-up starts with ack: '{wu}'"

    # 2. Transition from warm-up to Q1
    q1_spoken, _ = engine.process_candidate_turn("I have three years of experience in enterprise support.")
    assert not ACK_PREFIX_PATTERN.match(q1_spoken), f"Q1 starts with ack: '{q1_spoken}'"

    # 3. Transition to follow-up (cross-question)
    cross_spoken, _ = engine.process_candidate_turn("I prioritize P0 outages and notify on-call engineering.")
    assert not ACK_PREFIX_PATTERN.match(cross_spoken), f"Cross-question starts with ack: '{cross_spoken}'"

    # 4. Transition from cross-question to Q2
    q2_spoken, _ = engine.process_candidate_turn("I review error logs and telemetry in Grafana.")
    assert not ACK_PREFIX_PATTERN.match(q2_spoken), f"Q2 starts with ack: '{q2_spoken}'"
