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

