"""
Standalone PDF Text and Table Extractor for the 15 Healthcare Department PDFs.

Responsibility:
- Automatically discover the 15 department PDFs inside the knowledge_base/ folder.
- Extract text page-by-page using PyMuPDF (pymupdf).
- Detect multi-column medical tables using PyMuPDF find_tables() and convert them
  to clean Markdown tables in their original reading position.
- Strip repeated page footers, fix line-wrap hyphens, and normalize whitespace
  while preserving medical headings, bullet sections, cross-links, and page numbers.
"""

import argparse
import os
import re
import sys
import pymupdf


# Official 15 finalized healthcare departments and their canonical filenames.
# Aliases allow matching both finalized names (e.g., cardiology.pdf) and
# uploaded/hash-suffixed filenames (e.g., Cardiology_9f8f8e4e.pdf).
FINALIZED_DEPARTMENTS = [
    {
        "file_key": "general_physician",
        "department": "General Physician",
        "department_code": "GP",
        "aliases": ["general_physician", "general physician"],
    },
    {
        "file_key": "ent",
        "department": "ENT",
        "department_code": "ENT",
        "aliases": ["ent", "ent__otolaryngology", "ent (otolaryngology)"],
    },
    {
        "file_key": "ophthalmology",
        "department": "Ophthalmology",
        "department_code": "OPH",
        "aliases": ["ophthalmology"],
    },
    {
        "file_key": "dermatology",
        "department": "Dermatology",
        "department_code": "DERM",
        "aliases": ["dermatology"],
    },
    {
        "file_key": "cardiology",
        "department": "Cardiology",
        "department_code": "CARD",
        "aliases": ["cardiology"],
    },
    {
        "file_key": "neurology",
        "department": "Neurology",
        "department_code": "NEURO",
        "aliases": ["neurology"],
    },
    {
        "file_key": "orthopedics",
        "department": "Orthopedics",
        "department_code": "ORTHO",
        "aliases": ["orthopedics"],
    },
    {
        "file_key": "gastroenterology",
        "department": "Gastroenterology",
        "department_code": "GASTRO",
        "aliases": ["gastroenterology"],
    },
    {
        "file_key": "pulmonology",
        "department": "Pulmonology",
        "department_code": "PULM",
        "aliases": ["pulmonology"],
    },
    {
        "file_key": "dentistry",
        "department": "Dentistry",
        "department_code": "DENT",
        "aliases": ["dentistry", "dentistry___oral_medicine", "dentistry & oral medicine"],
    },
    {
        "file_key": "endocrinology",
        "department": "Endocrinology",
        "department_code": "ENDO",
        "aliases": ["endocrinology", "endocrinology___metabolism", "endocrinology & metabolism"],
    },
    {
        "file_key": "gynecology",
        "department": "Gynecology",
        "department_code": "GYN",
        "aliases": ["gynecology", "gynecology___women_s_reproductive_healthcare", "gynecology & women's reproductive healthcare"],
    },
    {
        "file_key": "pediatrics",
        "department": "Pediatrics",
        "department_code": "PED",
        "aliases": ["pediatrics", "pediatrics___child_healthcare", "pediatrics & child healthcare"],
    },
    {
        "file_key": "nephrology",
        "department": "Nephrology",
        "department_code": "NEPH",
        "aliases": ["nephrology", "nephrology___renal_medicine", "nephrology & renal medicine"],
    },
    {
        "file_key": "emergency_medicine",
        "department": "Emergency Medicine",
        "department_code": "EM",
        "aliases": ["emergency_medicine", "emergency_medicine___acute_triage", "emergency medicine & acute triage", "emergency medicine"],
    },
]


def identify_department_from_filename(filename):
    """Match a PDF filename to one of the 15 finalized healthcare departments."""
    base_name = os.path.splitext(filename)[0].strip().lower()

    # Strip an optional trailing 8-character hex hash (e.g., Cardiology_9f8f8e4e -> cardiology)
    base_without_hash = re.sub(r"_[0-9a-f]{8}$", "", base_name)
    normalized_name = base_without_hash.replace("-", " ").strip()

    for dept in FINALIZED_DEPARTMENTS:
        for alias in dept["aliases"]:
            if normalized_name == alias or normalized_name.startswith(alias + "_") or normalized_name.startswith(alias + " "):
                return dept

    return None


def is_footer_line(line):
    """Detect repeated page footer lines such as 'Cardiology — Clinical Reference (Module 05) Page 1 of 18'."""
    stripped = line.strip()
    if not stripped:
        return False

    if re.search(r"Clinical Reference\s*\(Module\s*\d+\)", stripped, re.IGNORECASE):
        return True

    if re.match(r"^Page\s+\d+\s+of\s+\d+$", stripped, re.IGNORECASE):
        return True

    return False


def clean_cell_text(value):
    """Clean text inside a single PDF table cell so Markdown table rows stay intact."""
    if value is None:
        return ""

    text = str(value)
    text = text.replace("\u00a0", " ")
    text = text.replace("\u00ad", "-")
    text = text.replace("\ufffd", "-")
    text = text.replace("\r\n", "\n").replace("\r", "\n")

    lines = [part.strip() for part in text.split("\n") if part.strip()]
    joined = ""
    for part in lines:
        if not joined:
            joined = part
        elif joined.endswith("-") and part[0].isalnum():
            joined = joined + part
        else:
            joined = joined + " " + part

    joined = re.sub(r"\s+", " ", joined).strip()
    joined = joined.replace("|", "\\|")
    return joined


def format_table_as_markdown(rows):
    """Convert extracted PyMuPDF table rows into a clean Markdown table string."""
    if not rows:
        return ""

    cleaned_rows = []
    max_columns = 0

    for row in rows:
        cleaned_cells = [clean_cell_text(cell) for cell in row]
        # Skip rows where every cell is empty
        if any(cell != "" for cell in cleaned_cells):
            cleaned_rows.append(cleaned_cells)
            if len(cleaned_cells) > max_columns:
                max_columns = len(cleaned_cells)

    if len(cleaned_rows) < 2 or max_columns < 2:
        return ""

    # Pad any shorter rows so column counts stay consistent
    for row in cleaned_rows:
        while len(row) < max_columns:
            row.append("")

    header_row = cleaned_rows[0]
    separator_row = ["---"] * max_columns
    data_rows = cleaned_rows[1:]

    markdown_lines = []
    markdown_lines.append("| " + " | ".join(header_row) + " |")
    markdown_lines.append("| " + " | ".join(separator_row) + " |")
    for data_row in data_rows:
        markdown_lines.append("| " + " | ".join(data_row) + " |")

    return "\n".join(markdown_lines)


def is_point_inside_bbox(x, y, bbox, margin=2.0):
    """Return True if point (x, y) lies inside bounding box (x0, y0, x1, y1)."""
    x0, y0, x1, y1 = bbox
    return (x0 - margin) <= x <= (x1 + margin) and (y0 - margin) <= y <= (y1 + margin)


def should_start_new_line(line):
    """Check whether a line inside a text block should remain on its own line."""
    stripped = line.strip()
    if not stripped:
        return False

    if stripped.startswith(("•", "- ", "* ")):
        return True
    if re.match(r"^Section\s+\d+\b", stripped):
        return True
    if re.match(r"^\d+\.\d+\s+", stripped):
        return True
    if re.match(r"^\d+\.\s+", stripped):
        return True

    return False


def clean_block_text(raw_text):
    """Clean a non-table PyMuPDF text block while preserving headings and compound hyphens."""
    text = raw_text.replace("\u00a0", " ")
    text = text.replace("\u00ad", "-")
    text = text.replace("\ufffd", "-")
    text = text.replace("\r\n", "\n").replace("\r", "\n")

    raw_lines = text.split("\n")
    kept_lines = []
    for line in raw_lines:
        stripped = re.sub(r"[ \t]+", " ", line).strip()
        if not stripped:
            continue
        if is_footer_line(stripped):
            continue
        kept_lines.append(stripped)

    if not kept_lines:
        return ""

    output_lines = []
    current_paragraph = kept_lines[0]

    for next_line in kept_lines[1:]:
        if should_start_new_line(next_line):
            output_lines.append(current_paragraph)
            current_paragraph = next_line
        elif current_paragraph.endswith("-") and next_line[0].isalnum():
            # Keep compound hyphens intact without introducing spaces (e.g., Red-\nFlag -> Red-Flag)
            current_paragraph = current_paragraph + next_line
        else:
            current_paragraph = current_paragraph + " " + next_line

    output_lines.append(current_paragraph)
    return "\n".join(output_lines).strip()


def extract_page_content(page, page_number):
    """
    Extract both structured tables and prose text from a single PDF page
    in top-to-bottom visual reading order.
    """
    page_elements = []
    table_bounding_boxes = []
    tables_count = 0

    # Step 1: Find multi-column tables on the page (PyMuPDF >= 1.23.0)
    if hasattr(page, "find_tables"):
        table_finder = page.find_tables()
        if table_finder and table_finder.tables:
            for table in table_finder.tables:
                # Ignore 1x1 bordered callout boxes (such as Red Flags boxes) so they remain normal text
                if table.row_count >= 2 and table.col_count >= 2:
                    rows = table.extract()
                    markdown_table = format_table_as_markdown(rows)
                    if markdown_table:
                        bbox = table.bbox
                        table_bounding_boxes.append(bbox)
                        y0 = bbox[1]
                        page_elements.append((y0, 0, markdown_table))
                        tables_count += 1

    # Step 2: Extract text blocks outside detected multi-column tables
    blocks = page.get_text("blocks")
    for block in blocks:
        x0, y0, x1, y1, raw_text, block_no, block_type = block
        # block_type == 0 means text block (1 means image block)
        if block_type != 0:
            continue

        center_x = (x0 + x1) / 2.0
        center_y = (y0 + y1) / 2.0

        inside_table = False
        for table_bbox in table_bounding_boxes:
            if is_point_inside_bbox(center_x, center_y, table_bbox):
                inside_table = True
                break

        if inside_table:
            continue

        cleaned_block = clean_block_text(raw_text)
        if cleaned_block:
            page_elements.append((y0, 1, cleaned_block))

    # Step 3: Sort top-to-bottom by vertical position y0
    page_elements.sort()

    ordered_parts = [item[2] for item in page_elements]
    full_page_text = "\n\n".join(ordered_parts).strip()

    return {
        "page_number": page_number,
        "text": full_page_text,
        "tables_count": tables_count,
        "char_count": len(full_page_text),
    }


def extract_single_pdf(pdf_path, dept_info):
    """Extract all pages from a single healthcare department PDF."""
    warnings = []
    pages_data = []

    if not os.path.exists(pdf_path):
        return {
            "department": dept_info["department"],
            "department_code": dept_info["department_code"],
            "file_key": dept_info["file_key"],
            "source_filename": os.path.basename(pdf_path),
            "total_pages": 0,
            "total_tables": 0,
            "total_chars": 0,
            "pages": [],
            "warnings": [f"File not found: {pdf_path}"],
            "status": "error",
        }

    doc = None
    try:
        doc = pymupdf.open(pdf_path)
        total_pages = len(doc)
        total_tables = 0
        total_chars = 0

        if total_pages == 0:
            warnings.append("PDF has 0 pages.")

        for index in range(total_pages):
            page_number = index + 1
            page = doc[index]
            page_result = extract_page_content(page, page_number)

            if not page_result["text"]:
                warnings.append(f"Page {page_number} produced no extractable text.")

            total_tables += page_result["tables_count"]
            total_chars += page_result["char_count"]
            pages_data.append(page_result)

        status = "success" if total_chars > 0 else "warning"

        return {
            "department": dept_info["department"],
            "department_code": dept_info["department_code"],
            "file_key": dept_info["file_key"],
            "source_filename": os.path.basename(pdf_path),
            "total_pages": total_pages,
            "total_tables": total_tables,
            "total_chars": total_chars,
            "pages": pages_data,
            "warnings": warnings,
            "status": status,
        }

    except Exception as error:
        return {
            "department": dept_info["department"],
            "department_code": dept_info["department_code"],
            "file_key": dept_info["file_key"],
            "source_filename": os.path.basename(pdf_path),
            "total_pages": 0,
            "total_tables": 0,
            "total_chars": 0,
            "pages": [],
            "warnings": [f"Extraction failed: {str(error)}"],
            "status": "error",
        }
    finally:
        if doc is not None:
            doc.close()


def discover_department_pdfs(knowledge_base_dir):
    """
    Scan knowledge_base_dir and match PDF files to the 15 finalized departments.
    Returns (matched_pdfs, missing_departments, unrecognized_files).
    """
    if not os.path.isdir(knowledge_base_dir):
        return [], [dept["department"] for dept in FINALIZED_DEPARTMENTS], []

    all_entries = sorted(os.listdir(knowledge_base_dir))
    pdf_files = [name for name in all_entries if name.lower().endswith(".pdf")]

    matched_by_key = {}
    unrecognized_files = []

    for filename in pdf_files:
        dept_info = identify_department_from_filename(filename)
        if dept_info is None:
            unrecognized_files.append(filename)
        else:
            file_key = dept_info["file_key"]
            if file_key not in matched_by_key:
                matched_by_key[file_key] = {
                    "dept_info": dept_info,
                    "pdf_path": os.path.join(knowledge_base_dir, filename),
                }

    ordered_matches = []
    missing_departments = []

    for dept in FINALIZED_DEPARTMENTS:
        key = dept["file_key"]
        if key in matched_by_key:
            ordered_matches.append(matched_by_key[key])
        else:
            missing_departments.append(dept["department"])

    return ordered_matches, missing_departments, unrecognized_files


def extract_all_pdfs(knowledge_base_dir="knowledge_base"):
    """Discover and extract all department PDFs independently."""
    matched_pdfs, missing_departments, unrecognized_files = discover_department_pdfs(
        knowledge_base_dir
    )

    extracted_documents = []
    for item in matched_pdfs:
        result = extract_single_pdf(item["pdf_path"], item["dept_info"])
        extracted_documents.append(result)

    return {
        "knowledge_base_dir": knowledge_base_dir,
        "documents": extracted_documents,
        "missing_departments": missing_departments,
        "unrecognized_files": unrecognized_files,
    }


def print_extraction_summary(summary_data, preview_dept=None):
    """Display a clear extraction summary and optional single-department page preview."""
    print("\n=== PDF EXTRACTION SUMMARY ===")
    print(f"Knowledge Base Folder : {summary_data['knowledge_base_dir']}")
    print(f"PDFs Found & Extracted: {len(summary_data['documents'])} / {len(FINALIZED_DEPARTMENTS)}")

    if summary_data["missing_departments"]:
        print("Missing Departments   : " + ", ".join(summary_data["missing_departments"]))
    if summary_data["unrecognized_files"]:
        print("Unrecognized PDFs     : " + ", ".join(summary_data["unrecognized_files"]))

    print("\n" + "-" * 95)
    print(f"{'Department':<22} {'PDF Filename':<32} {'Pages':<7} {'Tables':<8} {'Chars':<9} {'Status'}")
    print("-" * 95)

    for doc in summary_data["documents"]:
        print(
            f"{doc['department']:<22} "
            f"{doc['source_filename']:<32} "
            f"{doc['total_pages']:<7} "
            f"{doc['total_tables']:<8} "
            f"{doc['total_chars']:<9} "
            f"{doc['status']}"
        )
        if doc["warnings"]:
            for warning in doc["warnings"]:
                print(f"   [WARNING] {warning}")

    print("-" * 95)

    if preview_dept and preview_dept.lower() != "none":
        target = preview_dept.strip().lower()
        found = None

        if target == "auto" and summary_data["documents"]:
            # Prefer cardiology as default sample if present, otherwise first extracted PDF
            for doc in summary_data["documents"]:
                if doc["file_key"] == "cardiology":
                    found = doc
                    break
            if found is None:
                found = summary_data["documents"][0]
        else:
            target_no_ext = os.path.splitext(target)[0]
            for doc in summary_data["documents"]:
                if (
                    doc["file_key"] == target
                    or doc["file_key"] == target_no_ext
                    or doc["department"].lower() == target
                    or doc["source_filename"].lower() == target
                ):
                    found = doc
                    break

        if found and found["pages"]:
            print(f"\n=== SAMPLE PREVIEW: {found['department']} (Page 1 & Page 2) ===")
            for page in found["pages"][:2]:
                print(f"\n--- Page {page['page_number']} (Tables: {page['tables_count']}) ---")
                print(page["text"][:1500])
        elif not summary_data["documents"]:
            print(
                f"\n[INFO] No PDFs were found in '{summary_data['knowledge_base_dir']}', so no page preview can be shown."
            )
        else:
            print(f"\n[INFO] Could not preview department '{preview_dept}'.")


def main():
    parser = argparse.ArgumentParser(
        description="Extract text and Markdown tables from all 15 healthcare department PDFs."
    )
    parser.add_argument(
        "--input-dir",
        default="knowledge_base",
        help="Path to folder containing the 15 healthcare PDFs (default: knowledge_base)",
    )
    parser.add_argument(
        "--preview",
        default="auto",
        help="Department key/name/filename to preview, 'auto', or 'none' (default: auto)",
    )
    args = parser.parse_args()

    if not os.path.isdir(args.input_dir):
        print(f"[ERROR] Input directory '{args.input_dir}' does not exist.")
        sys.exit(1)

    summary_data = extract_all_pdfs(args.input_dir)
    print_extraction_summary(summary_data, preview_dept=args.preview)


if __name__ == "__main__":
    main()
