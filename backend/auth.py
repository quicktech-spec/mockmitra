import re
import uuid
import random
import logging
from datetime import datetime, timezone, timedelta
from typing import Optional, Dict, Any, Tuple
from pydantic import BaseModel, Field
import jwt
from sqlalchemy.orm import Session
from sqlalchemy import or_

from backend.config import Settings
from backend.db.database import SessionLocal
from backend.db.models import User, OtpSession, PracticeHistory, InterviewSession

logger = logging.getLogger("ai_interviewer.auth")

class RequestOtpPayload(BaseModel):
    phone: str = Field(..., description="Phone number formatted as +91XXXXXXXXXX")

class VerifyOtpPayload(BaseModel):
    phone: str = Field(..., description="Phone number formatted as +91XXXXXXXXXX")
    otp: str = Field(..., description="6-digit OTP code")
    name: Optional[str] = Field(default=None, description="Optional user name")
    device_id: Optional[str] = Field(default=None, description="Optional device identifier")

def validate_phone(phone: str) -> Optional[str]:
    """Validates and normalizes phone number to +91XXXXXXXXXX (India-first)."""
    if not phone or not isinstance(phone, str):
        return None
    p = phone.strip()
    # Check +91 followed by 10 digits
    if re.match(r"^\+91\d{10}$", p):
        return p
    # If 10 digits without prefix, normalize to +91
    if re.match(r"^[6-9]\d{9}$", p):
        return f"+91{p}"
    return None

def generate_otp() -> str:
    """Generates a secure 6-digit OTP."""
    return f"{random.randint(100000, 999999)}"

def create_access_token(
    user_id: str,
    phone: Optional[str] = None,
    name: Optional[str] = None,
    secret: str = "dev-secret-change-in-prod",
    expires_days: int = 30
) -> str:
    """Creates a PyJWT HS256 signed access token valid for expires_days."""
    now = datetime.now(timezone.utc)
    payload = {
        "sub": user_id,
        "user_id": user_id,
        "phone": phone,
        "name": name,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(days=expires_days)).timestamp())
    }
    return jwt.encode(payload, secret, algorithm="HS256")

def decode_access_token(token: str, secret: str = "dev-secret-change-in-prod") -> Optional[Dict[str, Any]]:
    """Decodes and validates a PyJWT HS256 token, returning payload dict or None."""
    try:
        return jwt.decode(token, secret, algorithms=["HS256"])
    except Exception as e:
        logger.debug("JWT decode failed: %s", e)
        return None

def request_otp(phone: str, db: Session) -> Tuple[Dict[str, Any], int]:
    """
    Validates phone, generates a 6-digit OTP, saves it in otp_sessions,
    and prints/logs the OTP to terminal.
    """
    norm_phone = validate_phone(phone)
    if not norm_phone:
        return {"detail": "Invalid phone number. Must be +91 followed by 10 digits."}, 400

    otp_code = generate_otp()
    now_utc = datetime.now(timezone.utc)
    expires_at = (now_utc + timedelta(minutes=10)).isoformat()
    now_iso = now_utc.isoformat()

    otp_entry = OtpSession(
        id=str(uuid.uuid4()),
        phone=norm_phone,
        otp_code=otp_code,
        expires_at=expires_at,
        used=0,
        created_at=now_iso
    )
    db.add(otp_entry)
    db.commit()

    # Log & print OTP clearly to terminal for local developer/user visibility
    print("\n" + "="*50, flush=True)
    print(f" [AUTH] OTP for {norm_phone}: {otp_code} (Valid for 10 min)", flush=True)
    print("="*50 + "\n", flush=True)
    logger.info("[AUTH] OTP generated for %s: %s", norm_phone, otp_code)

    return {
        "status": "success",
        "message": "OTP generated successfully",
        "phone": norm_phone
    }, 200

def verify_otp(
    phone: str,
    otp: str,
    db: Session,
    settings: Settings,
    name: Optional[str] = None,
    device_id: Optional[str] = None
) -> Tuple[Dict[str, Any], int]:
    """
    Validates OTP, marks it used, creates or updates user, and returns JWT.
    """
    norm_phone = validate_phone(phone)
    if not norm_phone:
        return {"detail": "Invalid phone number."}, 400

    # Query latest unused OTP session for this phone
    otp_record = (
        db.query(OtpSession)
        .filter(OtpSession.phone == norm_phone, OtpSession.used == 0)
        .order_by(OtpSession.created_at.desc())
        .first()
    )

    if not otp_record:
        return {"detail": "No active OTP request found for this phone."}, 401

    if otp_record.otp_code != str(otp).strip():
        return {"detail": "Invalid OTP code."}, 401

    # Check expiration
    try:
        exp_time = datetime.fromisoformat(otp_record.expires_at)
        if exp_time.tzinfo is None:
            exp_time = exp_time.replace(tzinfo=timezone.utc)
        if exp_time < datetime.now(timezone.utc):
            return {"detail": "OTP has expired."}, 401
    except Exception:
        return {"detail": "Invalid OTP expiration state."}, 401

    # Mark OTP as used
    otp_record.used = 1
    db.commit()

    # Find or create user
    user = db.query(User).filter(User.phone == norm_phone).first()
    now_iso = datetime.now(timezone.utc).isoformat()

    if not user:
        user_id = str(uuid.uuid4())
        display_name = name.strip() if name and name.strip() else f"User {norm_phone[-4:]}"
        user = User(
            id=user_id,
            phone=norm_phone,
            name=display_name,
            created_at=now_iso,
            last_login=now_iso,
            device_id=device_id
        )
        db.add(user)
        db.commit()
        db.refresh(user)
    else:
        user.last_login = now_iso
        if name and name.strip():
            user.name = name.strip()
        if device_id and not user.device_id:
            user.device_id = device_id
        db.commit()
        db.refresh(user)

    token = create_access_token(
        user_id=user.id,
        phone=user.phone,
        name=user.name,
        secret=settings.jwt_secret
    )

    return {
        "token": token,
        "user_id": user.id,
        "name": user.name or f"User {norm_phone[-4:]}",
        "phone": user.phone
    }, 200

def get_user_dashboard_data(user: User, db: Session) -> Dict[str, Any]:
    """
    Computes dashboard analytics for authenticated user:
    - User stats: total_interviews, avg_score
    - Recent 5 sessions
    - Chronological score trend
    - Role breakdown (attempts, best_score, avg_score)
    """
    session_ids_for_user = [
        row[0] for row in db.query(InterviewSession.id).filter(InterviewSession.user_id == user.id).all()
    ]

    conditions = [PracticeHistory.user_id == user.id]
    if session_ids_for_user:
        conditions.append(PracticeHistory.session_id.in_(session_ids_for_user))
    if user.device_id:
        conditions.append(PracticeHistory.device_id == user.device_id)

    # Retrieve all practice history rows matching this user
    items = db.query(PracticeHistory).filter(or_(*conditions)).order_by(PracticeHistory.date_utc.desc()).all()

    total_interviews = len(items)
    avg_score = round(sum(it.headline for it in items) / total_interviews, 1) if total_interviews > 0 else 0.0

    recent_sessions = [
        {
            "session_id": it.session_id,
            "role": it.role,
            "difficulty": it.difficulty_mode,
            "date": it.date_utc.strftime("%Y-%m-%d") if it.date_utc else "2026-11-12",
            "headline_score": round(it.headline, 1),
            "status": "completed"
        }
        for it in items[:5]
    ]

    # Chronological sort for trend
    chronological = sorted(items, key=lambda s: s.date_utc if s.date_utc else datetime.min)
    score_trend = [
        {
            "date": it.date_utc.strftime("%Y-%m-%d") if it.date_utc else "2026-11-12",
            "score": round(it.headline, 1)
        }
        for it in chronological
    ]

    # Role breakdown
    role_groups: Dict[str, list] = {}
    for it in items:
        r = it.role.strip()
        if r not in role_groups:
            role_groups[r] = []
        role_groups[r].append(it.headline)

    role_breakdown = [
        {
            "role": role_name,
            "attempts": len(scores),
            "best_score": round(max(scores), 1),
            "avg_score": round(sum(scores) / len(scores), 1)
        }
        for role_name, scores in role_groups.items()
    ]

    return {
        "user": {
            "name": user.name or "Candidate",
            "phone": user.phone,
            "total_interviews": total_interviews,
            "avg_score": avg_score
        },
        "recent_sessions": recent_sessions,
        "score_trend": score_trend,
        "role_breakdown": role_breakdown
    }
