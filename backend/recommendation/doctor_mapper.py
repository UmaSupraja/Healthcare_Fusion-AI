"""
Intelligent Doctor & Specialist Recommendation Engine (Phases 6 & 8).

Uses the finalized 15-department-to-doctor dictionary and clinical severity rules
so minor symptoms encourage safe self-care first, persistent symptoms route appropriately,
and emergencies always prioritize Emergency Medicine first.
"""

from backend.config import DEPARTMENT_TO_DOCTOR


def recommend_doctors(departments_used, severity="routine", intent="symptom_analysis"):
    """Return appropriate doctor recommendations without over-escalating mild symptoms."""
    if severity == "emergency":
        primary = DEPARTMENT_TO_DOCTOR["Emergency Medicine"]
        secondary = []
        for dept in departments_used:
            if dept != "Emergency Medicine" and dept in DEPARTMENT_TO_DOCTOR:
                secondary.append(DEPARTMENT_TO_DOCTOR[dept])
        return {
            "approach": "emergency_first",
            "primary_doctor": primary,
            "secondary_doctors": secondary[:2],
        }

    # For persistent, urgent, or explicit doctor-recommendation requests
    mapped = []
    for dept in departments_used:
        doctor_title = DEPARTMENT_TO_DOCTOR.get(dept)
        if doctor_title and doctor_title not in mapped:
            mapped.append(doctor_title)

    if not mapped:
        mapped = [DEPARTMENT_TO_DOCTOR["General Physician"]]

    approach = "consultation_first" if (severity == "urgent" or intent == "doctor_recommendation") else "self_care_first"

    return {
        "approach": approach,
        "primary_doctor": mapped[0],
        "secondary_doctors": mapped[1:3],
    }
