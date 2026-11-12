import pytest
import uuid
from backend.config import Settings
from backend.interview.planner import Planner
from backend.interview.evaluator import PerAnswerEvaluator
from backend.interview.engine import InterviewEngine
from backend.db.models import InterviewSession
from backend.db.database import SessionLocal


def test_hinglish_warm_up_text():
    p = Planner()
    res = p.plan(role="accountant", language="hinglish")
    warmup_text = res["plan"].questions[0].text
    closing_text = res["plan"].questions[-1].text
    assert "Namaste! Apne baare mein batayein" in warmup_text
    assert "Bahut accha! Interview complete hua" in closing_text


def test_hinglish_evaluator_prompt_includes_hindi_note():
    evaluator = PerAnswerEvaluator(Settings(groq_api_key="mock-key-dummy"))
    prompt = evaluator.build_evaluation_prompt(
        role="accountant",
        level="1-3 years",
        question="What is GST?",
        answer="GST stands for Goods and Services Tax.",
        language="hinglish"
    )
    assert "Candidate may answer in Hindi, English or Hinglish — all acceptable" in prompt


def test_hinglish_cross_question_prompt_includes_hindi_note():
    eng = InterviewEngine(Settings(groq_api_key="mock-key-dummy"), role="accountant", language="hinglish")
    prompt = eng.get_cross_question_prompt("Main ledger scrutiny karta hoon.")
    assert "Ask follow-up in Hinglish (Hindi+English mix)" in prompt


def test_language_stored_in_session():
    eng = InterviewEngine(Settings(groq_api_key="mock-key-dummy"), role="accountant", language="hinglish")
    assert eng.language in ("hinglish", "hi")
    assert eng.is_hinglish is True

    session_id = f"test_{uuid.uuid4().hex[:8]}"
    db = SessionLocal()
    fetched = None
    try:
        sess = InterviewSession(
            id=session_id,
            role="accountant",
            level="1-3 years",
            language="hinglish",
            status="IN_PROGRESS"
        )
        db.add(sess)
        db.commit()
        fetched = db.query(InterviewSession).filter(InterviewSession.id == session_id).first()
        assert fetched is not None
        assert fetched.language == "hinglish"
    finally:
        if fetched:
            db.delete(fetched)
            db.commit()
        db.close()
