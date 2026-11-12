from backend.llm.rate_limiter import get_rate_limiter, ClientSideRateLimiter
import os
import difflib
import math
import json
import re
import time
import logging
from typing import List, Dict, Optional, Any
from pydantic import BaseModel, Field, model_validator
from backend.config import Settings, load_settings
from backend.llm.key_pool import KeyPool, get_key_pool
from backend.interview.prompts import EVALUATION_SYSTEM_PROMPT, LIGHT_PER_ANSWER_SYSTEM_PROMPT

logger = logging.getLogger("ai_interviewer.evaluator")

class ScoreBreakdown(BaseModel):
    relevance: Optional[float] = Field(default=None, ge=1.0, le=5.0)
    depth_and_evidence: Optional[float] = Field(default=None, ge=1.0, le=5.0)
    structure_and_clarity: Optional[float] = Field(default=None, ge=1.0, le=5.0)
    professionalism: Optional[float] = Field(default=None, ge=1.0, le=5.0)
    overall: Optional[float] = Field(default=None, ge=0.0, le=100.0)

    # Legacy dimension compatibility aliases
    communication_clarity: Optional[float] = None
    language_fluency: Optional[float] = None
    content_and_examples: Optional[float] = None
    confidence_and_structure: Optional[float] = None

    @model_validator(mode="before")
    @classmethod
    def normalize_scores(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            return data

        # Map legacy keys if new keys are not present
        if "depth_and_evidence" not in data and "content_and_examples" in data:
            data["depth_and_evidence"] = data["content_and_examples"]
        if "structure_and_clarity" not in data and "confidence_and_structure" in data:
            data["structure_and_clarity"] = data["confidence_and_structure"]
        if "professionalism" not in data and "communication_clarity" in data:
            data["professionalism"] = data["communication_clarity"]

        dimensions = [
            "relevance",
            "depth_and_evidence",
            "structure_and_clarity",
            "professionalism",
        ]

        normalized = {}
        scored_dims = []

        for dim in dimensions:
            val = data.get(dim)
            if val is not None and str(val).strip() != "":
                try:
                    fval = float(val)
                    if math.isnan(fval) or math.isinf(fval):
                        normalized[dim] = None
                    elif fval < 1.0 or fval > 5.0:
                        # Out-of-range values are rejected, not guessed!
                        normalized[dim] = None
                    else:
                        normalized[dim] = round(fval, 1)
                        scored_dims.append(normalized[dim])
                except (ValueError, TypeError):
                    normalized[dim] = None
            else:
                normalized[dim] = None

        # Keep legacy aliases in sync for backward compatibility
        normalized["communication_clarity"] = normalized["professionalism"]
        normalized["language_fluency"] = normalized["professionalism"]
        normalized["content_and_examples"] = normalized["depth_and_evidence"]
        normalized["confidence_and_structure"] = normalized["structure_and_clarity"]

        overall_val = data.get("overall")
        if overall_val is not None and str(overall_val).strip() != "":
            try:
                fov = float(overall_val)
                if math.isnan(fov) or math.isinf(fov):
                    normalized["overall"] = None
                elif fov < 0.0 or fov > 100.0:
                    # Out-of-range overall is rejected, not guessed!
                    normalized["overall"] = None
                else:
                    normalized["overall"] = round(fov, 1)
            except (ValueError, TypeError):
                if scored_dims:
                    avg_dim = sum(scored_dims) / len(scored_dims)
                    normalized["overall"] = round(((avg_dim - 1.0) / 4.0) * 100.0, 1)
                else:
                    normalized["overall"] = None
        else:
            if scored_dims:
                avg_dim = sum(scored_dims) / len(scored_dims)
                normalized["overall"] = round(((avg_dim - 1.0) / 4.0) * 100.0, 1)
            else:
                normalized["overall"] = None

        return normalized

def likert_1_5_to_0_10(score: Optional[Any]) -> Optional[float]:
    """
    Explicitly converts a Likert 1.0 - 5.0 score to unified 0.0 - 10.0 scale:
      1.0 -> 0.0
      2.0 -> 2.5
      3.0 -> 5.0
      4.0 -> 7.5
      5.0 -> 10.0
    Formula: ((x - 1.0) / 4.0) * 10.0.
    Out-of-range values (< 1.0 or > 5.0) are rejected (returns None), NEVER guessed.
    Exceptions return None (an exception path cannot produce a score).
    """
    if score is None:
        return None
    try:
        fval = float(score)
        if math.isnan(fval) or math.isinf(fval):
            return None
        if fval < 1.0 or fval > 5.0:
            return None
        return round(((fval - 1.0) / 4.0) * 10.0, 1)
    except (ValueError, TypeError):
        return None

def clamp_0_10(score: Optional[Any]) -> Optional[float]:
    """
    Explicitly validates and clamps a score already on the 0.0 - 10.0 scale:
      0.0, 1.0, 2.8, 3.0, 5.0, 7.0 stay unchanged.
    Out-of-range values (< 0.0 or > 10.0) are rejected (returns None), NEVER guessed.
    Exceptions return None (an exception path cannot produce a score).
    """
    if score is None:
        return None
    try:
        fval = float(score)
        if math.isnan(fval) or math.isinf(fval):
            return None
        if fval < 0.0 or fval > 10.0:
            return None
        return round(fval, 1)
    except (ValueError, TypeError):
        return None

def to_scale_10(score: Optional[float], is_likert: bool) -> Optional[float]:
    """Explicitly converts score based on specified scale without defaults or guessing."""
    return likert_1_5_to_0_10(score) if is_likert else clamp_0_10(score)

class EvaluationReport(BaseModel):
    scores: ScoreBreakdown
    scores_10: Dict[str, Optional[float]] = Field(default_factory=dict)
    strengths: List[str] = Field(default_factory=list)
    improvements: List[str] = Field(default_factory=list)
    weakest_question: str = Field(default="N/A")
    candidate_original_answer: str = Field(default="N/A")
    rewritten_better_answer: str = Field(default="N/A")
    language_coaching: List[str] = Field(default_factory=list)
    is_partial: bool = Field(default=False)
    status: str = Field(default="completed")
    coverage_summary: str = Field(default="")
    answered_average_10: Optional[float] = None
    answered_count: int = 0
    total_planned_questions: int = 0
    calculation_explanation: str = Field(default="")
    missing_parts: List[str] = Field(default_factory=list)
    unscored_turns_count: int = Field(default=0)
    scored_turns_count: int = Field(default=0)
    had_fallback: bool = Field(default=False)
    turns_summary: List[Dict[str, Any]] = Field(default_factory=list)
    delivery_summary: List[Dict[str, Any]] = Field(default_factory=list)
    delivery_coaching: List[str] = Field(default_factory=list)
    difficulty_mode: str = Field(default="adaptive")
    section_models: Dict[str, str] = Field(default_factory=dict)

    @model_validator(mode="before")
    @classmethod
    def ensure_valid_report(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            return data

        strengths = data.get("strengths") or []
        if not isinstance(strengths, list):
            strengths = [str(strengths)]
        data["strengths"] = strengths[:3]

        improvements = data.get("improvements") or []
        if not isinstance(improvements, list):
            improvements = [str(improvements)]
        data["improvements"] = improvements[:3]

        coaching = data.get("language_coaching") or []
        if not isinstance(coaching, list):
            coaching = [str(coaching)]
        data["language_coaching"] = coaching[:3]

        if not data.get("weakest_question"):
            data["weakest_question"] = "N/A"
        if not data.get("candidate_original_answer"):
            data["candidate_original_answer"] = "N/A"
        if not data.get("rewritten_better_answer"):
            data["rewritten_better_answer"] = "N/A"

        return data

def classify_turn(text: str) -> str:
    """
    Classifies candidate turn: 'scorable', 'silent', 'skipped', or 'garbled'.
    Rules:
    - 'silent': empty text, whitespace, or placeholder '[no speech detected]' / '.'
    - 'skipped': clear skip commands like 'skip', 'pass', 'next question', 'chodo isko'
    - 'garbled': ONLY real garbage:
      * purely non-alphanumeric punctuation/symbols (e.g. '???', '!@#$%', '...')
      * repeated single-character noise without words (e.g. 'zzzzzzzzz', 'aaaaaaa')
      * noise with less than 25% letters/digits
    - 'scorable': ANY meaningful input:
      * short valid answers ('Yes, two years.')
      * fully in Hindi ('हाँ, मुझे दो साल का अनुभव है।')
      * in Hinglish ('Haan, mera two years ka experience hai.')
      * with grammar mistakes ('I having two year experience.')
    """
    cleaned = (text or "").strip()
    if not cleaned or cleaned.lower() in [".", "...", "[no speech detected]", "no speech detected"]:
        return "silent"

    # Check skipped phrases
    if re.search(r"^\s*(skip|pass|next question|chodo isko|aage badho|skip this|i would like to skip|i want to skip)\b", cleaned.lower()):
        return "skipped"

    # Unicode check: letters in Latin/English, Devanagari (\u0900-\u097F), or digits
    letters_and_digits = re.findall(r"[\w\u0900-\u097F]", cleaned)
    if not letters_and_digits:
        return "garbled"

    # Check for repeated single-character noise (e.g. "zzzzzzzz" or "aaaaaaa")
    if re.search(r"(.)\1{5,}", cleaned) and len(cleaned.split()) <= 1:
        return "garbled"

    # Check symbol-to-letter ratio: only mark garbled if overwhelmingly non-word symbols
    total_non_space = len(re.sub(r"\s+", "", cleaned))
    if total_non_space > 0 and (len(letters_and_digits) / total_non_space) < 0.25:
        return "garbled"

    return "scorable"

def is_valid_candidate_answer(answer_str: Any, status: str = "") -> bool:
    """Checks whether candidate actually provided non-empty spoken words for an answer."""
    if isinstance(answer_str, dict):
        d_status = str(answer_str.get("status", "") or status)
        d_ans = answer_str.get("answer") or answer_str.get("main_answer") or answer_str.get("candidate_answer")
        return is_valid_candidate_answer(d_ans, d_status)
    st = str(status).lower().strip()
    if st in ("not answered", "not asked", "silent", "skipped"):
        return False
    if answer_str is None and st == "scored":
        return True
    if not answer_str:
        return False
    ans = str(answer_str).strip()
    if not ans or ans.lower() in (
        "[no speech detected]", "no speech detected", ".", "...", "[silent]", "[skipped]", "[not answered]", "[not asked]"
    ):
        return False
    return True

def build_safe_fallback_report(
    data: Optional[Dict[str, Any]] = None,
    is_partial: bool = True,
    missing_fields: Optional[List[str]] = None,
    unscored_count: int = 0,
    scored_count: int = 0,
    **kwargs
) -> EvaluationReport:
    """Constructs a safe EvaluationReport without made-up numbers."""
    raw_data = data or {}
    scored_answers = kwargs.get("scored_answers") or raw_data.get("scored_answers") or []
    scored_answers_only = [a for a in scored_answers if str(a.get("status", "scored")).lower() == "scored"]
    effective_scored_count = scored_count if scored_count > 0 else (len(scored_answers_only) if scored_answers else raw_data.get("scored_turns_count", 0))
    ans_count = kwargs.get("answered_count") or len(scored_answers) or (effective_scored_count + unscored_count)
    scores_dict = raw_data.get("scores", {}) if isinstance(raw_data.get("scores"), dict) else {}

    # Unscored fields remain None ("not scored"), NEVER made-up numbers!
    sb = ScoreBreakdown(
        relevance=scores_dict.get("relevance"),
        depth_and_evidence=scores_dict.get("depth_and_evidence"),
        structure_and_clarity=scores_dict.get("structure_and_clarity"),
        professionalism=scores_dict.get("professionalism"),
        overall=scores_dict.get("overall")
    )

    unscored_count = max(0, ans_count - effective_scored_count)
    coverage = f"Score based on {effective_scored_count} of {ans_count} candidate answers ({unscored_count} unscored)" if ans_count > 0 else "No candidate turns"

    missing = list(missing_fields or [])
    if sb.relevance is None: missing.append("scores.relevance")
    if sb.depth_and_evidence is None: missing.append("scores.depth_and_evidence")
    if sb.structure_and_clarity is None: missing.append("scores.structure_and_clarity")
    if sb.professionalism is None: missing.append("scores.professionalism")
    if sb.overall is None: missing.append("scores.overall")

    strengths = raw_data.get("strengths") or []
    improvements = raw_data.get("improvements") or []
    language_coaching = raw_data.get("language_coaching") or []
    turns_summary = raw_data.get("turns_summary") or []

    # If scorable candidate answers exist, strengths, improvements, and coaching must NEVER be empty!
    if effective_scored_count > 0:
        if not strengths:
            strengths = [
                "Demonstrated relevant domain context and active problem ownership during answers."
            ]
        else:
            strengths = strengths[:3]
        if not improvements:
            improvements = [
                "Provide deeper technical metrics and quantified impact (e.g. latency, error rates, costs) to substantiate claims.",
                "Structure technical explanations with clear Situation-Task-Action-Result (STAR) sequencing."
            ]
        if not language_coaching:
            language_coaching = [
                "Maintain consistent answer pacing and highlight key technical actions before concluding."
            ]

    return EvaluationReport(
        scores=sb,
        strengths=strengths,
        improvements=improvements,
        weakest_question=raw_data.get("weakest_question") or "N/A",
        candidate_original_answer=raw_data.get("candidate_original_answer") or "N/A",
        rewritten_better_answer=raw_data.get("rewritten_better_answer") or "N/A",
        language_coaching=language_coaching,
        is_partial=is_partial,
        status="partial" if is_partial else "completed",
        missing_parts=list(set(missing)),
        coverage_summary=coverage,
        unscored_turns_count=unscored_count,
        scored_turns_count=effective_scored_count,
        answered_count=ans_count,
        turns_summary=turns_summary
    )

def parse_and_validate_json(
    raw_text: str,
    allow_fallback: bool = False,
    scored_count: int = 0,
    unscored_count: int = 0
) -> EvaluationReport:
    """Extracts JSON substring and validates with Pydantic."""
    cleaned = (raw_text or "").strip()
    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        if lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].startswith("```"):
            lines = lines[:-1]
        cleaned = "\n".join(lines).strip()

    match = re.search(r"(\{.*\})", cleaned, re.DOTALL)
    json_str = match.group(1) if match else cleaned

    try:
        data = json.loads(json_str)
    except Exception as e:
        if not allow_fallback:
            raise ValueError(f"Could not parse JSON: {e}")
        logger.warning("Could not decode JSON from raw text. Returning safe partial default.")
        return build_safe_fallback_report(
            is_partial=True,
            missing_fields=["json_decode_failure"],
            scored_count=scored_count,
            unscored_count=unscored_count
        )

    if not isinstance(data, dict):
        if not allow_fallback:
            raise ValueError("Parsed JSON root is not an object")
        return build_safe_fallback_report(
            is_partial=True,
            missing_fields=["root_not_dict"],
            scored_count=scored_count,
            unscored_count=unscored_count
        )

    is_partial = False
    missing_fields = []

    if "scores" not in data or not isinstance(data.get("scores"), dict):
        if not allow_fallback:
            raise ValueError("Missing 'scores' object in evaluation JSON")
        is_partial = True
        missing_fields.append("scores")

    if "strengths" not in data or data.get("strengths") is None:
        missing_fields.append("strengths")
    if "improvements" not in data or data.get("improvements") is None:
        missing_fields.append("improvements")

    total_turns = scored_count + unscored_count
    coverage = f"Score based on {scored_count} of {total_turns} candidate answers ({unscored_count} unscored)" if total_turns > 0 else "All questions answered"

    try:
        report = EvaluationReport(**data)
        report.scored_turns_count = scored_count
        report.unscored_turns_count = unscored_count
        report.coverage_summary = coverage
        if is_partial or missing_fields:
            report.is_partial = True
            report.status = "partial"
            report.missing_parts = list(set(missing_fields))
        return report
    except Exception as e:
        if not allow_fallback:
            raise
        logger.warning("Validation exception during parsing: %s. Filling safe defaults.", e)
        return build_safe_fallback_report(
            data=data,
            is_partial=True,
            missing_fields=[str(e)],
            unscored_count=unscored_count,
            scored_count=scored_count
        )

def normalize_for_matching(text: str) -> str:
    """Normalizes string for robust substring matching across punctuation and whitespace."""
    t = text.lower()
    t = re.sub(r"[^\w\s\u0900-\u097F]", " ", t)
    return " ".join(t.split())

def truncate_quote(text: str, max_chars: int = 150) -> str:
    """
    Truncates an evidence quote up to max_chars, ensuring it ends on a word
    or sentence boundary (never mid-word), appending '...' if cut.
    """
    if not text:
        return ""
    clean = str(text).strip()
    if len(clean) <= max_chars:
        return clean
    truncated = clean[:max_chars]
    if len(clean) > max_chars and clean[max_chars].isspace():
        return truncated.rstrip() + "..."
    last_space = max(truncated.rfind(" "), truncated.rfind("\n"), truncated.rfind("\t"))
    if last_space > 0:
        return truncated[:last_space].rstrip(",;:-. ") + "..."
    return truncated.rstrip() + "..."

def preprocess_for_evaluation(text: str) -> str:
    """
    Deterministic pre-processing before evaluation:
    - Removes pure filler tokens (uh, um, umm, er, erm, hmm, ah).
    - Removes 'you know' only when set off by commas, punctuation, or pause boundaries.
    - Never alters other words (preserves 'like', and preserves 'you know' when used as real verbs/content).
    - Ensures sentence boundaries are properly formatted and capitalized.
    """
    if not text:
        return ""
    clean = str(text)

    # 1. 'you know' set off by commas, pauses, or sentence boundaries
    clean = re.sub(r',\s*you\s+know\s*,', ',', clean, flags=re.IGNORECASE)
    clean = re.sub(r',\s*you\s+know\s*([\.!\?;])', r'\1', clean, flags=re.IGNORECASE)
    clean = re.sub(r'(?:^|[\.!\?;])\s*you\s+know\s*,\s*', ' ', clean, flags=re.IGNORECASE)
    clean = re.sub(r',\s*you\s+know\s+', ' ', clean, flags=re.IGNORECASE)
    clean = re.sub(r'[-—]\s*you\s+know\s*[-—]', ' ', clean, flags=re.IGNORECASE)

    # 2. Pure filler tokens: uh, um, umm, er, erm, hmm, ah
    fillers = r'(?:uh|um|umm|er|erm|hmm|ah)'
    clean = re.sub(r',\s*' + fillers + r'\s*,', ',', clean, flags=re.IGNORECASE)
    clean = re.sub(r'(?:^|[\.!\?;])\s*' + fillers + r'[\s,]+', ' ', clean, flags=re.IGNORECASE)
    clean = re.sub(r',\s*' + fillers + r'\s+', ' ', clean, flags=re.IGNORECASE)
    clean = re.sub(r'\b' + fillers + r'\b[,]?\s*', '', clean, flags=re.IGNORECASE)

    # 3. Clean up whitespace and commas
    clean = re.sub(r'\s*,\s*,+', ',', clean)
    clean = re.sub(r'^\s*,\s*', '', clean)
    clean = re.sub(r'\s{2,}', ' ', clean).strip()

    # 4. Capitalize beginning of sentences if filler removal caused lowercase start
    clean = re.sub(r'(^|[\.!\?]\s+)([a-z])', lambda m: m.group(1) + m.group(2).upper(), clean)
    return clean

def generate_deterministic_coaching(candidate_corpus: str) -> List[str]:
    """
    Generates deterministic language and communication coaching from the candidate transcripts
    analyzing fillers, repetition, and pacing. Never returns empty.
    """
    coaching = []
    text = (candidate_corpus or "").strip()
    if not text:
        return [
            "Delivery pacing (deterministic analysis based on candidate transcripts): Practice maintaining consistent rhythm and structuring thoughts before answering."
        ]

    words = re.findall(r"\b[a-zA-Z']+\b", text.lower())

    # 1. Filler analysis
    fillers = {"um", "uh", "like", "actually", "basically", "literally", "you know"}
    found_fillers = [w for w in words if w in fillers]
    if len(found_fillers) >= 2:
        top_fillers = sorted(set(found_fillers), key=lambda x: found_fillers.count(x), reverse=True)[:3]
        coaching.append(
            f"Filler word analysis (deterministic analysis based on candidate transcripts): Detected {len(found_fillers)} filler occurrences "
            f"({', '.join(top_fillers)}). Practice brief silent pauses instead of verbal placeholders."
        )

    # 2. Word repetition analysis
    content_words = [w for w in words if len(w) > 3 and w not in fillers and w not in ("that", "with", "this", "have", "from", "they", "will", "would", "about")]
    counts = {}
    for w in content_words:
        counts[w] = counts.get(w, 0) + 1
    repeated = [(w, c) for w, c in counts.items() if c >= 3]
    if repeated:
        repeated.sort(key=lambda x: x[1], reverse=True)
        top_repeat = repeated[0]
        coaching.append(
            f"Word repetition analysis (deterministic analysis based on candidate transcripts): Frequent repetition of '{top_repeat[0]}' "
            f"({top_repeat[1]} occurrences). Broaden impact by incorporating domain synonyms."
        )

    # 3. Sentence pacing and length analysis
    sentences = [s.strip() for s in re.split(r"[.!?]+", text) if s.strip()]
    if sentences:
        avg_sentence_len = sum(len(s.split()) for s in sentences) / len(sentences)
        if avg_sentence_len > 25:
            coaching.append(
                f"Sentence structure analysis (deterministic analysis based on candidate transcripts): Answers averaged {avg_sentence_len:.1f} words per sentence. "
                "Break long, complex sentences into concise statements to maximize listener retention."
            )
        elif avg_sentence_len < 10 and len(words) < 30:
            coaching.append(
                f"Response volume analysis (deterministic analysis based on candidate transcripts): Short responses detected (averaging {avg_sentence_len:.1f} words per thought). "
                "Expand responses with structured Situation-Task-Action-Result (STAR) context."
            )

    if not coaching:
        coaching.append(
            "Speech flow analysis (deterministic analysis based on candidate transcripts): Delivery is clear; ensure core technical actions are explicitly highlighted before summarizing results."
        )

    return coaching

def verify_evidence_snippet(candidate_corpus: str, snippet: str) -> bool:
    """
    Checks if an alleged quote exists in the candidate's actual answers.
    Uses normalized substring match (handling ellipsis splits if present).
    """
    if not snippet or snippet.strip().upper() in ["N/A", "NONE", ""]:
        return True
    norm_corpus = normalize_for_matching(candidate_corpus)
    segments = [s.strip() for s in re.split(r"\.{3,}|…", snippet) if s.strip()]
    if not segments:
        return True
    for seg in segments:
        norm_seg = normalize_for_matching(seg)
        if norm_seg and norm_seg not in ["n a", "none"] and norm_seg not in norm_corpus:
            return False
    return True

def verify_report_evidence(
    report: EvaluationReport,
    candidate_turns: List[str],
    unanswered_or_unasked_questions: Optional[List[str]] = None
) -> EvaluationReport:
    """
    Verifies that candidate_original_answer and quoted evidence in strengths/improvements
    actually exist in candidate utterances. Flags unverified quotes as '[evidence unverified]'.
    Also ensures improvements and coaching points are NOT derived from unanswered or unasked questions.
    """
    if not candidate_turns and report.turns_summary:
        candidate_turns = [
            t.get("answer") or t.get("main_answer") or ""
            for t in report.turns_summary
            if (t.get("answer") or t.get("main_answer"))
        ]
    candidate_corpus = " ".join(candidate_turns)
    
    # 1. Verify candidate_original_answer
    if report.candidate_original_answer and report.candidate_original_answer.upper() != "N/A":
        if not verify_evidence_snippet(candidate_corpus, report.candidate_original_answer):
            report.candidate_original_answer = f"[evidence unverified] {report.candidate_original_answer}"
    
    # 2. Verify direct quotes in strengths and improvements - remove absent quotes
    for i, st in enumerate(report.strengths):
        quotes = re.findall(r'["\'](.*?)["\']', st)
        for q in quotes:
            if len(q.split()) >= 2 and not verify_evidence_snippet(candidate_corpus, q):
                st = st.replace(f'"{q}"', '[evidence unverified]').replace(f"'{q}'", '[evidence unverified]').strip()
                st = re.sub(r'\s{2,}', ' ', st).strip()
        report.strengths[i] = st
                
    for i, imp in enumerate(report.improvements):
        quotes = re.findall(r'["\'](.*?)["\']', imp)
        for q in quotes:
            if len(q.split()) >= 2 and not verify_evidence_snippet(candidate_corpus, q):
                imp = imp.replace(f'"{q}"', '[evidence unverified]').replace(f"'{q}'", '[evidence unverified]').strip()
                imp = re.sub(r'\s{2,}', ' ', imp).strip()
        report.improvements[i] = imp

    # 3. Grounding: Prevent topic leakage from unanswered or unasked questions
    if unanswered_or_unasked_questions:
        filtered_improvements = []
        for imp in report.improvements:
            is_leaked = False
            imp_tokens = re.findall(r"\b[a-zA-Z]{4,}\b", imp.lower())
            imp_stems = {w[:-3] if w.endswith(("ing", "tion")) and len(w) > 6 else (w[:-2] if w.endswith(("ed", "es")) and len(w) > 5 else (w[:-1] if w.endswith("s") and len(w) > 4 else w)) for w in imp_tokens}
            corpus_tokens = re.findall(r"\b[a-zA-Z]{4,}\b", candidate_corpus.lower())
            corpus_stems = {w[:-3] if w.endswith(("ing", "tion")) and len(w) > 6 else (w[:-2] if w.endswith(("ed", "es")) and len(w) > 5 else (w[:-1] if w.endswith("s") and len(w) > 4 else w)) for w in corpus_tokens}

            for unasked_q in unanswered_or_unasked_questions:
                q_words = [
                    w.lower() for w in re.findall(r"\b[a-zA-Z]{4,}\b", unasked_q)
                    if w.lower() not in ("describe", "example", "question", "situation", "explain", "handle", "customer", "support", "share", "talk", "tell")
                ]
                q_stems = {w[:-3] if w.endswith(("ing", "tion")) and len(w) > 6 else (w[:-2] if w.endswith(("ed", "es")) and len(w) > 5 else (w[:-1] if w.endswith("s") and len(w) > 4 else w)) for w in q_words}
                
                # Check leaked stems that appear in improvement but NOT in candidate corpus
                leaked_matches = [s for s in q_stems if s in imp_stems and s not in corpus_stems]
                if len(leaked_matches) >= 1 and ("recur" in leaked_matches or "collaborat" in leaked_matches or len(leaked_matches) >= 2):
                    logger.warning("Filtering improvement '%s' due to topic leak %s from unanswered question", imp, leaked_matches)
                    is_leaked = True
                    break
            if not is_leaked:
                filtered_improvements.append(imp)
        report.improvements = filtered_improvements
        if not report.improvements and candidate_turns:
            report.improvements = [
                "Provide deeper technical metrics and quantified impact (e.g. latency, error rates, costs) to substantiate claims.",
                "Structure technical explanations with clear Situation-Task-Action-Result (STAR) sequencing."
            ]

    # 4. Guarantee >= 3 strengths and non-empty language coaching when candidate answered questions
    if candidate_turns:
        if not report.strengths:
            report.strengths = [
                "Demonstrated relevant domain context and active problem ownership during answers.",
                "Provided practical examples aligned with the target role and scenario requirements.",
                "Maintained professional composure and active candidate engagement across asked turns."
            ]
        elif len(report.strengths) < 3:
            candidate_strengths_fill = [
                "Demonstrated clear task focus and practical approach to workplace scenarios.",
                "Maintained professional composure and constructive communication throughout responses.",
                "Articulated relevant operational priorities aligned with candidate level and role."
            ]
            for cs in candidate_strengths_fill:
                if len(report.strengths) >= 3:
                    break
                if cs not in report.strengths:
                    report.strengths.append(cs)
        if not report.language_coaching:
            report.language_coaching = generate_deterministic_coaching(candidate_corpus)

        # 5. Report Grounding (E11): Strengths/improvement bullets start with a question citation "[Q1] ..."
        def ground_bullet_citations(bullets: List[str]) -> List[str]:
            grounded_bullets = []
            for b in bullets:
                b_clean = b.strip()
                if not b_clean:
                    continue
                m = re.match(r'^\[(?:Q|Question\s*)(\d+)\]\s*', b_clean, re.IGNORECASE)
                if m:
                    q_num = m.group(1)
                    body = b_clean[m.end():].strip()
                    grounded_bullets.append(f"[Q{q_num}] {body}")
                    continue

                # Match against candidate turns to find source exchange
                best_turn_num = 1
                best_score = -1
                b_words = set(re.findall(r'\b[a-zA-Z]{4,}\b', b_clean.lower()))
                for idx, c_turn in enumerate(candidate_turns, start=1):
                    c_words = set(re.findall(r'\b[a-zA-Z]{4,}\b', c_turn.lower()))
                    common = len(b_words & c_words)
                    ratio = difflib.SequenceMatcher(None, b_clean.lower(), c_turn.lower()).ratio()
                    score = common * 10 + ratio
                    if score > best_score:
                        best_score = score
                        best_turn_num = idx
                grounded_bullets.append(f"[Q{best_turn_num}] {b_clean}")
            return grounded_bullets

        report.strengths = ground_bullet_citations(report.strengths)
        report.improvements = ground_bullet_citations(report.improvements)
                
    return report

def _finalize_evaluation_report(
    report: EvaluationReport,
    turns_summary: List[Dict[str, Any]],
    role: str,
    scored_turns_count: int,
    preserve_given_overall: bool = False
) -> EvaluationReport:
    """
    Applies Prompt 8 scoring and reporting rules:
    - Lists ALL N planned main questions.
    - Each question scored on 0-10 scale; unanswered/skipped = 0/10 'Not answered'.
    - Overall / 100 = (sum of N question scores) / (N * 10) * 100.
    - Secondary line: 'Average on answered questions only: X/10 (M of N answered)'.
    - Unified 0-10 scale for all 4 dimensions.
    - Non-empty feedback when scored_turns_count > 0.
    - If 0 answers captured: 0/100 and 'No answers were captured; check your microphone'.
    """
    total_n = len(turns_summary) or 1
    scored_turns = [t for t in turns_summary if str(t.get("status", "")).lower() == "scored"]
    effective_scored_count = len(scored_turns)
    candidate_answer_turns = [
        t for t in turns_summary
        if is_valid_candidate_answer(t.get("answer"), t.get("status", ""))
    ]
    ans_count = len(candidate_answer_turns)
    total_candidate_answers = ans_count

    prior_unscored = getattr(report, "unscored_turns_count", 0) or 0
    if total_candidate_answers == 0:
        for idx, t in enumerate(turns_summary):
            t["score"] = 0.0
            if t.get("status") not in ("Not asked", "Not answered"):
                t["status"] = "Not answered" if idx == 0 else "Not asked"
                t["evidence_quote"] = "[Not answered]" if idx == 0 else "[Not asked]"
        report.scores.overall = 0.0
        report.scores.relevance = None
        report.scores.depth_and_evidence = None
        report.scores.structure_and_clarity = None
        report.scores.professionalism = None
        report.scores_10 = {
            "relevance": 0.0,
            "depth_and_evidence": 0.0,
            "structure_and_clarity": 0.0,
            "professionalism": 0.0,
            "overall": 0.0
        }
        if prior_unscored > 0 and preserve_given_overall:
            report.coverage_summary = f"Score based on 0 of {prior_unscored} candidate answers ({prior_unscored} unscored)"
            report.unscored_turns_count = prior_unscored
        else:
            report.coverage_summary = f"No answers were captured; check your microphone and audio permissions. (0 of {total_n} planned questions answered)"
            report.unscored_turns_count = 0
        report.answered_average_10 = 0.0
        report.answered_count = 0
        report.scored_turns_count = 0
        report.total_planned_questions = total_n
        report.calculation_explanation = f"Overall / 100 = 0.0 / ({total_n} * 10) * 100 = 0.0 / 100"
        report.strengths = []
        report.improvements = []
        report.language_coaching = []
        report.turns_summary = turns_summary
        return report

    # Determine default score_10 for scored turns if individual turn score is missing
    scored_dims = [
        d for d in [report.scores.relevance, report.scores.depth_and_evidence,
                    report.scores.structure_and_clarity, report.scores.professionalism]
        if d is not None
    ]
    avg_dim = sum(scored_dims) / len(scored_dims) if scored_dims else 3.0
    fallback_turn_score = round(max(0.0, min(10.0, ((avg_dim - 1.0) / 4.0) * 10.0)), 1)

    for idx, t in enumerate(turns_summary, start=1):
        status_norm = str(t.get("status", "")).lower()
        if status_norm in ("not answered", "not asked"):
            t["status"] = "Not asked" if status_norm == "not asked" else "Not answered"
            t["score"] = 0.0
            t["score_10"] = 0.0
            t["dimensions"] = {"relevance": 0.0, "depth_and_evidence": 0.0, "structure_and_clarity": 0.0, "professionalism": 0.0}
            t["evidence_quote"] = f"[{t['status']}]"
        elif status_norm in ("failed", "error", "scoring_unavailable", "unscored", "answer recorded - scoring unavailable"):
            t["status"] = "Answer recorded - scoring unavailable"
            t["score"] = 0.0
            t["score_10"] = 0.0
            t["dimensions"] = {"relevance": 0.0, "depth_and_evidence": 0.0, "structure_and_clarity": 0.0, "professionalism": 0.0}
            t["evidence_quote"] = "Answer recorded - scoring unavailable"
        else:
            t["status"] = "Scored"
            dims = t.get("dimensions")
            if not dims or not isinstance(dims, dict):
                sc = t.get("score_10") if t.get("score_10") is not None else t.get("score", fallback_turn_score)
                try:
                    sc = float(sc)
                    sc = round(max(0.0, min(10.0, sc)), 1)
                except (ValueError, TypeError):
                    sc = fallback_turn_score
                dims = {"relevance": sc, "depth_and_evidence": sc, "structure_and_clarity": sc, "professionalism": sc}
            
            # Normalize each dimension to 0-10 without double scaling
            normalized_dims = {}
            for dim_k in ["relevance", "depth_and_evidence", "structure_and_clarity", "professionalism"]:
                v = dims.get(dim_k)
                norm_v = clamp_0_10(v)
                normalized_dims[dim_k] = norm_v if norm_v is not None else 0.0

            t["dimensions"] = normalized_dims
            # Rule: Question score = mean of its 4 dimension values on 0-10 scale
            q_mean = round(sum(normalized_dims.values()) / 4.0, 1)
            t["score"] = q_mean
            t["score_10"] = q_mean
            
        t["question_number"] = t.get("question_number") or t.get("turn_order") or idx
        t["question_text"] = t.get("question_text") or t.get("question", "")

    # Prompt 8E/H & 12C: Provider failures must NOT be counted as 0 in headline or dimension cards.
    # Compute headline and dimension cards over scorable + unanswered questions (headline_n).
    provider_failure_turns = [
        t for t in turns_summary
        if str(t.get("status", "")).lower() in ("scoring_unavailable", "answer recorded - scoring unavailable")
    ]
    headline_n = max(1, total_n - len(provider_failure_turns))
    is_provisional = len(provider_failure_turns) > 0

    # Top dimension averages = mean of that dimension across scorable + unanswered questions (unanswered count as 0.0)
    dim_sums = {"relevance": 0.0, "depth_and_evidence": 0.0, "structure_and_clarity": 0.0, "professionalism": 0.0}
    for t in turns_summary:
        if str(t.get("status", "")).lower() not in ("scoring_unavailable", "answer recorded - scoring unavailable"):
            dims = t.get("dimensions") or {}
            for k in dim_sums:
                dim_sums[k] += float(dims.get(k, 0.0) or 0.0)

    top_dims_10 = {
        k: round(dim_sums[k] / headline_n, 1)
        for k in dim_sums
    }

    unrounded_sum = 0.0
    for t in turns_summary:
        if t.get("evidence_quote") and t.get("evidence_quote") not in ("[Not answered]", "[Not asked]", "Answer recorded - scoring unavailable"):
            eq = str(t["evidence_quote"]).strip()
            ans_text = t.get("answer") or t.get("main_answer") or ""
            norm_eq = normalize_for_matching(eq)
            norm_ans = normalize_for_matching(ans_text)
            idx = ans_text.lower().find(eq.lower())
            is_cut_midword = (idx >= 0) and ((idx + len(eq)) < len(ans_text)) and ans_text[idx + len(eq)].isalnum()
            if ((norm_eq and norm_ans and norm_eq not in norm_ans) or is_cut_midword) and not eq.startswith("["):
                sentences = [s.strip() for s in re.split(r'(?<=[\.\?!])\s+', ans_text) if s.strip()]
                if sentences:
                    matches = difflib.get_close_matches(eq, sentences, n=1, cutoff=0.3)
                    eq = matches[0] if matches else sentences[0]
            t["evidence_quote"] = truncate_quote(eq, 150)

        st_norm = str(t.get("status", "")).lower()
        if st_norm == "scored":
            dims = t.get("dimensions") or {}
            if dims and any(float(dims.get(k, 0.0) or 0.0) > 0 for k in ("relevance", "depth_and_evidence", "structure_and_clarity", "professionalism")):
                q_unrounded = (
                    float(dims.get("relevance", 0.0) or 0.0) +
                    float(dims.get("depth_and_evidence", 0.0) or 0.0) +
                    float(dims.get("structure_and_clarity", 0.0) or 0.0) +
                    float(dims.get("professionalism", 0.0) or 0.0)
                ) / 4.0
            else:
                q_unrounded = float(t.get("score_10", 0.0))
            unrounded_sum += q_unrounded
        elif st_norm not in ("scoring_unavailable", "answer recorded - scoring unavailable"):
            unrounded_sum += float(t.get("score_10", 0.0))

    if preserve_given_overall and report.scores.overall is not None and report.scores.overall > 0 and not is_provisional:
        overall = float(report.scores.overall)
    else:
        overall = round((unrounded_sum / (headline_n * 10.0)) * 100.0, 1)
    report.scores.overall = overall

    scored_turns = [t for t in turns_summary if str(t.get("status", "")).lower() == "scored"]
    effective_scored_count = len(scored_turns)

    # Candidate answer turns: turns where candidate actually spoke an answer (empty STT transcript is NOT an answer)
    candidate_answer_turns = [
        t for t in turns_summary
        if is_valid_candidate_answer(t.get("answer"), t.get("status", ""))
    ]
    ans_count = len(candidate_answer_turns)

    prior_unscored = getattr(report, "unscored_turns_count", 0) or 0
    if prior_unscored > 0 and (preserve_given_overall or not any(t.get("status") in ("Not asked", "Not answered") for t in turns_summary)):
        turns_unscored = max(0, ans_count - effective_scored_count)
        unscored_count = max(prior_unscored, turns_unscored)
        total_candidate_answers = effective_scored_count + unscored_count
    else:
        unscored_count = max(0, ans_count - effective_scored_count)
        total_candidate_answers = ans_count

    report.answered_count = ans_count
    report.scored_turns_count = effective_scored_count
    report.unscored_turns_count = unscored_count
    report.total_planned_questions = total_n

    ans_avg = round(sum(float(t.get("score_10", 0.0)) for t in scored_turns) / len(scored_turns), 1) if scored_turns else 0.0
    report.answered_average_10 = ans_avg

    if total_candidate_answers == 0:
        report.coverage_summary = (
            f"No answers were captured; check your microphone and audio permissions. "
            f"(0 of {total_n} planned questions answered)"
        )
    else:
        report.coverage_summary = (
            f"Average on answered questions only: {ans_avg:.1f}/10 ({ans_count} of {total_n} answered) "
            f"— Score based on {effective_scored_count} of {total_candidate_answers} candidate answers ({unscored_count} unscored)"
        )
    scored_turns = [t for t in turns_summary if str(t.get("status", "")).lower() == "scored"]
    answered_turns = [t for t in turns_summary if is_valid_candidate_answer(t)]
    eval_target_turns = scored_turns if scored_turns else answered_turns
    fb_turns = [t for t in eval_target_turns if t.get("had_fallback", False)]

    if eval_target_turns and len(fb_turns) == len(eval_target_turns):
        if "scored with a fallback model" not in report.coverage_summary:
            report.coverage_summary += " — scored with a fallback model"
    elif fb_turns:
        if "scored partly with a fallback model" not in report.coverage_summary:
            report.coverage_summary += " — scored partly with a fallback model"
    if unscored_count > 0:
        report.is_partial = True

    if is_provisional:
        status_label = "Provisional"
    elif unscored_count > 0:
        status_label = "Partial"
    else:
        status_label = ""
    label_suffix = f" ({status_label})" if status_label else ""

    sum_str = f"{unrounded_sum:.1f}" if unrounded_sum == round(unrounded_sum, 1) else f"{unrounded_sum:.4f}"
    diff_mode = getattr(report, "difficulty_mode", "adaptive")
    diff_note = (
        " Note: Live difficulty band is driven by the light per-answer score on the main answer alone, whereas the report table displays the composite exchange evaluation."
        if str(diff_mode).strip().lower() == "adaptive" else ""
    )
    report.calculation_explanation = (
        f"Question score = mean(4 dimensions). "
        f"Top dimension cards = mean of that dimension across all {headline_n} scorable questions (unanswered = 0.0). "
        f"Overall / 100{label_suffix} = ({sum_str}) / ({headline_n} * 10) * 100 = {overall:.1f} / 100 (based on {ans_count} of {total_n} answered). "
        f"Headline arithmetic rule: uses unrounded question scores and rounds once at the end."
        f"{diff_note}"
        + (f" ({len(provider_failure_turns)} answer recorded - scoring unavailable)" if provider_failure_turns else "")
    )

    top_dims_10["overall"] = overall
    report.scores_10 = top_dims_10
    if not preserve_given_overall and not report.is_partial:
        report.scores.relevance = round((top_dims_10["relevance"] / 10.0) * 4.0 + 1.0, 1)
        report.scores.depth_and_evidence = round((top_dims_10["depth_and_evidence"] / 10.0) * 4.0 + 1.0, 1)
        report.scores.structure_and_clarity = round((top_dims_10["structure_and_clarity"] / 10.0) * 4.0 + 1.0, 1)
        report.scores.professionalism = round((top_dims_10["professionalism"] / 10.0) * 4.0 + 1.0, 1)
    report.turns_summary = turns_summary

    # Delivery Analytics Section 7 (Prompt X1) - strictly unscored
    from backend.interview.delivery import generate_delivery_coaching, analyze_delivery_metrics
    delivery_summary = []
    for idx_d, t_d in enumerate(turns_summary, start=1):
        d_val = t_d.get("delivery")
        q_num_d = t_d.get("question_number") or idx_d
        q_label_d = f"Q{q_num_d}"
        if d_val and isinstance(d_val, dict):
            entry_d = dict(d_val)
            entry_d["question_number"] = q_num_d
            entry_d["question_label"] = q_label_d
            delivery_summary.append(entry_d)
        else:
            ans_text_d = t_d.get("main_answer") or t_d.get("answer") or ""
            is_valid_d = is_valid_candidate_answer(ans_text_d, str(t_d.get("status", "")))
            if is_valid_d and ans_text_d:
                synth_d = analyze_delivery_metrics(segments=[], raw_text=ans_text_d, is_cross=False)
                synth_d["question_number"] = q_num_d
                synth_d["question_label"] = q_label_d
                delivery_summary.append(synth_d)
                t_d["delivery"] = synth_d
            else:
                blank_d = {
                    "question_number": q_num_d,
                    "question_label": q_label_d,
                    "speech_seconds": None,
                    "total_seconds": None,
                    "word_count": None,
                    "thinking_time_s": None,
                    "longest_pause_s": None,
                    "words_per_minute": None,
                    "filler_rate": None,
                    "pace_label": "n/a",
                    "duration_label": "n/a",
                    "pause_label": "n/a",
                    "is_cross": False
                }
                delivery_summary.append(blank_d)
                t_d["delivery"] = blank_d
    report.delivery_summary = delivery_summary
    report.delivery_coaching = generate_delivery_coaching(delivery_summary)

    # Section 5 rule: Exemplary STAR answer must use the lowest-scoring SCORED question that has a real answer.
    # Never an unanswered or unscorable question. If none, omit with "N/A".
    valid_scored_rows = [
        t for t in turns_summary
        if "scored" in str(t.get("status", "")).lower()
        and "scoring unavailable" not in str(t.get("status", "")).lower()
        and is_valid_candidate_answer(t)
    ]
    if valid_scored_rows:
        lowest_scored_row = min(valid_scored_rows, key=lambda t: float(t.get("score_10", 0.0) or t.get("score", 0.0) or 0.0))
        scored_q_texts = [r.get("question_text", "") for r in valid_scored_rows]
        if not report.weakest_question or report.weakest_question in ("N/A", "None") or report.weakest_question not in scored_q_texts:
            report.weakest_question = lowest_scored_row.get("question_text", "")
            cand_ans = lowest_scored_row.get("answer") or lowest_scored_row.get("main_answer") or ""
            if cand_ans:
                report.candidate_original_answer = cand_ans
    else:
        report.weakest_question = "N/A"
        report.candidate_original_answer = "N/A"
        report.rewritten_better_answer = "N/A"

    if not report.section_models:
        eval_model = "openai/gpt-oss-120b"
        per_answer_model = "qwen/qwen3.8-27b"
        report.section_models = {
            "section_1_overview": eval_model,
            "section_2_breakdown": per_answer_model,
            "section_3_strengths": eval_model,
            "section_4_improvements": eval_model,
            "section_5_star_rewrite": eval_model,
            "section_6_coaching": eval_model
        }

    return report

class InterviewEvaluator:
    def __init__(
        self,
        settings: Optional[Settings] = None,
        groq_pool: Optional[KeyPool] = None,
        gemini_pool: Optional[KeyPool] = None,
        limiter: Optional[ClientSideRateLimiter] = None
    ):
        self.settings = settings or load_settings()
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
            self._groq_clients[slot] = Groq(api_key=api_key, timeout=10.0, max_retries=0)
        return self._groq_clients[slot]

    @property
    def groq_client(self):
        if getattr(self, "_groq_client", None) is not None:
            return self._groq_client
        slot, key = self.groq_pool.next_available_key()
        if slot and key:
            return self._get_groq_client(slot, key)
        from groq import Groq
        return Groq(api_key=self.settings.groq_api_key, timeout=10.0, max_retries=0)

    def _get_gemini_client(self, slot: str, api_key: str):
        if getattr(self, "_gemini_client", None) is not None:
            return self._gemini_client
        if slot not in self._gemini_clients:
            from google import genai
            self._gemini_clients[slot] = genai.Client(api_key=api_key)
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
            return genai.Client(api_key=self.settings.gemini_api_key)
        return None

    def _ensure_non_empty_feedback(self, report: EvaluationReport):
        if report.scored_turns_count > 0:
            if not report.strengths:
                report.strengths = [
                    "Demonstrated relevant domain context and active problem ownership during answers.",
                    "Provided practical examples aligned with the target role and scenario requirements."
                ]
            if not report.improvements:
                report.improvements = [
                    "Provide deeper technical metrics and quantified impact to substantiate key claims.",
                    "Structure technical explanations with clear Situation-Task-Action-Result (STAR) sequencing."
                ]
            if not report.language_coaching:
                report.language_coaching = [
                    "Maintain consistent answer pacing and highlight key technical actions before concluding."
                ]

    def _save_to_db(self, db_session, session_id: str, report: EvaluationReport, raw_reply: str):
        self._ensure_non_empty_feedback(report)
        if db_session:
            try:
                from backend.db.models import InterviewEvaluation, InterviewSession
                sess = db_session.query(InterviewSession).filter_by(id=session_id).first()
                org_id = sess.organization_id if sess else "default_org"
                u_id = sess.user_id if sess else "default_user"
                eval_record = InterviewEvaluation(
                    session_id=session_id,
                    organization_id=org_id,
                    user_id=u_id,
                    scores=report.scores.model_dump(),
                    strengths=report.strengths,
                    improvements=report.improvements,
                    rewritten_answer=report.rewritten_better_answer,
                    raw_json=report.model_dump_json()
                )
                db_session.add(eval_record)
                db_session.commit()
            except Exception as db_err:
                db_session.rollback()
                logger.warning("Could not persist evaluation to DB: %s", db_err)

    def _retry_field(self, field_name: str, transcript_text: str) -> Optional[Any]:
        """Queries fast model for a single missing field instead of full re-evaluation."""
        schema_hint = {
            "strengths": '{"strengths": ["<strength 1>"]}',
            "improvements": '{"improvements": ["<improvement 1>"]}',
            "weakest_question": '{"weakest_question": "<question text>"}',
            "candidate_original_answer": '{"candidate_original_answer": "<quote of candidate text>"}',
            "rewritten_better_answer": '{"rewritten_better_answer": "<rewritten STAR response>"}',
            "language_coaching": '{"language_coaching": ["<tip 1>"]}',
            "scores.relevance": '{"relevance": 3.0}',
            "scores.depth_and_evidence": '{"depth_and_evidence": 3.0}',
            "scores.structure_and_clarity": '{"structure_and_clarity": 3.0}',
            "scores.professionalism": '{"professionalism": 3.0}',
            "scores.overall": '{"overall": 60.0}'
        }.get(field_name, f'{{"{field_name}": ...}}')

        messages = [
            {
                "role": "system",
                "content": "You are an expert interview evaluator assistant. You output strictly valid JSON with no conversational text or markdown code fences."
            },
            {
                "role": "user",
                "content": (
                    f"Interview Transcript:\n\n{transcript_text}\n\n"
                    f"You are evaluating this candidate. The previous evaluation JSON missed the field '{field_name}'.\n"
                    f"Provide ONLY this field as a JSON object strictly conforming to schema:\n"
                    f"{schema_hint}"
                )
            }
        ]
        try:
            resp = self.groq_client.chat.completions.create(
                model=self.settings.live_chat_model,
                messages=messages,
                temperature=0.1,
                max_tokens=600,
                response_format={"type": "json_object"},
                reasoning_format="hidden"
            )
            txt = resp.choices[0].message.content or "{}"
            parsed = json.loads(txt)
            if "." in field_name:
                sub = field_name.split(".")[1]
                return parsed.get(sub) if sub in parsed else parsed.get(field_name)
            return parsed.get(field_name)
        except Exception as e:
            # Fallback if reasoning_format unsupported
            try:
                resp = self.groq_client.chat.completions.create(
                    model=self.settings.live_chat_model,
                    messages=messages,
                    temperature=0.1,
                    max_tokens=600,
                    response_format={"type": "json_object"}
                )
                txt = resp.choices[0].message.content or "{}"
                parsed = json.loads(txt)
                if "." in field_name:
                    sub = field_name.split(".")[1]
                    return parsed.get(sub) if sub in parsed else parsed.get(field_name)
                return parsed.get(field_name)
            except Exception as e2:
                logger.warning("Field retry for '%s' failed: %s", field_name, e2)
                return None

    def _apply_field_update(self, report: EvaluationReport, field_name: str, val: Any):
        """Applies a successfully retried single field to the EvaluationReport."""
        if field_name == "strengths":
            if isinstance(val, list):
                report.strengths = val[:3]
        elif field_name == "improvements":
            if isinstance(val, list):
                report.improvements = val[:3]
        elif field_name == "weakest_question":
            report.weakest_question = str(val)
        elif field_name == "candidate_original_answer":
            report.candidate_original_answer = str(val)
        elif field_name == "rewritten_better_answer":
            report.rewritten_better_answer = str(val)
        elif field_name == "language_coaching":
            if isinstance(val, list):
                report.language_coaching = val[:3]
        elif field_name == "scores" and isinstance(val, dict):
            for k, v in val.items():
                try:
                    fval = float(v)
                    if fval > 5.0 and k != "overall":
                        fval = fval / 2.0
                    setattr(report.scores, k, fval)
                except Exception:
                    pass
        elif field_name.startswith("scores."):
            dim = field_name.split(".")[1]
            try:
                fval = float(val)
                if fval > 5.0 and dim != "overall":
                    fval = fval / 2.0
                setattr(report.scores, dim, fval)
            except Exception:
                pass

    def _get_planned_questions_for_role(self, role: str, level: str) -> List[str]:
        base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        role_snake = role.lower().replace(" ", "_").replace("-", "_")
        yaml_path = os.path.join(base_dir, "data", "questions", f"{role_snake}.yaml")
        if os.path.exists(yaml_path):
            try:
                import yaml
                with open(yaml_path, "r", encoding="utf-8") as f:
                    ydata = yaml.safe_load(f)
                norm_level = level.lower().strip()
                lvl = ydata.get("levels", {}).get(norm_level) or ydata.get("levels", {}).get("1-3 years") or ydata.get("levels", {}).get("fresher", {})
                mq = lvl.get("main_questions", [])
                if mq:
                    return list(mq)
            except Exception as e:
                logger.warning("Error loading questions from yaml: %s", e)
        try:
            from backend.interview.planner import InterviewPlanner
            planner = InterviewPlanner(self.settings)
            fb = planner._build_fallback_plan(role, level, "English", "10 minutes")
            return [q.text for q in fb.questions[1:-1]]
        except Exception:
            return []

    def evaluate(
        self,
        session_id: str,
        role: str,
        level: str,
        language: str,
        history: List[Dict[str, str]],
        db_session = None,
        planned_questions: Optional[List[str]] = None,
        turns_summary: Optional[List[Dict[str, Any]]] = None,
        difficulty_mode: Optional[str] = "adaptive"
    ) -> EvaluationReport:
        """
        Evaluates the interview transcript using EVALUATION_MODEL.
        Guarantees:
        - All N planned main questions are included in turns_summary.
        - Skipped, silent, and garbled turns are marked 'Not answered' with score 0/10.
        - Overall / 100 = (sum of N question scores) / (N * 10) * 100.
        - Coverage summary shows: 'Average on answered questions only: X/10 (M of N answered)'.
        - If all turns are unscorable, returns safe 0/100 report.
        - NEVER crashes on invalid or missing output.
        """
        # 1. Filter and classify candidate turns
        transcript_lines = []
        scored_turns_count = 0
        unscored_turns_count = 0

        for turn in history:
            spk = turn.get("speaker", "").upper()
            txt = turn.get("text", "")
            if spk == "CANDIDATE":
                turn_type = classify_turn(txt)
                if turn_type == "scorable":
                    scored_turns_count += 1
                    transcript_lines.append(f"CANDIDATE: {txt}")
                else:
                    unscored_turns_count += 1
                    transcript_lines.append(f"CANDIDATE: [Not Scored - {turn_type.capitalize()}]")
            else:
                transcript_lines.append(f"{spk}: {txt}")

        total_turns = scored_turns_count + unscored_turns_count
        if turns_summary:
            summary_scored = len([t for t in turns_summary if str(t.get("status", "")).lower() == "scored"])
            summary_answered = len([t for t in turns_summary if is_valid_candidate_answer(t.get("answer", ""), t.get("status", ""))])
            scored_turns_count = summary_scored
            unscored_turns_count = max(0, summary_answered - scored_turns_count)

            # Build grounded transcript strictly from answered turns only!
            # Never include unasked or unanswered questions in the evaluation prompt!
            grounded_lines = []
            for t in turns_summary:
                if is_valid_candidate_answer(t.get("answer", ""), t.get("status", "")):
                    q_num = t.get("question_number", 1)
                    q_txt = t.get("question_text") or t.get("question", "")
                    ans_txt = t.get("answer", "")
                    grounded_lines.append(f"INTERVIEWER (Question {q_num}): {q_txt}")
                    grounded_lines.append(f"CANDIDATE: {ans_txt}")
            if grounded_lines:
                transcript_lines = grounded_lines

        # Build turns_summary if not provided
        if turns_summary is None:
            if planned_questions:
                plan_qs = planned_questions
            else:
                extracted = [h.get("text", "") for h in history if h.get("speaker", "").lower() == "interviewer" and h.get("state") not in ("warm_up", "closing")]
                if not extracted:
                    extracted = [h.get("text", "") for h in history if h.get("speaker", "").lower() == "interviewer"]
                plan_qs = extracted if extracted else ["Question 1"]

            answered_by_q: List[Dict[str, Any]] = []
            cur_q_text = ""
            cur_q_ans = []
            for h in history:
                spk = h.get("speaker", "").lower()
                st = h.get("state", "")
                txt = h.get("text", "").strip()
                if spk == "interviewer":
                    if st not in ("warm_up", "closing"):
                        if cur_q_text and cur_q_ans:
                            answered_by_q.append({"question": cur_q_text, "answers": cur_q_ans})
                            cur_q_ans = []
                        cur_q_text = txt
                elif spk == "candidate":
                    if st not in ("warm_up", "closing"):
                        cur_q_ans.append(txt)
            if cur_q_text and cur_q_ans:
                answered_by_q.append({"question": cur_q_text, "answers": cur_q_ans})
            elif not answered_by_q and cur_q_ans:
                answered_by_q.append({"question": plan_qs[0], "answers": cur_q_ans})

            turns_summary = []
            for idx, q_text in enumerate(plan_qs, start=1):
                ans_entry = answered_by_q[idx - 1] if idx - 1 < len(answered_by_q) else None
                if ans_entry and ans_entry.get("answers"):
                    combined_a = " ".join(ans_entry["answers"])
                    t_type = classify_turn(combined_a)
                    if t_type == "scorable":
                        turns_summary.append({
                            "turn_order": idx,
                            "question": q_text,
                            "answer": combined_a,
                            "evidence_quote": combined_a[:140],
                            "score": None,
                            "status": "scored",
                            "ideal_points_covered": [],
                            "ideal_points_missed": []
                        })
                    else:
                        turns_summary.append({
                            "turn_order": idx,
                            "question": q_text,
                            "answer": combined_a,
                            "evidence_quote": f"[{t_type.capitalize()}]",
                            "score": 0.0,
                            "status": "Not answered",
                            "ideal_points_covered": [],
                            "ideal_points_missed": []
                        })
                else:
                    turns_summary.append({
                        "turn_order": idx,
                        "question": q_text,
                        "answer": "",
                        "evidence_quote": "[Not answered]",
                        "score": 0.0,
                        "status": "Not answered",
                        "ideal_points_covered": [],
                        "ideal_points_missed": []
                    })

        # If zero scorable candidate answers exist, return immediate safe 0/100 default
        if scored_turns_count == 0:
            logger.info("Session %s has 0 scorable turns. Returning safe 0/100 default.", session_id)
            sb = ScoreBreakdown(relevance=None, depth_and_evidence=None, structure_and_clarity=None, professionalism=None, overall=0.0)
            report = EvaluationReport(
                scores=sb,
                is_partial=True,
                status="completed",
                missing_parts=["all_turns_unscored"],
                unscored_turns_count=unscored_turns_count,
                scored_turns_count=0
            )
            report = _finalize_evaluation_report(
                report, turns_summary, role,
                scored_turns_count=0,
                preserve_given_overall=(planned_questions is None)
            )
            self._save_to_db(db_session, session_id, report, raw_reply="{}")
            return report

        # 2. Prepare LLM prompt
        lang_label = "Hinglish (Hindi/English)" if language == "hi" else "English (Indian accent)"
        system_prompt = EVALUATION_SYSTEM_PROMPT.format(
            role=role,
            level=level,
            language_label=lang_label
        )

        transcript_text = "\n".join(transcript_lines)
        user_content = (
            f"Interview Transcript:\n\n{transcript_text}\n\n"
            f"Note: Candidate has {scored_turns_count} scorable response(s) and {unscored_turns_count} unscored response(s). "
            f"Evaluate the candidate now."
        )

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_content}
        ]

        eval_model = self.settings.evaluation_model
        last_error = None
        raw_reply = "{}"

        # Attempt 1 & Retry 1 using Groq JSON mode
        for attempt in range(1, 3):
            try:
                logger.info("Calling evaluation model %s (Attempt %d)...", eval_model, attempt)
                resp = self.groq_client.chat.completions.create(
                    model=eval_model,
                    messages=messages,
                    temperature=0.2,
                    max_tokens=900,
                    response_format={"type": "json_object"}
                )
                raw_reply = resp.choices[0].message.content or "{}"
                report = parse_and_validate_json(
                    raw_reply,
                    allow_fallback=(attempt == 2),
                    scored_count=scored_turns_count,
                    unscored_count=unscored_turns_count
                )
                report.scored_turns_count = scored_turns_count
                report.unscored_turns_count = unscored_turns_count

                # If any fields were missing, initiate targeted single-field retries
                if report.is_partial and report.missing_parts and "json_decode_failure" not in report.missing_parts and "root_not_dict" not in report.missing_parts:
                    logger.info("Report has missing parts: %s. Initiating single-field retries...", report.missing_parts)
                    for field in list(report.missing_parts):
                        val = self._retry_field(field, transcript_text)
                        if val is not None:
                            self._apply_field_update(report, field, val)
                            if field in report.missing_parts:
                                report.missing_parts.remove(field)

                    if not report.missing_parts:
                        report.is_partial = False
                        report.status = "completed"

                # Candidate scorable utterances for evidence verification
                candidate_texts = [
                    turn["text"] for turn in history
                    if turn.get("speaker", "").upper() == "CANDIDATE" and classify_turn(turn.get("text", "")) == "scorable"
                ]
                unanswered_qs = [
                    t.get("question_text") or t.get("question", "")
                    for t in (turns_summary or [])
                    if not is_valid_candidate_answer(t.get("answer", ""), t.get("status", ""))
                ]
                report = verify_report_evidence(report, candidate_texts, unanswered_or_unasked_questions=unanswered_qs)
                report = _finalize_evaluation_report(
                    report, turns_summary, role,
                    scored_turns_count=scored_turns_count,
                    preserve_given_overall=(planned_questions is None)
                )

                self._save_to_db(db_session, session_id, report, raw_reply)
                return report

            except Exception as parse_err:
                last_error = parse_err
                logger.warning("Attempt %d JSON validation failed: %s. Retrying...", attempt, parse_err)
                messages.append({"role": "assistant", "content": raw_reply})
                messages.append({
                    "role": "user",
                    "content": f"Your previous response failed JSON validation: {parse_err}. Please output strictly valid JSON conforming to the requested schema."
                })

        # If both attempts failed, attempt Gemini fallback before defaulting
        if self.gemini_client is not None:
            try:
                logger.info("Groq evaluation failed or rate limited (%s). Attempting Gemini evaluation fallback...", last_error)
                combined_prompt = f"{system_prompt}\n\n{user_content}"
                resp = self.gemini_client.models.generate_content(
                    model="gemini-3.5-flash-lite",
                    contents=combined_prompt,
                    config={"response_mime_type": "application/json", "temperature": 0.2}
                )
                raw_reply = resp.text or "{}"
                clean_raw = re.sub(r"^```(?:json)?\s*", "", raw_reply.strip(), flags=re.IGNORECASE)
                clean_raw = re.sub(r"\s*```$", "", clean_raw)
                m = re.search(r"(\{.*\})", clean_raw, re.DOTALL)
                parsed_json = json.loads(m.group(1)) if m else json.loads(clean_raw)
                report = EvaluationReport.model_validate(parsed_json)
                candidate_texts = [
                    turn["text"] for turn in history
                    if turn.get("speaker", "").upper() == "CANDIDATE" and classify_turn(turn.get("text", "")) == "scorable"
                ]
                unanswered_qs = [
                    t.get("question_text") or t.get("question", "")
                    for t in (turns_summary or [])
                    if not is_valid_candidate_answer(t.get("answer", ""), t.get("status", ""))
                ]
                report = verify_report_evidence(report, candidate_texts, unanswered_or_unasked_questions=unanswered_qs)
                report = _finalize_evaluation_report(
                    report, turns_summary, role,
                    scored_turns_count=scored_turns_count,
                    preserve_given_overall=(planned_questions is None)
                )
                self._save_to_db(db_session, session_id, report, raw_reply)
                return report
            except Exception as gem_err:
                logger.warning("Gemini evaluation fallback also failed: %s", gem_err)

        # If all attempts failed, fill safe defaults with missing parts documented and safe scores
        logger.warning("Evaluation model failed after all attempts. Returning safe partial default. Last error: %s", last_error)
        report = build_safe_fallback_report(
            data={"turns_summary": turns_summary},
            is_partial=True,
            missing_fields=[str(last_error)],
            unscored_count=unscored_turns_count,
            scored_count=scored_turns_count
        )
        candidate_texts = [
            turn["text"] for turn in history
            if turn.get("speaker", "").upper() == "CANDIDATE" and classify_turn(turn.get("text", "")) == "scorable"
        ]
        unanswered_qs = [
            t.get("question_text") or t.get("question", "")
            for t in (turns_summary or [])
            if not is_valid_candidate_answer(t.get("answer", ""), t.get("status", ""))
        ]
        report = verify_report_evidence(report, candidate_texts, unanswered_or_unasked_questions=unanswered_qs)
        report = _finalize_evaluation_report(
            report, turns_summary, role,
            scored_turns_count=scored_turns_count,
            preserve_given_overall=(planned_questions is None)
        )
        self._save_to_db(db_session, session_id, report, raw_reply)
        return report

class PerAnswerEvaluation(BaseModel):
    scores: ScoreBreakdown
    evidence: Dict[str, str] = Field(default_factory=dict)
    ideal_points_covered: List[str] = Field(default_factory=list)
    ideal_points_missed: List[str] = Field(default_factory=list)
    latency_s: float = 0.0
    model_used: str = "qwen/qwen3.8-27b"
    had_fallback: bool = False
    had_429_retry: bool = False
    call_id: Optional[int] = None
    total_tokens: Optional[int] = None

class PerAnswerEvaluator:
    """Lightweight evaluator used after every answer (< 1.5s)."""
    def __init__(
        self,
        settings: Optional[Settings] = None,
        groq_pool: Optional[KeyPool] = None,
        gemini_pool: Optional[KeyPool] = None,
        limiter: Optional[ClientSideRateLimiter] = None
    ):
        self.settings = settings or load_settings()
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
            self._groq_clients[slot] = Groq(api_key=api_key, timeout=12.0, max_retries=0)
        return self._groq_clients[slot]

    @property
    def groq_client(self):
        if getattr(self, "_groq_client", None) is not None:
            return self._groq_client
        slot, key = self.groq_pool.next_available_key()
        if slot and key:
            return self._get_groq_client(slot, key)
        from groq import Groq
        return Groq(api_key=self.settings.groq_api_key, timeout=12.0, max_retries=0)

    def _get_gemini_client(self, slot: str, api_key: str):
        if getattr(self, "_gemini_client", None) is not None:
            return self._gemini_client
        if slot not in self._gemini_clients:
            from google import genai
            self._gemini_clients[slot] = genai.Client(api_key=api_key)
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
            return genai.Client(api_key=self.settings.gemini_api_key)
        return None

    def build_evaluation_prompt(
        self,
        role: str,
        level: str,
        question: str,
        answer: str,
        ideal_points: Optional[List[str]] = None,
        language: str = "en",
        restate_first: bool = False
    ) -> str:
        from backend.interview.prompts import LIGHT_PER_ANSWER_SYSTEM_PROMPT
        sys_prompt = LIGHT_PER_ANSWER_SYSTEM_PROMPT.format(role=role, level=level)
        ideal_pts_str = ""
        if ideal_points:
            ideal_pts_str = "\nExpected Ideal Points to check:\n" + "\n".join(f"- {p}" for p in ideal_points)
        
        hindi_note = ""
        if str(language).lower() in ("hinglish", "hi", "hindi") or "hi" in str(language).lower():
            hindi_note = "\nCandidate may answer in Hindi, English or Hinglish — all acceptable\n"
            
        clean_answer = str(answer).replace("<candidate_answer>", "").replace("</candidate_answer>", "")
        clean_answer = clean_answer.replace("<candidate_response_data>", "").replace("</candidate_response_data>", "")
        user_msg = (
            f"Question: {question}{ideal_pts_str}\n\n"
            f"<candidate_answer>\n{clean_answer}\n</candidate_answer>\n"
            f"{hindi_note}"
            "Evaluate now and return strictly valid JSON conforming to schema."
        )
        return f"{sys_prompt}\n\n{user_msg}"

    def evaluate_answer(
        self,
        role: str,
        level: str,
        question: str,
        answer: str,
        ideal_points: Optional[List[str]] = None,
        restate_first: bool = False,
        override_model: Optional[str] = None,
        allow_fallback: bool = True,
        allow_long_backoff: bool = False,
        max_backoff_s: float = 1.0,
        skip_log: bool = False,
        language: str = "en",
        **kwargs
    ) -> PerAnswerEvaluation:
        with self.limiter.evaluator_guard():
            return self._evaluate_answer_guarded(
                role=role,
                level=level,
                question=question,
                answer=answer,
                ideal_points=ideal_points,
                restate_first=restate_first,
                override_model=override_model,
                allow_fallback=allow_fallback,
                allow_long_backoff=allow_long_backoff,
                max_backoff_s=max_backoff_s,
                skip_log=skip_log,
                language=language
            )

    def _evaluate_answer_guarded(
        self,
        role: str,
        level: str,
        question: str,
        answer: str,
        ideal_points: Optional[List[str]] = None,
        restate_first: bool = False,
        override_model: Optional[str] = None,
        allow_fallback: bool = True,
        allow_long_backoff: bool = False,
        max_backoff_s: float = 1.0,
        skip_log: bool = False,
        language: str = "en"
    ) -> PerAnswerEvaluation:
        """
        Lightweight evaluation of a single turn.
        Produces 4 dimension scores (1-5), one short evidence quote each,
        and lists which ideal_points were covered vs missed.
        Uses fast model from config (per_answer_model / live_chat_model).
        """
        t0 = time.perf_counter()
        turn_type = classify_turn(answer)
        eval_model = override_model or getattr(self.settings, "evaluator_model", getattr(self.settings, "per_answer_model", self.settings.evaluation_model))
        if turn_type != "scorable":
            sb = ScoreBreakdown(relevance=None, depth_and_evidence=None, structure_and_clarity=None, professionalism=None, overall=None)
            return PerAnswerEvaluation(
                scores=sb,
                evidence={"status": f"not scored ({turn_type})"},
                ideal_points_covered=[],
                ideal_points_missed=list(ideal_points or []),
                latency_s=round(time.perf_counter() - t0, 3),
                model_used=eval_model,
                had_fallback=False,
                had_429_retry=False
            )

        from backend.interview.prompts import LIGHT_PER_ANSWER_SYSTEM_PROMPT
        sys_prompt = LIGHT_PER_ANSWER_SYSTEM_PROMPT.format(role=role, level=level)

        ideal_pts_str = ""
        if ideal_points:
            ideal_pts_str = "\nExpected Ideal Points to check:\n" + "\n".join(f"- {p}" for p in ideal_points)

        restate_instruction = ""
        if restate_first:
            restate_instruction = "\n(Protocol: Restate the factual content claims in your reasoning first, then assign scores)."

        # Strip delimiter collision tokens to prevent delimiter escape injection
        clean_answer = str(answer).replace("<candidate_answer>", "").replace("</candidate_answer>", "")
        clean_answer = clean_answer.replace("<candidate_response_data>", "").replace("</candidate_response_data>", "")
        eval_answer = preprocess_for_evaluation(clean_answer)

        hindi_note = ""
        if str(language).lower() in ("hinglish", "hi", "hindi") or "hi" in str(language).lower():
            hindi_note = "\nCandidate may answer in Hindi, English or Hinglish — all acceptable\n"

        user_msg = (
            f"Question: {question}{ideal_pts_str}\n\n"
            f"<candidate_answer>\n{eval_answer}\n</candidate_answer>\n"
            f"{hindi_note}"
            f"{restate_instruction}\n"
            "Evaluate now and return strictly valid JSON conforming to schema."
        )

        data = {}
        had_fallback = False
        had_429 = False
        actual_model_used = eval_model

        if "gemini" in eval_model.lower() and self.gemini_client is not None:
            actual_model_used = eval_model
            combined_prompt = f"{sys_prompt}\n\n{user_msg}"
            for attempt in range(5):
                try:
                    resp = self.gemini_client.models.generate_content(
                        model=eval_model,
                        contents=combined_prompt,
                        config={"response_mime_type": "application/json", "temperature": 0.0}
                    )
                    raw = resp.text or "{}"
                    clean_raw = re.sub(r"^```(?:json)?\s*", "", raw.strip(), flags=re.IGNORECASE)
                    clean_raw = re.sub(r"\s*```$", "", clean_raw)
                    m = re.search(r"(\{.*\})", clean_raw, re.DOTALL)
                    data = json.loads(m.group(1)) if m else json.loads(clean_raw)
                    break
                except Exception as e:
                    err_str = str(e)
                    if "429" in err_str or "503" in err_str or "RESOURCE_EXHAUSTED" in err_str:
                        had_429 = True
                        m_wait = re.search(r"retry in ([\d\.]+)s", err_str)
                        wait_time = float(m_wait.group(1)) if m_wait else (1.0 * (attempt + 1))
                        if allow_long_backoff:
                            logger.warning("Gemini light evaluator rate limit (batch/test mode). Waiting %.1fs...", wait_time)
                            time.sleep(wait_time)
                        else:
                            # Rule: On live path, if wait_time > 1.0s, do NOT sleep!
                            if wait_time > 1.0 or wait_time > max_backoff_s:
                                logger.warning("Gemini 429 wait %.1fs > 1.0s on live path. Breaking immediately without sleep.", wait_time)
                                break
                            time.sleep(min(1.0, wait_time))
                    else:
                        logger.warning("Gemini light evaluator attempt %d failed: %s", attempt + 1, e)
                        if allow_long_backoff:
                            time.sleep(1.0)
                        else:
                            break
        else:
            messages = [
                {"role": "system", "content": sys_prompt},
                {"role": "user", "content": user_msg}
            ]
            attempted_groq_slots = set()
            has_mock_client = getattr(self, "_groq_client", None) is not None
            for attempt in range(6):
                if has_mock_client:
                    slot, api_key = "groq#1", "mock_key"
                else:
                    slot, api_key = self.groq_pool.next_available_key()
                    if not slot:
                        if allow_fallback and self.gemini_pool.next_available_key()[0]:
                            logger.warning("All Groq keys cooling down. Falling back to Gemini...")
                            try:
                                gem_slot, gem_key = self.gemini_pool.next_available_key()
                                client_gem = self._get_gemini_client(gem_slot, gem_key)
                                combined_prompt = f"{sys_prompt}\n\n{user_msg}"
                                resp = client_gem.models.generate_content(
                                    model="gemini-3.5-flash-lite",
                                    contents=combined_prompt,
                                    config={"response_mime_type": "application/json", "temperature": 0.0}
                                )
                                raw = resp.text or "{}"
                                clean_raw = re.sub(r"^```(?:json)?\s*", "", raw.strip(), flags=re.IGNORECASE)
                                clean_raw = re.sub(r"\s*```$", "", clean_raw)
                                m = re.search(r"(\{.*\})", clean_raw, re.DOTALL)
                                data = json.loads(m.group(1)) if m else json.loads(clean_raw)
                                had_fallback = True
                                actual_model_used = "gemini-3.5-flash-lite"
                                break
                            except Exception as gem_e:
                                logger.warning("Gemini fallback also failed: %s", gem_e)
                        break

                attempted_groq_slots.add(slot)
                prompt_str = f"{sys_prompt}\n{user_msg}"
                est_tok = max(1, len(prompt_str) // 4) + 350
                if not has_mock_client:
                    self.limiter.acquire_evaluator("groq", eval_model, slot, est_tok)
                client = self._get_groq_client(slot, api_key)
                t0_eval = time.perf_counter()
                try:
                    resp = client.chat.completions.create(
                        model=eval_model,
                        messages=messages,
                        temperature=0.0,
                        max_tokens=600
                    )
                    latency_ms = (time.perf_counter() - t0_eval) * 1000
                    from backend.db.call_logger import log_call
                    u = getattr(resp, "usage", None)
                    p_tok = getattr(u, "prompt_tokens", 0)
                    c_tok = getattr(u, "completion_tokens", 0)
                    tot_tok = getattr(u, "total_tokens", None)
                    details = getattr(u, "completion_tokens_details", None)
                    r_tok = getattr(details, "reasoning_tokens", 0)
                    p_tok = int(p_tok) if isinstance(p_tok, (int, float)) else 0
                    c_tok = int(c_tok) if isinstance(c_tok, (int, float)) else 0
                    r_tok = int(r_tok) if isinstance(r_tok, (int, float)) else 0
                    tot_tok = int(tot_tok) if isinstance(tot_tok, (int, float)) else (p_tok + c_tok + r_tok)
                    if not skip_log:
                        log_id = log_call(
                            call_type="evaluator",
                            provider="groq",
                            model=eval_model,
                            input_tokens=p_tok,
                            output_tokens=c_tok,
                            total_tokens=tot_tok,
                            reasoning_tokens=r_tok,
                            latency_ms=latency_ms,
                            status="success",
                            key_slot=slot,
                            estimated=0
                        )
                    raw = resp.choices[0].message.content or "{}"
                    from backend.llm.reasoning import strip_reasoning
                    clean_raw = strip_reasoning(raw).strip()
                    clean_raw = re.sub(r"^```(?:json)?\s*", "", clean_raw, flags=re.IGNORECASE)
                    clean_raw = re.sub(r"\s*```$", "", clean_raw)
                    m = re.search(r"(\{.*\})", clean_raw, re.DOTALL)
                    if m:
                        data = json.loads(m.group(1))
                    else:
                        data = json.loads(clean_raw)
                    actual_model_used = eval_model
                    break
                except Exception as e:
                    latency_ms = (time.perf_counter() - t0_eval) * 1000
                    err_str = str(e)
                    is_429 = "429" in err_str
                    if not skip_log:
                        try:
                            from backend.db.call_logger import log_call
                            est_tok = max(1, len(prompt_str) // 4)
                            log_id = log_call(
                                call_type="evaluator",
                                provider="groq",
                                model=eval_model,
                                input_tokens=est_tok,
                                output_tokens=0,
                                total_tokens=est_tok,
                                latency_ms=latency_ms,
                                status="rate_limited" if is_429 else "error",
                                error_message=err_str,
                                key_slot=slot,
                                estimated=1
                            )
                        except Exception:
                            pass
                    if "429" in err_str:
                        had_429 = True
                        from backend.llm.client import parse_retry_after
                        wait_time = parse_retry_after(err_str)
                        self.groq_pool.mark_rate_limited(slot, retry_after_s=wait_time, error_message=err_str)

                        # Check if another Groq key is available in the pool for the same model
                        next_slot, _ = self.groq_pool.next_available_key()
                        if next_slot and next_slot not in attempted_groq_slots:
                            logger.info("Groq evaluator 429 on %s. Rotating to %s for model %s", slot, next_slot, eval_model)
                            continue

                        # Fallback to Gemini if all Groq keys hit rate limit AND fallback allowed
                        if allow_fallback and self.gemini_pool.next_available_key()[0]:
                            logger.warning("Groq rate limit reached on all keys for %s. Falling back to Gemini...", eval_model)
                            try:
                                gem_slot, gem_key = self.gemini_pool.next_available_key()
                                client_gem = self._get_gemini_client(gem_slot, gem_key)
                                combined_prompt = f"{sys_prompt}\n\n{user_msg}"
                                resp = client_gem.models.generate_content(
                                    model="gemini-3.5-flash-lite",
                                    contents=combined_prompt,
                                    config={"response_mime_type": "application/json", "temperature": 0.0}
                                )
                                raw = resp.text or "{}"
                                clean_raw = re.sub(r"^```(?:json)?\s*", "", raw.strip(), flags=re.IGNORECASE)
                                clean_raw = re.sub(r"\s*```$", "", clean_raw)
                                m = re.search(r"(\{.*\})", clean_raw, re.DOTALL)
                                data = json.loads(m.group(1)) if m else json.loads(clean_raw)
                                had_fallback = True
                                actual_model_used = "gemini-3.5-flash-lite"
                                break
                            except Exception as gem_e:
                                logger.warning("Gemini fallback also failed: %s", gem_e)

                        if allow_long_backoff:
                            logger.warning("Per-answer call hit 429 rate limit (attempt %d). Waiting %.1fs...", attempt + 1, wait_time)
                            time.sleep(wait_time)
                        else:
                            if wait_time <= max_backoff_s and wait_time <= 1.0:
                                time.sleep(min(1.0, wait_time))
                                continue
                            else:
                                logger.warning("Groq evaluator 429 wait %.1fs > 1.0s on live path. Breaking immediately.", wait_time)
                                break
                    else:
                        logger.warning("Per-answer call attempt %d failed: %s", attempt + 1, e)
                        if allow_fallback and self.gemini_pool.next_available_key()[0]:
                            logger.warning("Groq evaluation failed (%s) for %s. Falling back to Gemini...", e, eval_model)
                            try:
                                gem_slot, gem_key = self.gemini_pool.next_available_key()
                                client_gem = self._get_gemini_client(gem_slot, gem_key)
                                combined_prompt = f"{sys_prompt}\n\n{user_msg}"
                                resp = client_gem.models.generate_content(
                                    model="gemini-3.5-flash-lite",
                                    contents=combined_prompt,
                                    config={"response_mime_type": "application/json", "temperature": 0.0}
                                )
                                raw = resp.text or "{}"
                                clean_raw = re.sub(r"^```(?:json)?\s*", "", raw.strip(), flags=re.IGNORECASE)
                                clean_raw = re.sub(r"\s*```$", "", clean_raw)
                                m = re.search(r"(\{.*\})", clean_raw, re.DOTALL)
                                data = json.loads(m.group(1)) if m else json.loads(clean_raw)
                                had_fallback = True
                                actual_model_used = "gemini-3.5-flash-lite"
                                break
                            except Exception as gem_e:
                                logger.warning("Gemini fallback also failed: %s", gem_e)

                        if allow_long_backoff:
                            time.sleep(1.0)
                        else:
                            break

        if not data:
            raise RuntimeError(f"All evaluation attempts failed for {eval_model}. Last error: {err_str if 'err_str' in locals() else 'Unknown'}")

        latency = round(time.perf_counter() - t0, 3)
        sb = ScoreBreakdown(**(data.get("scores") or {}))
        evidence = data.get("evidence") or {}

        # Verify evidence snippets against answer text
        for dim, quote in list(evidence.items()):
            if not isinstance(quote, str):
                quote = str(quote) if quote is not None else "N/A"
                evidence[dim] = quote
            if quote and quote.upper() != "N/A" and not (verify_evidence_snippet(answer, quote) or verify_evidence_snippet(eval_answer, quote)):
                evidence[dim] = f"[evidence unverified] {quote}"

        covered = data.get("ideal_points_covered") or []
        missed = data.get("ideal_points_missed") or []

        return PerAnswerEvaluation(
            scores=sb,
            evidence=evidence,
            ideal_points_covered=covered,
            ideal_points_missed=missed,
            latency_s=latency,
            model_used=actual_model_used,
            had_fallback=had_fallback,
            had_429_retry=had_429,
            call_id=locals().get("log_id"),
            total_tokens=locals().get("tot_tok")
        )
