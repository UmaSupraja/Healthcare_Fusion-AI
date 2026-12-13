"""
Cross-Department Knowledge Integration Engine (Phase 7).

Handles:
- Multi-label department classification across the 15 finalized healthcare departments.
- Common condition and overlapping guidance identification.
- Semantic duplicate removal across retrieved department chunks (e.g., merging
  hydration & rest guidance from General Physician + ENT).
- Contradictory guidance & precaution/contraindication preservation.
"""

import re


# Multi-label clinical symptom/condition -> candidate departments routing map
SYMPTOM_DEPARTMENT_MAP = [
    (["cold", "blocked nose", "nasal", "sinus", "sore throat", "ear", "tinnitus", "hearing", "tonsils"], ["General Physician", "ENT"]),
    (["cough", "wheez", "shortness of breath", "asthma", "bronchitis", "copd", "pneumonia", "sputum"], ["General Physician", "Pulmonology", "ENT"]),
    (["headache", "migraine", "vertigo", "dizziness", "numbness", "seizure", "tremor", "stroke", "memory"], ["General Physician", "Neurology", "ENT", "Ophthalmology"]),
    (["chest pain", "angina", "palpitation", "heart", "blood pressure", "hypertension", "bp", "cholesterol", "edema"], ["Cardiology", "General Physician", "Nephrology", "Pulmonology"]),
    (["diabetes", "sugar", "glucose", "hba1c", "thyroid", "tsh", "hormone", "insulin", "pcos"], ["Endocrinology", "General Physician", "Gynecology", "Ophthalmology", "Nephrology"]),
    (["eye", "vision", "blurred", "red eye", "conjunctivitis", "glaucoma", "cataract"], ["Ophthalmology", "General Physician"]),
    (["skin", "rash", "itch", "acne", "eczema", "psoriasis", "hair loss", "fungal", "ringworm"], ["Dermatology", "General Physician", "Endocrinology"]),
    (["joint", "knee", "back pain", "spine", "fracture", "sprain", "arthritis", "bone", "shoulder"], ["Orthopedics", "General Physician"]),
    (["stomach", "abdomen", "acidity", "gerd", "heartburn", "diarrhea", "constipation", "vomit", "liver", "jaundice", "ulcer"], ["Gastroenterology", "General Physician"]),
    (["tooth", "teeth", "gum", "dental", "jaw pain", "cavity", "mouth ulcer"], ["Dentistry", "ENT"]),
    (["period", "menstrual", "pregnan", "vaginal", "pelvic", "menopause", "breastfeed"], ["Gynecology", "Endocrinology", "General Physician"]),
    (["child", "baby", "infant", "toddler", "pediatric", "kid", "son", "daughter", "vaccine"], ["Pediatrics", "General Physician", "Pulmonology"]),
    (["kidney", "renal", "creatinine", "egfr", "urine", "uti", "proteinuria", "dialysis"], ["Nephrology", "General Physician", "Endocrinology"]),
    (["emergency", "first aid", "burn", "choking", "anaphylaxis", "poison", "fracture", "bleeding"], ["Emergency Medicine", "General Physician"]),
]


def identify_candidate_departments(query_text, patient_context=None, is_third_person=False):
    """
    Multi-label classifier predicting 1 to 4 relevant healthcare departments
    without restricting a query to only one department.
    """
    lowered = (query_text or "").lower()
    scores = {}

    for keywords, departments in SYMPTOM_DEPARTMENT_MAP:
        for kw in keywords:
            if kw in lowered:
                for rank_idx, dept in enumerate(departments):
                    # Earlier departments in the list receive slightly higher base priority
                    weight = max(1.0, 2.0 - 0.25 * rank_idx)
                    scores[dept] = scores.get(dept, 0.0) + weight

    # Consider authorized logged-in patient's own conditions only when NOT a third-person question
    if patient_context and not is_third_person:
        conditions_text = " ".join(patient_context.get("conditions", [])).lower()
        if "diabetes" in conditions_text and ("dizz" in lowered or "sugar" in lowered or "fatigue" in lowered):
            scores["Endocrinology"] = scores.get("Endocrinology", 0.0) + 1.5
        if ("hypertension" in conditions_text or "heart" in conditions_text) and ("dizz" in lowered or "chest" in lowered):
            scores["Cardiology"] = scores.get("Cardiology", 0.0) + 1.5
        if "kidney" in conditions_text or "ckd" in conditions_text:
            scores["Nephrology"] = scores.get("Nephrology", 0.0) + 1.5

    if not scores:
        return ["General Physician"]

    def _dept_score(item):
        return item[1]

    ranked = sorted(scores.items(), key=_dept_score, reverse=True)
    return [dept for dept, _ in ranked[:4]]


def _sentence_fingerprint(sentence):
    """Create a normalized fingerprint to detect semantically equivalent sentences across PDFs."""
    cleaned = re.sub(r"[^a-z0-9\s]", "", sentence.lower())
    # Collapse common equivalent clinical terms (hydration/fluids, rest/sleep, etc.)
    cleaned = cleaned.replace("drinking enough fluids", "hydration").replace("staying hydrated", "hydration")
    cleaned = cleaned.replace("adequate oral hydration", "hydration").replace("water intake", "hydration")
    cleaned = cleaned.replace("physical rest", "rest").replace("adequate rest", "rest")
    words = [w for w in cleaned.split() if len(w) > 2]
    return " ".join(words[:10])


def integrate_cross_department_chunks(chunks):
    """
    Consolidate retrieved multi-department chunks:
    - Track contributing departments and source citations.
    - Deduplicate overlapping self-care sentences.
    - Preserve all Red Flags and safety precautions.
    - Detect potential medication/precaution conflicts across sources.
    """
    if not chunks:
        return {
            "departments_used": [],
            "citations": [],
            "red_flags": [],
            "deduplicated_context": "",
            "conflict_notes": [],
        }

    departments_used = []
    citations = []
    seen_citations = set()
    seen_fingerprints = set()
    red_flags = []
    merged_sections = []
    has_nsaid_caution = False
    has_nsaid_mention = False

    for chunk in chunks:
        dept = chunk.get("department", "General")
        if dept and dept not in departments_used:
            departments_used.append(dept)

        cite_label = f"{dept} ({chunk.get('source', '')}, p. {chunk.get('page_range', '1')})"
        if cite_label not in seen_citations:
            seen_citations.add(cite_label)
            citations.append(
                {
                    "department": dept,
                    "source": chunk.get("source", ""),
                    "page_range": chunk.get("page_range", "1"),
                    "subsection": chunk.get("subsection", ""),
                    "review_status": chunk.get("review_status", "pending_review"),
                }
            )

        text = chunk.get("text", "")
        lowered = text.lower()
        if "avoid nsaid" in lowered or "contraindicated" in lowered or "do not take nsaid" in lowered:
            has_nsaid_caution = True
        if "ibuprofen" in lowered or "nsaid" in lowered:
            has_nsaid_mention = True

        # Extract Red Flags lines explicitly so they are never accidentally pruned
        for line in text.split("\n"):
            stripped = line.strip()
            if not stripped:
                continue
            if "red flag" in stripped.lower():
                if stripped not in red_flags:
                    red_flags.append(stripped)

        # Deduplicate repeated advice sentences while keeping unique clinical content
        kept_lines = []
        for paragraph in text.split("\n"):
            p = paragraph.strip()
            if not p:
                continue
            fp = _sentence_fingerprint(p)
            if fp and fp in seen_fingerprints and "red flag" not in p.lower():
                continue
            if fp:
                seen_fingerprints.add(fp)
            kept_lines.append(p)

        if kept_lines:
            merged_sections.append(
                f"Source: {dept} — {chunk.get('subsection', '')} (Page {chunk.get('page_range', '1')})\n"
                + "\n".join(kept_lines)
            )

    conflict_notes = []
    if has_nsaid_caution and has_nsaid_mention:
        conflict_notes.append(
            "Retrieved guidance notes NSAID cautions (e.g., in dengue, kidney disease, heart failure, or GI bleeding risk). "
            "Highlight contraindications rather than recommending OTC pain relievers universally."
        )

    return {
        "departments_used": departments_used,
        "citations": citations,
        "red_flags": red_flags,
        "deduplicated_context": "\n\n---\n\n".join(merged_sections),
        "conflict_notes": conflict_notes,
    }
