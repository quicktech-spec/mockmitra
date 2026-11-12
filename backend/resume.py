import io
import re
import json
import uuid
import logging
from datetime import datetime, timezone
from typing import Optional, Dict, Any
import pypdf
import docx
from sqlalchemy.orm import Session

from backend.config import Settings, load_settings
from backend.db.models import UserResume
from backend.llm.client import MultiProviderLLMClient

logger = logging.getLogger("ai_interviewer.resume")

MAX_FILE_SIZE_BYTES = 5 * 1024 * 1024  # 5 MB hard limit

def extract_text_from_file(filename: str, file_bytes: bytes) -> str:
    """
    Extracts text from PDF or DOCX file bytes.
    Enforces 5MB size limit and file extension validation.
    """
    if len(file_bytes) > MAX_FILE_SIZE_BYTES:
        raise ValueError(f"File size ({len(file_bytes)} bytes) exceeds the 5MB maximum limit.")

    lower = (filename or "").lower()
    if lower.endswith(".pdf"):
        try:
            reader = pypdf.PdfReader(io.BytesIO(file_bytes))
            text_pages = [page.extract_text() for page in reader.pages if page.extract_text()]
            return "\n".join(text_pages).strip()
        except Exception as e:
            raise ValueError(f"Could not read PDF document: {e}")
    elif lower.endswith(".docx") or lower.endswith(".doc"):
        try:
            doc = docx.Document(io.BytesIO(file_bytes))
            lines = [p.text for p in doc.paragraphs if p.text]
            for tbl in doc.tables:
                for row in tbl.rows:
                    for cell in row.cells:
                        if cell.text:
                            lines.append(cell.text)
            return "\n".join(lines).strip()
        except Exception as e:
            raise ValueError(f"Could not read DOCX document: {e}")
    else:
        raise ValueError("Unsupported file format. Only PDF and DOCX files are allowed.")


def parse_resume_with_llm(
    raw_text: str,
    settings: Optional[Settings] = None,
    client: Optional[MultiProviderLLMClient] = None
) -> Dict[str, Any]:
    """
    Parses raw resume text into structured JSON using LLM (or heuristic fallback).
    Enforces exact keys:
    - candidate_name: str
    - total_experience_years: int/float
    - current_role: str
    - skills: list of str
    - industries: list of str
    - education_level: str
    """
    st = settings or load_settings()
    llm = client or MultiProviderLLMClient(settings=st)

    prompt = f"""Extract from this resume and return JSON only, no explanation:
{{
  "candidate_name": "",
  "total_experience_years": 0,
  "current_role": "",
  "skills": [],
  "industries": [],
  "education_level": ""
}}

Resume text:
{raw_text[:3000]}"""

    llm_output = ""
    try:
        resp = llm.generate(
            messages=[{"role": "user", "content": prompt}],
            temperature=0.1,
            max_tokens=500,
            call_type="resume_parse"
        )
        llm_output = resp.content if hasattr(resp, "content") else str(resp)
    except Exception as e:
        logger.warning("[resume] LLM generation failed or unavailable: %s. Using heuristic parse.", e)

    return clean_and_validate_resume_json(llm_output, raw_text)


def clean_and_validate_resume_json(content: str, raw_text: str = "") -> Dict[str, Any]:
    """
    Parses and sanitizes LLM JSON output, ensuring required keys and data types.
    """
    default_res = {
        "candidate_name": "",
        "total_experience_years": 0,
        "current_role": "",
        "skills": [],
        "industries": [],
        "education_level": ""
    }

    if not content or not content.strip():
        return heuristic_resume_parse(raw_text)

    clean = content.strip()
    # Remove markdown code fences if wrapped in ```json ... ```
    if "```" in clean:
        match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", clean, re.DOTALL)
        if match:
            clean = match.group(1).strip()
        else:
            clean = re.sub(r"^```(?:json)?|```$", "", clean, flags=re.MULTILINE).strip()

    data = None
    try:
        data = json.loads(clean)
    except Exception:
        # Try finding outermost brace
        m = re.search(r"(\{.*\})", clean, re.DOTALL)
        if m:
            try:
                data = json.loads(m.group(1))
            except Exception:
                pass

    if not isinstance(data, dict):
        return heuristic_resume_parse(raw_text)

    # Ensure all keys exist
    for k, v in default_res.items():
        if k not in data:
            data[k] = v

    # Normalize total_experience_years
    try:
        val = float(data.get("total_experience_years", 0))
        data["total_experience_years"] = int(val) if val.is_integer() else val
    except Exception:
        data["total_experience_years"] = 0

    # Ensure lists
    if not isinstance(data.get("skills"), list):
        data["skills"] = [str(data["skills"])] if data.get("skills") else []
    if not isinstance(data.get("industries"), list):
        data["industries"] = [str(data["industries"])] if data.get("industries") else []

    # Clean string fields
    for field in ("candidate_name", "current_role", "education_level"):
        if not isinstance(data.get(field), str):
            data[field] = str(data.get(field) or "")

    return data


def heuristic_resume_parse(raw_text: str) -> Dict[str, Any]:
    """Fallback heuristic parser if LLM is offline or output is invalid."""
    years = 0
    m_exp = re.search(r"(\d+)(?:\+|\.5)?\s*(?:years?|yrs?)(?:\s+of)?\s*(?:experience|exp)?", raw_text, re.IGNORECASE)
    if m_exp:
        try:
            years = int(m_exp.group(1))
        except Exception:
            pass

    common_skills = ["GST", "Tally", "Excel", "Accounting", "Python", "Java", "SQL", "React", "Sales", "Communication"]
    found_skills = [s for s in common_skills if s.lower() in raw_text.lower()]

    name_match = re.search(r"(?:name\s*[:\-]?\s*|candidate\s*[:\-]?\s*)([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)", raw_text, re.IGNORECASE)
    candidate_name = name_match.group(1) if name_match else "Candidate"

    return {
        "candidate_name": candidate_name,
        "total_experience_years": years,
        "current_role": "",
        "skills": found_skills,
        "industries": [],
        "education_level": ""
    }


def save_user_resume(
    db: Session,
    user_id: str,
    filename: str,
    raw_text: str,
    parsed_json: Dict[str, Any]
) -> UserResume:
    """Marks previous user resumes inactive, saves and returns active UserResume."""
    # Deactivate existing resumes
    db.query(UserResume).filter(
        UserResume.user_id == user_id,
        UserResume.is_active == 1
    ).update({"is_active": 0})
    db.commit()

    resume_entry = UserResume(
        id=str(uuid.uuid4()),
        user_id=user_id,
        filename=filename,
        raw_text=raw_text,
        parsed_json=json.dumps(parsed_json),
        uploaded_at=datetime.now(timezone.utc).isoformat(),
        is_active=1
    )
    db.add(resume_entry)
    db.commit()
    db.refresh(resume_entry)
    return resume_entry


def get_active_resume_for_user(db: Session, user_id: str) -> Optional[UserResume]:
    """Retrieves current user's active resume record."""
    return (
        db.query(UserResume)
        .filter(UserResume.user_id == user_id, UserResume.is_active == 1)
        .order_by(UserResume.uploaded_at.desc())
        .first()
    )
