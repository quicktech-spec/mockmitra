import logging
from typing import Dict, Optional, Literal, List, Tuple
from pydantic import BaseModel, Field
from backend.config import Settings, load_settings

logger = logging.getLogger("ai_interviewer.decision_engine")

class DecisionOutput(BaseModel):
    score_10: float = Field(..., ge=0.0, le=10.0, description="Normalized score on 0-10 scale")
    score_100: float = Field(..., ge=0.0, le=100.0, description="Normalized score on 0-100 scale")
    band: Literal["HIGH", "MID", "LOW", "UNSCORED"] = Field(..., description="Performance band")
    action: Literal["push_deeper", "raise_difficulty", "stay_difficulty", "lower_difficulty", "retry_simpler", "advance_topic", "conclude"]
    current_difficulty: int = Field(..., ge=1, le=3, description="Target difficulty level clamped between 1 and 3")
    followup_count: int = Field(..., ge=0, le=2, description="Current follow-up count for topic (max 2)")
    should_followup: bool = Field(default=False, description="Whether to ask a follow-up on the current topic")
    reason: str = Field(..., description="Deterministic decision explanation")

class DecisionEngine:
    """
    Deterministic Decision Engine for AI Interviewer.
    Applies pure mathematical evaluation and state-transition rules with zero LLM dependence.
    """
    def __init__(self, settings: Optional[Settings] = None):
        self.settings = settings or load_settings()
        self.weights = self.settings.scoring_weights or {
            "relevance": 0.30,
            "depth_and_evidence": 0.30,
            "structure_and_clarity": 0.20,
            "professionalism": 0.20
        }
        raw_t_low = float(self.settings.t_low)
        raw_t_high = float(self.settings.t_high)

        # Normalize thresholds to 0-100 scale
        self.t_low_100 = raw_t_low if raw_t_low > 10.0 else raw_t_low * 10.0
        self.t_high_100 = raw_t_high if raw_t_high > 10.0 else raw_t_high * 10.0

        # Normalized to 0-10 scale for 10-scale comparisons
        self.t_low_10 = self.t_low_100 / 10.0
        self.t_high_10 = self.t_high_100 / 10.0

    def get_thresholds_for_model(self, model_name: Optional[str] = None) -> Tuple[float, float]:
        """Returns calibrated (t_low_100, t_high_100) for target model if available, else defaults."""
        if model_name and hasattr(self.settings, "evaluator_thresholds"):
            eth = self.settings.evaluator_thresholds.get(model_name)
            if eth and "t_low" in eth and "t_high" in eth:
                return float(eth["t_low"]), float(eth["t_high"])
        return self.t_low_100, self.t_high_100

    def compute_score(self, dimension_scores: Dict[str, Optional[float]]) -> Tuple[float, float]:
        """
        Calculates weighted average and formula-based scores:
        score = ((weighted_avg - 1) / 4) * 10
        Returns: (score_10, score_100)
        """
        total_weight = 0.0
        weighted_sum = 0.0

        for dim, weight in self.weights.items():
            val = dimension_scores.get(dim)
            if val is not None:
                # Clamp raw dimension score between 1.0 and 5.0
                clamped_val = max(1.0, min(5.0, float(val)))
                weighted_sum += clamped_val * weight
                total_weight += weight

        if total_weight == 0.0:
            return 0.0, 0.0

        weighted_avg = weighted_sum / total_weight
        # Deterministic formula: ((weighted_avg - 1) / 4) * 10
        score_10 = ((weighted_avg - 1.0) / 4.0) * 10.0
        score_10 = max(0.0, min(10.0, round(score_10, 2)))
        score_100 = round(score_10 * 10.0, 2)

        return score_10, score_100

    def decide(
        self,
        dimension_scores: Optional[Dict[str, Optional[float]]],
        turn_type: str = "scorable",
        current_difficulty: int = 2,
        current_followup_count: int = 0,
        is_closing: bool = False,
        model_name: Optional[str] = None
    ) -> DecisionOutput:
        """
        Pure deterministic decision engine logic.
        
        Rules:
        - Silence / skip / garbled: difficulty -1 (min 1), max 1 retry with a simpler question, then move on.
        - HIGH (score >= T_high):
            * if current_followup_count < 2: push deeper on same topic (follow-up) OR raise difficulty (+1, max 3)
            * if current_followup_count >= 2: force move to next topic with difficulty raised (+1, max 3)
        - LOW (score <= T_low):
            * lower difficulty (-1, min 1)
            * if current_followup_count < 2: offer simpler hint question
            * if current_followup_count >= 2: move to different topic
        - MID (T_low < score < T_high):
            * stay at same difficulty, continue plan
        - Clamping: difficulty is strictly clamped within [1, 3].
        """
        clamped_diff = max(1, min(3, int(current_difficulty)))

        if is_closing:
            return DecisionOutput(
                score_10=0.0,
                score_100=0.0,
                band="UNSCORED",
                action="conclude",
                current_difficulty=clamped_diff,
                followup_count=0,
                should_followup=False,
                reason="Interview plan completed. Concluding session."
            )

        # 1. Awkward / Unscorable turns: silence, skip, garbled (Prompt 8: no cross-question on skip/silence/garbled)
        if turn_type in ["silence", "skip", "garbled"]:
            new_diff = max(1, clamped_diff - 1)
            return DecisionOutput(
                score_10=0.0,
                score_100=0.0,
                band="UNSCORED",
                action="advance_topic",
                current_difficulty=new_diff,
                followup_count=0,
                should_followup=False,
                reason=f"{turn_type.capitalize()} detected: difficulty lowered to {new_diff}, advancing to next question without cross-question."
            )

        # 2. Scorable Turns
        dim_scores = dimension_scores or {}
        score_10, score_100 = self.compute_score(dim_scores)

        # Determine band with model-specific calibrated thresholds
        t_low, t_high = self.get_thresholds_for_model(model_name)
        if score_100 >= t_high:
            band = "HIGH"
        elif score_100 <= t_low:
            band = "LOW"
        else:
            band = "MID"

        # Apply transitions (Prompt 8: exactly ONE cross-question per main question)
        if band == "HIGH":
            new_diff = min(3, clamped_diff + 1)
            if current_followup_count < 1:
                return DecisionOutput(
                    score_10=score_10,
                    score_100=score_100,
                    band="HIGH",
                    action="push_deeper",
                    current_difficulty=new_diff,
                    followup_count=1,
                    should_followup=True,
                    reason=f"HIGH score ({score_100:.1f} >= {self.t_high_100}): asking 1 cross-question, next difficulty raised to {new_diff}."
                )
            else:
                return DecisionOutput(
                    score_10=score_10,
                    score_100=score_100,
                    band="HIGH",
                    action="advance_topic",
                    current_difficulty=new_diff,
                    followup_count=0,
                    should_followup=False,
                    reason=f"HIGH score ({score_100:.1f} >= {self.t_high_100}): cross-question completed, moving to next main question at difficulty {new_diff}."
                )

        elif band == "LOW":
            new_diff = max(1, clamped_diff - 1)
            if current_followup_count < 1:
                return DecisionOutput(
                    score_10=score_10,
                    score_100=score_100,
                    band="LOW",
                    action="retry_simpler",
                    current_difficulty=new_diff,
                    followup_count=1,
                    should_followup=True,
                    reason=f"LOW score ({score_100:.1f} <= {self.t_low_100}): asking 1 simpler cross-question, next difficulty lowered to {new_diff}."
                )
            else:
                return DecisionOutput(
                    score_10=score_10,
                    score_100=score_100,
                    band="LOW",
                    action="advance_topic",
                    current_difficulty=new_diff,
                    followup_count=0,
                    should_followup=False,
                    reason=f"LOW score ({score_100:.1f} <= {self.t_low_100}): cross-question completed, moving to next main question at difficulty {new_diff}."
                )

        else: # MID
            if current_followup_count < 1:
                return DecisionOutput(
                    score_10=score_10,
                    score_100=score_100,
                    band="MID",
                    action="stay_difficulty",
                    current_difficulty=clamped_diff,
                    followup_count=1,
                    should_followup=True,
                    reason=f"MID score ({self.t_low_100} < {score_100:.1f} < {self.t_high_100}): asking 1 follow-up for concrete detail/metric."
                )
            else:
                return DecisionOutput(
                    score_10=score_10,
                    score_100=score_100,
                    band="MID",
                    action="advance_topic",
                    current_difficulty=clamped_diff,
                    followup_count=0,
                    should_followup=False,
                    reason=f"MID score ({self.t_low_100} < {score_100:.1f} < {self.t_high_100}): cross-question completed, advancing to next main question."
                )
