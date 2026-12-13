"""
Central Configuration & Domain Constants for the Multi-Specialty Healthcare AI Assistant.

Holds:
- Environment variable loading (via python-dotenv).
- The 15 finalized healthcare departments and department-to-doctor dictionary.
- The 20 finalized healthcare modules.
- Helper functions to create Google Gemini and Pinecone clients safely.
"""

import os
from dotenv import load_dotenv
from google import genai
from google.genai import types
from pinecone import Pinecone


load_dotenv()


# Exactly 15 finalized healthcare departments (sources of medical knowledge)
HEALTHCARE_DEPARTMENTS = [
    {"id": "general_physician", "name": "General Physician", "code": "GP", "pdf": "general_physician.pdf"},
    {"id": "ent", "name": "ENT", "code": "ENT", "pdf": "ent.pdf"},
    {"id": "ophthalmology", "name": "Ophthalmology", "code": "OPH", "pdf": "ophthalmology.pdf"},
    {"id": "dermatology", "name": "Dermatology", "code": "DERM", "pdf": "dermatology.pdf"},
    {"id": "cardiology", "name": "Cardiology", "code": "CARD", "pdf": "cardiology.pdf"},
    {"id": "neurology", "name": "Neurology", "code": "NEURO", "pdf": "neurology.pdf"},
    {"id": "orthopedics", "name": "Orthopedics", "code": "ORTHO", "pdf": "orthopedics.pdf"},
    {"id": "gastroenterology", "name": "Gastroenterology", "code": "GASTRO", "pdf": "gastroenterology.pdf"},
    {"id": "pulmonology", "name": "Pulmonology", "code": "PULM", "pdf": "pulmonology.pdf"},
    {"id": "dentistry", "name": "Dentistry", "code": "DENT", "pdf": "dentistry.pdf"},
    {"id": "endocrinology", "name": "Endocrinology", "code": "ENDO", "pdf": "endocrinology.pdf"},
    {"id": "gynecology", "name": "Gynecology", "code": "GYN", "pdf": "gynecology.pdf"},
    {"id": "pediatrics", "name": "Pediatrics", "code": "PED", "pdf": "pediatrics.pdf"},
    {"id": "nephrology", "name": "Nephrology", "code": "NEPH", "pdf": "nephrology.pdf"},
    {"id": "emergency_medicine", "name": "Emergency Medicine", "code": "EM", "pdf": "emergency_medicine.pdf"},
]

DEPARTMENT_NAMES = [item["name"] for item in HEALTHCARE_DEPARTMENTS]

# Simple Python dictionary mapping each department to its specialist doctor title
DEPARTMENT_TO_DOCTOR = {
    "General Physician": "General Physician",
    "ENT": "ENT Specialist",
    "Ophthalmology": "Ophthalmologist",
    "Dermatology": "Dermatologist",
    "Cardiology": "Cardiologist",
    "Neurology": "Neurologist",
    "Orthopedics": "Orthopedic Specialist",
    "Gastroenterology": "Gastroenterologist",
    "Pulmonology": "Pulmonologist",
    "Dentistry": "Dentist",
    "Endocrinology": "Endocrinologist",
    "Gynecology": "Gynecologist",
    "Pediatrics": "Pediatrician",
    "Nephrology": "Nephrologist",
    "Emergency Medicine": "Emergency Medicine Physician",
}

# Exactly 20 finalized healthcare modules (services provided by the assistant)
HEALTHCARE_MODULES = [
    "Disease Information",
    "Symptom Analysis",
    "General Care Guidance",
    "Doctor Recommendation",
    "Medication Information",
    "Medical Test Information",
    "Laboratory Report Understanding",
    "Nutrition and Diet",
    "Preventive Healthcare",
    "Emergency Assistance",
    "First Aid",
    "Mental Health Support",
    "Sleep Healthcare",
    "Maternal and Child Healthcare",
    "Vaccination Information",
    "Chronic Disease Management",
    "Lifestyle Management",
    "Rehabilitation",
    "Medical Terminology",
    "Healthcare FAQs",
]


def get_env_str(name, default=""):
    """Read an environment variable safely without surrounding quotes."""
    raw = os.getenv(name, default)
    if raw is None:
        return default
    return raw.strip().strip('"').strip("'")


def get_settings():
    """Return all runtime configuration values as a clean dictionary."""
    dim_raw = get_env_str("GEMINI_EMBEDDING_DIMENSIONS", "768")
    try:
        embedding_dimensions = int(dim_raw)
    except ValueError:
        embedding_dimensions = 768

    return {
        "gemini_api_key": get_env_str("GEMINI_API_KEY", ""),
        "gemini_embedding_model": get_env_str("GEMINI_EMBEDDING_MODEL", "gemini-embedding-001"),
        "gemini_embedding_dimensions": embedding_dimensions,
        "gemini_llm_model": get_env_str("GEMINI_LLM_MODEL", "gemini-4-hydrogen"),
        "pinecone_api_key": get_env_str("PINECONE_API_KEY", ""),
        "pinecone_index_name": get_env_str("PINECONE_INDEX_NAME", "healthcare-rag"),
        "pinecone_namespace": get_env_str("PINECONE_NAMESPACE", "medical-knowledge"),
        "pinecone_cloud": get_env_str("PINECONE_CLOUD", "aws"),
        "pinecone_region": get_env_str("PINECONE_REGION", "us-east-1"),
        "knowledge_base_dir": get_env_str("KNOWLEDGE_BASE_DIR", "knowledge_base"),
        "chunks_dir": get_env_str("CHUNKS_DIR", "chunks"),
        "allowed_origins": get_env_str(
            "ALLOWED_ORIGINS",
            "http://localhost:3000,http://127.0.0.1:3000,http://localhost:5173",
        ),
    }


def is_valid_secret(value):
    """Check that an API key or credential is configured and not a placeholder."""
    if not value:
        return False
    lowered = value.lower()
    placeholders = {"my_gemini_api_key", "your_gemini_api_key", "your_pinecone_api_key", "my_app_url"}
    return lowered not in placeholders


_GEMINI_CLIENT_CACHE = None
_GEMINI_KEY_CACHE = None
_WORKING_LLM_MODEL_CACHE = None
_WORKING_LLM_CONFIGURED_FOR = None
_PINECONE_INDEX_CACHE = None
_PINECONE_KEY_CACHE = None


def create_gemini_client():
    """Return a cached initialized Google GenAI client, or None if API key is not configured."""
    global _GEMINI_CLIENT_CACHE, _GEMINI_KEY_CACHE
    settings = get_settings()
    api_key = settings["gemini_api_key"]
    if not is_valid_secret(api_key):
        return None
    if _GEMINI_CLIENT_CACHE is not None and _GEMINI_KEY_CACHE == api_key:
        return _GEMINI_CLIENT_CACHE
    _GEMINI_CLIENT_CACHE = genai.Client(api_key=api_key)
    _GEMINI_KEY_CACHE = api_key
    return _GEMINI_CLIENT_CACHE


def _call_model_fast(client, model_name, contents, config):
    """Call Gemini with thinking_budget=0 when supported, and cleanly retry standard call if rejected."""
    if config is not None and isinstance(config, types.GenerateContentConfig):
        if getattr(config, "thinking_config", None) is None:
            try:
                fast_config = config.model_copy(
                    update={"thinking_config": types.ThinkingConfig(thinking_budget=0)}
                )
                return client.models.generate_content(
                    model=model_name,
                    contents=contents,
                    config=fast_config,
                )
            except Exception:
                pass

    return client.models.generate_content(
        model=model_name,
        contents=contents,
        config=config,
    )


def generate_text_with_fallback(client, contents, config=None, preferred_model=None):
    """
    Generate text with the configured Gemini model and automatically fall back
    to supported Flash models if an .env model alias (such as gemini-3.8-flash)
    is unsupported for generateContent. Caches the working model for fast reuse.
    """
    global _WORKING_LLM_MODEL_CACHE, _WORKING_LLM_CONFIGURED_FOR
    configured = (preferred_model or get_settings()["gemini_llm_model"] or "").strip()

    candidates = []
    if _WORKING_LLM_MODEL_CACHE and _WORKING_LLM_CONFIGURED_FOR == configured:
        candidates.append(_WORKING_LLM_MODEL_CACHE)
    for model_name in [configured, "gemini-2.5-flash", "gemini-4-hydrogen", "gemini-3.5-flash-lite"]:
        if model_name and model_name not in candidates:
            candidates.append(model_name)

    last_error = None
    for model_name in candidates:
        try:
            response = _call_model_fast(client, model_name, contents, config)
            _WORKING_LLM_MODEL_CACHE = model_name
            _WORKING_LLM_CONFIGURED_FOR = configured
            return response
        except Exception as exc:
            last_error = exc
            print(f"[Gemini warning] Model '{model_name}' failed: {exc}")

    if last_error is not None:
        raise last_error
    raise RuntimeError("No Gemini text model available.")


def get_pinecone_index():
    """Return a cached connected Pinecone index object, or None if credentials/index are unavailable."""
    global _PINECONE_INDEX_CACHE, _PINECONE_KEY_CACHE
    settings = get_settings()
    api_key = settings["pinecone_api_key"]
    if not is_valid_secret(api_key):
        return None

    if _PINECONE_INDEX_CACHE is not None and _PINECONE_KEY_CACHE == api_key:
        return _PINECONE_INDEX_CACHE

    pc = Pinecone(api_key=api_key)
    existing = pc.list_indexes()
    index_names = []
    for item in existing:
        if isinstance(item, dict):
            index_names.append(item.get("name", ""))
        else:
            index_names.append(getattr(item, "name", str(item)))

    if settings["pinecone_index_name"] not in index_names:
        return None

    _PINECONE_INDEX_CACHE = pc.Index(settings["pinecone_index_name"])
    _PINECONE_KEY_CACHE = api_key
    return _PINECONE_INDEX_CACHE
