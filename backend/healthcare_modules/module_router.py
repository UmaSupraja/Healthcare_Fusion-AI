"""
Healthcare Module Router Across All 20 Finalized Modules (Phase 9).

Also tracks transparent knowledge-gap notices and approved supplementary public-health
references (without ever fabricating missing PDF text).
"""


MODULE_DEFINITIONS = [
    {"id": "disease_information", "name": "Disease Information", "coverage": "full", "note": ""},
    {"id": "symptom_analysis", "name": "Symptom Analysis", "coverage": "full", "note": ""},
    {"id": "general_care_guidance", "name": "General Care Guidance", "coverage": "full", "note": ""},
    {"id": "doctor_recommendation", "name": "Doctor Recommendation", "coverage": "full", "note": ""},
    {
        "id": "medication_information",
        "name": "Medication Information",
        "coverage": "class_level",
        "note": "Department PDFs cover major medication classes and safety rules; individual brand/drug specifics require pharmacist or DailyMed/CDSCO verification.",
    },
    {"id": "medical_test_information", "name": "Medical Test Information", "coverage": "full", "note": ""},
    {"id": "laboratory_report_understanding", "name": "Laboratory Report Understanding", "coverage": "full", "note": ""},
    {"id": "nutrition_and_diet", "name": "Nutrition and Diet", "coverage": "full", "note": ""},
    {"id": "preventive_healthcare", "name": "Preventive Healthcare", "coverage": "full", "note": ""},
    {"id": "emergency_assistance", "name": "Emergency Assistance", "coverage": "full", "note": ""},
    {"id": "first_aid", "name": "First Aid", "coverage": "full", "note": ""},
    {
        "id": "mental_health_support",
        "name": "Mental Health Support",
        "coverage": "partial_gap",
        "note": "No dedicated Psychiatry PDF is included; severe distress or self-harm triggers immediate crisis support (India Tele-MANAS 14416 / Emergency 112) and clinician referral.",
    },
    {
        "id": "sleep_healthcare",
        "name": "Sleep Healthcare",
        "coverage": "partial_gap",
        "note": "PDFs cover obstructive sleep apnea, infant safe sleep, and seizure/migraine sleep triggers; chronic insomnia evaluation should be discussed with a General Physician or Sleep Specialist.",
    },
    {
        "id": "maternal_and_child_healthcare",
        "name": "Maternal and Child Healthcare",
        "coverage": "partial_gap",
        "note": "PDFs cover Pediatrics, Gynecology, GDM, and early pregnancy emergencies; routine antenatal/labor care should follow a registered OB/GYN.",
    },
    {
        "id": "vaccination_information",
        "name": "Vaccination Information",
        "coverage": "partial_gap",
        "note": "Adult immunizations appear in General Physician, while the Pediatrics PDF omits a childhood immunization table. Refer to the MoHFW Universal Immunization Programme (UIP) / IAP immunization schedule via a Pediatrician.",
    },
    {"id": "chronic_disease_management", "name": "Chronic Disease Management", "coverage": "full", "note": ""},
    {"id": "lifestyle_management", "name": "Lifestyle Management", "coverage": "full", "note": ""},
    {"id": "rehabilitation", "name": "Rehabilitation", "coverage": "full", "note": ""},
    {"id": "medical_terminology", "name": "Medical Terminology", "coverage": "full", "note": ""},
    {"id": "healthcare_faqs", "name": "Healthcare FAQs", "coverage": "full", "note": ""},
]


def select_healthcare_modules(query_text, intent="symptom_analysis"):
    """Select active healthcare modules and collect any applicable knowledge-gap notes."""
    lowered = (query_text or "").lower()
    active_ids = []

    intent_map = {
        "emergency": "emergency_assistance",
        "symptom_analysis": "symptom_analysis",
        "disease_info": "disease_information",
        "general_care": "general_care_guidance",
        "doctor_recommendation": "doctor_recommendation",
        "medication_info": "medication_information",
        "medical_test_info": "medical_test_information",
        "report_understanding": "laboratory_report_understanding",
    }
    if intent in intent_map:
        active_ids.append(intent_map[intent])

    keyword_modules = [
        (["diet", "food", "eat", "nutrition", "salt", "fiber", "dash"], "nutrition_and_diet"),
        (["prevent", "screening", "checkup", "preventive"], "preventive_healthcare"),
        (["first aid", "burn", "choking", "bleeding", "sprain", "bite", "heatstroke"], "first_aid"),
        (["anxiety", "stress", "depress", "panic", "mental", "sad", "sleep", "insomnia"], "mental_health_support"),
        (["sleep", "snoring", "apnea", "insomnia"], "sleep_healthcare"),
        (["pregnan", "child", "baby", "infant", "breastfeed", "maternal"], "maternal_and_child_healthcare"),
        (["vaccine", "vaccination", "immunization", "booster", "flu shot"], "vaccination_information"),
        (["diabetes", "hypertension", "asthma", "thyroid", "ckd", "chronic"], "chronic_disease_management"),
        (["exercise", "weight", "smoking", "lifestyle", "hydration"], "lifestyle_management"),
        (["rehab", "physiotherapy", "stroke recovery", "cardiac rehab"], "rehabilitation"),
        (["what does", "meaning of", "terminology", "define"], "medical_terminology"),
    ]

    for keywords, mod_id in keyword_modules:
        if any(kw in lowered for kw in keywords) and mod_id not in active_ids:
            active_ids.append(mod_id)

    if not active_ids:
        active_ids.append("general_care_guidance")

    gap_notes = []
    selected_names = []
    for mod in MODULE_DEFINITIONS:
        if mod["id"] in active_ids:
            selected_names.append(mod["name"])
            if mod["note"]:
                gap_notes.append(mod["note"])

    return {
        "module_names": selected_names,
        "gap_notes": gap_notes,
    }
