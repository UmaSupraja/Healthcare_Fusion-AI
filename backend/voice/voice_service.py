"""
Multilingual Voice Input (STT) & Voice Response (TTS) Service (Phase 14).

Supports:
- English ('en'), Telugu ('te'), Hindi ('hi'), and mixed EN-TE / EN-HI.
- Speech-to-Text via audio-capable Gemini models with clean MIME normalization,
  zero-thinking low-latency configuration, and clear medical/symptom transcription.
- Text-to-Speech via gTTS with automatic Telugu/Hindi/English script detection.
"""

import base64
import io
import re
from google.genai import types
from gtts import gTTS

from backend.config import create_gemini_client


_WORKING_STT_MODEL_CACHE = None

MIME_NORMALIZATION_MAP = {
    "video/webm": "audio/webm",
    "application/ogg": "audio/ogg",
    "audio/x-wav": "audio/wav",
    "audio/wave": "audio/wav",
    "audio/x-m4a": "audio/mp4",
    "audio/m4a": "audio/mp4",
    "application/octet-stream": "audio/webm",
}


def _normalize_audio_mime(mime_type):
    base_mime = (mime_type or "audio/webm").split(";")[0].strip().lower()
    return MIME_NORMALIZATION_MAP.get(base_mime, base_mime or "audio/webm")


def _clean_transcript(raw_text):
    text = (raw_text or "").strip()
    if not text:
        return ""
    text = re.sub(r"^(?:transcript|transcription|audio)\s*:\s*", "", text, flags=re.IGNORECASE).strip()
    if len(text) >= 2 and ((text[0] == '"' and text[-1] == '"') or (text[0] == "'" and text[-1] == "'")):
        text = text[1:-1].strip()
    if text.lower() in {"[silence]", "[no speech]", "[inaudible]", "inaudible", "silence", "none"}:
        return ""
    return text


def _call_stt_model(client, model_name, contents):
    """Call Gemini audio transcription with temperature=0 and disabled thinking when supported."""
    try:
        config = types.GenerateContentConfig(
            temperature=0.0,
            max_output_tokens=512,
            thinking_config=types.ThinkingConfig(thinking_budget=0),
        )
        return client.models.generate_content(model=model_name, contents=contents, config=config)
    except Exception:
        fallback_config = types.GenerateContentConfig(temperature=0.0, max_output_tokens=512)
        return client.models.generate_content(model=model_name, contents=contents, config=fallback_config)


def transcribe_audio_bytes(audio_bytes, mime_type="audio/webm", language_hint="auto"):
    """Transcribe patient voice audio accurately into text using audio-capable Gemini models."""
    global _WORKING_STT_MODEL_CACHE

    if not audio_bytes or len(audio_bytes) < 250:
        return {"transcript": "", "uncertain": True, "error": "Recording was too short or silent. Please hold and speak clearly."}

    client = create_gemini_client()
    if client is None:
        return {
            "transcript": "",
            "uncertain": True,
            "error": "Voice transcription requires GEMINI_API_KEY configured on the backend. Please type your query instead.",
        }

    clean_mime = _normalize_audio_mime(mime_type)
    lang_note = ""
    if language_hint in {"te", "en-te"}:
        lang_note = "The speaker may be using Telugu or Telugu-English. "
    elif language_hint in {"hi", "en-hi"}:
        lang_note = "The speaker may be using Hindi or Hindi-English. "
    else:
        lang_note = "The speaker may use English (including Indian English accents), Telugu, Hindi, or a natural mix. "

    prompt = (
        "Listen carefully to this patient's spoken healthcare audio and transcribe it accurately word-for-word. "
        + lang_note
        + "Preserve exact symptom names, durations, numbers, and medication names. "
        "Do NOT translate, summarize, answer the question, or add commentary. "
        "If the audio contains only silence or background noise with no intelligible speech, output [silence]. "
        "Only use [unclear] if a critical number or medication name is genuinely unintelligible. "
        "Output ONLY the clean transcript text."
    )
    contents = [
        types.Part.from_bytes(data=audio_bytes, mime_type=clean_mime),
        prompt,
    ]

    candidates = []
    if _WORKING_STT_MODEL_CACHE:
        candidates.append(_WORKING_STT_MODEL_CACHE)
    for model_name in ("gemini-2.5-flash", "gemini-4-hydrogen", "gemini-3.5-flash-lite", "gemini-3.5-transcribe"):
        if model_name not in candidates:
            candidates.append(model_name)

    last_err = None
    for model_name in candidates:
        try:
            response = _call_stt_model(client, model_name, contents)
            _WORKING_STT_MODEL_CACHE = model_name
            transcript = _clean_transcript(response.text)
            if not transcript:
                return {
                    "transcript": "",
                    "uncertain": True,
                    "error": "No clear speech was detected. Please speak closer to your microphone and try again.",
                }
            uncertain = "[unclear]" in transcript.lower()
            return {"transcript": transcript, "uncertain": uncertain, "error": ""}
        except Exception as err:
            last_err = err
            print(f"[Voice STT warning] Model '{model_name}' failed: {err}")

    return {
        "transcript": "",
        "uncertain": True,
        "error": f"Speech recognition could not complete ({str(last_err)}). Please use text input.",
    }


def _detect_tts_language(text, language_hint):
    if language_hint in {"te", "hi"}:
        return language_hint
    if re.search(r"[\u0C00-\u0C7F]", text):
        return "te"
    if re.search(r"[\u0900-\u097F]", text):
        return "hi"
    return "en"


def synthesize_speech_base64(text, language="auto"):
    """Convert a chatbot text response into base64-encoded MP3 audio using gTTS."""
    cleaned = re.sub(r"[*•`#]+", " ", text or "")
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if not cleaned:
        return {"audio_base64": "", "mime_type": "audio/mpeg", "error": "No text to speak."}

    lang_code = _detect_tts_language(cleaned, language)

    try:
        tts = gTTS(text=cleaned[:1800], lang=lang_code, slow=False)
        buffer = io.BytesIO()
        tts.write_to_fp(buffer)
        encoded = base64.b64encode(buffer.getvalue()).decode("ascii")
        return {"audio_base64": encoded, "mime_type": "audio/mpeg", "error": ""}
    except Exception as err:
        return {"audio_base64": "", "mime_type": "audio/mpeg", "error": f"Audio generation unavailable: {str(err)}"}
