"""
Printed Medical & Laboratory Report Understanding Module (Phase 13).

Supports:
- Digital PDFs and printed lab report images (.pdf, .png, .jpg, .jpeg, max 10 MB).
- Multi-test health checkup packages AND single blood test reports (CBC, Blood Sugar,
  HbA1c, Thyroid, KFT, LFT, Lipid Profile, Electrolytes, Vitamins, Urine, Written Imaging).
- Patient name extraction for personalized greetings ("Hi <Patient Name>,") and
  package-wide vs single-test plain-language precautions.

Strictly Excluded:
- Handwritten prescription recognition.
- Independent medical diagnosis from raw X-ray/MRI/CT scan images.
- Guessing unclear test numbers, units, or reference ranges.
"""

import io
import os
import re
import pymupdf
from PIL import Image
import pytesseract
from google.genai import types

from backend.config import create_gemini_client, generate_text_with_fallback
from backend.knowledge_integration.integrator import identify_candidate_departments
from backend.recommendation.doctor_mapper import recommend_doctors
from backend.retrieval.retriever import retrieve_healthcare_evidence
from backend.safety.emergency_engine import validate_response_safety


MAX_REPORT_BYTES = 10 * 1024 * 1024  # 10 MB
ALLOWED_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg"}

REPORT_TYPE_KEYWORDS = [
    ("Complete Blood Count (CBC)", ["hemoglobin", "haemoglobin", "wbc", "rbc", "platelet", "hematocrit", "mcv", "leukocyte"]),
    ("Blood Sugar / HbA1c", ["hba1c", "a1c", "fasting glucose", "fasting blood sugar", "postprandial", "random blood sugar", "blood glucose"]),
    ("Thyroid Profile", ["tsh", "free t4", "free t3", "total t4", "total t3", "thyroid"]),
    ("Kidney Function Test (KFT)", ["creatinine", "egfr", "blood urea", "bun", "uric acid"]),
    ("Liver Function Test (LFT)", ["sgpt", "alt", "sgot", "ast", "bilirubin", "alkaline phosphatase", "albumin", "globulin"]),
    ("Lipid Profile", ["ldl", "hdl", "triglycerides", "total cholesterol", "vldl", "cholesterol"]),
    ("Electrolyte Panel", ["sodium", "potassium", "chloride", "bicarbonate", "calcium"]),
    ("Vitamin Panel", ["vitamin d", "vitamin b12", "ferritin", "folate", "iron"]),
    ("Urine Examination", ["urine", "leukocyte esterase", "nitrite", "proteinuria", "pus cells"]),
    ("Written Radiology / Imaging Findings", ["impression:", "findings:", "x-ray", "mri ", "ct scan", "ultrasound", "sonography"]),
]

PACKAGE_CUE_KEYWORDS = (
    "package",
    "master health",
    "full body",
    "wellness",
    "comprehensive",
    "executive health",
    "preventive health",
    "health check",
    "checkup",
    "profile",
)

# Built-in adult fallback reference ranges used ONLY when report omits a printed range
DEFAULT_ADULT_RANGES = {
    "hemoglobin": (12.0, 17.5, "g/dL"),
    "haemoglobin": (12.0, 17.5, "g/dL"),
    "wbc": (4000.0, 11000.0, "/µL"),
    "total leukocyte": (4000.0, 11000.0, "/µL"),
    "rbc": (4.0, 5.9, "million/µL"),
    "platelets": (150000.0, 450000.0, "/µL"),
    "platelet count": (150000.0, 450000.0, "/µL"),
    "mcv": (80.0, 100.0, "fL"),
    "mch": (27.0, 33.0, "pg"),
    "mchc": (32.0, 36.0, "g/dL"),
    "hba1c": (4.0, 5.6, "%"),
    "fasting blood glucose": (70.0, 99.0, "mg/dL"),
    "fasting blood sugar": (70.0, 99.0, "mg/dL"),
    "fasting glucose": (70.0, 99.0, "mg/dL"),
    "random blood sugar": (70.0, 140.0, "mg/dL"),
    "postprandial": (70.0, 140.0, "mg/dL"),
    "tsh": (0.4, 4.0, "mIU/L"),
    "free t4": (0.8, 1.8, "ng/dL"),
    "free t3": (2.3, 4.2, "pg/mL"),
    "serum creatinine": (0.6, 1.3, "mg/dL"),
    "creatinine": (0.6, 1.3, "mg/dL"),
    "blood urea": (7.0, 20.0, "mg/dL"),
    "uric acid": (3.5, 7.2, "mg/dL"),
    "total cholesterol": (0.0, 200.0, "mg/dL"),
    "ldl cholesterol": (0.0, 100.0, "mg/dL"),
    "ldl": (0.0, 100.0, "mg/dL"),
    "hdl cholesterol": (40.0, 90.0, "mg/dL"),
    "hdl": (40.0, 90.0, "mg/dL"),
    "vldl": (5.0, 30.0, "mg/dL"),
    "triglycerides": (0.0, 150.0, "mg/dL"),
    "sgpt": (7.0, 56.0, "U/L"),
    "alt": (7.0, 56.0, "U/L"),
    "sgot": (8.0, 45.0, "U/L"),
    "ast": (8.0, 45.0, "U/L"),
    "total bilirubin": (0.1, 1.2, "mg/dL"),
    "albumin": (3.5, 5.0, "g/dL"),
    "calcium": (8.5, 10.5, "mg/dL"),
    "vitamin d": (30.0, 100.0, "ng/mL"),
    "vitamin b12": (200.0, 900.0, "pg/mL"),
    "potassium": (3.5, 5.1, "mEq/L"),
    "sodium": (135.0, 145.0, "mEq/L"),
}

# Known clinical parameter terms (helps accept valid lab rows & ignore address/admin lines)
KNOWN_LAB_TEST_KEYWORDS = tuple(DEFAULT_ADULT_RANGES.keys()) + (
    "hb",
    "hematocrit",
    "pcv",
    "rdw",
    "neutrophil",
    "lymphocyte",
    "monocyte",
    "eosinophil",
    "basophil",
    "esr",
    "glucose",
    "sugar",
    "t3",
    "t4",
    "urea",
    "bun",
    "egfr",
    "bilirubin",
    "alkaline phosphatase",
    "alp",
    "protein",
    "globulin",
    "cholesterol",
    "triglyceride",
    "chloride",
    "bicarbonate",
    "ferritin",
    "iron",
    "tibc",
    "folate",
    "crp",
    "d-dimer",
    "troponin",
    "psa",
    "insulin",
    "prolactin",
    "testosterone",
)

KNOWN_LAB_UNITS = {
    "g/dl", "mg/dl", "miu/l", "uiu/ml", "u/l", "iu/l", "%", "pg/ml", "ng/ml",
    "ng/dl", "meq/l", "mmol/l", "fl", "pg", "/ul", "/µl", "cells/cumm",
    "lakhs/cumm", "million/ul", "million/µl", "k/ul", "mm/hr", "g/l", "ug/dl",
}

NON_LAB_NOISE_TERMS = (
    # Cities, addresses & PIN metadata
    "hyderabad", "visakhapatnam", "vizag", "bengaluru", "bangalore", "chennai",
    "mumbai", "delhi", "kolkata", "pune", "secunderabad", "vijayawada", "guntur",
    "tirupati", "warangal", "nellore", "kakinada", "rajahmundry", "karnataka",
    "telangana", "andhra", "tamil nadu", "maharashtra", "pin", "pincode",
    "road", "street", "lane", "colony", "nagar", "vada", "mandal", "village",
    "district", "state", "india", "plot", "flat", "floor", "door", "house",
    "block", "sector", "near", "opp", "address", "landmark", "highway",
    # Demographics, hospital & report metadata
    "male", "female", "adult", "child", "pediatric", "age", "sex", "gender",
    "years", "yrs", "dob", "patient", "doctor", "dr.", "referred", "hospital",
    "clinic", "diagnostic", "diagnostics", "laboratory", "sample", "specimen",
    "collected", "received", "reported", "printed", "verified", "approved",
    "page", "date", "time", "phone", "mobile", "email", "fax", "uhid", "mrn",
    "reg", "visit", "barcode", "bill", "invoice", "receipt", "branch", "client",
    "accession", "sid", "pid", "ref no", "ref. no", "order id",
    # Threshold legends & interpretive headers
    "below", "above", "less than", "more than", "greater than", "up to", "upto",
    "desirable", "borderline", "optimal", "prediabetes", "pre-diabetes",
    "diabetic", "reference", "range", "method", "comment", "note", "remarks",
    "interpretation", "biological ref", "non-diabetic", "target",
)


def validate_uploaded_report(filename, file_bytes):
    """Validate file extension and size before processing."""
    ext = os.path.splitext(filename or "")[1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        return False, f"Unsupported file type '{ext}'. Please upload a digital PDF or printed PNG/JPG report."
    if not file_bytes:
        return False, "Uploaded file is empty."
    if len(file_bytes) > MAX_REPORT_BYTES:
        return False, "File exceeds the 10 MB upload limit."
    return True, ""


def extract_text_from_report_bytes(filename, file_bytes):
    """Extract text from a digital PDF via PyMuPDF or a printed image via Tesseract OCR."""
    ext = os.path.splitext(filename or "")[1].lower()

    if ext == ".pdf":
        doc = None
        try:
            doc = pymupdf.open(stream=file_bytes, filetype="pdf")
            pages_text = []
            for page in doc:
                text = page.get_text("text").strip()
                if text:
                    pages_text.append(text)

            joined = "\n".join(pages_text).strip()
            if joined:
                return joined, "digital_pdf", ""

            # Scanned PDF fallback: render pages to image and run printed-text OCR
            ocr_pages = []
            for page in doc:
                pix = page.get_pixmap(dpi=200)
                img = Image.open(io.BytesIO(pix.tobytes("png")))
                ocr_pages.append(pytesseract.image_to_string(img))
            return "\n".join(ocr_pages).strip(), "scanned_pdf_ocr", ""
        except Exception as err:
            return "", "error", f"Could not read PDF report: {str(err)}"
        finally:
            if doc is not None:
                doc.close()

    # Printed image (.png, .jpg, .jpeg)
    try:
        img = Image.open(io.BytesIO(file_bytes))
        text = pytesseract.image_to_string(img).strip()
        return text, "printed_image_ocr", ""
    except Exception as err:
        return "", "error", (
            f"Printed-text OCR could not run ({str(err)}). Ensure Tesseract OCR is installed for image reports, "
            "or upload a digital PDF report."
        )


def detect_unsupported_content(raw_text, filename=""):
    """
    Reject handwritten prescriptions or raw scan image uploads lacking written radiologist text.
    """
    lowered = f"{filename} {raw_text}".lower()
    if "rx" in lowered and ("sig:" in lowered or "disp:" in lowered) and not any(
        k in lowered for k in ("reference", "range", "impression", "findings", "laboratory")
    ):
        return (
            "Handwritten prescriptions cannot be safely interpreted because unclear handwriting risks "
            "incorrect medicine or dosage identification. Please verify medicines directly with your doctor or pharmacist."
        )

    if len((raw_text or "").strip()) < 20:
        return (
            "Little or no readable printed text was found. Note that we do not diagnose raw X-ray, MRI, or CT "
            "scan images directly—only printed laboratory reports or written diagnostic findings."
        )

    return ""


def _clean_patient_name(candidate):
    """Normalize extracted patient name and reject lab/doctor/header false positives."""
    cleaned = re.sub(r"^(?:mr\.?|mrs\.?|ms\.?|miss|smt\.?|shri|master|baby\s+of)\s+", "", candidate or "", flags=re.IGNORECASE)
    cleaned = re.split(r"\b(?:age|sex|gender|dob|yrs|years|date|ref|sample|id|uhid|mobile|phone)\b", cleaned, maxsplit=1, flags=re.IGNORECASE)[0]
    cleaned = re.sub(r"\([^)]*\)", "", cleaned)
    cleaned = re.sub(r"[^A-Za-z.\s]", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" .:-")
    if len(cleaned) < 2 or len(cleaned) > 45:
        return ""
    lowered = cleaned.lower()
    forbidden = ("laboratory", "diagnostics", "hospital", "medical", "report", "unknown", "none", "self", "dr.")
    if any(word in lowered for word in forbidden):
        return ""
    words = []
    for w in cleaned.split():
        if len(w) <= 3 and w.isupper():
            words.append(w)
        else:
            words.append(w.capitalize())
    return " ".join(words)


def extract_patient_name(raw_text, filename=""):
    """Extract the patient's name from printed report headers or standard report filenames."""
    header_slice = "\n".join((raw_text or "").splitlines()[:35])
    patterns = [
        r"(?:patient(?:'s)?\s*name|name\s*of\s*patient)\s*[:\-]\s*([^\n\r]{2,60})",
        r"^\s*name\s*[:\-]\s*([^\n\r]{2,55})",
        r"\b(?:mr\.?|mrs\.?|ms\.?|smt\.?)\s+([A-Za-z][A-Za-z\s.]{2,40})",
    ]
    for pattern in patterns:
        match = re.search(pattern, header_slice, flags=re.IGNORECASE | re.MULTILINE)
        if match:
            cleaned = _clean_patient_name(match.group(1))
            if cleaned:
                return cleaned

    # Fallback: filenames like 'Report_MADHAVI PNV(DOF179).pdf'
    stem = os.path.splitext(os.path.basename(filename or ""))[0]
    stem = re.sub(r"^(?:lab_)?report[_\-\s]*", "", stem, flags=re.IGNORECASE)
    cleaned_file = _clean_patient_name(stem)
    if cleaned_file and not any(k in cleaned_file.lower() for k in ("blood", "cbc", "thyroid", "lipid", "sample", "test")):
        return cleaned_file
    return ""


def detect_report_panels(raw_text):
    """Detect all medical/blood test panels present in the report."""
    lowered = (raw_text or "").lower()
    detected = []
    for label, keywords in REPORT_TYPE_KEYWORDS:
        if any(kw in lowered for kw in keywords):
            detected.append(label)
    return detected


def identify_report_type(raw_text):
    """Identify the medical report category (or package panels) from extracted keywords."""
    detected = detect_report_panels(raw_text)
    if not detected:
        return "General Laboratory / Clinical Report"
    if len(detected) > 3:
        return ", ".join(detected[:3]) + f" (+{len(detected) - 3} more)"
    return ", ".join(detected)


def detect_report_scope(raw_text, detected_panels, parsed_values):
    """Determine whether the uploaded document is a multi-test package or a single blood test."""
    lowered = (raw_text or "").lower()
    if len(detected_panels) >= 2 or len(parsed_values) >= 6:
        return "package"
    if any(cue in lowered for cue in PACKAGE_CUE_KEYWORDS) and len(parsed_values) >= 3:
        return "package"
    return "single"


def compare_value_against_range(numeric_value, ref_low, ref_high):
    """Deterministic Python numerical comparison (never delegated to an LLM)."""
    if numeric_value is None or ref_low is None or ref_high is None:
        return "uncertain"
    if numeric_value < ref_low:
        return "low"
    if numeric_value > ref_high:
        return "high"
    return "normal"


def _is_non_lab_noise_line(line_text, test_name):
    """Reject address lines, PIN codes, demographic headers, and threshold legend rows."""
    combined = f"{test_name} {line_text}".lower()
    if re.search(r"-\d{2,6}$", test_name.strip()):
        return True
    for term in NON_LAB_NOISE_TERMS:
        if re.search(rf"\b{re.escape(term)}\b", combined):
            return True
    return False


def _prepare_candidate_lines(raw_text):
    """Merge multi-line lab rows where a test name is immediately followed by its numeric result."""
    raw_lines = [line.strip() for line in (raw_text or "").split("\n") if line.strip()]
    merged = []
    idx = 0
    while idx < len(raw_lines):
        curr = raw_lines[idx]
        curr_lower = curr.lower()
        has_number = bool(re.search(r"\d", curr))
        looks_like_known_test = any(kw in curr_lower for kw in KNOWN_LAB_TEST_KEYWORDS)
        if not has_number and looks_like_known_test and idx + 1 < len(raw_lines):
            nxt = raw_lines[idx + 1]
            if re.match(r"^\d+(?:\.\d+)?\b", nxt):
                combined = f"{curr} {nxt}"
                if idx + 2 < len(raw_lines) and re.match(r"^\d+(?:\.\d+)?\s*[-–to]+\s*\d+(?:\.\d+)?", raw_lines[idx + 2]):
                    combined = f"{combined} ({raw_lines[idx + 2]})"
                    idx += 3
                else:
                    idx += 2
                merged.append(combined)
                continue
        merged.append(curr)
        idx += 1
    return merged


def parse_lab_values(raw_text):
    """
    Extract test name, numeric value, unit, and reference range using deterministic Regex,
    strictly filtering out addresses, PIN codes, demographic labels, and reference legends.
    """
    extracted = []
    seen_names = set()

    line_pattern = re.compile(
        r"^\s*([A-Za-z][A-Za-z0-9\s/\-\(\)]{1,45}?)\s*[:\t ]+\s*"
        r"(\d+(?:\.\d+)?)\s*"
        r"([a-zA-Z%/µμ]+(?:/[a-zA-Z0-9µμ]+)?)?\s*"
        r"(?:[\(\[\s]+(\d+(?:\.\d+)?)\s*[-–to]+\s*(\d+(?:\.\d+)?)[\)\]]?)?",
        re.IGNORECASE,
    )

    for stripped in _prepare_candidate_lines(raw_text):
        if not stripped or len(stripped) > 140:
            continue

        match = line_pattern.match(stripped)
        if not match:
            continue

        test_name = re.sub(r"\s+", " ", match.group(1)).strip(" :-")
        if len(test_name) < 2 or _is_non_lab_noise_line(stripped, test_name):
            continue

        try:
            value_num = float(match.group(2))
        except ValueError:
            continue

        unit = (match.group(3) or "").strip()
        ref_low = float(match.group(4)) if match.group(4) else None
        ref_high = float(match.group(5)) if match.group(5) else None
        range_source = "printed_report"

        lowered_name = test_name.lower()
        is_known_test = any(re.search(rf"\b{re.escape(k)}\b", lowered_name) for k in KNOWN_LAB_TEST_KEYWORDS)
        has_known_unit = unit.lower() in KNOWN_LAB_UNITS
        has_printed_range = ref_low is not None and ref_high is not None

        # Reject 5-6+ digit numbers (PIN codes, phone/order numbers) unless unit is a cell-count lab unit
        if value_num >= 10000 and not has_known_unit and not is_known_test:
            continue
        if not is_known_test and not has_known_unit and not has_printed_range:
            continue

        # If report omitted range, check adult reference table conservatively
        if not has_printed_range:
            for key, (d_low, d_high, d_unit) in DEFAULT_ADULT_RANGES.items():
                if re.search(rf"\b{re.escape(key)}\b", lowered_name):
                    ref_low, ref_high = d_low, d_high
                    if not unit:
                        unit = d_unit
                    range_source = "adult_reference_default"
                    break

        status = compare_value_against_range(value_num, ref_low, ref_high)
        norm_key = lowered_name
        if norm_key in seen_names:
            continue
        seen_names.add(norm_key)

        ref_text = f"{ref_low} - {ref_high}" if (ref_low is not None and ref_high is not None) else "Not printed"
        extracted.append(
            {
                "test_name": test_name,
                "value": value_num,
                "unit": unit or "-",
                "reference_low": ref_low,
                "reference_high": ref_high,
                "reference_range": ref_text,
                "range_source": range_source,
                "status": status,
                "needs_user_confirmation": (status == "uncertain" or range_source != "printed_report"),
            }
        )

    return extracted


def _build_report_fallback_explanation(patient_name, report_scope, report_type, detected_panels, values, abnormal, suggested_doctor):
    """Build a friendly, plain-language fallback interpretation with package/single precautions."""
    greeting = f"Hi {patient_name}," if patient_name else "Hi there,"

    if report_scope == "package":
        panel_text = ", ".join(detected_panels) if detected_panels else report_type
        intro = (
            f"{greeting}\n\n"
            f"I reviewed your **multi-test health checkup package** covering: **{panel_text}**."
        )
    else:
        intro = (
            f"{greeting}\n\n"
            f"I reviewed your **{report_type}** blood test report."
        )

    lines = [intro]
    if abnormal:
        abnormal_str = ", ".join([f"{v['test_name']} ({v['value']} {v['unit']}, {v['status']})" for v in abnormal[:6]])
        lines.append(f"**Findings to Discuss:** Values outside the expected range include: {abnormal_str}.")
    elif values:
        lines.append("**Findings:** The extracted test numbers fall within normal limits where ranges were identified.")
    else:
        lines.append("**Findings:** The report text was read cleanly, though structured table rows may need direct review on the printed PDF.")

    if report_scope == "package":
        lines.append(
            "**Precautions for Your Health Package:**\n"
            "- Keep all results together and share the full package with one doctor so patterns across blood count, sugar, thyroid, liver, or lipids are viewed together.\n"
            "- Stay well-hydrated, eat balanced home-cooked meals low in excess sugar, salt, and fried foods, and get regular light exercise.\n"
            "- Do not start or stop any medicines or supplements solely from a lab printout before discussing with your doctor."
        )
    else:
        lines.append(
            f"**Precautions for Your {report_type}:**\n"
            "- Compare this single test alongside how you are feeling physically and any past reports.\n"
            "- Follow consistent meal, sleep, and hydration habits, and avoid changing any prescribed medicine on your own.\n"
            "- Ask your doctor whether any repeat or follow-up check is needed."
        )

    lines.append(f"**Doctor to Consult:** Please review this report with a **{suggested_doctor}**.")
    lines.append(
        "**Emergency Warning:** Call **112 / 108** immediately if you experience sudden chest pain, severe shortness of breath, fainting, confusion, or severe weakness."
    )
    return "\n\n".join(lines)


def _generate_report_explanation(patient_name, report_scope, report_type, detected_panels, values, abnormal, raw_text):
    """Generate a personalized, plain-English report explanation + precautions via Gemini & RAG."""
    abnormal_summary = ", ".join([f"{v['test_name']} {v['value']} {v['unit']} ({v['status']})" for v in abnormal[:6]])
    normal_summary = ", ".join([f"{v['test_name']} {v['value']} {v['unit']}" for v in values if v["status"] == "normal"][:6])

    rag_query = f"{report_type} {abnormal_summary or raw_text[:350]}"
    target_depts = identify_candidate_departments(rag_query)
    retrieval = retrieve_healthcare_evidence(rag_query, target_departments=target_depts)
    chunks = retrieval.get("chunks", [])
    citations = [
        {
            "department": c.get("department", ""),
            "source": c.get("source", ""),
            "page_range": c.get("page_range", "1"),
            "subsection": c.get("subsection", ""),
            "review_status": c.get("review_status", "pending_review"),
        }
        for c in chunks[:4]
    ]
    doctor_rec = recommend_doctors(target_depts or ["General Physician"], severity="routine", intent="report_understanding")
    suggested_doctor = doctor_rec.get("primary_doctor") or "General Physician"

    client = create_gemini_client()
    if client is None:
        return (
            _build_report_fallback_explanation(
                patient_name, report_scope, report_type, detected_panels, values, abnormal, suggested_doctor
            ),
            suggested_doctor,
            citations,
        )

    greeting_rule = (
        f'Start the very first line with: "Hi {patient_name},"'
        if patient_name
        else 'Start the very first line with: "Hi there,"'
    )
    scope_rule = (
        f"This is a MULTI-TEST HEALTH CHECKUP PACKAGE covering: {', '.join(detected_panels) or report_type}. "
        "Explicitly acknowledge that it is a full blood test package, summarize what is normal vs out-of-range in simple everyday language, "
        "and give practical, bulleted precautions covering the package as a whole (diet, hydration, follow-up checks, medication safety)."
        if report_scope == "package"
        else f"This is a SINGLE BLOOD TEST REPORT ({report_type}). "
        "Explain what the result means in simple everyday words and give focused, bulleted precautions specific to this test."
    )

    system_instruction = (
        "You are a warm, clear Health Assistant helping a patient understand their printed laboratory report.\n"
        "RULES:\n"
        f"1. {greeting_rule}\n"
        f"2. {scope_rule}\n"
        "3. Use ZERO medical jargon and explain everything in simple everyday bullet points.\n"
        "4. Never diagnose a disease definitively or prescribe medicines/doses.\n"
        f"5. End with a clear **Doctor to Consult** ({suggested_doctor}) and an **Emergency Warning** (call 112 / 108 for severe chest pain, breathing trouble, fainting, etc.)."
    )

    prompt = (
        f"Patient Name: {patient_name or 'Not printed'}\n"
        f"Report Scope: {report_scope}\n"
        f"Detected Panels: {', '.join(detected_panels) or report_type}\n"
        f"Out-of-Range Values: {abnormal_summary or 'None detected'}\n"
        f"Normal Values: {normal_summary or 'See excerpt'}\n\n"
        f"Printed Report Excerpt:\n{raw_text[:2200]}"
    )

    try:
        response = generate_text_with_fallback(
            client,
            prompt,
            config=types.GenerateContentConfig(
                system_instruction=system_instruction,
                temperature=0.3,
                max_output_tokens=2048,
            ),
        )
        explanation = validate_response_safety((response.text or "").strip(), is_emergency=False)
        if explanation:
            return explanation, suggested_doctor, citations
    except Exception as exc:
        print(f"[Report warning] Falling back to structured report summary: {exc}")

    return (
        _build_report_fallback_explanation(
            patient_name, report_scope, report_type, detected_panels, values, abnormal, suggested_doctor
        ),
        suggested_doctor,
        citations,
    )


def analyze_medical_report(filename, file_bytes, run_rag_fn=None):
    """
    Full report analysis pipeline:
    validate -> extract text -> verify supported type -> extract patient name & scope ->
    parse clean numeric lab values -> retrieve & generate personalized guidance.
    """
    valid, err_msg = validate_uploaded_report(filename, file_bytes)
    if not valid:
        return {"status": "rejected", "error": err_msg}

    raw_text, extraction_method, read_err = extract_text_from_report_bytes(filename, file_bytes)
    if read_err:
        return {"status": "error", "error": read_err}

    rejection_reason = detect_unsupported_content(raw_text, filename)
    if rejection_reason:
        return {"status": "rejected", "error": rejection_reason}

    patient_name = extract_patient_name(raw_text, filename=filename)
    detected_panels = detect_report_panels(raw_text)
    report_type = identify_report_type(raw_text)
    values = parse_lab_values(raw_text)
    report_scope = detect_report_scope(raw_text, detected_panels, values)

    abnormal = [v for v in values if v["status"] in ("low", "high")]
    uncertain = [v for v in values if v["status"] == "uncertain"]

    explanation, suggested_doctor, citations = _generate_report_explanation(
        patient_name=patient_name,
        report_scope=report_scope,
        report_type=report_type,
        detected_panels=detected_panels,
        values=values,
        abnormal=abnormal,
        raw_text=raw_text,
    )

    return {
        "status": "success",
        "filename": filename,
        "extraction_method": extraction_method,
        "patient_name": patient_name,
        "report_scope": report_scope,
        "detected_panels": detected_panels,
        "report_type": report_type,
        "extracted_values": values,
        "uncertain_count": len(uncertain),
        "explanation": explanation,
        "suggested_doctor": suggested_doctor,
        "citations": citations,
        "raw_excerpt": raw_text[:800],
    }
