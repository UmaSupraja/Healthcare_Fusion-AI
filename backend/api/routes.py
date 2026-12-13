"""
FastAPI Backend Routes (Anonymous Session-Isolated Access).
"""

from fastapi import APIRouter, Depends, File, Header, HTTPException, Query, UploadFile
from backend.api.schemas import ChatRequest, ChatResponse, SessionResponse, TTSRequest
from backend.api.session_security import (
    SESSION_TTL_SECONDS,
    rate_limit_dependency,
    session_store,
    validate_audio_upload,
    validate_report_upload,
)
from backend.config import DEPARTMENT_TO_DOCTOR, HEALTHCARE_DEPARTMENTS, get_settings, is_valid_secret
from backend.healthcare_modules.module_router import MODULE_DEFINITIONS
from backend.rag.workflow import run_healthcare_assistant
from backend.reports.report_analyzer import analyze_medical_report
from backend.voice.voice_service import synthesize_speech_base64, transcribe_audio_bytes


router = APIRouter(prefix="/api")


@router.get("/health", dependencies=[Depends(rate_limit_dependency("general", limit=90, window_seconds=60))])
def health_check():
    """Verify server readiness and external integration configuration status (no secrets exposed)."""
    settings = get_settings()
    return {
        "status": "ok",
        "gemini_configured": is_valid_secret(settings["gemini_api_key"]),
        "pinecone_configured": is_valid_secret(settings["pinecone_api_key"]),
    }


@router.get("/metadata", dependencies=[Depends(rate_limit_dependency("general", limit=90, window_seconds=60))])
def get_system_metadata():
    """Return the finalized 15 healthcare departments, doctor map, and 20 healthcare modules."""
    return {
        "departments": HEALTHCARE_DEPARTMENTS,
        "doctor_mapping": DEPARTMENT_TO_DOCTOR,
        "modules": MODULE_DEFINITIONS,
    }


@router.post(
    "/session",
    response_model=SessionResponse,
    dependencies=[Depends(rate_limit_dependency("session", limit=30, window_seconds=60))],
)
def create_anonymous_session():
    """Create a temporary, isolated in-memory consultation session."""
    session_id, session_token = session_store.create_session()
    return SessionResponse(
        session_id=session_id,
        session_token=session_token,
        expires_in_seconds=SESSION_TTL_SECONDS,
    )


@router.delete(
    "/session",
    dependencies=[Depends(rate_limit_dependency("session", limit=30, window_seconds=60))],
)
def clear_anonymous_session(
    x_session_id: str = Header(default=""),
    x_session_token: str = Header(default=""),
):
    """Clear a temporary consultation session from memory (e.g., on New Chat or close)."""
    deleted = session_store.delete_session(x_session_id, x_session_token)
    return {"ok": True, "cleared": deleted}


@router.post(
    "/chat",
    response_model=ChatResponse,
    dependencies=[Depends(rate_limit_dependency("chat", limit=20, window_seconds=60))],
)
def chat_endpoint(
    body: ChatRequest,
    x_session_id: str = Header(default=""),
    x_session_token: str = Header(default=""),
):
    """Execute the LangGraph Agentic RAG healthcare consultation pipeline inside an isolated session."""
    requested_session_id = body.session_id or x_session_id or None
    resolved_id, issued_token, server_history = session_store.resolve_session(
        session_id=requested_session_id,
        session_token=x_session_token,
    )

    # Use isolated server-side session memory when available; only seed from bounded request history
    # on a brand new session (e.g., after server restart) without mixing other users' contexts.
    if server_history:
        conversation_history = server_history[-10:]
    else:
        conversation_history = [{"role": m.role, "content": m.content} for m in body.history[-8:]]

    result = run_healthcare_assistant(
        user_query=body.query,
        conversation_history=conversation_history,
        patient_context={},
        preferred_language=body.preferred_language,
        user_display_name="",
    )

    session_store.append_turn(resolved_id, body.query, result.get("reply", ""))
    return ChatResponse(**result, session_id=resolved_id, session_token=issued_token)


@router.post(
    "/reports/analyze",
    dependencies=[Depends(rate_limit_dependency("reports", limit=8, window_seconds=60))],
)
async def analyze_report_endpoint(file: UploadFile = File(...)):
    """Analyze an uploaded printed medical or laboratory report temporarily in memory."""
    file_bytes = await file.read()
    safe_filename = validate_report_upload(file.filename or "uploaded_report.pdf", file_bytes)
    result = analyze_medical_report(
        filename=safe_filename,
        file_bytes=file_bytes,
        run_rag_fn=run_healthcare_assistant,
    )
    if result.get("status") == "rejected":
        raise HTTPException(status_code=400, detail=result.get("error", "Unsupported document."))
    if result.get("status") == "error":
        raise HTTPException(status_code=500, detail=result.get("error", "Report analysis failed."))
    return result


@router.post(
    "/voice/stt",
    dependencies=[Depends(rate_limit_dependency("voice_stt", limit=12, window_seconds=60))],
)
async def voice_stt_endpoint(
    audio: UploadFile = File(...),
    language: str = Query(default="auto", max_length=16),
):
    """Transcribe spoken audio input into text for the chat pipeline."""
    audio_bytes = await audio.read()
    validated_mime = validate_audio_upload(audio.content_type or "audio/webm", audio_bytes)
    safe_lang = language if language in {"auto", "en", "te", "hi", "en-te", "en-hi"} else "auto"
    return transcribe_audio_bytes(audio_bytes, mime_type=validated_mime, language_hint=safe_lang)


@router.post(
    "/voice/tts",
    dependencies=[Depends(rate_limit_dependency("voice_tts", limit=20, window_seconds=60))],
)
def voice_tts_endpoint(body: TTSRequest):
    """Synthesize spoken audio response in English, Telugu, or Hindi."""
    return synthesize_speech_base64(body.text, language=body.language)
