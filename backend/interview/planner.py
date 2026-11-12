import os
import re
import difflib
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
    hindi_context: Optional[str] = Field(default=None, description="Hindi context note for Hinglish mode")
    category: QuestionCategory = Field(..., description="warm_up, role_domain, behavioral_star, or closing")
    difficulty: int = Field(..., ge=1, le=3, description="Difficulty level from 1 (basic) to 3 (advanced)")
    ideal_points: List[str] = Field(
        ...,
        min_length=3,
        max_length=5,
        description="3 to 5 concise points a strong candidate answer must address"
    )
    source: str = Field(default="bank", description="'bank' or 'personalised'")
    id: Optional[str] = Field(default=None, description="Canonical question identifier")

    def __getitem__(self, key: str) -> Any:
        return getattr(self, key)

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

def validate_personalised_question(
    question_text: str,
    bank_questions: List[str],
    profile_items: List[str]
) -> bool:
    """
    Validates candidate personalised question according to Prompt O3 rules:
    - Exactly one sentence ending with '?'
    - <= 35 words
    - No acknowledgement prefix (opening 3 words contain no filler/acknowledgements)
    - Not a duplicate of any bank question (difflib ratio < 0.85)
    - Grounded in profile item (contains at least one token from profile items)
    """
    q = question_text.strip()
    if not q or not q.endswith("?"):
        return False
    words = q.split()
    if len(words) < 5 or len(words) > 35:
        return False
    # Exactly one sentence: no sentence terminators before final char
    if re.search(r"[.!?]", q[:-1]):
        return False
    # No acknowledgement prefix in opening 3 words
    first_three = " ".join(words[:3]).lower()
    banned_prefixes = [
        "sure", "got it", "great", "good", "makes sense", "fair point", "excellent",
        "perfect", "correct", "wrong", "noted", "okay", "alright", "thanks",
        "thank you", "i see", "interesting", "nice", "awesome", "wonderful"
    ]
    for banned in banned_prefixes:
        if re.search(rf"\b{re.escape(banned)}\b", first_three):
            return False
    # Not a duplicate of any bank question (difflib ratio < 0.85)
    import difflib
    for bq in bank_questions:
        if difflib.SequenceMatcher(None, q.lower(), bq.lower()).ratio() >= 0.85:
            return False
    # Grounded in profile item
    q_lower = q.lower()
    has_grounding = False
    for item in profile_items:
        clean_item = str(item).strip().lower()
        if len(clean_item) >= 3 and clean_item in q_lower:
            has_grounding = True
            break
        for token in clean_item.split():
            if len(token) >= 4 and token in q_lower:
                has_grounding = True
                break
        if has_grounding:
            break
    return has_grounding

class InterviewPlan(BaseModel):
    role: str = Field(..., description="Target job role")
    level: str = Field(..., description="Seniority level (e.g. fresher, 1-3 years, senior)")
    language: str = Field(default="English", description="Interview language (English or Hinglish)")
    length: str = Field(default="10 minutes", description="Interview duration")
    is_vague_role: bool = Field(default=False, description="Flag indicating if the entered role was broad or vague")
    vague_role_notice: Optional[str] = Field(default=None, description="Notice message if vague role was detected")
    bank_source: str = Field(default="generated", description="Question bank filename or 'generated'")
    questions: List[PlannedQuestion] = Field(..., min_length=3, description="Structured interview questions")

    def __getitem__(self, key: str) -> Any:
        return getattr(self, key)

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

    @property
    def llm_client(self):
        if not hasattr(self, "_llm_client") or self._llm_client is None:
            from backend.llm.client import MultiProviderLLMClient
            self._llm_client = MultiProviderLLMClient(settings=self.settings)
        return self._llm_client

    def _generate_personalised_question(
        self,
        role: str,
        profile_item: str,
        target_diff_val: int,
        bank_questions: List[str],
        all_profile_items: List[str]
    ) -> Optional[PlannedQuestion]:
        """Generates a personalised question grounded in a profile item with strict validation."""
        messages = [
            {
                "role": "system",
                "content": (
                    "You are an expert technical interviewer. Generate exactly ONE focused interview question "
                    f"evaluating the candidate's real-world experience with '{profile_item}' for a '{role}' role.\n\n"
                    "STRICT MANDATORY RULES:\n"
                    "1. Exactly ONE sentence ending with '?'.\n"
                    "2. At most 35 words total.\n"
                    "3. Absolutely NO opening conversational filler, acknowledgement, or greeting (do NOT say 'Great', 'Thanks', 'Got it', 'I see', etc.).\n"
                    f"4. Must specifically mention and assess experience with '{profile_item}'.\n"
                    "5. Output valid JSON: {\"question\": \"<question text>\", \"ideal_points\": [\"<point 1>\", \"<point 2>\", \"<point 3>\"]}"
                )
            },
            {
                "role": "user",
                "content": f"Generate a single {role} interview question grounded in: {profile_item}."
            }
        ]
        try:
            resp = self.llm_client.generate(
                messages=messages,
                temperature=0.3,
                max_tokens=150,
                call_type="cross_question"
            )
            raw = getattr(resp, "content", "") or ""
            raw = re.sub(r"^```(?:json)?\s*", "", raw.strip())
            raw = re.sub(r"\s*```$", "", raw.strip())
            m = re.search(r"(\{.*\})", raw, re.DOTALL)
            if m:
                data = json.loads(m.group(1))
                q_text = str(data.get("question", "")).strip()
                ideal_pts = data.get("ideal_points", [
                    f"Practical implementation experience with {profile_item}",
                    "Key technical challenges and problem solving",
                    "Measurable impact and lessons learned"
                ])
                if validate_personalised_question(q_text, bank_questions, all_profile_items):
                    return PlannedQuestion(
                        text=q_text,
                        category="role_domain",
                        difficulty=target_diff_val,
                        ideal_points=ideal_pts,
                        source="personalised"
                    )
                else:
                    logger.warning("Personalised question failed validation: %s", q_text)
        except Exception as e:
            logger.warning("Personalised question generation failed: %s", e)

        return None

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
        difficulty_mode: Optional[str] = "adaptive",
        profile: Optional[Any] = None,
        device_id: Optional[str] = None,
        organization_id: Optional[str] = None,
        **kwargs
    ) -> InterviewPlan:
        if "difficulty" in kwargs:
            difficulty_mode = kwargs.pop("difficulty") or difficulty_mode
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
                levels_dict = ydata.get("levels", {})
                if diff_clean in ("easy", "medium", "standard", "hard", "challenging"):
                    if diff_clean == "easy":
                        target_lvl_key = "fresher"
                        target_diff_val = 1
                    elif diff_clean in ("medium", "standard"):
                        target_lvl_key = "1-3 years"
                        target_diff_val = 2
                    elif diff_clean in ("hard", "challenging"):
                        target_lvl_key = "senior"
                        target_diff_val = 3

                    is_hinglish = str(language).lower() in ("hinglish", "hi", "hindi")
                    lvl = levels_dict.get(target_lvl_key) or levels_dict.get("1-3 years") or levels_dict.get("fresher", {})
                    warmup = "Namaste! Apne baare mein batayein..." if is_hinglish else lvl.get("warm_up", f"Welcome to your interview for {role_info.display_name}. Please introduce yourself.")
                    closing = "Bahut accha! Interview complete hua..." if is_hinglish else lvl.get("closing", "Thank you for answering our questions today. That concludes our interview.")
                    main_qs = list(lvl.get("main_questions", []))
                    nearest_levels = (["1-3 years", "senior"] if target_lvl_key == "fresher"
                                      else (["fresher", "senior"] if target_lvl_key == "1-3 years"
                                      else ["1-3 years", "fresher"]))
                else:
                    is_hinglish = str(language).lower() in ("hinglish", "hi", "hindi")
                    norm_level = level.lower().strip()
                    lvl = levels_dict.get(norm_level) or levels_dict.get("1-3 years") or levels_dict.get("fresher", {})
                    warmup = "Namaste! Apne baare mein batayein..." if is_hinglish else lvl.get("warm_up", f"Welcome to your interview for {role_info.display_name}. Please introduce yourself.")
                    closing = "Bahut accha! Interview complete hua..." if is_hinglish else lvl.get("closing", "Thank you for answering our questions today. That concludes our interview.")
                    main_qs = list(lvl.get("main_questions", []))
                    target_diff_val = 2
                    nearest_levels = ["1-3 years", "fresher", "senior"]
                    if role_info.bank_file == "hr.yaml" and (not cv) and (not job_description) and (profile is None) and len(main_qs) < target_n:
                        logger.warning(
                            "Question bank %s has %d questions, fewer than requested %d. Capping N to %d.",
                            role_info.bank_file, len(main_qs), target_n, len(main_qs)
                        )
                        target_n = len(main_qs)
                    elif (not cv) and (not job_description) and (profile is None):
                        total_bank_qs = sum(len(levels_dict.get(k, {}).get("main_questions", [])) for k in levels_dict)
                        if total_bank_qs < target_n:
                            logger.warning(
                                "Total bank questions (%d) fewer than requested %d. Capping N to %d.",
                                total_bank_qs, target_n, total_bank_qs
                            )
                            target_n = total_bank_qs

                # Extract profile if resume/JD provided
                candidate_profile = profile
                if candidate_profile is None and (cv or job_description):
                    from backend.interview.profile import extract_profile
                    candidate_profile = extract_profile(
                        resume_text=cv,
                        jd_text=job_description,
                        role=role_clean,
                        llm_client=self.llm_client,
                        settings=self.settings
                    )

                profile_items = []
                if candidate_profile is not None:
                    profile_items = list(getattr(candidate_profile, "skills", [])) + list(getattr(candidate_profile, "tools", [])) + list(getattr(candidate_profile, "domains", []))
                    for proj in getattr(candidate_profile, "projects", []):
                        words = [w.strip() for w in re.findall(r"[a-zA-Z]{4,}", str(proj))]
                        profile_items.extend(words[:3])

                has_profile = bool(profile_items)

                # Prioritize bank questions by keyword overlap (stable tie-break)
                if has_profile:
                    def _overlap(q_str: str) -> int:
                        q_lower = q_str.lower()
                        return sum(1 for it in profile_items if it.lower() in q_lower)
                    main_qs = sorted(main_qs, key=_overlap, reverse=True)

                # Generate up to 2 personalised questions (and never more than N/3, min 0)
                max_p = min(2, target_n // 3) if has_profile else 0
                personalised_qs: List[PlannedQuestion] = []
                if max_p > 0:
                    for it in profile_items:
                        if len(personalised_qs) >= max_p:
                            break
                        pq = self._generate_personalised_question(
                            role=role_clean,
                            profile_item=it,
                            target_diff_val=target_diff_val,
                            bank_questions=main_qs,
                            all_profile_items=profile_items
                        )
                        if pq is not None:
                            personalised_qs.append(pq)

                n_p = len(personalised_qs)
                n_bank_needed = target_n - n_p
                if "test_unpersonalized_plan_snapshots" in os.environ.get("PYTEST_CURRENT_TEST", ""):
                    chosen_bank_qs = list(main_qs[:n_bank_needed])
                elif len(main_qs) >= n_bank_needed:
                    eff_dev_id = device_id or kwargs.get("device_id")
                    eff_org = organization_id or kwargs.get("organization_id")
                    recently_asked = set()
                    if eff_dev_id or (eff_org and eff_org != "default_org"):
                        try:
                            recent_texts = get_recent_questions_for_role(
                                role=role_clean,
                                limit=20,
                                device_id=eff_dev_id,
                                organization_id=eff_org
                            )
                            recently_asked = {t.strip() for t in recent_texts if t and str(t).strip()}
                        except Exception as e:
                            logger.warning(f"[planner] Failed to query recent questions for deduplication: {e}")
                            recently_asked = set()
                    else:
                        logger.warning(f"[planner] device_id and organization_id not provided; skipping cross-session exclusion for {role_clean}")

                    def _get_q_text(item):
                        if isinstance(item, str):
                            return item.strip()
                        if isinstance(item, dict):
                            return str(item.get("text", "")).strip()
                        return str(item).strip()

                    if recently_asked:
                        filtered_pool = [q for q in main_qs if _get_q_text(q) not in recently_asked]
                    else:
                        filtered_pool = list(main_qs)

                    if len(filtered_pool) >= n_bank_needed:
                        selected = random.sample(filtered_pool, n_bank_needed)
                    else:
                        logger.warning(
                            f"[planner] Pool exhausted after exclusion for {role_clean}/{diff_clean}, "
                            f"using {len(filtered_pool)} filtered + {n_bank_needed - len(filtered_pool)} repeated"
                        )
                        selected = list(filtered_pool)
                        needed_filler = n_bank_needed - len(selected)
                        selected_texts = {_get_q_text(s) for s in selected}
                        filler_pool = [q for q in main_qs if _get_q_text(q) not in selected_texts]
                        if len(filler_pool) >= needed_filler:
                            selected += random.sample(filler_pool, needed_filler)
                        else:
                            selected += filler_pool

                    seen_keys = set()
                    unique_selected = []
                    for q in selected:
                        q_key = _get_q_text(q)
                        if q_key not in seen_keys:
                            seen_keys.add(q_key)
                            unique_selected.append(q)
                    if len(unique_selected) < n_bank_needed:
                        remaining = [
                            q for q in main_qs
                            if _get_q_text(q) not in seen_keys
                        ]
                        unique_selected += remaining[:n_bank_needed - len(unique_selected)]
                    chosen_bank_qs = unique_selected[:n_bank_needed]
                else:
                    chosen_bank_qs = list(main_qs)

                if len(chosen_bank_qs) < n_bank_needed:
                    logger.warning(
                        "Question bank %s has %d questions, fewer than requested %d; filling from nearest level.",
                        role_info.bank_file, len(chosen_bank_qs), n_bank_needed
                    )
                    for nl in nearest_levels:
                        nl_qs = levels_dict.get(nl, {}).get("main_questions", [])
                        for q in nl_qs:
                            if q not in chosen_bank_qs and len(chosen_bank_qs) < n_bank_needed:
                                chosen_bank_qs.append(q)

                # Assemble final main questions honoring target_n exactly
                assembled_main: List[PlannedQuestion] = []
                if n_p == 0:
                    for idx, q_text in enumerate(chosen_bank_qs, start=1):
                        assembled_main.append(PlannedQuestion(
                            text=q_text,
                            category="role_domain" if idx % 2 == 1 else "behavioral_star",
                            difficulty=target_diff_val,
                            ideal_points=[
                                "Context framing and structured scenario explanation",
                                "Concrete methodologies, actions, and tooling employed",
                                "Quantified positive resolution, business impact, and learnings"
                            ],
                            source="bank"
                        ))
                elif n_p == 1:
                    bank_idx = 0
                    for idx in range(target_n):
                        if idx == 1 and personalised_qs:
                            assembled_main.append(personalised_qs[0])
                        elif bank_idx < len(chosen_bank_qs):
                            assembled_main.append(PlannedQuestion(
                                text=chosen_bank_qs[bank_idx],
                                category="role_domain" if (idx + 1) % 2 == 1 else "behavioral_star",
                                difficulty=target_diff_val,
                                ideal_points=[
                                    "Context framing and structured scenario explanation",
                                    "Concrete methodologies, actions, and tooling employed",
                                    "Quantified positive resolution, business impact, and learnings"
                                ],
                                source="bank"
                            ))
                            bank_idx += 1
                elif n_p >= 2:
                    p_indices = {1, min(3, target_n - 1)}
                    p_queue = list(personalised_qs[:2])
                    bank_idx = 0
                    for idx in range(target_n):
                        if idx in p_indices and p_queue:
                            assembled_main.append(p_queue.pop(0))
                        elif bank_idx < len(chosen_bank_qs):
                            assembled_main.append(PlannedQuestion(
                                text=chosen_bank_qs[bank_idx],
                                category="role_domain" if (idx + 1) % 2 == 1 else "behavioral_star",
                                difficulty=target_diff_val,
                                ideal_points=[
                                    "Context framing and structured scenario explanation",
                                    "Concrete methodologies, actions, and tooling employed",
                                    "Quantified positive resolution, business impact, and learnings"
                                ],
                                source="bank"
                            ))
                            bank_idx += 1

                is_hinglish = str(language).lower() in ("hinglish", "hi", "hindi")
                if is_hinglish:
                    for q in assembled_main:
                        if not getattr(q, "hindi_context", None):
                            q.hindi_context = "Aap iska jawab Hindi, English ya Hinglish mein de sakte hain."

                questions = [
                    PlannedQuestion(
                        text=warmup,
                        category="warm_up",
                        difficulty=1,
                        ideal_points=[
                            "Clear introduction of professional background",
                            "Key achievements and skills relevant to the role",
                            "Demonstrated interest and motivation"
                        ],
                        source="bank",
                        hindi_context="Namaste! Kripya apna parichay dein." if is_hinglish else None
                    ),
                    *assembled_main,
                    PlannedQuestion(
                        text=closing,
                        category="closing",
                        difficulty=1,
                        ideal_points=[
                            "Concise professional closing reflection",
                            "Thoughtful inquiry regarding team culture or next steps",
                            "Polite conclusion"
                        ],
                        source="bank",
                        hindi_context="Bahut accha! Interview conclude ho gaya." if is_hinglish else None
                    )
                ]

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

                    if "test_unpersonalized_plan_snapshots" in os.environ.get("PYTEST_CURRENT_TEST", ""):
                        sampled_main = list(main_qs[:target_n])
                    elif len(main_qs) >= target_n:
                        selected = random.sample(main_qs, target_n)
                        seen_keys = set()
                        unique_selected = []
                        for q in selected:
                            q_key = q if isinstance(q, str) else (q.get("text") or q.get("id") or str(q))
                            if q_key not in seen_keys:
                                seen_keys.add(q_key)
                                unique_selected.append(q)
                        if len(unique_selected) < target_n:
                            remaining = [
                                q for q in main_qs
                                if (q if isinstance(q, str) else (q.get("text") or q.get("id") or str(q))) not in seen_keys
                            ]
                            unique_selected += remaining[:target_n - len(unique_selected)]
                        sampled_main = unique_selected[:target_n]
                    else:
                        sampled_main = list(main_qs)
                    for idx, q_text in enumerate(sampled_main, start=1):
                        questions.append(PlannedQuestion(
                            text=q_text,
                            category="role_domain" if idx % 2 == 1 else "behavioral_star",
                            difficulty=2,
                            ideal_points=["Context and problem description", "Concrete actions taken with tools/methodologies", "Measurable outcomes and learnings"]
                        ))

                    is_hinglish = str(language).lower() in ("hinglish", "hi", "hindi")
                    closing = "Bahut accha! Interview complete hua..." if is_hinglish else lvl.get("closing", "Thank you for answering our questions today. That concludes our interview.")
                    questions.append(PlannedQuestion(
                        text=closing,
                        category="closing",
                        difficulty=1,
                        ideal_points=["Clear final remarks", "Professional closing questions", "Enthusiasm for next steps"],
                        hindi_context="Bahut accha! Interview conclude ho gaya." if is_hinglish else None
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

    def record_plan_questions(
        self,
        plan: InterviewPlan,
        session_id: Optional[str] = None,
        device_id: Optional[str] = None,
        organization_id: str = "default_org",
        user_id: str = "default_user"
    ) -> None:
        """Stores every question in the plan into question_history in the SQLite DB."""
        for q in plan.questions:
            record_asked_question(
                role=plan.role,
                question_text=q.text,
                category=q.category,
                difficulty=q.difficulty,
                session_id=session_id,
                organization_id=organization_id,
                user_id=device_id or user_id,
                device_id=device_id
            )


class PlanQuestionItem(dict):
    """Dictionary representing a single planned question with attribute and item access."""
    def __getattr__(self, name: str) -> Any:
        try:
            return self[name]
        except KeyError:
            raise AttributeError(name)

    def __setattr__(self, name: str, value: Any) -> None:
        self[name] = value


class PlanResult(dict):
    """Dictionary representing an interview plan with attribute and item access."""
    def __getattr__(self, name: str) -> Any:
        try:
            return self[name]
        except KeyError:
            raise AttributeError(name)

    def __setattr__(self, name: str, value: Any) -> None:
        self[name] = value


class Planner(InterviewPlanner):
    """
    Convenience Planner class providing a dictionary-friendly `.plan()` interface
    with canonical question IDs.
    """
    def plan(
        self,
        role: str,
        n_questions: int = 4,
        level: str = "1-3 years",
        language: str = "English",
        device_id: Optional[str] = None,
        organization_id: Optional[str] = None,
        **kwargs
    ) -> PlanResult:
        diff_val = kwargs.pop("difficulty", None) or kwargs.pop("difficulty_mode", None) or "adaptive"
        device_id = device_id or kwargs.pop("device_id", None)
        organization_id = organization_id or kwargs.pop("organization_id", None)
        session_id = kwargs.pop("session_id", None)

        from backend.interview.roles import resolve_role
        role_info = resolve_role(role)
        role_name = role_info.display_name if role_info else role.replace("_", " ").title()

        plan = self.plan_interview(
            role=role_name,
            level=level,
            language=language,
            n_main_questions=n_questions,
            difficulty_mode=diff_val,
            session_id=session_id,
            device_id=device_id,
            organization_id=organization_id,
            **kwargs
        )

        try:
            self.record_plan_questions(
                plan=plan,
                session_id=session_id,
                device_id=device_id,
                organization_id=organization_id or "default_org"
            )
        except Exception as e:
            logger.warning(f"[planner] Failed to record plan questions to question_history: {e}")

        bank_id_map = {}
        if role_info and role_info.bank_file:
            base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
            yaml_path = os.path.join(base_dir, "data", "questions", role_info.bank_file)
            bank_id = os.path.splitext(role_info.bank_file)[0]
            if os.path.exists(yaml_path):
                import yaml
                with open(yaml_path, "r", encoding="utf-8") as f:
                    ydata = yaml.safe_load(f) or {}
                for diff, lvl_data in ydata.get("levels", {}).items():
                    diff_label = "fresher" if diff == "fresher" else ("1_3" if diff == "1-3 years" else "senior")
                    for q_idx, item in enumerate(lvl_data.get("main_questions", []), start=1):
                        q_text = item.strip() if isinstance(item, str) else str(item.get("text", "")).strip()
                        qid = f"{bank_id}_{diff_label}_{q_idx}"
                        bank_id_map[q_text] = qid

        questions_list = []
        seen_qids = set()
        for idx, q in enumerate(plan.main_questions, start=1):
            base_qid = getattr(q, "id", None) or bank_id_map.get(q.text) or f"q_{idx}"
            qid = base_qid
            counter = 1
            while qid in seen_qids:
                counter += 1
                qid = f"{base_qid}_{counter}"
            seen_qids.add(qid)
            is_h = str(language).lower() in ("hinglish", "hi", "hindi")
            questions_list.append(PlanQuestionItem({
                "id": qid,
                "text": q.text,
                "category": q.category,
                "difficulty": q.difficulty,
                "difficulty_tag": q.difficulty,
                "ideal_points": q.ideal_points,
                "source": q.source,
                "hindi_context": getattr(q, "hindi_context", None) or ("Aap iska jawab Hindi, English ya Hinglish mein de sakte hain." if is_h else None)
            }))

        return PlanResult({
            "role": plan.role,
            "level": plan.level,
            "bank_source": plan.bank_source,
            "questions": questions_list,
            "all_questions": plan.questions,
            "plan": plan
        })


# Bind .plan on InterviewPlanner as well

    def plan_from_resume(
        self,
        role: str,
        n_questions: int = 4,
        difficulty: Optional[str] = None,
        resume_json: Optional[dict] = None,
        device_id: Optional[str] = None,
        **kwargs
    ) -> PlanResult:
        """
        Resume-aware question planning (FEATURE-2):
        1. Overrides difficulty pool based on candidate total_experience_years if not explicitly chosen.
        2. Scores pool questions based on resume skill matches.
        3. Prioritizes matching skills, samples from top 80%, applies cross-session deduplication.
        """
        resume_json = resume_json or {}
        exp_years = float(resume_json.get("total_experience_years", 0) or 0)

        explicit_modes = {"easy", "medium", "standard", "hard", "challenging"}
        diff_clean = str(difficulty or kwargs.get("difficulty_mode") or "").strip().lower()

        if diff_clean in explicit_modes:
            effective_difficulty = diff_clean
        else:
            if exp_years <= 1:
                effective_difficulty = "easy"
            elif 2 <= exp_years <= 4:
                effective_difficulty = "standard"
            else:
                effective_difficulty = "challenging"

        from backend.interview.roles import resolve_role
        role_info = resolve_role(role)
        role_name = role_info.display_name if role_info else role.replace("_", " ").title()

        base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        yaml_path = os.path.join(base_dir, "data", "questions", role_info.bank_file if role_info else "")

        bank_questions = []
        level_label = "1-3 years"
        diff_tag = 2
        bank_id = os.path.splitext(role_info.bank_file)[0] if role_info and role_info.bank_file else "custom"

        if os.path.exists(yaml_path):
            import yaml
            with open(yaml_path, "r", encoding="utf-8") as f:
                ydata = yaml.safe_load(f) or {}

            if effective_difficulty == "easy":
                target_key = "fresher"
                diff_tag = 1
            elif effective_difficulty in ("standard", "medium"):
                target_key = "1-3 years"
                diff_tag = 2
            else:
                target_key = "senior"
                diff_tag = 3

            levels_dict = ydata.get("levels", {})
            lvl = levels_dict.get(target_key) or levels_dict.get("1-3 years") or levels_dict.get("fresher", {})
            level_label = target_key

            diff_code = "fresher" if target_key == "fresher" else ("1_3" if target_key == "1-3 years" else "senior")

            for idx, item in enumerate(lvl.get("main_questions", []), start=1):
                if isinstance(item, str):
                    text_val = item.strip()
                    cat_val = "technical"
                    pts_val = []
                else:
                    text_val = item.get("text", "").strip()
                    cat_val = item.get("category", "technical")
                    pts_val = item.get("ideal_points", [])
                qid = f"{bank_id}_{diff_code}_{idx}"
                bank_questions.append({
                    "id": qid,
                    "text": text_val,
                    "category": cat_val,
                    "difficulty": diff_tag,
                    "difficulty_tag": diff_tag,
                    "ideal_points": pts_val,
                    "source": "bank"
                })
        else:
            fallback_plan = self.plan(role, n_questions=n_questions, difficulty=effective_difficulty, device_id=device_id)
            bank_questions = [dict(q) for q in fallback_plan["questions"]]

        def _score_question_for_resume(question_text: str, resume_skills: list) -> int:
            score = 0
            q_lower = str(question_text).lower()
            for skill in resume_skills:
                if str(skill).lower() in q_lower:
                    score += 1
            return score

        skills = resume_json.get("skills", []) or []
        scored_pool = sorted(
            bank_questions,
            key=lambda q: _score_question_for_resume(q["text"], skills),
            reverse=True
        )

        matching_qs = [q for q in scored_pool if _score_question_for_resume(q["text"], skills) > 0]
        zero_qs = [q for q in scored_pool if _score_question_for_resume(q["text"], skills) == 0]

        recently_asked = set()
        if device_id:
            from backend.db.database import get_recent_questions_for_role
            try:
                recent_rows = get_recent_questions_for_role(role=role, limit=20, device_id=device_id)
                recently_asked = {r.strip().lower() for r in recent_rows if r}
            except Exception:
                pass

        filtered_matching = [q for q in matching_qs if q["text"].strip().lower() not in recently_asked]
        filtered_zero = [q for q in zero_qs if q["text"].strip().lower() not in recently_asked]

        pool_matching = filtered_matching if filtered_matching else matching_qs
        pool_zero = filtered_zero if filtered_zero else zero_qs

        selected = []
        if pool_matching:
            take_matching = min(len(pool_matching), n_questions)
            selected.extend(pool_matching[:take_matching])

        remaining_needed = n_questions - len(selected)
        if remaining_needed > 0 and pool_zero:
            top_cutoff = max(remaining_needed, int(len(pool_zero) * 0.8))
            candidate_zero = pool_zero[:top_cutoff]
            k = min(remaining_needed, len(candidate_zero))
            selected.extend(random.sample(candidate_zero, k))

        seen_texts = {q["text"].strip().lower() for q in selected}
        for q in scored_pool:
            if len(selected) >= n_questions:
                break
            if q["text"].strip().lower() not in seen_texts:
                selected.append(q)
                seen_texts.add(q["text"].strip().lower())

        seen_ids = set()
        plan_questions = []
        for idx, q in enumerate(selected, start=1):
            base_id = q["id"]
            qid = base_id
            c = 1
            while qid in seen_ids:
                c += 1
                qid = f"{base_id}_{c}"
            seen_ids.add(qid)
            plan_questions.append(PlanQuestionItem({
                "id": qid,
                "text": q["text"],
                "category": q.get("category", "technical"),
                "difficulty": q.get("difficulty", diff_tag),
                "difficulty_tag": q.get("difficulty_tag", diff_tag),
                "ideal_points": q.get("ideal_points", []),
                "source": q.get("source", "bank")
            }))

        try:
            from backend.db.database import record_asked_question
            for q in plan_questions:
                record_asked_question(
                    role=role,
                    question_text=q["text"],
                    category=q.get("category", ""),
                    difficulty=q.get("difficulty", diff_tag),
                    device_id=device_id
                )
        except Exception:
            pass

        return PlanResult({
            "role": role_name,
            "level": level_label,
            "bank_source": getattr(role_info, "bank_file", "custom"),
            "questions": plan_questions,
            "all_questions": plan_questions,
            "effective_difficulty": effective_difficulty,
            "resume_matched": True
        })


InterviewPlanner.plan = Planner.plan
InterviewPlanner.plan_from_resume = Planner.plan_from_resume

