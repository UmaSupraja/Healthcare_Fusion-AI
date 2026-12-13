"""
Hybrid Multi-Department Retrieval & Evidence Grading Module (Phases 4 & 7).

Combines:
1. Pinecone semantic vector retrieval (global + department-filtered).
2. Local BM25 sparse retrieval over chunks/*_chunks.json (when exact clinical terms,
   lab abbreviations like HbA1c/TSH/CRB-65, or offline fallback are needed).
3. Relevance grading, duplicate chunk removal, and evidence sufficiency checking.
"""

from concurrent.futures import ThreadPoolExecutor
import json
import os
import re
from google.genai import types
from rank_bm25 import BM25Okapi

from backend.config import create_gemini_client, get_pinecone_index, get_settings


# Cached local chunks and BM25 index for fast sparse hybrid retrieval
_LOCAL_CHUNKS_CACHE = None
_BM25_INDEX_CACHE = None


def tokenize_for_bm25(text):
    """Simple lowercase alphanumeric tokenizer for BM25 matching."""
    return re.findall(r"[a-z0-9]+", (text or "").lower())


def load_local_chunks(chunks_dir=None):
    """Load chunks from all individual JSON files in chunks/ without combining source files on disk."""
    global _LOCAL_CHUNKS_CACHE, _BM25_INDEX_CACHE

    if _LOCAL_CHUNKS_CACHE is not None:
        return _LOCAL_CHUNKS_CACHE

    if chunks_dir is None:
        chunks_dir = get_settings()["chunks_dir"]

    loaded_chunks = []
    if os.path.isdir(chunks_dir):
        for filename in sorted(os.listdir(chunks_dir)):
            if not filename.endswith("_chunks.json"):
                continue
            filepath = os.path.join(chunks_dir, filename)
            try:
                with open(filepath, "r", encoding="utf-8") as f:
                    data = json.load(f)
                for chunk in data.get("chunks", []):
                    loaded_chunks.append(chunk)
            except Exception:
                continue

    _LOCAL_CHUNKS_CACHE = loaded_chunks
    if loaded_chunks:
        corpus_tokens = [
            tokenize_for_bm25(f"{c.get('department', '')} {c.get('subsection', '')} {c.get('text', '')}")
            for c in loaded_chunks
        ]
        _BM25_INDEX_CACHE = BM25Okapi(corpus_tokens)

    return _LOCAL_CHUNKS_CACHE


def generate_query_embedding(query_text):
    """Generate a Gemini embedding vector for a user query using RETRIEVAL_QUERY task type."""
    settings = get_settings()
    client = create_gemini_client()
    if client is None:
        return None

    try:
        response = client.models.embed_content(
            model=settings["gemini_embedding_model"],
            contents=query_text,
            config=types.EmbedContentConfig(
                task_type="RETRIEVAL_QUERY",
                output_dimensionality=settings["gemini_embedding_dimensions"],
            ),
        )
        return response.embeddings[0].values
    except Exception:
        return None


def _query_pinecone_global(index, query_vector, top_k_global, namespace):
    res = index.query(
        vector=query_vector,
        top_k=top_k_global,
        namespace=namespace,
        include_metadata=True,
    )
    return [_format_pinecone_match(match, retrieval_mode="global_semantic") for match in res.get("matches", [])]


def _query_pinecone_dept(index, query_vector, top_k_dept, namespace, dept_name):
    res = index.query(
        vector=query_vector,
        top_k=top_k_dept,
        namespace=namespace,
        filter={"department": {"$eq": dept_name}},
        include_metadata=True,
    )
    return [_format_pinecone_match(match, retrieval_mode=f"dept_filter:{dept_name}") for match in res.get("matches", [])]


def search_pinecone(query_text, target_departments=None, top_k_global=4, top_k_dept=2):
    """
    Perform global semantic retrieval AND department-specific filtered retrieval
    in parallel inside the shared Pinecone index ('healthcare-rag', namespace 'medical-knowledge').
    """
    settings = get_settings()
    index = get_pinecone_index()
    if index is None:
        return [], False

    query_vector = generate_query_embedding(query_text)
    if query_vector is None:
        return [], False

    namespace = settings["pinecone_namespace"]
    collected = []

    try:
        dept_targets = list(target_departments[:2]) if target_departments else []
        with ThreadPoolExecutor(max_workers=1 + len(dept_targets)) as executor:
            futures = [executor.submit(_query_pinecone_global, index, query_vector, top_k_global, namespace)]
            for dept_name in dept_targets:
                futures.append(executor.submit(_query_pinecone_dept, index, query_vector, top_k_dept, namespace, dept_name))
            for fut in futures:
                collected.extend(fut.result())

        return collected, True
    except Exception:
        return [], False


def _format_pinecone_match(match, retrieval_mode):
    """Normalize a Pinecone match object into a consistent internal dictionary."""
    meta = match.get("metadata", {})
    return {
        "chunk_id": meta.get("chunk_id") or match.get("id", ""),
        "department": meta.get("department", ""),
        "section": meta.get("section", ""),
        "subsection": meta.get("subsection", ""),
        "condition": meta.get("condition", ""),
        "symptoms": meta.get("symptoms", []),
        "related_departments": meta.get("related_departments", []),
        "has_red_flags": bool(meta.get("has_red_flags", False)),
        "source": meta.get("source", ""),
        "page_number": meta.get("page_number", 1),
        "page_end": meta.get("page_end", meta.get("page_number", 1)),
        "page_range": meta.get("page_range", "1"),
        "review_status": meta.get("review_status", "pending_review"),
        "text": meta.get("text", ""),
        "score": float(match.get("score", 0.0)),
        "retrieval_mode": retrieval_mode,
    }


def _score_pair_key(pair):
    return pair[0]


def search_bm25_local(query_text, target_departments=None, top_k=5):
    """
    Sparse keyword rescue using BM25 over local chunks/*_chunks.json.
    Useful for exact medical terms (HbA1c, BPPV, CRB-65, TSH) and offline resilience.
    """
    chunks = load_local_chunks()
    if not chunks or _BM25_INDEX_CACHE is None:
        return []

    query_tokens = tokenize_for_bm25(query_text)
    if not query_tokens:
        return []

    raw_scores = _BM25_INDEX_CACHE.get_scores(query_tokens)
    scored_items = []

    for idx, score in enumerate(raw_scores):
        if score <= 0:
            continue
        chunk = chunks[idx]
        boosted_score = float(score)
        if target_departments and chunk.get("department") in target_departments:
            boosted_score *= 1.25
        scored_items.append((boosted_score, chunk))

    scored_items.sort(key=_score_pair_key, reverse=True)

    results = []
    max_score = scored_items[0][0] if scored_items else 1.0
    for score, chunk in scored_items[:top_k]:
        normalized_score = round(min(0.95, score / max(max_score, 1e-6) * 0.85), 4)
        results.append(
            {
                "chunk_id": chunk.get("chunk_id", ""),
                "department": chunk.get("department", ""),
                "section": chunk.get("section", ""),
                "subsection": chunk.get("subsection", ""),
                "condition": chunk.get("condition", ""),
                "symptoms": chunk.get("symptoms", []),
                "related_departments": chunk.get("related_departments", []),
                "has_red_flags": bool(chunk.get("has_red_flags", False)),
                "source": chunk.get("source", ""),
                "page_number": chunk.get("page_number", 1),
                "page_end": chunk.get("page_end", chunk.get("page_number", 1)),
                "page_range": chunk.get("page_range", "1"),
                "review_status": chunk.get("review_status", "pending_review"),
                "text": chunk.get("text", ""),
                "score": normalized_score,
                "retrieval_mode": "bm25_hybrid",
            }
        )
    return results


def _combined_score_key(item):
    return item["combined_score"]


def deduplicate_and_grade_chunks(chunks, query_text, min_score=0.35, max_chunks=5):
    """
    Remove duplicate chunk IDs (keeping highest score), grade relevance by similarity
    and query-term overlap, and return ranked evidence chunks plus sufficiency boolean.
    """
    best_by_id = {}
    query_terms = set(tokenize_for_bm25(query_text))

    for item in chunks:
        cid = item.get("chunk_id", "")
        if not cid:
            continue

        # Simple lexical overlap boost for reranking
        doc_terms = set(tokenize_for_bm25(f"{item.get('subsection', '')} {item.get('text', '')}"))
        overlap_ratio = len(query_terms & doc_terms) / max(len(query_terms), 1)
        combined_score = item.get("score", 0.0) + (0.15 * overlap_ratio)

        graded_item = dict(item)
        graded_item["combined_score"] = round(combined_score, 4)

        if cid not in best_by_id or combined_score > best_by_id[cid]["combined_score"]:
            best_by_id[cid] = graded_item

    ranked = list(best_by_id.values())
    ranked.sort(key=_combined_score_key, reverse=True)

    relevant = [item for item in ranked if item["combined_score"] >= min_score]
    selected = relevant[:max_chunks]

    evidence_sufficient = len(selected) >= 1 and selected[0]["combined_score"] >= 0.45
    return selected, evidence_sufficient


def retrieve_healthcare_evidence(query_text, target_departments=None):
    """
    Main retrieval entry point:
    - Searches Pinecone (global + department-filtered) and local BM25 concurrently.
    - Deduplicates, grades, reranks, and checks evidence sufficiency.
    """
    with ThreadPoolExecutor(max_workers=2) as executor:
        pinecone_future = executor.submit(search_pinecone, query_text, target_departments)
        bm25_future = executor.submit(search_bm25_local, query_text, target_departments, 4)
        pinecone_matches, pinecone_available = pinecone_future.result()
        bm25_matches = bm25_future.result()

    combined = pinecone_matches + bm25_matches
    selected_chunks, evidence_sufficient = deduplicate_and_grade_chunks(combined, query_text)

    return {
        "chunks": selected_chunks,
        "evidence_sufficient": evidence_sufficient,
        "pinecone_available": pinecone_available,
        "bm25_used": len(bm25_matches) > 0,
    }
