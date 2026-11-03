import os
import time
import json
import random
import logging
import uuid
from typing import List, Optional, Literal, Dict, Any
from pydantic import BaseModel, Field, field_validator, model_validator
from backend.config import Settings, load_settings
from backend.db.database import get_recent_questions_for_role, record_asked_question
from backend.llm.reasoning import strip_reasoning

logger = logging.getLogger("ai_interviewer.planner")

# Question categories
QuestionCategory = Literal["warm_up", "role_domain", "behavioral_star", "closing"]

class PlannedQuestion(BaseModel):
    text: str = Field(..., min_length=10, description="The spoken interview question text")
    category: QuestionCategory = Field(..., description="warm_up, role_domain, behavioral_star, or closing")
    difficulty: int = Field(..., ge=1, le=3, description="Difficulty level from 1 (basic) to 3 (advanced)")
    ideal_points: List[str] = Field(
        ...,
        min_length=3,
        max_length=5,
        description="3 to 5 concise points a strong candidate answer must address"
    )

    @field_validator("ideal_points")
    @classmethod
    def validate_ideal_points(cls, v: List[str]) -> List[str]:
        cleaned = [p.strip() for p in v if p and p.strip()]
        if len(cleaned) < 3:
            # Pad with sensible fallbacks if model returned 2
            while len(cleaned) < 3:
                cleaned.append("Demonstrates practical problem solving and clear communication.")
        if len(cleaned) > 5:
            cleaned = cleaned[:5]
        return cleaned

class InterviewPlan(BaseModel):
    role: str = Field(..., description="Target job role")
    level: str = Field(..., description="Seniority level (e.g. fresher, 1-3 years, senior)")
    language: str = Field(default="English", description="Interview language (English or Hinglish)")
    length: str = Field(default="10 minutes", description="Interview duration")
    is_vague_role: bool = Field(default=False, description="Flag indicating if the entered role was broad or vague")
    vague_role_notice: Optional[str] = Field(default=None, description="Notice message if vague role was detected")
    bank_source: str = Field(default="generated", description="Question bank filename or 'generated'")
    questions: List[PlannedQuestion] = Field(..., min_length=3, description="Structured interview questions")

    @property
    def main_questions(self) -> List[PlannedQuestion]:
        """Returns all main questions excluding warm_up and closing."""
        return [q for q in self.questions if q.category not in ("warm_up", "closing")]

    @model_validator(mode="after")
    def validate_structure(self) -> "InterviewPlan":
        # Ensure at least 1 warm_up and 1 closing exist
        has_warmup = any(q.category == "warm_up" for q in self.questions)
        has_closing = any(q.category == "closing" for q in self.questions)
        if not has_warmup and self.questions:
            self.questions[0].category = "warm_up"
        if not has_closing and len(self.questions) > 1:
            self.questions[-1].category = "closing"
        return self

# Vague role keywords for detection
VAGUE_ROLE_KEYWORDS = {
    "job", "worker", "employee", "intern", "staff", "manager", "anything", "associate",
    "fresher", "test", "candidate", "role", "person", "human", "consultant", "general",
    "professional", "any", "executive", "officer", "assistant"
}

def detect_vague_role(role: str) -> bool:
    """Detects whether a role string is ambiguous, broad, or too short."""
    r = role.strip().lower()
    if len(r) < 3:
        return True
    tokens = set(r.split())
    if tokens.issubset(VAGUE_ROLE_KEYWORDS) or r in VAGUE_ROLE_KEYWORDS:
        return True
    return False

PLANNER_SYSTEM_PROMPT = """You are an expert executive talent acquisition specialist, technical interviewer, and assessment designer.
Your task is to generate a comprehensive, highly customized, and diverse interview question plan for a candidate.

STRICT MANDATORY RULES:
1. STRICT PROTECTED TOPICS BAN (Zero Tolerance):
   You must NEVER ask about, reference, or imply inquiries into:
   - Age, date of birth, graduation year
   - Marital status, relationship status, spouse
   - Religion, religious practices, faith, holidays
   - Caste, race, ethnicity, nationality, community
   - Health, medical condition, disability, physical appearance, mental health
   - Family plans, pregnancy, children, childcare responsibilities
   All questions must strictly assess professional competence, technical depth, operational problem-solving, and collaboration.

2. STRUCTURE REQUIREMENTS:
   - Exactly 1 'warm_up' question (welcoming, introducing background/interest in this specific role).
   - Balanced mix of 'role_domain' (technical, functional, situational industry knowledge) and 'behavioral_star' (STAR format behavioral challenges).
   - Exactly 1 'closing' question (wrapping up, concluding reflections).
   - Each question must have 'text', 'category', 'difficulty' (1=basic, 2=intermediate, 3=advanced), and 'ideal_points' (3 to 4 concise bullet points defining what a top-tier answer covers; keep each point a short crisp phrase, maximum 10-12 words).

3. LENGTH & QUESTION COUNT TARGETS:
   - 5 minutes: Exactly 4 to 5 questions total.
   - 10 minutes: Exactly 6 to 8 questions total.
   - 15 minutes: Exactly 9 to 12 questions total.

4. VARIETY & NO DUPLICATES:
   - Do NOT repeat or closely paraphrase any of the recently asked questions listed below.
   - Invent fresh scenarios, different tools, distinct operational challenges, and unique behavioral situations.

5. LANGUAGE:
   - If language is 'Hinglish', write the questions in conversational natural Hinglish (Hindi + English in Roman script).
   - If language is 'English', write in clear, professional English.

6. STRICT ROLE-RELEVANCE INTEGRITY:
   - Every single question must strictly evaluate the duties, technical skills, and operational challenges of the specific job role specified.
   - NEVER ask questions about hiring, recruiting, candidate evaluation, HR processes, or onboarding new employees unless the candidate's target role is explicitly an HR, Recruiter, or Hiring Manager position.
   - For Customer Support / Service roles, all questions MUST focus on customer interaction, de-escalation, empathy, product troubleshooting, multichannel communication, and SLA adherence.

You MUST respond strictly with a valid JSON object matching this schema:
{
  "role": "<role>",
  "level": "<level>",
  "language": "<language>",
  "length": "<length>",
  "is_vague_role": <true|false>,
  "vague_role_notice": "<optional notice or null>",
  "questions": [
    {
      "text": "<Question text>",
      "category": "<warm_up|role_domain|behavioral_star|closing>",
      "difficulty": <1|2|3>,
      "ideal_points": [
        "<Point 1>",
        "<Point 2>",
        "<Point 3>"
      ]
    }
  ]
}
"""

class InterviewPlanner:
    def __init__(self, settings: Optional[Settings] = None):
        self.settings = settings or load_settings()
        self._groq_client = None
        self._gemini_client = None

    @property
    def groq_client(self):
        if self._groq_client is None:
            from groq import Groq
            self._groq_client = Groq(api_key=self.settings.groq_api_key, timeout=25.0)
        return self._groq_client

    @property
    def gemini_client(self):
        if self._gemini_client is None:
            if self.settings.gemini_api_key:
                from google import genai
                self._gemini_client = genai.Client(api_key=self.settings.gemini_api_key)
        return self._gemini_client

    def _get_target_counts(self, length: str) -> tuple[int, int]:
        l = str(length).lower()
        if "5" in l:
            return 4, 5
        elif "15" in l:
            return 9, 12
        else: # 10 min default
            return 6, 8

    def plan_interview(
        self,
        role: str,
        level: str = "1-3 years",
        language: str = "English",
        length: str = "10 minutes",
        job_description: Optional[str] = "",
        cv: Optional[str] = "",
        session_id: Optional[str] = None,
        n_main_questions: Optional[int] = None,
        allow_custom_role: bool = False,
        difficulty_mode: Optional[str] = "adaptive"
    ) -> InterviewPlan:
        """
        Generates a customized interview plan for any supported role using verified question banks,
        or dynamically for custom roles if explicitly allowed.
        Enforces exact N main questions, protected-topic protection, and bank source attribution.
        """
        role_clean = role.strip()
        from backend.interview.roles import resolve_role, get_role_or_raise
        role_info = resolve_role(role_clean)
        if role_info is None and not allow_custom_role:
            get_role_or_raise(role_clean)

        sess_id = session_id or f"session_{uuid.uuid4().hex[:8]}"

        # Calculate exact target N main questions
        if n_main_questions is not None:
            target_n = max(1, int(n_main_questions))
        else:
            min_q, max_q = self._get_target_counts(length)
            target_n = max_q - 2

        # 1. Supported role with question bank: load directly from bank file
        if role_info is not None:
            base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
            yaml_path = os.path.join(base_dir, "data", "questions", role_info.bank_file)
            if os.path.exists(yaml_path):
                global _YAML_BANK_CACHE
                if "_YAML_BANK_CACHE" not in globals():
                    _YAML_BANK_CACHE = {}
                if yaml_path in _YAML_BANK_CACHE:
                    ydata = _YAML_BANK_CACHE[yaml_path]
                else:
                    import yaml
                    with open(yaml_path, "r", encoding="utf-8") as f:
                        ydata = yaml.safe_load(f) or {}
                    _YAML_BANK_CACHE[yaml_path] = ydata

                diff_clean = str(difficulty_mode or "adaptive").strip().lower()
                if diff_clean in ("easy", "medium", "hard"):
                    if diff_clean == "easy":
                        target_lvl_key = "fresher"
                        target_diff_val = 1
                    elif diff_clean == "medium":
                        target_lvl_key = "1-3 years"
                        target_diff_val = 2
                    elif diff_clean == "hard":
                        target_lvl_key = "senior"
                        target_diff_val = 3

                    levels_dict = ydata.get("levels", {})
                    lvl = levels_dict.get(target_lvl_key) or levels_dict.get("1-3 years") or levels_dict.get("fresher", {})

                    warmup = lvl.get("warm_up", f"Welcome to your interview for {role_info.display_name}. Please introduce yourself.")
                    closing = lvl.get("closing", "Thank you for answering our questions today. That concludes our interview.")
                    main_qs = list(lvl.get("main_questions", []))

                    chosen_main_qs = list(main_qs[:target_n])
                    if len(chosen_main_qs) < target_n:
                        logger.warning(
                            "Question bank %s has %d questions at level '%s', fewer than requested %d; filling from nearest level.",
                            role_info.bank_file, len(chosen_main_qs), target_lvl_key, target_n
                        )
                        nearest_levels = (["1-3 years", "senior"] if target_lvl_key == "fresher"
                                          else (["fresher", "senior"] if target_lvl_key == "1-3 years"
                                          else ["1-3 years", "fresher"]))
                        for nl in nearest_levels:
                            nl_qs = levels_dict.get(nl, {}).get("main_questions", [])
                            for q in nl_qs:
                                if q not in chosen_main_qs and len(chosen_main_qs) < target_n:
                                    chosen_main_qs.append(q)
                else:
                    norm_level = level.lower().strip()
                    lvl = ydata.get("levels", {}).get(norm_level) or ydata.get("levels", {}).get("1-3 years") or ydata.get("levels", {}).get("fresher", {})

                    warmup = lvl.get("warm_up", f"Welcome to your interview for {role_info.display_name}. Please introduce yourself.")
                    closing = lvl.get("closing", "Thank you for answering our questions today. That concludes our interview.")
                    main_qs = list(lvl.get("main_questions", []))

                    if len(main_qs) < target_n:
                        logger.warning(
                            "Question bank %s has %d questions, fewer than requested %d. Capping N to %d.",
                            role_info.bank_file, len(main_qs), target_n, len(main_qs)
                        )
                        target_n = len(main_qs)

                    chosen_main_qs = main_qs[:target_n]
                    target_diff_val = 2

                questions = [
                    PlannedQuestion(
                        text=warmup,
                        category="warm_up",
                        difficulty=1,
                        ideal_points=[
                            "Clear introduction of professional background",
                            "Key achievements and skills relevant to the role",
                            "Demonstrated interest and motivation"
                        ]
                    )
                ]
                for idx, q_text in enumerate(chosen_main_qs, start=1):
                    questions.append(PlannedQuestion(
                        text=q_text,
                        category="role_domain" if idx % 2 == 1 else "behavioral_star",
                        difficulty=target_diff_val,
                        ideal_points=[
                            "Context framing and structured scenario explanation",
                            "Concrete methodologies, actions, and tooling employed",
                            "Quantified positive resolution, business impact, and learnings"
                        ]
                    ))
                questions.append(PlannedQuestion(
                    text=closing,
                    category="closing",
                    difficulty=1,
                    ideal_points=[
                        "Concise professional closing reflection",
                        "Thoughtful inquiry regarding team culture or next steps",
                        "Polite conclusion"
                    ]
                ))

                plan = InterviewPlan(
                    role=role_info.display_name,
                    level=level,
                    language=language,
                    length=length,
                    is_vague_role=False,
                    vague_role_notice=None,
                    bank_source=role_info.bank_file,
                    questions=questions
                )
                self.record_plan_questions(plan, session_id=sess_id)
                return plan

        # 2. Custom role (only reached if allow_custom_role is True)
        is_vague = detect_vague_role(role_clean)
        vague_notice = None
        if is_vague:
            vague_notice = (
                f"The entered role '{role_clean}' is broad or ambiguous. "
                "A general-competency plan (evaluating problem-solving, communication, teamwork, and ownership) has been generated."
            )

        fb_plan = self._build_fallback_plan(
            role=role_clean,
            level=level,
            language=language,
            length=length,
            is_vague=is_vague,
            vague_notice=vague_notice,
            n_main_questions=target_n,
            allow_custom_role=allow_custom_role
        )
        self.record_plan_questions(fb_plan, session_id=sess_id)
        return fb_plan

    def _call_model_for_plan(
        self,
        model: str,
        messages: List[Dict[str, str]],
        role: str,
        level: str,
        language: str,
        length: str,
        is_vague: bool,
        vague_notice: Optional[str]
    ) -> InterviewPlan:
        resp = None
        target_tokens = 560 if "5" in str(length).lower() else (750 if "10" in str(length).lower() else 950)
        for attempt in range(4):
            try:
                resp = self.groq_client.chat.completions.create(
                    model=model,
                    messages=messages,
                    temperature=0.7,
                    max_tokens=target_tokens,
                    response_format={"type": "json_object"}
                )
                break
            except Exception as e:
                err_str = str(e).lower()
                if "429" in err_str or "rate limit" in err_str:
                    logger.warning("Planner 429 rate limit on %s (attempt %d/4).", model, attempt + 1)
                    if self.gemini_client is not None:
                        try:
                            logger.info("Falling back to Gemini for interview planning...")
                            combined = "\n\n".join(m.get("content", "") for m in messages)
                            resp_gem = self.gemini_client.models.generate_content(
                                model="gemini-3.5-flash-lite",
                                contents=combined,
                                config={"response_mime_type": "application/json"}
                            )
                            raw_text = resp_gem.text or "{}"
                            clean_text = strip_reasoning(raw_text)
                            data = json.loads(clean_text)
                            resp = True
                            break
                        except Exception as gem_e:
                            logger.warning("Gemini planner fallback failed: %s", gem_e)
                    if attempt == 3:
                        raise e
                else:
                    raise e

        if resp is not True:
            raw_text = resp.choices[0].message.content or "{}"
            clean_text = strip_reasoning(raw_text)
            data = json.loads(clean_text)

        # Override metadata to match request
        data["role"] = role
        data["level"] = level
        data["language"] = language
        data["length"] = length
        data["is_vague_role"] = is_vague
        data["vague_role_notice"] = vague_notice

        # Normalize any slight question schema slips
        if "questions" in data and isinstance(data["questions"], list):
            valid_cats = {"warm_up", "role_domain", "behavioral_star", "closing"}
            for q in data["questions"]:
                if isinstance(q, dict):
                    cat = str(q.get("category", "")).lower()
                    if cat not in valid_cats:
                        if "warm" in cat or "intro" in cat:
                            q["category"] = "warm_up"
                        elif "close" in cat or "wrap" in cat:
                            q["category"] = "closing"
                        elif "behavior" in cat or "star" in cat:
                            q["category"] = "behavioral_star"
                        else:
                            q["category"] = "role_domain"
                    # Clamp difficulty
                    try:
                        q["difficulty"] = max(1, min(3, int(q.get("difficulty", 2))))
                    except (ValueError, TypeError):
                        q["difficulty"] = 2
                    # Ensure ideal_points is list of strings
                    pts = q.get("ideal_points")
                    if not isinstance(pts, list) or len(pts) == 0:
                        q["ideal_points"] = [
                            "Demonstrates clear role understanding",
                            "Provides concrete examples or methodologies",
                            "Highlights measurable results and learnings"
                        ]

        return InterviewPlan.model_validate(data)

    def _build_fallback_plan(
        self,
        role: str,
        level: str,
        language: str,
        length: str,
        is_vague: bool,
        vague_notice: Optional[str],
        n_main_questions: Optional[int] = None,
        allow_custom_role: bool = True
    ) -> InterviewPlan:
        """Constructs a guaranteed valid plan using data/questions or generic bank with exact N honored."""
        if n_main_questions is not None:
            target_n = max(1, int(n_main_questions))
        else:
            min_q, max_q = self._get_target_counts(length)
            target_n = max_q - 2

        from backend.interview.roles import resolve_role, get_role_or_raise
        role_info = resolve_role(role)

        if role_info is None and not allow_custom_role:
            get_role_or_raise(role)

        questions = []
        bank_source = "generated"

        if role_info is not None:
            bank_source = role_info.bank_file
            base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
            yaml_path = os.path.join(base_dir, "data", "questions", role_info.bank_file)
            if os.path.exists(yaml_path):
                try:
                    import yaml
                    with open(yaml_path, "r", encoding="utf-8") as f:
                        ydata = yaml.safe_load(f) or {}
                    norm_level = level.lower().strip()
                    lvl = ydata.get("levels", {}).get(norm_level) or ydata.get("levels", {}).get("1-3 years") or ydata.get("levels", {}).get("fresher", {})

                    warmup = lvl.get("warm_up", f"Welcome to the interview. Please introduce yourself and your background relevant to {role_info.display_name}.")
                    questions.append(PlannedQuestion(
                        text=warmup,
                        category="warm_up",
                        difficulty=1,
                        ideal_points=["Clear introduction of career background", "Key technical or functional achievements", "Motivation for this role"]
                    ))

                    main_qs = list(lvl.get("main_questions", []))
                    if len(main_qs) < target_n:
                        logger.warning("Bank %s has %d questions, fewer than %d. Capping to %d.", role_info.bank_file, len(main_qs), target_n, len(main_qs))
                        target_n = len(main_qs)

                    for idx, q_text in enumerate(main_qs[:target_n], start=1):
                        questions.append(PlannedQuestion(
                            text=q_text,
                            category="role_domain" if idx % 2 == 1 else "behavioral_star",
                            difficulty=2,
                            ideal_points=["Context and problem description", "Concrete actions taken with tools/methodologies", "Measurable outcomes and learnings"]
                        ))

                    closing = lvl.get("closing", "Thank you for answering our questions today. That concludes our interview.")
                    questions.append(PlannedQuestion(
                        text=closing,
                        category="closing",
                        difficulty=1,
                        ideal_points=["Clear final remarks", "Professional closing questions", "Enthusiasm for next steps"]
                    ))
                except Exception as e:
                    logger.warning("Error reading fallback YAML: %s", e)

        # If custom role allowed and no bank exists, build general competency bank with grammatically correct wording
        if len(questions) < 4:
            bank_source = "generated"
            generic_pool = [
                f"What methodologies and quality practices do you follow to ensure high performance and reliability in {role}?",
                "Describe a high-stakes or time-sensitive challenge you encountered in a recent project. How did you prioritize and resolve it?",
                "Tell me about a situation where you had a disagreement with a team member or stakeholder regarding a project requirement.",
                f"How do you stay updated with industry trends and continuously upgrade your skills in {role}?",
                "Walk me through how you prioritize competing tasks and deadlines when multiple high-urgency requests arrive simultaneously.",
                "Describe a time you identified a process inefficiency or bottleneck in your workflow and took initiative to improve it."
            ]
            chosen_generic = generic_pool[:target_n]

            questions = [
                PlannedQuestion(
                    text=f"Welcome to your interview for {role}. To start, could you please introduce yourself and summarize your professional journey?",
                    category="warm_up",
                    difficulty=1,
                    ideal_points=["Clear professional background", "Highlighting core skills", "Expressing interest in the position"]
                )
            ]
            for idx, q_text in enumerate(chosen_generic, start=1):
                questions.append(PlannedQuestion(
                    text=q_text,
                    category="role_domain" if idx % 2 == 1 else "behavioral_star",
                    difficulty=2,
                    ideal_points=["STAR method structured response", "Specific personal contributions", "Quantified positive impact"]
                ))
            questions.append(PlannedQuestion(
                text="Thank you for your responses today. Do you have any questions for me regarding this role or our team?",
                category="closing",
                difficulty=1,
                ideal_points=["Thoughtful inquiry about team culture or goals", "Reiterating enthusiasm for the role", "Professional conclusion"]
            ))

        return InterviewPlan(
            role=role_info.display_name if role_info else role,
            level=level,
            language=language,
            length=length,
            is_vague_role=is_vague,
            vague_role_notice=vague_notice,
            bank_source=bank_source,
            questions=questions
        )

    def record_plan_questions(self, plan: InterviewPlan, session_id: Optional[str] = None) -> None:
        """Stores every question in the plan into question_history in the SQLite DB."""
        for q in plan.questions:
            record_asked_question(
                role=plan.role,
                question_text=q.text,
                category=q.category,
                difficulty=q.difficulty,
                session_id=session_id
            )
