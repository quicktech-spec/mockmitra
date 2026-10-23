import json
import re
import time
import logging
from typing import List, Dict, Optional, Any
from pydantic import BaseModel, Field, model_validator
from backend.config import Settings, load_settings
from backend.interview.prompts import EVALUATION_SYSTEM_PROMPT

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
                    # If model outputs on 1-10 scale, scale down to 1-5
                    if fval > 5.0:
                        fval = fval / 2.0
                    fval = max(1.0, min(5.0, fval))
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
                # If model outputs 0-10 scale, scale up to 0-100
                if fov <= 10.0:
                    fov = fov * 10.0
                fov = max(0.0, min(100.0, fov))
                normalized["overall"] = round(fov, 1)
            except (ValueError, TypeError):
                if scored_dims:
                    avg_dim = sum(scored_dims) / len(scored_dims)
                    normalized["overall"] = round(max(0.0, min(100.0, ((avg_dim - 1.0) / 4.0) * 100.0)), 1)
                else:
                    normalized["overall"] = None
        else:
            if scored_dims:
                avg_dim = sum(scored_dims) / len(scored_dims)
                normalized["overall"] = round(max(0.0, min(100.0, ((avg_dim - 1.0) / 4.0) * 100.0)), 1)
            else:
                normalized["overall"] = None

        return normalized

class EvaluationReport(BaseModel):
    scores: ScoreBreakdown
    strengths: List[str] = Field(default_factory=list)
    improvements: List[str] = Field(default_factory=list)
    weakest_question: str = Field(default="N/A")
    candidate_original_answer: str = Field(default="N/A")
    rewritten_better_answer: str = Field(default="N/A")
    language_coaching: List[str] = Field(default_factory=list)
    is_partial: bool = Field(default=False)
    status: str = Field(default="completed")
    coverage_summary: str = Field(default="")
    missing_parts: List[str] = Field(default_factory=list)
    unscored_turns_count: int = Field(default=0)
    scored_turns_count: int = Field(default=0)
    turns_summary: List[Dict[str, Any]] = Field(default_factory=list)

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

def build_safe_fallback_report(
    data: Optional[Dict[str, Any]] = None,
    is_partial: bool = True,
    missing_fields: Optional[List[str]] = None,
    unscored_count: int = 0,
    scored_count: int = 0
) -> EvaluationReport:
    """Constructs a safe EvaluationReport without made-up numbers."""
    raw_data = data or {}
    scores_dict = raw_data.get("scores", {}) if isinstance(raw_data.get("scores"), dict) else {}

    # Unscored fields remain None ("not scored"), NEVER made-up numbers!
    sb = ScoreBreakdown(
        relevance=scores_dict.get("relevance"),
        depth_and_evidence=scores_dict.get("depth_and_evidence"),
        structure_and_clarity=scores_dict.get("structure_and_clarity"),
        professionalism=scores_dict.get("professionalism"),
        overall=scores_dict.get("overall")
    )

    total_turns = scored_count + unscored_count
    coverage = f"Score based on {scored_count} of {total_turns} candidate answers ({unscored_count} unscored)" if total_turns > 0 else "No candidate turns"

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
    if scored_count > 0:
        if not strengths:
            strengths = [
                "Demonstrated relevant domain context and active problem ownership during answers.",
                "Provided practical examples aligned with the target role and scenario requirements."
            ]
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
        scored_turns_count=scored_count,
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

def verify_report_evidence(report: EvaluationReport, candidate_turns: List[str]) -> EvaluationReport:
    """
    Verifies that candidate_original_answer and quoted evidence in strengths/improvements
    actually exist in candidate utterances. Flags unverified quotes as '[evidence unverified]'.
    """
    candidate_corpus = " ".join(candidate_turns)
    
    # 1. Verify candidate_original_answer
    if report.candidate_original_answer and report.candidate_original_answer.upper() != "N/A":
        if not verify_evidence_snippet(candidate_corpus, report.candidate_original_answer):
            report.candidate_original_answer = f"[evidence unverified] {report.candidate_original_answer}"
    
    # 2. Verify direct quotes in strengths and improvements
    for i, st in enumerate(report.strengths):
        quotes = re.findall(r'["\'](.*?)["\']', st)
        for q in quotes:
            if len(q.split()) >= 2 and not verify_evidence_snippet(candidate_corpus, q):
                report.strengths[i] = st.replace(f'"{q}"', f'"{q}" [evidence unverified]').replace(f"'{q}'", f"'{q}' [evidence unverified]")
                
    for i, imp in enumerate(report.improvements):
        quotes = re.findall(r'["\'](.*?)["\']', imp)
        for q in quotes:
            if len(q.split()) >= 2 and not verify_evidence_snippet(candidate_corpus, q):
                report.improvements[i] = imp.replace(f'"{q}"', f'"{q}" [evidence unverified]').replace(f"'{q}'", f"'{q}' [evidence unverified]")
                
    return report

class InterviewEvaluator:
    def __init__(self, settings: Optional[Settings] = None):
        self.settings = settings or load_settings()
        self._groq_client = None
        self._gemini_client = None

    @property
    def groq_client(self):
        if self._groq_client is None:
            from groq import Groq
            self._groq_client = Groq(api_key=self.settings.groq_api_key, timeout=10.0, max_retries=0)
        return self._groq_client

    @property
    def gemini_client(self):
        if self._gemini_client is None:
            if self.settings.gemini_api_key:
                from google import genai
                self._gemini_client = genai.Client(api_key=self.settings.gemini_api_key)
        return self._gemini_client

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

    def evaluate(
        self,
        session_id: str,
        role: str,
        level: str,
        language: str,
        history: List[Dict[str, str]],
        db_session = None
    ) -> EvaluationReport:
        """
        Evaluates the interview transcript using EVALUATION_MODEL.
        Guarantees:
        - Skipped, silent, and garbled turns are filtered and marked 'not scored'.
        - If all turns are unscorable or fields are missing after retry, fills safe defaults (scores=None, missing fields logged) and flags as 'partial'.
        - Reports coverage summary ("based on X of Y answers").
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
        coverage = f"Score based on {scored_turns_count} of {total_turns} candidate answers ({unscored_turns_count} unscored)"

        # Build per-question turns summary
        turns_summary: List[Dict[str, Any]] = []
        cur_q = None
        q_order = 1
        for h in history:
            spk = h.get("speaker", "").lower()
            txt = h.get("text", "").strip()
            state = h.get("state", "")
            if spk == "interviewer":
                cur_q = txt
            elif spk == "candidate":
                t_type = classify_turn(txt)
                turns_summary.append({
                    "turn_order": q_order,
                    "question": cur_q or f"Question {q_order}",
                    "answer": txt,
                    "evidence_quote": txt[:140] if t_type == "scorable" else f"[{t_type.capitalize()}]",
                    "status": t_type,
                    "state": state
                })
                q_order += 1

        # If zero scorable candidate answers exist, return immediate safe partial report with None scores
        if scored_turns_count == 0:
            logger.info("Session %s has 0 scorable turns. Returning safe partial default.", session_id)
            report = build_safe_fallback_report(
                data={"turns_summary": turns_summary},
                is_partial=True,
                missing_fields=["all_turns_unscored"],
                unscored_count=unscored_turns_count,
                scored_count=0
            )
            report.coverage_summary = coverage
            report.turns_summary = turns_summary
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
                report.coverage_summary = coverage

                # If any fields were missing, initiate targeted single-field retries
                if report.is_partial and report.missing_parts and "json_decode_failure" not in report.missing_parts and "root_not_dict" not in report.missing_parts:
                    logger.info("Report has missing parts: %s. Initiating single-field retries...", report.missing_parts)
                    for field in list(report.missing_parts):
                        val = self._retry_field(field, transcript_text)
                        if val is not None:
                            self._apply_field_update(report, field, val)
                            if field in report.missing_parts:
                                report.missing_parts.remove(field)

                    # Recheck if all 4 dimensions are now present to compute overall if missing
                    dims = [report.scores.relevance, report.scores.depth_and_evidence, report.scores.structure_and_clarity, report.scores.professionalism]
                    if report.scores.overall is None and all(d is not None for d in dims):
                        report.scores.overall = round((sum(dims) / 20.0) * 100.0, 1)
                        if "scores.overall" in report.missing_parts:
                            report.missing_parts.remove("scores.overall")

                    if not report.missing_parts:
                        report.is_partial = False
                        report.status = "completed"

                # Candidate scorable utterances for evidence verification
                candidate_texts = [
                    turn["text"] for turn in history
                    if turn.get("speaker", "").upper() == "CANDIDATE" and classify_turn(turn.get("text", "")) == "scorable"
                ]
                report = verify_report_evidence(report, candidate_texts)
                report.turns_summary = turns_summary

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
                report.coverage_summary = coverage
                candidate_texts = [
                    turn["text"] for turn in history
                    if turn.get("speaker", "").upper() == "CANDIDATE" and classify_turn(turn.get("text", "")) == "scorable"
                ]
                report = verify_report_evidence(report, candidate_texts)
                report.turns_summary = turns_summary
                self._save_to_db(db_session, session_id, report, raw_reply)
                return report
            except Exception as gem_err:
                logger.warning("Gemini evaluation fallback also failed: %s", gem_err)

        # If all attempts failed, fill safe defaults with missing parts documented and None scores
        logger.warning("Evaluation model failed after all attempts. Returning safe partial default. Last error: %s", last_error)
        report = build_safe_fallback_report(
            data={"turns_summary": turns_summary},
            is_partial=True,
            missing_fields=[str(last_error)],
            unscored_count=unscored_turns_count,
            scored_count=scored_turns_count
        )
        report.coverage_summary = coverage
        report.turns_summary = turns_summary
        candidate_texts = [
            turn["text"] for turn in history
            if turn.get("speaker", "").upper() == "CANDIDATE" and classify_turn(turn.get("text", "")) == "scorable"
        ]
        report = verify_report_evidence(report, candidate_texts)
        self._save_to_db(db_session, session_id, report, raw_reply)
        return report

class PerAnswerEvaluation(BaseModel):
    scores: ScoreBreakdown
    evidence: Dict[str, str] = Field(default_factory=dict)
    ideal_points_covered: List[str] = Field(default_factory=list)
    ideal_points_missed: List[str] = Field(default_factory=list)
    latency_s: float = 0.0

class PerAnswerEvaluator:
    """Lightweight evaluator used after every answer (< 1.5s)."""
    def __init__(self, settings: Optional[Settings] = None):
        self.settings = settings or load_settings()
        self._groq_client = None
        self._gemini_client = None

    @property
    def groq_client(self):
        if self._groq_client is None:
            from groq import Groq
            self._groq_client = Groq(api_key=self.settings.groq_api_key, timeout=12.0)
        return self._groq_client

    @property
    def gemini_client(self):
        if self._gemini_client is None:
            if self.settings.gemini_api_key:
                from google import genai
                self._gemini_client = genai.Client(api_key=self.settings.gemini_api_key)
        return self._gemini_client

    def evaluate_answer(
        self,
        role: str,
        level: str,
        question: str,
        answer: str,
        ideal_points: Optional[List[str]] = None,
        restate_first: bool = False
    ) -> PerAnswerEvaluation:
        """
        Lightweight evaluation of a single turn.
        Produces 4 dimension scores (1-5), one short evidence quote each,
        and lists which ideal_points were covered vs missed.
        Uses fast model from config (per_answer_model / live_chat_model).
        """
        t0 = time.perf_counter()
        turn_type = classify_turn(answer)
        if turn_type != "scorable":
            sb = ScoreBreakdown(relevance=None, depth_and_evidence=None, structure_and_clarity=None, professionalism=None, overall=None)
            return PerAnswerEvaluation(
                scores=sb,
                evidence={"status": f"not scored ({turn_type})"},
                ideal_points_covered=[],
                ideal_points_missed=list(ideal_points or []),
                latency_s=round(time.perf_counter() - t0, 3)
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

        user_msg = (
            f"Question: {question}{ideal_pts_str}\n\n"
            f"<candidate_answer>\n{clean_answer}\n</candidate_answer>\n"
            f"{restate_instruction}\n"
            "Evaluate now and return strictly valid JSON conforming to schema."
        )

        model = getattr(self.settings, "per_answer_model", self.settings.evaluation_model)
        data = {}

        if "gemini" in model.lower() and self.gemini_client is not None:
            combined_prompt = f"{sys_prompt}\n\n{user_msg}"
            for attempt in range(4):
                try:
                    resp = self.gemini_client.models.generate_content(
                        model=model,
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
                    if "429" in err_str or "503" in err_str:
                        logger.warning("Gemini light evaluator rate limit/unavailable (attempt %d). Waiting 3s...", attempt + 1)
                        time.sleep(3.0 * (attempt + 1))
                    else:
                        logger.warning("Gemini light evaluator attempt %d failed: %s", attempt + 1, e)
                        time.sleep(1.0)
        else:
            messages = [
                {"role": "system", "content": sys_prompt},
                {"role": "user", "content": user_msg}
            ]
            for attempt in range(5):
                try:
                    resp = self.groq_client.chat.completions.create(
                        model=model,
                        messages=messages,
                        temperature=0.0,
                        max_tokens=600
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
                    break
                except Exception as e:
                    err_str = str(e)
                    if "429" in err_str:
                        # Fallback to Gemini if Groq TPD limit hit
                        if "tokens per day" in err_str and self.gemini_client is not None:
                            logger.warning("Groq TPD limit reached on %s. Falling back to Gemini...", model)
                            try:
                                combined_prompt = f"{sys_prompt}\n\n{user_msg}"
                                resp = self.gemini_client.models.generate_content(
                                    model="gemini-3.5-flash-lite",
                                    contents=combined_prompt,
                                    config={"response_mime_type": "application/json", "temperature": 0.0}
                                )
                                raw = resp.text or "{}"
                                clean_raw = re.sub(r"^```(?:json)?\s*", "", raw.strip(), flags=re.IGNORECASE)
                                clean_raw = re.sub(r"\s*```$", "", clean_raw)
                                m = re.search(r"(\{.*\})", clean_raw, re.DOTALL)
                                data = json.loads(m.group(1)) if m else json.loads(clean_raw)
                                break
                            except Exception as gem_e:
                                logger.warning("Gemini fallback also failed: %s", gem_e)

                        m_wait = re.search(r"try again in ([\d\.]+)s", err_str)
                        wait_time = float(m_wait.group(1)) + 2.0 if m_wait else (15.0 * (attempt + 1))
                        logger.warning("Per-answer call hit 429 rate limit (attempt %d). Waiting %.1fs...", attempt + 1, wait_time)
                        time.sleep(wait_time)
                    else:
                        logger.warning("Per-answer call attempt %d failed: %s", attempt + 1, e)
                        time.sleep(1.0)

        latency = round(time.perf_counter() - t0, 3)
        sb = ScoreBreakdown(**(data.get("scores") or {}))
        evidence = data.get("evidence") or {}

        # Verify evidence snippets against answer text
        for dim, quote in list(evidence.items()):
            if not isinstance(quote, str):
                quote = str(quote) if quote is not None else "N/A"
                evidence[dim] = quote
            if quote and quote.upper() != "N/A" and not verify_evidence_snippet(answer, quote):
                evidence[dim] = f"[evidence unverified] {quote}"

        covered = data.get("ideal_points_covered") or []
        missed = data.get("ideal_points_missed") or []

        return PerAnswerEvaluation(
            scores=sb,
            evidence=evidence,
            ideal_points_covered=covered,
            ideal_points_missed=missed,
            latency_s=latency
        )
