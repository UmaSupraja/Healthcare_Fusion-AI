"""
Environment & API Connectivity Test for Google Gemini and Pinecone (Phase 3).

Responsibility:
- Load environment variables safely from the local .env file using python-dotenv.
- Check for missing or placeholder API keys before making network calls.
- Verify Google Gemini Embedding generation (model + dimensions).
- Verify Google Gemini LLM text generation.
- Verify Pinecone API authentication and inspect existing indexes.
"""

import os
from dotenv import load_dotenv
from google import genai
from google.genai import types
from pinecone import Pinecone


PLACEHOLDER_VALUES = {
    "",
    "my_gemini_api_key",
    "your_gemini_api_key",
    "your_pinecone_api_key",
}


def get_clean_env(var_name, default_value=""):
    """Read an environment variable and strip surrounding quotes or spaces."""
    raw_value = os.getenv(var_name, default_value)
    if raw_value is None:
        return ""
    return raw_value.strip().strip('"').strip("'")


def is_missing_or_placeholder(value):
    """Return True if a credential is empty or still set to a placeholder."""
    if not value:
        return True
    return value.lower() in PLACEHOLDER_VALUES


def mask_key(secret_value):
    """Safely mask an API key for terminal logs without exposing secrets."""
    if len(secret_value) <= 8:
        return "****"
    return secret_value[:4] + "..." + secret_value[-4:]


def test_gemini_connection():
    """Verify Gemini API key, embedding model dimensions, and LLM response."""
    print("\n[1/2] Testing Google Gemini Connection...")
    api_key = get_clean_env("GEMINI_API_KEY")
    embedding_model = get_clean_env("GEMINI_EMBEDDING_MODEL", "gemini-embedding-001")
    llm_model = get_clean_env("GEMINI_LLM_MODEL", "gemini-2.5-flash")
    dim_text = get_clean_env("GEMINI_EMBEDDING_DIMENSIONS", "768")

    try:
        target_dimensions = int(dim_text)
    except ValueError:
        print(f"  [ERROR] GEMINI_EMBEDDING_DIMENSIONS must be a number, got '{dim_text}'.")
        return False

    if is_missing_or_placeholder(api_key):
        print("  [ERROR] GEMINI_API_KEY is missing or still a placeholder in your .env file.")
        print("          Open .env in VS Code and paste your Gemini API key from Google AI Studio.")
        return False

    print(f"  API Key detected      : {mask_key(api_key)}")
    print(f"  Embedding Model       : {embedding_model} (target dims: {target_dimensions})")
    print(f"  LLM Model             : {llm_model}")

    try:
        client = genai.Client(api_key=api_key)

        embed_response = client.models.embed_content(
            model=embedding_model,
            contents="Patient reports mild headache and nasal congestion.",
            config=types.EmbedContentConfig(
                task_type="RETRIEVAL_QUERY",
                output_dimensionality=target_dimensions,
            ),
        )
        vector_values = embed_response.embeddings[0].values
        print(f"  [OK] Embedding check passed! Vector length = {len(vector_values)}")

        llm_response = client.models.generate_content(
            model=llm_model,
            contents="Reply with exactly three words: Connection test successful.",
        )
        reply_text = (llm_response.text or "").strip()
        print(f"  [OK] LLM check passed! Response = '{reply_text}'")
        return True

    except Exception as error:
        print(f"  [ERROR] Gemini API call failed: {str(error)}")
        print("          Verify your GEMINI_API_KEY, model names, and internet connection.")
        return False


def test_pinecone_connection():
    """Verify Pinecone API key and check whether the target index already exists."""
    print("\n[2/2] Testing Pinecone Connection...")
    api_key = get_clean_env("PINECONE_API_KEY")
    index_name = get_clean_env("PINECONE_INDEX_NAME", "healthcare-rag")
    namespace = get_clean_env("PINECONE_NAMESPACE", "medical-knowledge")

    if is_missing_or_placeholder(api_key):
        print("  [ERROR] PINECONE_API_KEY is missing or still a placeholder in your .env file.")
        print("          Open .env in VS Code and paste your Pinecone API key from app.pinecone.io.")
        return False

    print(f"  API Key detected      : {mask_key(api_key)}")
    print(f"  Target Index          : {index_name}")
    print(f"  Target Namespace      : {namespace}")

    try:
        pc = Pinecone(api_key=api_key)
        existing_indexes = pc.list_indexes()
        index_names = []
        for item in existing_indexes:
            if isinstance(item, dict):
                index_names.append(item.get("name", ""))
            else:
                index_names.append(getattr(item, "name", str(item)))

        print(f"  [OK] Pinecone authenticated! Existing indexes: {index_names}")
        if index_name in index_names:
            print(f"  [OK] Index '{index_name}' already exists and is ready.")
        else:
            print(f"  [INFO] Index '{index_name}' does not exist yet (will be created in the ingestion step).")
        return True

    except Exception as error:
        print(f"  [ERROR] Pinecone connection failed: {str(error)}")
        print("          Verify your PINECONE_API_KEY in .env and your Pinecone project status.")
        return False


def main():
    print("=== HEALTHCARE RAG: API CREDENTIALS & CONNECTIVITY CHECK ===")

    if not os.path.exists(".env"):
        print("[WARNING] No '.env' file found in the project root.")
        print("          Copy '.env.example' to '.env' and fill in GEMINI_API_KEY and PINECONE_API_KEY.")

    load_dotenv()

    gemini_ok = test_gemini_connection()
    pinecone_ok = test_pinecone_connection()

    print("\n=== SUMMARY ===")
    print(f"Google Gemini : {'PASS' if gemini_ok else 'FAIL'}")
    print(f"Pinecone      : {'PASS' if pinecone_ok else 'FAIL'}")

    if gemini_ok and pinecone_ok:
        print("\nAll Phase 3 API connections are ready. Proceed to Pinecone embedding ingestion.")
    else:
        print("\nPlease fix the failed connection(s) in '.env' and run this test again.")


if __name__ == "__main__":
    main()
