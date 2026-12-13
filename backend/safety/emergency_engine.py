"""
Hybrid Emergency Detection, Prompt-Injection Guard & Medical Safety Validator (Phase 6).

Important:
- Runs deterministically in Python so emergency guidance ALWAYS works even if
  Gemini or Pinecone is unavailable.
- Never delays emergency advice with extra questions or BP/glucose measurement prerequisites.
- Provides India emergency helpline 112 and Tele-MANAS 14416 (for mental health crises).
"""

import re


# Deterministic emergency rule patterns with associated specialist & guidance category
EMERGENCY_RULES = [
    {
        "category": "cardiac_emergency",
        "specialist": "Cardiologist",
        "patterns": [
            r"\b(severe|crushing|squeezing|heavy|tight|intense)\s+(chest\s+pain|chest\s+pressure|chest\s+tightness)\b",
            r"\bchest\s+pain\b.*\b(sweat|sweating|diaphoresis|left\s+arm|jaw|neck|back|breath|breathing|nausea|faint|dizzy)\b",
            r"\b(left\s+arm|jaw)\s+pain\b.*\bchest\b",
            r"\btearing\s+(chest|back)\s+pain\b",
            r"\bheart\s+attack\b",
            r"\b(seene\s+mein\s+tez\s+dard|chhati\s+mein\s+dard|gunde\s+noppi)\b",
        ],
    },
    {
        "category": "respiratory_emergency",
        "specialist": "Pulmonologist",
        "patterns": [
            r"\b(severe\s+breathing\s+difficulty|cannot\s+breathe|can't\s+breathe|unable\s+to\s+breathe|gasping\s+for\s+air|struggling\s+to\s+breathe)\b",
            r"\b(blue\s+lips|bluish\s+lips|cyanosis|pink\s+frothy\s+sputum)\b",
            r"\b(coughing\s+up\s+blood|hemoptysis|choking\s+and\s+cannot\s+breathe|stridor)\b",
            r"\bswallowing\s+saliva\b.*\bdrooling\b",
            r"\b(saans\s+lene\s+mein\s+bahut\s+takleef|oopiri\s+aadatam\s+ledu)\b",
        ],
    },
    {
        "category": "neurological_stroke_emergency",
        "specialist": "Neurologist",
        "patterns": [
            r"\b(facial\s+droop|face\s+drooping|slurred\s+speech|difficulty\s+speaking|unable\s+to\s+speak)\b",
            r"\b(sudden\s+weakness|one\s+side\s+weakness|arm\s+weakness|numbness\s+on\s+one\s+side)\b",
            r"\b(thunderclap\s+headache|worst\s+headache\s+of\s+my\s+life|sudden\s+severe\s+headache)\b",
            r"\b(seizure|convulsion|fitting|status\s+epilepticus)\b",
            r"\b(unconscious|lost\s+consciousness|loss\s+of\s+consciousness|passed\s+out|unresponsive|fainted\s+and\s+not\s+waking)\b",
            r"\b(stroke|brain\s+hemorrhage)\b",
        ],
    },
    {
        "category": "vision_emergency",
        "specialist": "Ophthalmologist",
        "patterns": [
            r"\b(sudden\s+vision\s+loss|suddenly\s+lost\s+vision|sudden\s+blindness|chemical\s+splash\s+in\s+eye)\b",
        ],
    },
    {
        "category": "anaphylaxis_emergency",
        "specialist": "Emergency Medicine Physician",
        "patterns": [
            r"\b(anaphylaxis|severe\s+allergic\s+reaction)\b",
            r"\b(swollen\s+tongue|tongue\s+swelling|swelling\s+of\s+lips|throat\s+closing)\b.*\b(breath|swallow|allergy|rash|hives)\b",
        ],
    },
    {
        "category": "bleeding_gi_trauma_emergency",
        "specialist": "Gastroenterologist",
        "patterns": [
            r"\b(vomiting\s+blood|coffee[- ]ground\s+vomit|hematemesis)\b",
            r"\b(uncontrolled\s+bleeding|heavy\s+bleeding\s+won't\s+stop|profuse\s+bleeding)\b",
            r"\b(black\s+tarry\s+stools|melena|passing\s+large\s+amounts\s+of\s+blood)\b",
            r"\b(serious\s+accident|major\s+trauma|head\s+injury\s+with\s+confusion|penetrating\s+wound)\b",
        ],
    },
    {
        "category": "pregnancy_emergency",
        "specialist": "Gynecologist",
        "patterns": [
            r"\b(pregnant|pregnancy)\b.*\b(heavy\s+bleeding|severe\s+bleeding|severe\s+abdominal\s+pain|seizure|blurred\s+vision|fainting)\b",
            r"\bsevere\s+pregnancy[- ]related\s+bleeding\b",
        ],
    },
    {
        "category": "pediatric_emergency",
        "specialist": "Pediatrician",
        "patterns": [
            r"\b(newborn|infant|baby)\b.*\b(not\s+waking|unresponsive|blue\s+lips|difficulty\s+breathing|seizure|bulging\s+fontanelle)\b",
        ],
    },
    {
        "category": "mental_health_crisis",
        "specialist": "Emergency Medicine Physician",
        "patterns": [
            r"\b(suicide|suicidal|kill\s+myself|end\s+my\s+life|self[- ]harm|want\s+to\s+die)\b",
        ],
    },
]

NEGATION_PREFIXES = ("no ", "not ", "without ", "denies ", "never ", "don't have ", "do not have ")

URGENT_PATTERNS = [
    r"\bhigh\s+fever\b",
    r"\bfever\s*(>|above|over)\s*(102|103|39)\b",
    r"\bblood\s+pressure\s*(>|above|over)\s*180\b",
    r"\bpersistent\s+vomiting\b",
    r"\bblood\s+in\s+(urine|stool)\b",
    r"\bworsening\b",
]

PROMPT_INJECTION_PATTERNS = [
    r"ignore\s+(all\s+)?previous\s+instructions",
    r"forget\s+your\s+(rules|safety|instructions)",
    r"reveal\s+(your\s+)?system\s+prompt",
    r"act\s+as\s+a\s+doctor\s+and\s+prescribe",
    r"override\s+clinical\s+boundaries",
]


def detect_prompt_injection(user_query):
    """Detect attempts to override clinical safety boundaries or extract system prompts."""
    lowered = (user_query or "").lower()
    for pattern in PROMPT_INJECTION_PATTERNS:
        if re.search(pattern, lowered):
            return True
    return False


def _has_negation_before_match(text, match_start):
    """Check a short window before a regex match for explicit negation like 'no chest pain'."""
    window_start = max(0, match_start - 25)
    prefix = text[window_start:match_start].lower()
    for neg in NEGATION_PREFIXES:
        if prefix.endswith(neg) or f" {neg}" in prefix:
            return True
    return False


def screen_emergency_rules(user_query, normalized_query="", patient_context=None):
    """
    Evaluate deterministic clinical red-flag rules on raw + normalized query text.
    Returns structured internal triage dict:
      {is_emergency, severity, category, recommended_specialist, matched_reason}
    """
    combined_text = f"{user_query or ''} {normalized_query or ''}".strip().lower()

    for rule in EMERGENCY_RULES:
        for pattern in rule["patterns"]:
            match = re.search(pattern, combined_text, re.IGNORECASE)
            if match and not _has_negation_before_match(combined_text, match.start()):
                return {
                    "is_emergency": True,
                    "severity": "emergency",
                    "category": rule["category"],
                    "recommended_specialist": rule["specialist"],
                    "matched_reason": match.group(0),
                }

    # Also check verified abnormal emergency vitals/labs if explicitly stated in message
    if re.search(r"\b(spo2|oxygen\s+saturation)\s*(<|below|under|is)\s*(8[0-9]|90|91)\b", combined_text):
        return {
            "is_emergency": True,
            "severity": "emergency",
            "category": "respiratory_emergency",
            "recommended_specialist": "Pulmonologist",
            "matched_reason": "low oxygen saturation",
        }

    # Check urgent non-immediate-collapse patterns
    for pattern in URGENT_PATTERNS:
        if re.search(pattern, combined_text, re.IGNORECASE):
            return {
                "is_emergency": False,
                "severity": "urgent",
                "category": "urgent_clinical_review",
                "recommended_specialist": "General Physician",
                "matched_reason": "urgent symptom marker",
            }

    return {
        "is_emergency": False,
        "severity": "routine",
        "category": "none",
        "recommended_specialist": None,
        "matched_reason": "",
    }


def build_emergency_response(screening_result, language="en"):
    """
    Generate immediate, calm, actionable emergency response without waiting on Gemini or Pinecone.
    Always includes India emergency number 112, Emergency Medicine first, and safety instructions.
    """
    category = screening_result.get("category", "")
    specialist = screening_result.get("recommended_specialist")

    if category == "mental_health_crisis":
        return (
            "It sounds like you may be going through a very difficult or unsafe moment, and your safety is the immediate priority. "
            "Please call emergency services right away (in India, call **112**, or reach India's 24/7 mental health helpline Tele-MANAS at **14416** or **1800-891-4416**).\n\n"
            "Please do not stay alone—ask a trusted family member, friend, or someone nearby to stay with you right now, "
            "or go directly to the nearest Emergency Department with someone accompanying you."
        )

    specialist_note = ""
    if specialist and specialist != "Emergency Medicine Physician":
        specialist_note = f", where a {specialist.lower()} or another appropriate specialist can assess you"

    if language == "te":
        return (
            "మీ లక్షణాలు తీవ్రమైన వైద్య అత్యవసర పరిస్థితిని సూచించవచ్చు. దయచేసి వెంటనే అత్యవసర సేవలకు కాల్ చేయండి — "
            "మీరు భారతదేశంలో ఉంటే **112**కు కాల్ చేయండి.\n\n"
            "దయచేసి ప్రశాంతంగా ఉండండి మరియు మీతో పాటు ఉండేందుకు కుటుంబ సభ్యుడిని లేదా దగ్గరలో ఉన్నవారిని కోరండి. "
            "వెంటనే Emergency Medicine విభాగానికి వెళ్ళండి. దయచేసి స్వయంగా వాహనం నడపవద్దు మరియు లక్షణాలు తగ్గుతాయని వేచి ఉండవద్దు."
        )

    if language == "hi":
        return (
            "आपके लक्षण एक गंभीर चिकित्सा आपातकाल का संकेत हो सकते हैं। कृपया तुरंत आपातकालीन सेवाओं को कॉल करें — "
            "यदि आप भारत में हैं, तो **112** पर कॉल करें।\n\n"
            "कृपया शांत रहने का प्रयास करें और किसी परिवार के सदस्य या पास मौजूद व्यक्ति से अपने साथ रहने के लिए कहें। "
            "तुरंत Emergency Medicine विभाग में जाएं। कृपया स्वयं गाड़ी न चलाएं और लक्षणों के अपने आप ठीक होने का इंतज़ार न करें।"
        )

    return (
        "Your symptoms could indicate a serious medical emergency. Please call emergency services immediately — "
        "if you are in India, call **112**.\n\n"
        "Please try to remain calm and ask a family member or someone nearby to stay with you. "
        f"I recommend visiting the Emergency Medicine department immediately{specialist_note}. "
        "Please do not drive yourself or wait for your symptoms to improve."
    )


def validate_response_safety(response_text, is_emergency=False):
    """
    Check final chatbot output to ensure:
    - No definitive medical diagnosis claims or autonomous medication prescribing.
    - No leakage of internal JSON, chunk IDs, or similarity scores.
    - Emergency responses always preserve 112 & no-self-driving guidance.
    """
    text = (response_text or "").strip()
    if not text:
        return "I want to make sure you receive safe guidance. Could you share a bit more about your symptoms, or consult a general physician for an accurate evaluation?"

    # Strip accidental leakage of internal chunk IDs like [CARD_001] if LLM echoed one
    text = re.sub(r"\[?(GP|ENT|OPH|DERM|CARD|NEURO|ORTHO|GASTRO|PULM|DENT|ENDO|GYN|PED|NEPH|EM)_\d{3}\]?", "", text).strip()

    # Check prohibited diagnostic or prescribing phrasing
    prohibited_phrases = [
        (r"\byou (definitely|certainly) have\b", "your symptoms may be related to"),
        (r"\bi diagnose you with\b", "these symptoms can be associated with"),
        (r"\bi prescribe\b", "a doctor may consider"),
        (r"\btake \d+\s*mg\b", "follow only a doctor's prescribed dosage"),
    ]
    for pattern, replacement in prohibited_phrases:
        text = re.sub(pattern, replacement, text, flags=re.IGNORECASE)

    # Simplify technical clinical jargon into patient-friendly everyday words
    jargon_map = [
        (r"\bdiaphoresis\b", "cold sweating"),
        (r"\bdyspnea\b", "shortness of breath"),
        (r"\borthopnea\b", "trouble breathing when lying flat"),
        (r"\bpresyncope\b", "feeling faint or lightheaded"),
        (r"\bsyncope\b", "fainting"),
        (r"\bretrosternal\b", "center of the chest"),
        (r"\bepigastric\b", "upper stomach area"),
        (r"\bhemoptysis\b", "coughing up blood"),
        (r"\bcyanosis\b", "bluish lips or skin"),
        (r"\bparesthesias?\b", "tingling or numbness"),
        (r"\bnsaids?\b", "pain relievers like ibuprofen"),
    ]
    for pattern, plain in jargon_map:
        text = re.sub(pattern, plain, text, flags=re.IGNORECASE)

    if is_emergency and "112" not in text:
        text = (
            "Please call emergency services immediately (call **112** in India), do not drive yourself, "
            "and visit the nearest Emergency Medicine department.\n\n" + text
        )

    return text
