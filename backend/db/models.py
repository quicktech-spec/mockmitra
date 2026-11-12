import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Integer, Float, DateTime, Text, ForeignKey, JSON
from sqlalchemy.orm import relationship
from backend.db.database import Base

def generate_uuid():
    return str(uuid.uuid4())

class InterviewSession(Base):
    __tablename__ = "interview_sessions"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    organization_id = Column(String(50), nullable=False, default="default_org", index=True)
    user_id = Column(String(50), nullable=False, default="default_user", index=True)
    device_id = Column(String(64), nullable=True, default="anonymous", index=True)
    resume_id = Column(String(36), nullable=True, index=True)
    role = Column(String(50), nullable=False, default="Sales Executive")
    level = Column(String(20), nullable=False, default="fresher") # fresher, 1-3 years, senior
    language = Column(String(20), nullable=False, default="en") # en, hi
    status = Column(String(20), nullable=False, default="IN_PROGRESS") # IN_PROGRESS, COMPLETED, ABORTED
    start_time = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    end_time = Column(DateTime, nullable=True)

    turns = relationship("InterviewTurn", back_populates="session", cascade="all, delete-orphan", order_by="InterviewTurn.turn_order")
    evaluation = relationship("InterviewEvaluation", back_populates="session", uselist=False, cascade="all, delete-orphan")

class InterviewTurn(Base):
    __tablename__ = "interview_turns"

    id = Column(Integer, primary_key=True, autoincrement=True)
    organization_id = Column(String(50), nullable=False, default="default_org", index=True)
    user_id = Column(String(50), nullable=False, default="default_user", index=True)
    session_id = Column(String(36), ForeignKey("interview_sessions.id"), nullable=False)
    turn_order = Column(Integer, nullable=False)
    speaker = Column(String(20), nullable=False) # interviewer, candidate
    text = Column(Text, nullable=False)
    state = Column(String(30), nullable=False, default="main_question") # warm_up, main_question, follow_up, closing
    stt_time = Column(Float, default=0.0)
    llm_time = Column(Float, default=0.0)
    tts_time = Column(Float, default=0.0)
    total_turn_time = Column(Float, default=0.0)
    speech_seconds = Column(Float, default=0.0)
    total_seconds = Column(Float, default=0.0)
    word_count = Column(Integer, default=0)
    thinking_time_s = Column(Float, default=0.0)
    longest_pause_s = Column(Float, default=0.0)
    segments = Column(JSON, default=list)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    session = relationship("InterviewSession", back_populates="turns")

class InterviewEvaluation(Base):
    __tablename__ = "interview_evaluations"

    id = Column(Integer, primary_key=True, autoincrement=True)
    organization_id = Column(String(50), nullable=False, default="default_org", index=True)
    user_id = Column(String(50), nullable=False, default="default_user", index=True)
    session_id = Column(String(36), ForeignKey("interview_sessions.id"), unique=True, nullable=False)
    scores = Column(JSON, nullable=False) # dict: communication_clarity, fluency, content_examples, confidence_structure, relevance, overall
    strengths = Column(JSON, nullable=False) # list of 3 strings
    improvements = Column(JSON, nullable=False) # list of 3 strings
    rewritten_answer = Column(Text, nullable=False)
    raw_json = Column(Text, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    session = relationship("InterviewSession", back_populates="evaluation")

class QuestionHistory(Base):
    __tablename__ = "question_history"

    id = Column(Integer, primary_key=True, autoincrement=True)
    organization_id = Column(String(50), nullable=False, default="default_org", index=True)
    user_id = Column(String(50), nullable=False, default="default_user", index=True)
    role = Column(String(100), nullable=False, index=True)
    question_text = Column(Text, nullable=False)
    category = Column(String(50), nullable=True)
    difficulty = Column(Integer, default=1)
    session_id = Column(String(36), nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

class CallLog(Base):
    __tablename__ = "call_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    organization_id = Column(String(50), nullable=False, default="default_org", index=True)
    user_id = Column(String(50), nullable=False, default="default_user", index=True)
    session_id = Column(String(36), nullable=True, index=True)
    call_type = Column(String(20), nullable=False) # llm, stt, tts
    provider = Column(String(50), nullable=False) # groq, gemini, edge_tts, whisper
    model = Column(String(50), nullable=False)
    input_tokens = Column(Integer, default=0) # tokens or audio duration in ms / chars
    output_tokens = Column(Integer, default=0)
    total_tokens = Column(Integer, default=0)
    latency_ms = Column(Float, default=0.0)
    estimated_cost_usd = Column(Float, default=0.0)
    status = Column(String(20), default="success") # success, error, rate_limited
    error_message = Column(Text, nullable=True)
    key_slot = Column(String(50), nullable=True) # e.g. groq#1, groq#2
    rotation_count = Column(Integer, default=0) # number of key rotations performed
    estimated = Column(Integer, default=0) # 1 if tokens estimated, 0 if from usage
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

class PracticeHistory(Base):
    __tablename__ = "practice_history"

    session_id = Column(String(36), primary_key=True)
    device_id = Column(String(64), nullable=False, index=True)
    user_id = Column(String(50), nullable=True, index=True)
    date_utc = Column(DateTime, default=lambda: datetime.now(timezone.utc), index=True)
    role = Column(String(100), nullable=False)
    difficulty_mode = Column(String(30), nullable=False, default="adaptive")
    n_planned = Column(Integer, default=0)
    n_answered = Column(Integer, default=0)
    headline = Column(Float, default=0.0)
    provisional = Column(Integer, default=0) # 1 if provisional, 0 otherwise
    relevance = Column(Float, default=0.0)
    depth_and_evidence = Column(Float, default=0.0)
    structure_and_clarity = Column(Float, default=0.0)
    professionalism = Column(Float, default=0.0)
    per_question_scores = Column(JSON, nullable=False, default=list)
    report_markdown = Column(Text, nullable=False, default="")

    def to_dict(self):
        return {
            "session_id": self.session_id,
            "device_id": self.device_id,
            "date": self.date_utc.isoformat() if self.date_utc else None,
            "date_utc": self.date_utc.isoformat() if self.date_utc else None,
            "role": self.role,
            "difficulty_mode": self.difficulty_mode,
            "n_planned": self.n_planned,
            "n_answered": self.n_answered,
            "headline": round(self.headline, 1),
            "provisional": bool(self.provisional),
            "dimension_scores": {
                "relevance": round(self.relevance, 1),
                "depth_and_evidence": round(self.depth_and_evidence, 1),
                "structure_and_clarity": round(self.structure_and_clarity, 1),
                "professionalism": round(self.professionalism, 1)
            },
            "per_question_scores": self.per_question_scores or [],
            "report_markdown": self.report_markdown or ""
        }

class User(Base):
    __tablename__ = "users"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    phone = Column(String(20), unique=True, nullable=True, index=True)
    email = Column(String(100), unique=True, nullable=True, index=True)
    name = Column(String(100), nullable=True)
    created_at = Column(String(40), default=lambda: datetime.now(timezone.utc).isoformat())
    last_login = Column(String(40), nullable=True)
    device_id = Column(String(64), nullable=True, index=True)


class OtpSession(Base):
    __tablename__ = "otp_sessions"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    phone = Column(String(20), nullable=False, index=True)
    otp_code = Column(String(10), nullable=False)
    expires_at = Column(String(40), nullable=False)
    used = Column(Integer, default=0)
    created_at = Column(String(40), default=lambda: datetime.now(timezone.utc).isoformat())


class UserResume(Base):
    __tablename__ = "user_resumes"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    user_id = Column(String(50), nullable=False, index=True)
    filename = Column(String(255), nullable=True)
    raw_text = Column(Text, nullable=False)
    parsed_json = Column(Text, nullable=True)
    uploaded_at = Column(String(40), default=lambda: datetime.now(timezone.utc).isoformat())
    is_active = Column(Integer, default=1, index=True)
