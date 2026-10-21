import pytest
from backend.config import load_settings
from backend.interview.decision_engine import DecisionEngine

@pytest.fixture
def engine():
    settings = load_settings()
    # Explicitly ensure standard thresholds for test determinism
    settings.t_low = 50.0
    settings.t_high = 72.0
    settings.weights = {
        "relevance": 0.30,
        "depth_and_evidence": 0.30,
        "structure_and_clarity": 0.20,
        "professionalism": 0.20
    }
    return DecisionEngine(settings=settings)

def test_formula_minimum_and_maximum(engine):
    # Minimum possible: all 1.0 -> weighted_avg = 1.0 -> ((1.0 - 1.0)/4.0)*10 = 0.0
    scores_min = {
        "relevance": 1.0,
        "depth_and_evidence": 1.0,
        "structure_and_clarity": 1.0,
        "professionalism": 1.0
    }
    s10, s100 = engine.compute_score(scores_min)
    assert s10 == 0.0
    assert s100 == 0.0

    # Maximum possible: all 5.0 -> weighted_avg = 5.0 -> ((5.0 - 1.0)/4.0)*10 = 10.0
    scores_max = {
        "relevance": 5.0,
        "depth_and_evidence": 5.0,
        "structure_and_clarity": 5.0,
        "professionalism": 5.0
    }
    s10, s100 = engine.compute_score(scores_max)
    assert s10 == 10.0
    assert s100 == 100.0

def test_formula_weighted_midpoint(engine):
    # Midpoint: all 3.0 -> weighted_avg = 3.0 -> ((3.0 - 1.0)/4.0)*10 = 5.0 (50.0 on 100 scale)
    scores_mid = {
        "relevance": 3.0,
        "depth_and_evidence": 3.0,
        "structure_and_clarity": 3.0,
        "professionalism": 3.0
    }
    s10, s100 = engine.compute_score(scores_mid)
    assert s10 == 5.0
    assert s100 == 50.0

def test_float_boundary_t_low(engine):
    # T_low is 50.0
    # Exact boundary 50.00 should classify as LOW (<= 50.0)
    scores_boundary = {"relevance": 3.0, "depth_and_evidence": 3.0, "structure_and_clarity": 3.0, "professionalism": 3.0}
    dec = engine.decide(dimension_scores=scores_boundary, current_difficulty=2, current_followup_count=0)
    assert dec.score_100 == 50.00
    assert dec.band == "LOW"
    assert dec.current_difficulty == 1 # 2 -> 1
    assert dec.action == "retry_simpler"

    # Just above boundary: weighted avg 3.01 -> score_100 = ((3.01 - 1)/4)*100 = 50.25 -> MID
    scores_just_above = {"relevance": 3.05, "depth_and_evidence": 3.0, "structure_and_clarity": 3.0, "professionalism": 3.0}
    dec_mid = engine.decide(dimension_scores=scores_just_above, current_difficulty=2, current_followup_count=0)
    assert dec_mid.score_100 > 50.0
    assert dec_mid.band == "MID"
    assert dec_mid.current_difficulty == 2 # Unchanged

def test_float_boundary_t_high(engine):
    # T_high is 72.0
    # Weighted avg needed for 72.0: (weighted_avg - 1)/4 * 100 = 72 => weighted_avg - 1 = 2.88 => weighted_avg = 3.88
    # Using relevance=4.0(0.3=1.2), depth=4.0(0.3=1.2), struct=3.7(0.2=0.74), prof=3.7(0.2=0.74) -> sum = 3.88
    scores_exact_high = {"relevance": 4.0, "depth_and_evidence": 4.0, "structure_and_clarity": 3.7, "professionalism": 3.7}
    s10, s100 = engine.compute_score(scores_exact_high)
    assert s100 == 72.00

    dec_high = engine.decide(dimension_scores=scores_exact_high, current_difficulty=2, current_followup_count=0)
    assert dec_high.band == "HIGH"
    assert dec_high.current_difficulty == 3 # 2 -> 3
    assert dec_high.action == "push_deeper"
    assert dec_high.should_followup is True

    # Just below boundary: weighted avg 3.87 -> score_100 = 71.75 -> MID
    scores_just_below = {"relevance": 4.0, "depth_and_evidence": 4.0, "structure_and_clarity": 3.65, "professionalism": 3.7}
    dec_below = engine.decide(dimension_scores=scores_just_below, current_difficulty=2, current_followup_count=0)
    assert dec_below.score_100 < 72.00
    assert dec_below.band == "MID"
    assert dec_below.current_difficulty == 2

def test_difficulty_clamping_bounds(engine):
    # Clamping ceiling at 3: when candidate scores HIGH at difficulty 3, difficulty stays 3
    scores_high = {"relevance": 5.0, "depth_and_evidence": 5.0, "structure_and_clarity": 5.0, "professionalism": 5.0}
    dec_ceil = engine.decide(dimension_scores=scores_high, current_difficulty=3, current_followup_count=0)
    assert dec_ceil.current_difficulty == 3 # Clamped to 3, cannot exceed

    # Clamping floor at 1: when candidate scores LOW at difficulty 1, difficulty stays 1
    scores_low = {"relevance": 1.0, "depth_and_evidence": 1.0, "structure_and_clarity": 1.0, "professionalism": 1.0}
    dec_floor = engine.decide(dimension_scores=scores_low, current_difficulty=1, current_followup_count=0)
    assert dec_floor.current_difficulty == 1 # Clamped to 1, cannot drop below

def test_max_2_followups_rule(engine):
    scores_high = {"relevance": 4.5, "depth_and_evidence": 4.5, "structure_and_clarity": 4.0, "professionalism": 4.0}
    # Turn 1 on topic (followup_count 0 -> 1)
    d1 = engine.decide(dimension_scores=scores_high, current_difficulty=1, current_followup_count=0)
    assert d1.action == "push_deeper"
    assert d1.followup_count == 1
    assert d1.should_followup is True

    # Turn 2 on topic (followup_count 1 -> 2)
    d2 = engine.decide(dimension_scores=scores_high, current_difficulty=2, current_followup_count=1)
    assert d2.action == "push_deeper"
    assert d2.followup_count == 2
    assert d2.should_followup is True

    # Turn 3 on topic (followup_count 2 -> MAX reached, must advance topic!)
    d3 = engine.decide(dimension_scores=scores_high, current_difficulty=2, current_followup_count=2)
    assert d3.action == "advance_topic"
    assert d3.followup_count == 0
    assert d3.should_followup is False

def test_silence_skip_garbled_handling(engine):
    # Silence on initial attempt: difficulty lowered by 1, 1 retry granted
    d_silence_1 = engine.decide(dimension_scores=None, turn_type="silence", current_difficulty=2, current_followup_count=0)
    assert d_silence_1.action == "retry_simpler"
    assert d_silence_1.current_difficulty == 1
    assert d_silence_1.followup_count == 1
    assert d_silence_1.should_followup is True

    # Silence on second attempt (retry attempt): forces advance to next topic
    d_silence_2 = engine.decide(dimension_scores=None, turn_type="silence", current_difficulty=1, current_followup_count=1)
    assert d_silence_2.action == "advance_topic"
    assert d_silence_2.current_difficulty == 1
    assert d_silence_2.followup_count == 0
    assert d_silence_2.should_followup is False

    # Skip handling: max 1 retry then advance
    d_skip_1 = engine.decide(dimension_scores=None, turn_type="skip", current_difficulty=3, current_followup_count=0)
    assert d_skip_1.action == "retry_simpler"
    assert d_skip_1.current_difficulty == 2
    assert d_skip_1.should_followup is True

    d_skip_2 = engine.decide(dimension_scores=None, turn_type="skip", current_difficulty=2, current_followup_count=1)
    assert d_skip_2.action == "advance_topic"
    assert d_skip_2.should_followup is False
