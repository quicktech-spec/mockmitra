import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from backend.db.database import Base
from backend.db.models import InterviewSession, InterviewTurn, InterviewEvaluation

@pytest.fixture
def test_db():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()

def test_database_save_and_load(test_db):
    # 1. Create and Save Session
    session = InterviewSession(
        role="Sales Executive",
        level="1-3 years",
        language="en",
        status="IN_PROGRESS"
    )
    test_db.add(session)
    test_db.commit()
    test_db.refresh(session)
    session_id = session.id
    assert session_id is not None

    # 2. Add Turns
    turn1 = InterviewTurn(
        session_id=session_id,
        turn_order=1,
        speaker="interviewer",
        text="Welcome to the interview.",
        state="warm_up",
        tts_time=1.2
    )
    turn2 = InterviewTurn(
        session_id=session_id,
        turn_order=2,
        speaker="candidate",
        text="Hello, thank you for having me.",
        state="warm_up",
        stt_time=0.8
    )
    test_db.add_all([turn1, turn2])
    test_db.commit()

    # 3. Add Evaluation
    evaluation = InterviewEvaluation(
        session_id=session_id,
        scores={"communication_clarity": 8.0, "overall": 8.0},
        strengths=["Clear voice", "Good pacing", "Relevant examples"],
        improvements=["Expand on closing", "Use more numbers", "Slow down"],
        rewritten_answer="A better rewritten answer here.",
        raw_json="{}"
    )
    test_db.add(evaluation)
    test_db.commit()

    # 4. Load & Verify
    loaded_session = test_db.query(InterviewSession).filter_by(id=session_id).first()
    assert loaded_session is not None
    assert loaded_session.role == "Sales Executive"
    assert len(loaded_session.turns) == 2
    assert loaded_session.turns[0].text == "Welcome to the interview."
    assert loaded_session.turns[1].speaker == "candidate"
    assert loaded_session.evaluation.scores["overall"] == 8.0
    assert len(loaded_session.evaluation.strengths) == 3
