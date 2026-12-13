"""
Pinecone Embedding Generator & Vector Database Ingestor (Phase 3).

Responsibility:
- Create the single shared Pinecone index ('healthcare-rag', cosine similarity) if missing.
- Read each of the 15 individual JSON chunk files in chunks/ independently.
- Generate Gemini embeddings (task_type='RETRIEVAL_DOCUMENT') in clean batches.
- Upsert deterministic vector IDs into the single shared namespace ('medical-knowledge')
  with department-specific metadata (never merging all PDFs or storing patient data).
- Clean up stale vector versions when a document_version changes.
- Verify stored vector counts and run single-department & cross-department retrieval checks.
"""

import argparse
import json
import os
import sys
import time
from google.genai import types
from pinecone import Pinecone, ServerlessSpec

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.abspath(os.path.join(CURRENT_DIR, "..", ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from backend.config import HEALTHCARE_DEPARTMENTS, create_gemini_client, get_settings, is_valid_secret


BATCH_SIZE = 20


def ensure_pinecone_index(pc, settings):
    """Create the shared serverless cosine index if it does not yet exist."""
    index_name = settings["pinecone_index_name"]
    dimensions = settings["gemini_embedding_dimensions"]

    existing = pc.list_indexes()
    index_names = []
    for item in existing:
        if isinstance(item, dict):
            index_names.append(item.get("name", ""))
        else:
            index_names.append(getattr(item, "name", str(item)))

    if index_name not in index_names:
        print(f"[INFO] Creating Pinecone index '{index_name}' (dims={dimensions}, metric='cosine')...")
        pc.create_index(
            name=index_name,
            dimension=dimensions,
            metric="cosine",
            spec=ServerlessSpec(
                cloud=settings["pinecone_cloud"],
                region=settings["pinecone_region"],
            ),
        )
        # Wait briefly until index is ready
        for _ in range(30):
            desc = pc.describe_index(index_name)
            status = getattr(desc, "status", {})
            ready = status.get("ready", False) if isinstance(status, dict) else getattr(status, "ready", False)
            if ready:
                break
            time.sleep(2)
        print(f"[OK] Index '{index_name}' is ready.")
    else:
        print(f"[OK] Using existing Pinecone index '{index_name}'.")

    return pc.Index(index_name)


def embed_documents_batch(gemini_client, texts, settings):
    """Embed a batch of medical text chunks using Google Gemini embeddings."""
    response = gemini_client.models.embed_content(
        model=settings["gemini_embedding_model"],
        contents=texts,
        config=types.EmbedContentConfig(
            task_type="RETRIEVAL_DOCUMENT",
            output_dimensionality=settings["gemini_embedding_dimensions"],
        ),
    )
    vectors = [item.values for item in response.embeddings]
    return vectors


def build_pinecone_metadata(chunk):
    """
    Build clean, flat Pinecone metadata (Pinecone requires strings, numbers, booleans,
    or lists of strings; None values are omitted).
    """
    metadata = {
        "chunk_id": chunk["chunk_id"],
        "department": chunk["department"],
        "section": chunk.get("section", ""),
        "subsection": chunk.get("subsection", ""),
        "has_red_flags": bool(chunk.get("has_red_flags", False)),
        "source": chunk.get("source", ""),
        "page_number": int(chunk.get("page_number", 1)),
        "page_end": int(chunk.get("page_end", chunk.get("page_number", 1))),
        "page_range": str(chunk.get("page_range", "1")),
        "document_version": str(chunk.get("document_version", "1")),
        "review_status": str(chunk.get("review_status", "pending_review")),
        "text": chunk.get("text", ""),
    }

    if chunk.get("condition"):
        metadata["condition"] = str(chunk["condition"])
    if chunk.get("condition_id"):
        metadata["condition_id"] = str(chunk["condition_id"])
    if chunk.get("symptoms"):
        metadata["symptoms"] = [str(s) for s in chunk["symptoms"]]
    if chunk.get("related_departments"):
        metadata["related_departments"] = [str(d) for d in chunk["related_departments"]]

    return metadata


def remove_outdated_vectors_for_source(index, namespace, source_filename, active_version):
    """
    Delete any older document_version vectors for a specific PDF source so updates
    do not leave stale medical records behind.
    """
    try:
        index.delete(
            namespace=namespace,
            filter={
                "source": {"$eq": source_filename},
                "document_version": {"$ne": str(active_version)},
            },
        )
    except Exception:
        # Some serverless tiers restrict delete-by-metadata-filter when index is empty; safe to skip.
        pass


def ingest_single_chunk_file(json_path, gemini_client, index, settings):
    """Read one JSON chunk file, generate embeddings, and upsert vectors into Pinecone."""
    with open(json_path, "r", encoding="utf-8") as f:
        payload = json.load(f)

    department = payload["department"]
    source_filename = payload["source"]
    document_version = payload.get("document_version", "1")
    chunks = payload.get("chunks", [])
    namespace = settings["pinecone_namespace"]

    if not chunks:
        return {"department": department, "file": os.path.basename(json_path), "upserted": 0, "status": "empty"}

    remove_outdated_vectors_for_source(index, namespace, source_filename, document_version)

    total_upserted = 0
    for start_idx in range(0, len(chunks), BATCH_SIZE):
        batch = chunks[start_idx : start_idx + BATCH_SIZE]
        texts = [item["text"] for item in batch]
        embeddings = embed_documents_batch(gemini_client, texts, settings)

        records = []
        for chunk, vector in zip(batch, embeddings):
            records.append(
                {
                    "id": chunk["chunk_id"],
                    "values": vector,
                    "metadata": build_pinecone_metadata(chunk),
                }
            )

        index.upsert(vectors=records, namespace=namespace)
        total_upserted += len(records)

    return {
        "department": department,
        "file": os.path.basename(json_path),
        "upserted": total_upserted,
        "status": "success",
    }


def ingest_all_chunk_files(chunks_dir="chunks"):
    """Ingest all 15 individual JSON chunk files independently into Pinecone."""
    settings = get_settings()
    gemini_client = create_gemini_client()

    if gemini_client is None:
        print("[ERROR] GEMINI_API_KEY is missing or invalid in .env.")
        sys.exit(1)
    if not is_valid_secret(settings["pinecone_api_key"]):
        print("[ERROR] PINECONE_API_KEY is missing or invalid in .env.")
        sys.exit(1)

    pc = Pinecone(api_key=settings["pinecone_api_key"])
    index = ensure_pinecone_index(pc, settings)
    namespace = settings["pinecone_namespace"]

    results = []
    for dept in HEALTHCARE_DEPARTMENTS:
        expected_json = os.path.join(chunks_dir, f"{dept['id']}_chunks.json")
        if not os.path.exists(expected_json):
            print(f"[WARNING] Missing chunk file: {expected_json}")
            results.append(
                {
                    "department": dept["name"],
                    "file": f"{dept['id']}_chunks.json",
                    "upserted": 0,
                    "status": "missing",
                }
            )
            continue

        print(f"Processing {dept['name']} ({os.path.basename(expected_json)})...")
        item_result = ingest_single_chunk_file(expected_json, gemini_client, index, settings)
        results.append(item_result)

    # Allow Pinecone index stats a brief moment to settle
    time.sleep(2)
    stats = index.describe_index_stats()
    ns_stats = stats.get("namespaces", {}) if isinstance(stats, dict) else getattr(stats, "namespaces", {})
    ns_info = ns_stats.get(namespace, {})
    vector_count = ns_info.get("vector_count", 0) if isinstance(ns_info, dict) else getattr(ns_info, "vector_count", 0)

    print("\n=== PINECONE INGESTION SUMMARY ===")
    print(f"Index: {settings['pinecone_index_name']} | Namespace: {namespace}")
    print("-" * 75)
    for row in results:
        print(f"{row['department']:<22} {row['file']:<32} {row['upserted']:<6} {row['status']}")
    print("-" * 75)
    print(f"Total vectors in namespace '{namespace}': {vector_count}")

    return index, gemini_client, settings


def run_retrieval_smoke_tests(index, gemini_client, settings):
    """Test both single-department and cross-department Pinecone retrieval."""
    namespace = settings["pinecone_namespace"]

    def embed_query(text):
        res = gemini_client.models.embed_content(
            model=settings["gemini_embedding_model"],
            contents=text,
            config=types.EmbedContentConfig(
                task_type="RETRIEVAL_QUERY",
                output_dimensionality=settings["gemini_embedding_dimensions"],
            ),
        )
        return res.embeddings[0].values

    print("\n=== RETRIEVAL VERIFICATION TESTS ===")

    # Test 1: Individual department filter (Cardiology)
    q1 = "What are the warning signs of stable angina becoming unstable?"
    v1 = embed_query(q1)
    r1 = index.query(
        vector=v1,
        top_k=3,
        namespace=namespace,
        filter={"department": {"$eq": "Cardiology"}},
        include_metadata=True,
    )
    print("\n[Test 1] Department-Filtered Query (Cardiology):", q1)
    for match in r1.get("matches", []):
        meta = match.get("metadata", {})
        print(f"  - {match['id']} | {meta.get('department')} (p.{meta.get('page_range')}) | score={match['score']:.4f} | {meta.get('subsection')}")

    # Test 2: Global / Cross-department retrieval (Cold + cough + blocked nose)
    q2 = "I have a common cold, cough, and blocked nose"
    v2 = embed_query(q2)
    r2 = index.query(
        vector=v2,
        top_k=5,
        namespace=namespace,
        include_metadata=True,
    )
    print("\n[Test 2] Global Cross-Department Query:", q2)
    for match in r2.get("matches", []):
        meta = match.get("metadata", {})
        print(f"  - {match['id']} | {meta.get('department')} (p.{meta.get('page_range')}) | score={match['score']:.4f} | {meta.get('subsection')}")


def main():
    parser = argparse.ArgumentParser(description="Embed 15 individual JSON chunk files and upsert to Pinecone.")
    parser.add_argument("--chunks-dir", default="chunks", help="Directory containing the 15 JSON chunk files.")
    parser.add_argument("--skip-test", action="store_true", help="Skip retrieval verification tests after ingestion.")
    args = parser.parse_args()

    index, gemini_client, settings = ingest_all_chunk_files(args.chunks_dir)
    if not args.skip_test:
        run_retrieval_smoke_tests(index, gemini_client, settings)


if __name__ == "__main__":
    main()
