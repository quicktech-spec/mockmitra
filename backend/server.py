import os
import sys
import logging
from typing import Optional, List
from fastapi import FastAPI, WebSocket, HTTPException, status, Query, Header
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import RedirectResponse, FileResponse
from pydantic import BaseModel, Field

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from backend.config import load_settings
from backend.db.database import (
    init_db,
    delete_session_data,
    get_session_by_id,
    list_sessions_for_org,
    get_session_turns,
    get_session_evaluation
)
from backend.ws_handler import InterviewWebSocketHandler

# Initialize DB tables and run safe migrations on startup
init_db()

settings = load_settings()
app = FastAPI(
    title="AI Voice Mock-Interviewer Real-Time Backend",
    version="2.1.0"
)

@app.on_event("startup")
async def on_app_startup():
    from backend.audio.tts import prewarm_kokoro
    from backend.audio.acknowledgements import prewarm_active_acks
    prewarm_kokoro(settings=settings)
    await prewarm_active_acks(settings=settings)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

samples_dir = os.path.join(BASE_DIR, "data", "tts_samples")
if os.path.exists(samples_dir):
    app.mount("/samples", StaticFiles(directory=samples_dir, html=True), name="samples")

@app.get("/tts/preview/{voice}")
@app.get("/api/tts/preview/{voice}")
def get_voice_preview(voice: str):
    """Serves a pre-generated cached sample for the requested voice (zero live synthesis)."""
    clean_voice = os.path.basename(voice.strip())
    previews_dir = os.path.join(BASE_DIR, "data", "tts_samples", "previews")
    for ext in [".wav", ".mp3"]:
        target = os.path.join(previews_dir, f"{clean_voice}{ext}")
        if os.path.isfile(target):
            media_type = "audio/wav" if ext == ".wav" else "audio/mpeg"
            return FileResponse(target, media_type=media_type)
    target_direct = os.path.join(previews_dir, clean_voice)
    if os.path.isfile(target_direct):
        media_type = "audio/wav" if clean_voice.endswith(".wav") else "audio/mpeg"
        return FileResponse(target_direct, media_type=media_type)
    raise HTTPException(status_code=404, detail=f"Preview sample not found for voice '{voice}'")

@app.get("/listen")
def redirect_to_listening_sheet():
    return RedirectResponse(url="/samples/listen.html")

@app.get("/roles")
@app.get("/api/roles")
def list_supported_roles():
    """Returns canonical supported role banks."""
    from backend.interview.roles import get_supported_roles
    return {"roles": get_supported_roles()}

class StartSessionRequest(BaseModel):
    role: str = "Software Developer"
    level: str = "1-3 years"
    language: str = "English"
    length: str = "5 minutes"
    jd: Optional[str] = None
    consent: bool = Field(..., description="Explicit user consent flag")
    organization_id: str = Field(default="default_org", description="Tenant organization ID")
    user_id: str = Field(default="default_user", description="Tenant user ID")
    device_id: Optional[str] = Field(default="anonymous_device", description="Anonymous device UUID")
    difficulty: Optional[str] = Field(default="adaptive", description="Difficulty mode: easy, medium, hard, adaptive")

@app.get("/health")
def health_check():
    from backend.llm.key_pool import get_global_pool_health
    from backend.llm.rate_limiter import get_rate_limiter
    limiter = get_rate_limiter(settings)
    return {
        "status": "healthy",
        "vad_backend": settings.vad_backend,
        "stt_model": settings.stt_model,
        "live_chat_model": settings.live_chat_model,
        "key_pools": get_global_pool_health(settings),
        "daily_budgets": limiter.get_all_daily_budgets()
    }

@app.post("/api/session/start")
def start_session_rest(req: StartSessionRequest):
    if not req.consent:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Session rejected: user consent is required before processing voice data."
        )

    # Input length limits
    if len(req.role) > settings.max_role_length:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Target role exceeds maximum allowed length of {settings.max_role_length} characters."
        )
    if req.jd and len(req.jd) > settings.max_jd_length:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Job description exceeds maximum allowed length of {settings.max_jd_length} characters."
        )

    # Validate difficulty mode parameter
    valid_difficulties = {"easy", "medium", "hard", "adaptive"}
    clean_diff = str(req.difficulty or "adaptive").strip().lower()
    if clean_diff not in valid_difficulties:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid difficulty mode '{req.difficulty}'. Must be one of: easy, medium, hard, adaptive."
        )

    # Validate role against canonical roles registry
    from backend.interview.roles import resolve_role, get_role_or_raise
    try:
        role_info = get_role_or_raise(req.role)
    except ValueError as ve:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(ve)
        )

    # Daily Cost Cap Check
    from backend.db.call_logger import get_today_cost
    today_spend = get_today_cost()
    if today_spend >= settings.daily_cost_cap_usd:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Daily cost limit reached (${today_spend:.2f} / ${settings.daily_cost_cap_usd:.2f}). New sessions are temporarily suspended."
        )

    import uuid
    session_id = f"sess_{uuid.uuid4().hex[:12]}"
    return {
        "session_id": session_id,
        "role": req.role,
        "level": req.level,
        "difficulty": clean_diff,
        "organization_id": req.organization_id,
        "user_id": req.user_id,
        "ws_url": f"/ws/interview/{session_id}"
    }

@app.get("/api/sessions")
def list_sessions(
    org_id: str = Query("default_org", alias="org_id", description="Organization ID filter")
):
    """Lists sessions filtered strictly by organization_id."""
    sessions = list_sessions_for_org(org_id)
    return {
        "organization_id": org_id,
        "count": len(sessions),
        "sessions": [
            {
                "id": s.id,
                "role": s.role,
                "level": s.level,
                "language": s.language,
                "status": s.status,
                "start_time": s.start_time.isoformat() if s.start_time else None,
                "end_time": s.end_time.isoformat() if s.end_time else None,
                "organization_id": s.organization_id,
                "user_id": s.user_id
            }
            for s in sessions
        ]
    }

@app.get("/api/session/{session_id}")
def get_session_detail(
    session_id: str,
    org_id: Optional[str] = Query(None, alias="org_id", description="Organization ID filter")
):
    """Retrieves session details, turns, and evaluation scoped to the organization."""
    sess = get_session_by_id(session_id, organization_id=org_id)
    if not sess:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Session '{session_id}' not found or access denied for organization."
        )
    turns = get_session_turns(session_id, organization_id=org_id)
    eval_rec = get_session_evaluation(session_id, organization_id=org_id)

    return {
        "id": sess.id,
        "organization_id": sess.organization_id,
        "user_id": sess.user_id,
        "role": sess.role,
        "level": sess.level,
        "language": sess.language,
        "status": sess.status,
        "start_time": sess.start_time.isoformat() if sess.start_time else None,
        "turns_count": len(turns),
        "evaluation": {
            "scores": eval_rec.scores if eval_rec else None,
            "strengths": eval_rec.strengths if eval_rec else None,
            "improvements": eval_rec.improvements if eval_rec else None,
        } if eval_rec else None
    }

@app.get("/api/session/{session_id}/report")
def get_session_report(
    session_id: str,
    org_id: Optional[str] = Query(None, alias="org_id", description="Organization ID filter")
):
    """Retrieves markdown evaluation report, enforcing organization scoping."""
    sess = get_session_by_id(session_id, organization_id=org_id)
    if not sess:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Session '{session_id}' not found or access denied."
        )

    report_path = os.path.join(BASE_DIR, "reports", f"session_{session_id}.md")
    if not os.path.exists(report_path):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Report markdown file not found on disk."
        )

    with open(report_path, "r", encoding="utf-8") as f:
        content = f.read()

    eval_rec = get_session_evaluation(session_id, organization_id=org_id)
    evaluation_data = None
    if eval_rec:
        evaluation_data = {
            "scores": eval_rec.scores,
            "strengths": eval_rec.strengths,
            "improvements": eval_rec.improvements,
            "rewritten_better_answer": eval_rec.rewritten_answer
        }
        if eval_rec.raw_json:
            try:
                evaluation_data = json.loads(eval_rec.raw_json)
            except Exception:
                pass

    return {
        "session_id": session_id,
        "organization_id": sess.organization_id,
        "status": sess.status,
        "report_markdown": content,
        "evaluation": evaluation_data
    }

@app.delete("/api/session/{session_id}")
def delete_session_rest(
    session_id: str,
    org_id: Optional[str] = Query(None, alias="org_id", description="Organization ID filter")
):
    res = delete_session_data(session_id, organization_id=org_id)
    if "error" in res:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=res["error"]
        )
    return {
        "status": "success",
        "message": f"Data for session '{session_id}' has been permanently deleted.",
        "details": res
    }

# --------------------------------------------------------------------------
# Practice History & Progress Tracking (Prompt O2)
# --------------------------------------------------------------------------
@app.get("/history")
@app.get("/api/history")
def list_practice_history(
    device_id: str = Query(..., description="Anonymous device UUID"),
    limit: int = Query(50, ge=1, le=50, description="Paging limit (max 50)"),
    offset: int = Query(0, ge=0, description="Paging offset"),
    role: Optional[str] = Query(None, description="Optional role filter")
):
    """
    Lists practice sessions for an anonymous device_id, newest first with paging limit 50.
    Strictly isolated: only sessions belonging to device_id are returned.
    """
    from backend.db.database import get_practice_history
    items = get_practice_history(device_id=device_id, limit=limit, offset=offset)
    if role:
        items = [it for it in items if it.role.lower() == role.lower()]
    return [it.to_dict() for it in items]

@app.get("/history/insights")
@app.get("/api/history/insights")
def get_practice_insights(
    device_id: str = Query(..., description="Anonymous device UUID"),
    role: Optional[str] = Query(None, description="Target role filter")
):
    """
    Returns deterministic progress insights for the given device_id and role.
    """
    from backend.db.database import get_practice_history
    from backend.interview.insights import compute_progress_insights
    items = get_practice_history(device_id=device_id, limit=50, offset=0)
    # Reverse to chronological (earliest to latest) for insights comparison
    items.reverse()
    return compute_progress_insights(items, role=role)

@app.get("/history/{session_id}")
@app.get("/api/history/{session_id}")
def get_practice_history_detail(
    session_id: str,
    device_id: str = Query(..., description="Anonymous device UUID")
):
    """
    Retrieves full practice report and summary for session_id.
    Strictly isolated: wrong device_id => 404 (never 403 with details).
    """
    from backend.db.database import get_practice_summary
    item = get_practice_summary(session_id=session_id, device_id=device_id)
    if not item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Practice session '{session_id}' not found."
        )
    d = item.to_dict()
    d["report"] = item.report_markdown
    return d

@app.delete("/history/{session_id}")
@app.delete("/api/history/{session_id}")
def delete_practice_history_item(
    session_id: str,
    device_id: str = Query(..., description="Anonymous device UUID")
):
    """
    Removes the summary, transcript turns, report, and audit audio for that session.
    Strictly isolated: wrong device_id => 404 (never 403 with details).
    """
    from backend.db.database import delete_practice_session
    res = delete_practice_session(session_id=session_id, device_id=device_id)
    if "error" in res and res["error"] == "not_found":
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Practice session '{session_id}' not found."
        )
    return {
        "status": "success",
        "session_id": session_id,
        "message": f"Practice session '{session_id}' completely purged.",
        "details": res
    }

@app.websocket("/ws/interview/{session_id}")
async def websocket_interview_endpoint(websocket: WebSocket, session_id: str):
    await websocket.accept()
    handler = InterviewWebSocketHandler(websocket, session_id=session_id, settings=settings)
    await handler.run()

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("backend.server:app", host="0.0.0.0", port=8000, reload=True)
