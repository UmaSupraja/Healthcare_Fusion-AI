"""
Section-Aware Medical Text Chunker for the 15 Healthcare Department PDFs.

Responsibility:
- Call pdf_extractor.py to extract each of the 15 department PDFs independently.
- Reconstruct logical medical sections (Section X) and subsections (X.Y) across page breaks
  so tables and Red-Flag warnings stay attached to their parent clinical topic.
- Measure length using an actual tokenizer (tiktoken) rather than character counts.
- Apply LangChain's RecursiveCharacterTextSplitter.from_tiktoken_encoder() only when
  a single subsection exceeds the target maximum token limit (~900 tokens, overlap 120 tokens).
- Assign deterministic chunk IDs and truthful metadata (never fabricating missing citations
  or clinical review approvals).
- Save 15 separate JSON files into chunks/<department>_chunks.json and print a full summary.
"""

import argparse
import json
import os
import re
import sys
import tiktoken
from langchain_text_splitters import RecursiveCharacterTextSplitter

# Ensure this script can import pdf_extractor whether executed from project root
# or from inside backend/ingestion/.
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
if CURRENT_DIR not in sys.path:
    sys.path.insert(0, CURRENT_DIR)

from pdf_extractor import extract_all_pdfs


# Token-based chunking configuration (starting baseline: 500-1,000 tokens, 75-150 overlap)
MAX_SUBSECTION_TOKENS = 900
SPLIT_CHUNK_TOKENS = 800
SPLIT_OVERLAP_TOKENS = 120
TOKEN_ENCODING_NAME = "cl100k_base"

# Canonical department names used to detect cross-departmental referrals mentioned in text
KNOWN_DEPARTMENTS = [
    "General Physician",
    "ENT",
    "Ophthalmology",
    "Dermatology",
    "Cardiology",
    "Neurology",
    "Orthopedics",
    "Gastroenterology",
    "Pulmonology",
    "Dentistry",
    "Endocrinology",
    "Gynecology",
    "Pediatrics",
    "Nephrology",
    "Emergency Medicine",
]


def count_tokens(text, token_encoder):
    """Count exact tokens in text using tiktoken."""
    if not text:
        return 0
    return len(token_encoder.encode(text))


def normalize_condition_id(condition_name):
    """Convert a condition title into a normalized lowercase snake_case ID."""
    if not condition_name:
        return None
    cleaned = condition_name.lower()
    cleaned = re.sub(r"[^a-z0-9]+", "_", cleaned)
    cleaned = cleaned.strip("_")
    return cleaned if cleaned else None


def extract_condition_name(section_title, subsection_title):
    """
    Identify a medical condition name from condition-focused sections (Sections 2-4)
    or clear clinical headings without fabricating condition names for scope/table sections.
    """
    if not subsection_title:
        return None

    # Remove leading subsection numbering like "2.1 " or "3.4 "
    title_without_number = re.sub(r"^\d+\.\d+\s+", "", subsection_title).strip()

    # Sections 1, 5, and 6 typically cover scope, intake protocols, diagnostic tables, and general safety
    section_num_match = re.match(r"^Section\s+(\d+)\b", section_title or "", re.IGNORECASE)
    if section_num_match:
        section_number = int(section_num_match.group(1))
        if section_number in (1, 5, 6):
            return None

    # Skip generic non-condition titles if any appear
    non_condition_keywords = [
        "role of",
        "clinical boundaries",
        "intake protocol",
        "triage matrix",
        "referral directory",
        "document overview",
        "diagnostic reference",
        "medication stewardship",
    ]
    lower_title = title_without_number.lower()
    for keyword in non_condition_keywords:
        if keyword in lower_title:
            return None

    return title_without_number


def extract_symptoms_from_text(text):
    """
    Extract explicit symptom phrases only when a 'Typical Symptoms:' line appears
    in the PDF text. Never invent symptoms not present in the document.
    """
    if not text:
        return []

    match = re.search(
        r"Typical Symptoms:\s*(.+?)(?=\n(?:Standard Diagnostic|First-Line|Red Flags)|$)",
        text,
        re.IGNORECASE | re.DOTALL,
    )
    if not match:
        return []

    symptom_block = re.sub(r"\s+", " ", match.group(1)).strip()
    if not symptom_block:
        return []

    # Split into concise clauses by semicolons or commas when practical
    raw_parts = re.split(r"[;.]\s+", symptom_block)
    symptoms = []
    for part in raw_parts:
        cleaned = part.strip(" .;,")
        if cleaned:
            symptoms.append(cleaned)

    return symptoms[:8]


def extract_related_departments(text, current_department):
    """
    Detect explicit cross-departmental references (e.g., 'Cross-link: Refer to Pulmonology')
    written in the text without guessing unsupported departments.
    """
    if not text:
        return []

    found_departments = []
    lower_text = text.lower()

    for dept_name in KNOWN_DEPARTMENTS:
        if dept_name == current_department:
            continue
        # Match whole word/phrase to avoid partial false positives
        pattern = r"\b" + re.escape(dept_name.lower()) + r"\b"
        if re.search(pattern, lower_text):
            found_departments.append(dept_name)

    return found_departments


def detect_red_flags(text):
    """Check whether the chunk contains red-flag or emergency escalation warnings."""
    if not text:
        return False
    lower_text = text.lower()
    return ("red flag" in lower_text) or ("red-flag" in lower_text) or ("emergency" in lower_text)


def build_subsection_blocks(extracted_doc):
    """
    Reconstruct logical sections and numbered subsections across page boundaries.
    Each block tracks page_start, page_end, section heading, subsection heading, and text lines.
    """
    blocks = []

    current_section = "Document Overview"
    current_subsection = "Document Overview & Clinical Sections"
    current_lines = []
    current_page_start = 1
    current_page_end = 1

    section_pattern = re.compile(r"^Section\s+\d+\s*:\s*.+$", re.IGNORECASE)
    subsection_pattern = re.compile(r"^[1-6]\.\d+\s+[A-Z(].+$")

    for page_item in extracted_doc["pages"]:
        page_num = page_item["page_number"]
        page_text = page_item["text"]

        if not page_text:
            continue

        lines = page_text.split("\n")
        for line in lines:
            stripped = line.strip()

            if section_pattern.match(stripped):
                # Save any accumulated block before starting a new major section
                if current_lines:
                    blocks.append(
                        {
                            "section": current_section,
                            "subsection": current_subsection,
                            "page_start": current_page_start,
                            "page_end": current_page_end,
                            "text": "\n".join(current_lines).strip(),
                        }
                    )
                    current_lines = []

                current_section = stripped
                current_subsection = stripped
                current_page_start = page_num
                current_page_end = page_num
                current_lines.append(stripped)

            elif subsection_pattern.match(stripped):
                # Save previous subsection block unless current_lines only has the parent Section header
                only_section_header = (
                    len(current_lines) == 1 and current_lines[0] == current_section
                )
                if current_lines and not only_section_header:
                    blocks.append(
                        {
                            "section": current_section,
                            "subsection": current_subsection,
                            "page_start": current_page_start,
                            "page_end": current_page_end,
                            "text": "\n".join(current_lines).strip(),
                        }
                    )
                    current_lines = []

                current_subsection = stripped
                if not current_lines:
                    current_page_start = page_num
                current_page_end = page_num
                current_lines.append(stripped)

            else:
                if not current_lines:
                    current_page_start = page_num
                current_page_end = page_num
                current_lines.append(line)

    if current_lines:
        blocks.append(
            {
                "section": current_section,
                "subsection": current_subsection,
                "page_start": current_page_start,
                "page_end": current_page_end,
                "text": "\n".join(current_lines).strip(),
            }
        )

    # Remove empty blocks if any
    return [block for block in blocks if block["text"]]


def create_text_splitter():
    """Create a token-aware recursive text splitter using tiktoken."""
    return RecursiveCharacterTextSplitter.from_tiktoken_encoder(
        encoding_name=TOKEN_ENCODING_NAME,
        chunk_size=SPLIT_CHUNK_TOKENS,
        chunk_overlap=SPLIT_OVERLAP_TOKENS,
        separators=["\n\n", "\n| ", "\n• ", "\n", ". ", " "],
    )


def chunk_single_document(extracted_doc, token_encoder, text_splitter):
    """
    Convert one extracted department PDF into section-aware chunks with deterministic IDs
    and metadata. Returns (output_payload, stats_summary).
    """
    department = extracted_doc["department"]
    dept_code = extracted_doc["department_code"]
    source_filename = extracted_doc["source_filename"]

    subsection_blocks = build_subsection_blocks(extracted_doc)
    chunk_records = []
    chunk_counter = 1

    for block in subsection_blocks:
        block_text = block["text"]
        token_count = count_tokens(block_text, token_encoder)

        # Keep cohesive subsections intact when within token threshold
        if token_count <= MAX_SUBSECTION_TOKENS:
            split_texts = [block_text]
        else:
            # Split oversized subsections (e.g., long multi-page tables) using LangChain
            raw_parts = text_splitter.split_text(block_text)
            split_texts = []
            context_prefix = f"[{department} | {block['subsection']}]\n"
            for part_index, part in enumerate(raw_parts):
                cleaned_part = part.strip()
                if part_index > 0 and not cleaned_part.startswith(block["subsection"]):
                    cleaned_part = context_prefix + cleaned_part
                split_texts.append(cleaned_part)

        condition_name = extract_condition_name(block["section"], block["subsection"])
        condition_id = normalize_condition_id(condition_name)
        page_start = block["page_start"]
        page_end = block["page_end"]
        page_range = f"{page_start}-{page_end}" if page_end > page_start else str(page_start)

        for chunk_text in split_texts:
            chunk_id = f"{dept_code}_{chunk_counter:03d}"
            chunk_counter += 1

            exact_tokens = count_tokens(chunk_text, token_encoder)
            symptoms = extract_symptoms_from_text(chunk_text)
            related_depts = extract_related_departments(chunk_text, department)
            has_red_flags = detect_red_flags(chunk_text)

            chunk_record = {
                "chunk_id": chunk_id,
                "department": department,
                "section": block["section"],
                "subsection": block["subsection"],
                "condition": condition_name,
                "condition_id": condition_id,
                "symptoms": symptoms,
                "related_departments": related_depts,
                "has_red_flags": has_red_flags,
                "source": source_filename,
                "page_number": page_start,
                "page_end": page_end,
                "page_range": page_range,
                "token_count": exact_tokens,
                "original_reference": None,
                "guideline_publication_date": None,
                "document_version": "1",
                "review_status": "pending_review",
                "text": chunk_text,
            }
            chunk_records.append(chunk_record)

    token_counts = [chunk["token_count"] for chunk in chunk_records]
    min_tokens = min(token_counts) if token_counts else 0
    max_tokens = max(token_counts) if token_counts else 0
    avg_tokens = round(sum(token_counts) / len(token_counts), 1) if token_counts else 0.0

    output_payload = {
        "department": department,
        "department_code": dept_code,
        "file_key": extracted_doc["file_key"],
        "source": source_filename,
        "document_version": "1",
        "review_status": "pending_review",
        "total_pages": extracted_doc["total_pages"],
        "total_chunks": len(chunk_records),
        "token_stats": {
            "encoding": TOKEN_ENCODING_NAME,
            "min_tokens": min_tokens,
            "avg_tokens": avg_tokens,
            "max_tokens": max_tokens,
        },
        "chunks": chunk_records,
    }

    stats_summary = {
        "source_filename": source_filename,
        "department": department,
        "total_pages": extracted_doc["total_pages"],
        "total_chunks": len(chunk_records),
        "min_tokens": min_tokens,
        "avg_tokens": avg_tokens,
        "max_tokens": max_tokens,
        "output_filename": f"{extracted_doc['file_key']}_chunks.json",
        "status": extracted_doc["status"],
        "warnings": list(extracted_doc["warnings"]),
    }

    return output_payload, stats_summary


def process_all_pdfs_to_chunks(knowledge_base_dir="knowledge_base", chunks_dir="chunks"):
    """
    Extract each PDF independently and save 15 individual JSON chunk files into chunks_dir.
    """
    os.makedirs(chunks_dir, exist_ok=True)

    extraction_result = extract_all_pdfs(knowledge_base_dir)
    token_encoder = tiktoken.get_encoding(TOKEN_ENCODING_NAME)
    text_splitter = create_text_splitter()

    summaries = []
    for extracted_doc in extraction_result["documents"]:
        output_payload, stats_summary = chunk_single_document(
            extracted_doc, token_encoder, text_splitter
        )

        output_path = os.path.join(chunks_dir, stats_summary["output_filename"])
        try:
            with open(output_path, "w", encoding="utf-8") as json_file:
                json.dump(output_payload, json_file, indent=2, ensure_ascii=False)
        except Exception as error:
            stats_summary["status"] = "error"
            stats_summary["warnings"].append(f"Failed to write JSON file: {str(error)}")

        summaries.append(stats_summary)

    return {
        "knowledge_base_dir": knowledge_base_dir,
        "chunks_dir": chunks_dir,
        "summaries": summaries,
        "missing_departments": extraction_result["missing_departments"],
        "unrecognized_files": extraction_result["unrecognized_files"],
    }


def print_chunking_summary(report):
    """Display the complete per-PDF chunking report for user verification."""
    print("\n=== INDIVIDUAL PDF CHUNKING SUMMARY ===")
    print(f"Input PDF Folder   : {report['knowledge_base_dir']}")
    print(f"Output Chunks Dir  : {report['chunks_dir']}")
    print(f"JSON Files Created : {len(report['summaries'])} / 15")

    if report["missing_departments"]:
        print("Missing Departments: " + ", ".join(report["missing_departments"]))
    if report["unrecognized_files"]:
        print("Unrecognized PDFs  : " + ", ".join(report["unrecognized_files"]))

    print("\n" + "-" * 115)
    print(
        f"{'Department':<21} {'PDF Filename':<26} {'Pages':<6} {'Chunks':<7} "
        f"{'Tokens(min/avg/max)':<21} {'Output JSON':<31} {'Status'}"
    )
    print("-" * 115)

    total_pages = 0
    total_chunks = 0

    for item in report["summaries"]:
        total_pages += item["total_pages"]
        total_chunks += item["total_chunks"]
        token_range = f"{item['min_tokens']}/{item['avg_tokens']}/{item['max_tokens']}"

        print(
            f"{item['department']:<21} "
            f"{item['source_filename']:<26} "
            f"{item['total_pages']:<6} "
            f"{item['total_chunks']:<7} "
            f"{token_range:<21} "
            f"{item['output_filename']:<31} "
            f"{item['status']}"
        )
        if item["warnings"]:
            for warning in item["warnings"]:
                print(f"   [WARNING] {warning}")

    print("-" * 115)
    print(f"TOTAL: {total_pages} pages -> {total_chunks} chunks across {len(report['summaries'])} individual JSON files.")
    print("\nPlease inspect the generated JSON files inside 'chunks/' before proceeding to Phase 3 (Embeddings & Pinecone).")


def main():
    parser = argparse.ArgumentParser(
        description="Chunk all 15 healthcare department PDFs independently into individual JSON files."
    )
    parser.add_argument(
        "--input-dir",
        default="knowledge_base",
        help="Path to folder containing the 15 healthcare PDFs (default: knowledge_base)",
    )
    parser.add_argument(
        "--output-dir",
        default="chunks",
        help="Path to folder where the 15 JSON chunk files will be saved (default: chunks)",
    )
    args = parser.parse_args()

    if not os.path.isdir(args.input_dir):
        print(f"[ERROR] Input directory '{args.input_dir}' does not exist.")
        sys.exit(1)

    report = process_all_pdfs_to_chunks(
        knowledge_base_dir=args.input_dir,
        chunks_dir=args.output_dir,
    )
    print_chunking_summary(report)


if __name__ == "__main__":
    main()
