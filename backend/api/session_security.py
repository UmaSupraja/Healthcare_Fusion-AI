"""
Anonymous Session Isolation, Rate Limiting, and Upload Validation Safeguards.

- Maintains temporary, isolated in-memory conversation context per anonymous session.
- Verifies session ownership using a server-issued secret token (hmac.compare_digest).
- Never writes conversations, personal details, or uploaded reports to disk or any database.
- Enforces sliding-window per-IP rate limiting and strict upload size/content checks.
"""

from collections import OrderedDict, deque
import hmac
from pathlib import Path
import secrets
import threading
import time
from typing import Dict, List, Optional, Tuple
from fastapi import HTTPException, Request


SESSION_TTL_SECONDS = 3600  # 1 hour inactivity expiration
MAX_ACTIVE_SESSIONS = 500
MAX_SESSION_MESSAGES = 20

MAX_REPORT_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB
MAX_AUDIO_UPLOAD_BYTES = 5 * 1024 * 1024    # 5 MB

ALLOWED_REPORT_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg"}
ALLOWED_AUDIO_MIME_PREFIXES = ("audio/", "video/webm", "application/ogg")


class IsolatedSessionStore:
    """Thread-safe bounded in-memory store for temporary anonymous chat sessions."""

    def __init__(self, max_sessions: int = MAX_ACTIVE_SESSIONS, ttl_seconds: int = SESSION_TTL_SECONDS):
        self._lock = threading.Lock()
        self._sessions: "OrderedDict[str, Dict[str, object]]" = OrderedDict()
        self._max_sessions = max_sessions
        self._ttl_seconds = ttl_seconds

    def _prune_expired_locked(self, now: float) -> None:
        expired_ids = [
            sid
            for sid, data in self._sessions.items()
            if now - float(data["last_seen"]) > self._ttl_seconds
        ]
        for sid in expired_ids:
            self._sessions.pop(sid, None)

        while len(self._sessions) > self._max_sessions:
            self._sessions.popitem(last=False)

    def create_session(self) -> Tuple[str, str]:
        """Create a brand new isolated anonymous session with a cryptographic token."""
        now = time.monotonic()
        session_id = f"anon_{secrets.token_urlsafe(18)}"
        session_token = secrets.token_urlsafe(32)
        with self._lock:
            self._prune_expired_locked(now)
            self._sessions[session_id] = {
                "token": session_token,
                "history": [],
                "last_seen": now,
            }
            self._sessions.move_to_end(session_id)
        return session_id, session_token

    def resolve_session(
        self,
        session_id: Optional[str],
        session_token: Optional[str],
    ) -> Tuple[str, Optional[str], List[Dict[str, str]]]:
        """
        Resolve and verify an isolated session.
        - If session_id exists: requires a matching session_token (constant-time compare).
        - If session_id is omitted or not found (e.g. first turn or expired): creates a fresh session.
        Returns (session_id, new_token_if_created, copy_of_history).
        """
        now = time.monotonic()
        clean_id = (session_id or "").strip()
        clean_token = (session_token or "").strip()

        with self._lock:
            self._prune_expired_locked(now)
            if clean_id and clean_id in self._sessions:
                record = self._sessions[clean_id]
                stored_token = str(record["token"])
                if not clean_token or not hmac.compare_digest(stored_token, clean_token):
                    raise HTTPException(
                        status_code=403,
                        detail="Session verification failed. Start a New Chat to begin an isolated session.",
                    )
                record["last_seen"] = now
                self._sessions.move_to_end(clean_id)
                history_copy = [dict(item) for item in record["history"]]  # type: ignore[index]
                return clean_id, None, history_copy

        new_id, new_token = self.create_session()
        return new_id, new_token, []

    def append_turn(self, session_id: str, user_query: str, assistant_reply: str) -> None:
        """Append a single user+assistant exchange to the verified session in memory only."""
        now = time.monotonic()
        with self._lock:
            record = self._sessions.get(session_id)
            if record is None:
                return
            history: List[Dict[str, str]] = record["history"]  # type: ignore[assignment]
            history.append({"role": "user", "content": user_query[:4000]})
            history.append({"role": "assistant", "content": assistant_reply[:4000]})
            if len(history) > MAX_SESSION_MESSAGES:
                del history[:-MAX_SESSION_MESSAGES]
            record["last_seen"] = now
            self._sessions.move_to_end(session_id)

    def delete_session(self, session_id: str, session_token: str) -> bool:
        """Delete a temporary session only if its secret token matches."""
        clean_id = (session_id or "").strip()
        clean_token = (session_token or "").strip()
        if not clean_id or not clean_token:
            return False

        with self._lock:
            record = self._sessions.get(clean_id)
            if record is None:
                return False
            if not hmac.compare_digest(str(record["token"]), clean_token):
                raise HTTPException(
                    status_code=403,
                    detail="Cannot clear a session belonging to another browser context.",
                )
            self._sessions.pop(clean_id, None)
            return True


class SlidingWindowRateLimiter:
    """Thread-safe in-memory per-IP rate limiter for anonymous API protection."""

    def __init__(self, max_buckets: int = 2000):
        self._lock = threading.Lock()
        self._requests: "OrderedDict[str, deque]" = OrderedDict()
        self._max_buckets = max_buckets

    def check(self, key: str, limit: int, window_seconds: int) -> None:
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            bucket = self._requests.get(key)
            if bucket is None:
                bucket = deque()
                self._requests[key] = bucket
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()

            if len(bucket) >= limit:
                retry_after = max(1, int(window_seconds - (now - bucket[0])) + 1)
                raise HTTPException(
                    status_code=429,
                    detail=f"Too many requests. Please wait {retry_after} seconds before trying again.",
                    headers={"Retry-After": str(retry_after)},
                )

            bucket.append(now)
            self._requests.move_to_end(key)
            while len(self._requests) > self._max_buckets:
                self._requests.popitem(last=False)


session_store = IsolatedSessionStore()
rate_limiter = SlidingWindowRateLimiter()


def get_client_ip(request: Request) -> str:
    """Extract client IP address safely without trusting spoofable forwarding headers."""
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


def rate_limit_dependency(bucket: str, limit: int, window_seconds: int = 60):
    """Create a FastAPI dependency that enforces per-IP sliding-window limits."""

    def _enforce(request: Request) -> None:
        client_ip = get_client_ip(request)
        rate_limiter.check(f"{bucket}:{client_ip}", limit=limit, window_seconds=window_seconds)

    return _enforce


def validate_report_upload(filename: str, file_bytes: bytes) -> str:
    """Validate uploaded report extension, byte size limit, and magic header."""
    safe_name = Path(filename or "uploaded_report").name
    ext = Path(safe_name).suffix.lower()
    if ext not in ALLOWED_REPORT_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail="Unsupported file format. Please upload a PDF, PNG, or JPG medical report.",
        )

    size = len(file_bytes)
    if size == 0:
        raise HTTPException(status_code=400, detail="Uploaded report file is empty.")
    if size > MAX_REPORT_UPLOAD_BYTES:
        raise HTTPException(
            status_code=413,
            detail="Uploaded report exceeds the 10 MB size limit. Please upload a smaller file.",
        )

    if ext == ".pdf" and not file_bytes.startswith(b"%PDF-"):
        raise HTTPException(
            status_code=400,
            detail="Invalid PDF file header. Please upload a valid PDF medical report.",
        )
    if ext == ".png" and not file_bytes.startswith(b"\x89PNG\r\n\x1a\n"):
        raise HTTPException(
            status_code=400,
            detail="Invalid PNG image file. Please upload a valid PNG medical report.",
        )
    if ext in {".jpg", ".jpeg"} and not file_bytes.startswith(b"\xff\xd8\xff"):
        raise HTTPException(
            status_code=400,
            detail="Invalid JPG/JPEG image file. Please upload a valid JPEG medical report.",
        )

    return safe_name


def validate_audio_upload(mime_type: str, audio_bytes: bytes) -> str:
    """Validate voice audio MIME type and byte size limit."""
    normalized_mime = (mime_type or "audio/webm").split(";")[0].strip().lower()
    if normalized_mime in {"", "application/octet-stream"}:
        normalized_mime = "audio/webm"
    elif normalized_mime == "video/webm":
        normalized_mime = "audio/webm"
    elif normalized_mime == "application/ogg":
        normalized_mime = "audio/ogg"

    if not any(normalized_mime.startswith(prefix) for prefix in ALLOWED_AUDIO_MIME_PREFIXES):
        raise HTTPException(
            status_code=400,
            detail="Unsupported audio format for speech recognition.",
        )

    size = len(audio_bytes)
    if size == 0:
        raise HTTPException(status_code=400, detail="Recorded audio is empty.")
    if size > MAX_AUDIO_UPLOAD_BYTES:
        raise HTTPException(
            status_code=413,
            detail="Recorded audio exceeds the 5 MB upload limit.",
        )

    return normalized_mime
