"""
tests/test_resume.py

Unit and integration tests for FEATURE-2 Resume Upload + Custom Questions:
1. test_resume_upload_pdf() — upload sample PDF, verify raw_text extracted
2. test_resume_upload_docx() — upload sample DOCX, verify raw_text extracted
3. test_resume_parse_structure() — mock LLM response, verify parsed_json has all keys
4. test_plan_from_resume_experience_routing_fresher() — 0 years exp → fresher pool questions
5. test_plan_from_resume_experience_routing_senior() — 5 years exp → senior pool questions
6. test_plan_from_resume_skill_matching() — resume with "GST" skill → GST questions prioritized
7. test_resume_upload_too_large() — 6MB file → 400 error
8. test_resume_get_me_no_resume() — no resume uploaded → 404
"""

import os
import sys
import io
import random
from unittest.mock import MagicMock
import pytest
from fastapi.testclient import TestClient

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from backend.server import app
from backend.db.database import SessionLocal, init_db
from backend.db.models import OtpSession
from backend.interview.planner import Planner
from backend.resume import clean_and_validate_resume_json, parse_resume_with_llm

client = TestClient(app)

@pytest.fixture(autouse=True)
def setup_db():
    init_db()

def _get_auth_token_for_new_user(name: str = "Candidate User") -> str:
    """Helper to authenticate a fresh phone user and return JWT token."""
    phone = f"+9199{random.randint(10000000, 99999999)}"
    req_resp = client.post("/auth/request-otp", json={"phone": phone})
    assert req_resp.status_code == 200

    db = SessionLocal()
    try:
        otp_rec = (
            db.query(OtpSession)
            .filter(OtpSession.phone == phone, OtpSession.used == 0)
            .order_by(OtpSession.created_at.desc())
            .first()
        )
        assert otp_rec is not None
        code = otp_rec.otp_code
    finally:
        db.close()

    v_resp = client.post("/auth/verify-otp", json={"phone": phone, "otp": code, "name": name})
    assert v_resp.status_code == 200
    return v_resp.json()["token"]

def _generate_sample_pdf_bytes(text_content: str = "Candidate: Aarav Sharma. 3 years experience.") -> bytes:
    """Generates a minimal, valid PDF containing searchable text stream."""
    stream_content = f"BT /F1 12 Tf 72 712 Td ({text_content}) Tj ET".encode("latin-1")
    length = len(stream_content)
    pdf_bytes = (
        b"%PDF-1.4\n"
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n"
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n"
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>\nendobj\n"
        b"4 0 obj\n<< /Length " + str(length).encode() + b" >>\nstream\n"
        + stream_content + b"\nendstream\nendobj\n"
        b"5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n"
        b"xref\n0 6\n0000000000 65535 f \n0000000009 00000 n \n0000000058 00000 n \n0000000115 00000 n \n0000000229 00000 n \n0000000334 00000 n \n"
        b"trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n403\n%%EOF"
    )
    return pdf_bytes

def _generate_sample_docx_bytes(paragraphs: list) -> bytes:
    """Generates an in-memory DOCX document."""
    import docx
    doc = docx.Document()
    for p in paragraphs:
        doc.add_paragraph(p)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()

def test_resume_upload_pdf():
    """Uploads a valid PDF resume, asserts 200, and verifies extracted raw_text."""
    token = _get_auth_token_for_new_user("PDF Candidate")
    pdf_bytes = _generate_sample_pdf_bytes("Aarav Sharma - Accountant with 3 years experience in Tally and GST.")

    resp = client.post(
        "/resume/upload",
        headers={"Authorization": f"Bearer {token}"},
        files={"file": ("resume.pdf", pdf_bytes, "application/pdf")}
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert "id" in data
    assert "parsed_json" in data
    assert data["raw_text_length"] > 0
    assert "Aarav Sharma" in data["raw_text"]

def test_resume_upload_docx():
    """Uploads a valid DOCX resume, asserts 200, and verifies extracted raw_text."""
    token = _get_auth_token_for_new_user("DOCX Candidate")
    docx_bytes = _generate_sample_docx_bytes([
        "Priya Patel",
        "Experience: 4 years as Senior Financial Analyst",
        "Key Skills: GST, Excel, Financial Modeling, Balance Sheets"
    ])

    resp = client.post(
        "/resume/upload",
        headers={"Authorization": f"Bearer {token}"},
        files={"file": ("resume.docx", docx_bytes, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")}
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert "id" in data
    assert "parsed_json" in data
    assert data["raw_text_length"] > 0
    assert "Priya Patel" in data["raw_text"]

def test_resume_parse_structure():
    """Mocks LLM response and verifies parsed_json conforms to exact required keys."""
    mock_llm_json = """
    ```json
    {
      "candidate_name": "Rohan Verma",
      "total_experience_years": 4,
      "current_role": "Chartered Accountant",
      "skills": ["GST", "Tally ERP", "Tax Audits"],
      "industries": ["Financial Services"],
      "education_level": "Chartered Accountant (ICAI)"
    }
    ```
    """
    mock_client = MagicMock()
    mock_client.generate.return_value = MagicMock(content=mock_llm_json)

    parsed = parse_resume_with_llm("raw resume text", client=mock_client)
    required_keys = [
        "candidate_name",
        "total_experience_years",
        "current_role",
        "skills",
        "industries",
        "education_level"
    ]
    for key in required_keys:
        assert key in parsed, f"Missing key '{key}' in parsed resume json"

    assert parsed["candidate_name"] == "Rohan Verma"
    assert parsed["total_experience_years"] == 4
    assert "GST" in parsed["skills"]

def test_plan_from_resume_experience_routing_fresher():
    """0 years experience routes to fresher pool (difficulty_tag 1)."""
    p = Planner()
    res = p.plan_from_resume("accountant", n_questions=4, resume_json={"total_experience_years": 0})
    tags = [q.get("difficulty_tag") for q in res["questions"]]
    assert tags == [1, 1, 1, 1], f"Expected fresher tags [1, 1, 1, 1], got {tags}"

def test_plan_from_resume_experience_routing_senior():
    """5 years experience routes to senior pool (difficulty_tag 3)."""
    p = Planner()
    res = p.plan_from_resume("accountant", n_questions=4, resume_json={"total_experience_years": 5})
    tags = [q.get("difficulty_tag") for q in res["questions"]]
    assert tags == [3, 3, 3, 3], f"Expected senior tags [3, 3, 3, 3], got {tags}"

def test_plan_from_resume_skill_matching():
    """Resume with GST skill prioritizes GST questions in selection."""
    p = Planner()
    res = p.plan_from_resume("accountant", n_questions=4, resume_json={"skills": ["GST"]})
    gst_matched = any("gst" in str(q.get("text", "")).lower() for q in res["questions"])
    assert gst_matched, "Expected at least one GST-matched question to be selected"

def test_resume_upload_too_large():
    """Files exceeding 5MB are rejected with HTTP 400."""
    token = _get_auth_token_for_new_user("Large File User")
    large_bytes = b"0" * (6 * 1024 * 1024)  # 6 MB

    resp = client.post(
        "/resume/upload",
        headers={"Authorization": f"Bearer {token}"},
        files={"file": ("large_resume.pdf", large_bytes, "application/pdf")}
    )
    assert resp.status_code == 400, f"Expected 400, got {resp.status_code}"

def test_resume_get_me_no_resume():
    """GET /resume/me with no resume uploaded returns HTTP 404."""
    token = _get_auth_token_for_new_user("No Resume User")
    resp = client.get("/resume/me", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 404, f"Expected 404, got {resp.status_code}"
