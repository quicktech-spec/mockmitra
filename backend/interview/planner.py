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
    questions: List[PlannedQuestion] = Field(..., min_length=3, description="Structured interview questions")

    @model_validator(mode="after")
    def validate_structure(self) -> "InterviewPlan":
        # Ensure at least 4 questions total by inserting a role behavioral question if model returned only 3
        if len(self.questions) < 4:
            has_behavioral = any(q.category == "behavioral_star" for q in self.questions)
            if not has_behavioral:
                self.questions.insert(
                    -1 if len(self.questions) > 1 else len(self.questions),
                    PlannedQuestion(
                        text=f"Describe a challenging situation or obstacle you resolved in your work related to {self.role}.",
                        category="behavioral_star",
                        difficulty=2,
                        ideal_points=[
                            "Context and problem framing using STAR method",
                            "Specific actions taken with tools and methodologies",
                            "Measurable positive resolution and team impact"
                        ]
                    )
                )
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
        session_id: Optional[str] = None
    ) -> InterviewPlan:
        """
        Generates a customized interview plan for any free-text role using LLM structured output.
        Enforces variety, protected-topic protection, and fallback safety.
        """
        role_clean = role.strip()
        is_vague = detect_vague_role(role_clean)
        vague_notice = None
        if is_vague:
            vague_notice = (
                f"The entered role '{role_clean}' is broad or ambiguous. "
                "A general-competency plan (evaluating problem-solving, communication, teamwork, and ownership) has been generated."
            )

        min_q, max_q = self._get_target_counts(length)

        # Retrieve last 30 questions for this role to prevent duplication
        recent_questions = get_recent_questions_for_role(role_clean, limit=30)
        recent_context = ""
        if recent_questions:
            recent_context = (
                "RECENTLY ASKED QUESTIONS FOR THIS ROLE (MANDATORY NEGATIVE CONSTRAINT: "
                "DO NOT REPEAT, DUPLICATE, OR CLOSELY PARAPHRASE ANY OF THESE SCENARIOS OR QUESTIONS):\n"
                + "\n".join(f"- {q}" for q in recent_questions[:30])
                + "\nYOU MUST ASK QUESTIONS COVERING COMPLETELY DIFFERENT PROBLEMS, TOPICS, AND SCENARIOS."
            )

        # Additional JD and CV context
        extra_context = ""
        if job_description and job_description.strip():
            extra_context += f"\nPASTED JOB DESCRIPTION:\n{job_description.strip()[:1500]}\n"
        if cv and cv.strip():
            extra_context += f"\nCANDIDATE CV / RESUME:\n{cv.strip()[:1500]}\n"

        # Varied focus topics to ensure diverse question dimensions across runs
        is_support = any(kw in role_clean.lower() for kw in ["support", "service", "helpdesk", "call center", "care", "agent"])
        is_hr_or_manager = any(kw in role_clean.lower() for kw in ["hr", "human resource", "recruit", "talent", "hiring", "lead", "manager", "head"])
        is_senior = "senior" in str(level).lower() or "5+" in str(level).lower() or "lead" in str(level).lower()

        if is_support:
            focus_angles = [
                "handling deeply upset or angry customer de-escalation and retention",
                "urgent triage and prioritizing incoming tickets during high-volume spikes or outages",
                "structured troubleshooting and root-cause discovery for technical glitches",
                "collaborating with product and engineering teams on bug reports and documentation gaps",
                "maintaining empathy, patience, and high CSAT under strict SLA targets",
                "handling difficult policy enforcement while preserving customer trust"
            ]
        elif not is_hr_or_manager and not is_senior:
            # Individual contributor roles (fresher, 1-3 years): no onboarding/hiring angles
            focus_angles = [
                "cross-functional stakeholder communication and conflict resolution",
                "crisis management, emergency triaging, and urgent incident response",
                "prioritization under tight deadlines and competing task trade-offs",
                "data-driven metrics, quality assurance, and execution best practices",
                "customer or user feedback integration and problem-solving",
                "handling ambiguous project requirements or shifting priorities"
            ]
        else:
            focus_angles = [
                "cross-functional stakeholder conflict and negotiation",
                "crisis management, emergency triaging, and urgent incident response",
                "budgeting, resource trade-offs, and technical debt decisions",
                "team mentorship, coaching, and onboarding junior members",
                "data-driven metrics, retrospective process optimization, and KPIs",
                "customer dissatisfaction escalation and recovery strategies",
                "vendor evaluation, external dependency failures, and contract management",
                "scope change management and handling shifting executive priorities"
            ]

        chosen_angles = random.sample(focus_angles, min(2, len(focus_angles)))
        angle_hint = f"Focus particularly on unique aspects such as: {chosen_angles[0]} AND {chosen_angles[1]}."

        role_enforcement_note = ""
        if is_support:
            role_enforcement_note = "\nMANDATORY: This is a Customer Support interview. NEVER ask questions about recruiting, hiring, or onboarding new employees. Focus strictly on customer empathy, de-escalation, troubleshooting, and support workflows.\n"

        # Unique entropy seed to guarantee variation
        entropy_token = f"seed_{random.randint(100000, 999999)}_{uuid.uuid4().hex[:6]}"

        user_prompt = f"""Plan an interview for:
- Job Role: {role_clean}
- Seniority Level: {level}
- Language: {language}
- Target Duration: {length} (Target question count: {min_q} to {max_q} questions total)
- Variety Focus: {angle_hint}
- Randomness Token: {entropy_token}
{role_enforcement_note}
{extra_context}
{recent_context}

Generate the structured JSON plan now with 1 warm_up, role_domain and behavioral_star questions, and 1 closing question.
Ensure questions are completely unique and do not borrow phrasing or scenarios from previous questions.
"""

        messages = [
            {"role": "system", "content": PLANNER_SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt}
        ]

        model_name = getattr(self.settings, "planner_model", "qwen/qwen3.8-27b")
        sess_id = session_id or f"session_{uuid.uuid4().hex[:8]}"

        # Attempt 1: Call with json_object mode
        try:
            plan = self._call_model_for_plan(model_name, messages, role_clean, level, language, length, is_vague, vague_notice)
            self.record_plan_questions(plan, session_id=sess_id)
            return plan
        except Exception as e:
            logger.warning("Planner initial call failed (%s). Retrying with schema reminder...", e)

        # Attempt 2: Retry with explicit reminder
        try:
            retry_messages = messages + [
                {"role": "assistant", "content": '{"error": "invalid format"}'},
                {"role": "user", "content": "Please output strictly the valid JSON object conforming to the schema with all required fields."}
            ]
            plan = self._call_model_for_plan(model_name, retry_messages, role_clean, level, language, length, is_vague, vague_notice)
            self.record_plan_questions(plan, session_id=sess_id)
            return plan
        except Exception as retry_err:
            logger.error("Planner retry failed (%s). Falling back to safe question bank.", retry_err)

        # Fallback to local question bank
        fallback_plan = self._build_fallback_plan(role_clean, level, language, length, is_vague, vague_notice)
        self.record_plan_questions(fallback_plan, session_id=sess_id)
        return fallback_plan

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
                    time.sleep(3.5)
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
        vague_notice: Optional[str]
    ) -> InterviewPlan:
        """Constructs a guaranteed valid plan using data/questions or generic bank with random order."""
        min_q, max_q = self._get_target_counts(length)

        # Check local yaml banks
        base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        role_snake = role.lower().replace(" ", "_").replace("-", "_")
        yaml_path = os.path.join(base_dir, "data", "questions", f"{role_snake}.yaml")

        questions = []
        if os.path.exists(yaml_path):
            try:
                import yaml
                with open(yaml_path, "r", encoding="utf-8") as f:
                    ydata = yaml.safe_load(f)
                norm_level = level.lower().strip()
                lvl = ydata.get("levels", {}).get(norm_level) or ydata.get("levels", {}).get("1-3 years") or ydata.get("levels", {}).get("fresher", {})
                
                warmup = lvl.get("warm_up", f"Welcome to the interview. Please introduce yourself and your background relevant to {role}.")
                questions.append(PlannedQuestion(
                    text=warmup,
                    category="warm_up",
                    difficulty=1,
                    ideal_points=["Clear introduction of career background", "Key technical or functional achievements", "Motivation for this role"]
                ))

                main_qs = lvl.get("main_questions", [])
                random.shuffle(main_qs)
                for q_text in main_qs[:max_q - 2]:
                    questions.append(PlannedQuestion(
                        text=q_text,
                        category="role_domain" if len(questions) % 2 == 1 else "behavioral_star",
                        difficulty=random.choice([1, 2, 3]),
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

        # If questions still empty (e.g. unknown role), build general competency bank
        if len(questions) < 4:
            questions = [
                PlannedQuestion(
                    text=f"Welcome to your interview for {role}. To start, could you please introduce yourself and summarize your professional journey?",
                    category="warm_up",
                    difficulty=1,
                    ideal_points=["Clear professional background", "Highlighting core skills", "Expressing interest in the position"]
                ),
                PlannedQuestion(
                    text=f"What methodologies and quality practices do you follow to ensure high performance and reliability as a {role}?",
                    category="role_domain",
                    difficulty=2,
                    ideal_points=["Specific technical or domain workflow", "Quality control and error mitigation", "Handling unexpected delays"]
                ),
                PlannedQuestion(
                    text="Describe a high-stakes or time-sensitive challenge you encountered in a recent project. How did you prioritize and resolve it?",
                    category="behavioral_star",
                    difficulty=2,
                    ideal_points=["STAR method structured response", "Specific personal contributions", "Quantified positive impact"]
                ),
                PlannedQuestion(
                    text="Tell me about a situation where you had a disagreement with a team member or stakeholder regarding a project requirement.",
                    category="behavioral_star",
                    difficulty=2,
                    ideal_points=["Active listening and empathy", "Constructive debate focusing on business goals", "Successful collaborative resolution"]
                ),
                PlannedQuestion(
                    text=f"How do you stay updated with industry trends and continuously upgrade your skills in {role}?",
                    category="role_domain",
                    difficulty=1,
                    ideal_points=["Continuous learning habits", "Applying new learnings to work", "Knowledge sharing with team"]
                ),
                PlannedQuestion(
                    text="Thank you for your responses today. Do you have any questions for me regarding this role or our team?",
                    category="closing",
                    difficulty=1,
                    ideal_points=["Thoughtful inquiry about team culture or goals", "Reiterating enthusiasm for the role", "Professional conclusion"]
                )
            ]

        # Slice to requested count
        if len(questions) > max_q:
            questions = [questions[0]] + questions[1:max_q - 1] + [questions[-1]]

        return InterviewPlan(
            role=role,
            level=level,
            language=language,
            length=length,
            is_vague_role=is_vague,
            vague_role_notice=vague_notice,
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
