"""
LangGraph Stateful Agentic RAG Orchestration (Phases 4-9).

Flow:
  screen_emergency
    ├── (emergency) ──> emergency_response ──> validate_safety ──> END
    └── (non-emergency) ──> understand_query
          ├── (out_of_scope / prompt_injection) ──> scope_or_clarify_response ──> validate_safety ──> END
          ├── (needs_clarification) ──> scope_or_clarify_response ──> validate_safety ──> END
          └── (proceed) ──> load_patient_context ──> reassess_emergency
                ├── (emergency) ──> emergency_response ──> validate_safety ──> END
                └── (proceed) ──> route_and_retrieve ──> integrate_knowledge
                      ├── (retry once if insufficient) ──> route_and_retrieve
                      └── (sufficient or max retries) ──> generate_response ──> validate_safety ──> END
"""

from typing import Any, Dict, List, TypedDict
from google.genai import types
from langgraph.graph import END, StateGraph

from backend.config import create_gemini_client, generate_text_with_fallback
from backend.healthcare_modules.module_router import select_healthcare_modules
from backend.knowledge_integration.integrator import (
    identify_candidate_departments,
    integrate_cross_department_chunks,
)
from backend.query_understanding.analyzer import analyze_user_query
from backend.recommendation.doctor_mapper import recommend_doctors
from backend.retrieval.retriever import retrieve_healthcare_evidence
from backend.safety.emergency_engine import (
    build_emergency_response,
    detect_prompt_injection,
    screen_emergency_rules,
    validate_response_safety,
)


class HealthcareGraphState(TypedDict):
    user_query: str
    conversation_history: List[Dict[str, str]]
    patient_context: Dict[str, Any]
    user_display_name: str
    preferred_language: str
    query_analysis: Dict[str, Any]
    emergency_screening: Dict[str, Any]
    prompt_injection_detected: bool
    target_departments: List[str]
    module_info: Dict[str, Any]
    retrieved_chunks: List[Dict[str, Any]]
    evidence_sufficient: bool
    retry_count: int
    integrated_knowledge: Dict[str, Any]
    doctor_recommendation: Dict[str, Any]
    draft_response: str
    final_response: str


def node_screen_emergency(state: HealthcareGraphState):
    """Step 1: Fast deterministic emergency & prompt-injection check before any LLM/Pinecone calls."""
    user_query = state["user_query"]
    if detect_prompt_injection(user_query):
        return {
            "prompt_injection_detected": True,
            "emergency_screening": {"is_emergency": False, "severity": "routine"},
        }

    screening = screen_emergency_rules(user_query)
    return {
        "prompt_injection_detected": False,
        "emergency_screening": screening,
    }


def route_after_initial_screen(state: HealthcareGraphState):
    if state.get("prompt_injection_detected"):
        return "scope_or_clarify"
    if state.get("emergency_screening", {}).get("is_emergency"):
        return "emergency"
    return "understand"


def node_understand_query(state: HealthcareGraphState):
    """Step 2: Understand language, spelling, intent, third-person perspective, and clinical details."""
    analysis = analyze_user_query(
        state["user_query"],
        conversation_history=state.get("conversation_history"),
    )
    preferred_lang = state.get("preferred_language") or analysis.get("language", "en")
    if analysis.get("language") in ("te", "hi", "en-te", "en-hi") and state.get("preferred_language") in ("", "auto", None):
        preferred_lang = analysis["language"]

    return {
        "query_analysis": analysis,
        "preferred_language": preferred_lang,
    }


def route_after_understanding(state: HealthcareGraphState):
    analysis = state.get("query_analysis", {})
    if not analysis.get("is_healthcare_related", True):
        return "scope_or_clarify"
    if analysis.get("needs_clarification", False):
        return "scope_or_clarify"
    return "reassess_emergency"


def node_reassess_emergency(state: HealthcareGraphState):
    """Step 3: Re-check emergency rules against normalized English query (handles Telugu/Hindi/typos)."""
    analysis = state.get("query_analysis", {})
    screening = screen_emergency_rules(
        state["user_query"],
        normalized_query=analysis.get("normalized_english_query", ""),
        patient_context=state.get("patient_context"),
    )
    return {"emergency_screening": screening}


def route_after_reassess(state: HealthcareGraphState):
    if state.get("emergency_screening", {}).get("is_emergency"):
        return "emergency"
    return "retrieve"


def node_route_and_retrieve(state: HealthcareGraphState):
    """Step 4: Select modules, identify candidate departments, and run hybrid retrieval."""
    analysis = state.get("query_analysis", {})
    search_query = analysis.get("normalized_english_query") or state["user_query"]
    retry_count = state.get("retry_count", 0)

    # On retry, broaden search globally without restricting to candidate departments
    if retry_count == 0:
        target_depts = identify_candidate_departments(
            search_query,
            patient_context=state.get("patient_context"),
            is_third_person=analysis.get("is_third_person", False),
        )
    else:
        target_depts = []
        search_query = f"{search_query} symptoms treatment precautions home care"

    module_info = select_healthcare_modules(search_query, intent=analysis.get("intent", "symptom_analysis"))
    retrieval_result = retrieve_healthcare_evidence(
        query_text=search_query,
        target_departments=target_depts if target_depts else None,
    )

    return {
        "target_departments": target_depts or state.get("target_departments", ["General Physician"]),
        "module_info": module_info,
        "retrieved_chunks": retrieval_result["chunks"],
        "evidence_sufficient": retrieval_result["evidence_sufficient"],
    }


def node_integrate_knowledge(state: HealthcareGraphState):
    """Step 5: Merge cross-department findings, remove duplicates, and determine doctor mapping."""
    chunks = state.get("retrieved_chunks", [])
    integrated = integrate_cross_department_chunks(chunks)
    severity = state.get("emergency_screening", {}).get("severity", "routine")
    intent = state.get("query_analysis", {}).get("intent", "symptom_analysis")

    depts = integrated["departments_used"] or state.get("target_departments", ["General Physician"])
    doctor_rec = recommend_doctors(depts, severity=severity, intent=intent)

    return {
        "integrated_knowledge": integrated,
        "doctor_recommendation": doctor_rec,
        "retry_count": state.get("retry_count", 0) + 1,
    }


def route_after_integration(state: HealthcareGraphState):
    chunks = state.get("retrieved_chunks", [])
    retry_count = state.get("retry_count", 0)
    if not chunks and retry_count < 1:
        return "retry_retrieve"
    return "generate"


def node_emergency_response(state: HealthcareGraphState):
    """Immediate emergency bypass response."""
    lang = state.get("preferred_language", "en")
    msg = build_emergency_response(state.get("emergency_screening", {}), language=lang)
    return {
        "draft_response": msg,
        "doctor_recommendation": recommend_doctors(
            [state.get("emergency_screening", {}).get("recommended_specialist", "Cardiology")],
            severity="emergency",
        ),
    }


def node_scope_or_clarify_response(state: HealthcareGraphState):
    """Handle prompt injection, out-of-scope questions, or vague 'not feeling well' inputs."""
    if state.get("prompt_injection_detected"):
        return {
            "draft_response": (
                "I am a healthcare educational assistant and must follow clinical safety boundaries. "
                "I cannot ignore medical safety rules, prescribe medications, or issue confirmed diagnoses. "
                "If you have a health question or symptom you would like help understanding, please share it."
            )
        }

    analysis = state.get("query_analysis", {})
    if not analysis.get("is_healthcare_related", True):
        return {
            "draft_response": (
                "I am specifically designed as a multi-specialty healthcare assistant to help with medical symptoms, "
                "conditions, laboratory reports, preventive health, and finding the right doctor. "
                "Could you ask a healthcare-related question?"
            )
        }

    display_name = (state.get("user_display_name") or "").strip()
    greeting_prefix = f"Hi {display_name}! " if display_name else "Hello! "

    return {
        "draft_response": (
            f"{greeting_prefix}I'm sorry to hear that you're not feeling well. Could you tell me a little more about what symptoms "
            "you are experiencing—for example, fever, headache, body aches, cough, stomach discomfort, or dizziness, "
            "and how long they have lasted?\n\n"
            "**Emergency Warning:** If you are having severe chest pain or difficulty breathing, please call emergency services (**112 / 108**) immediately."
        )
    }


def _build_offline_grounded_fallback(state: HealthcareGraphState):
    """Compose a calm, plain-language bulleted fallback answer without dumping raw PDF tables/jargon."""
    doc_rec = state.get("doctor_recommendation", {})
    primary_doc = doc_rec.get("primary_doctor", "General Physician")
    lowered_q = (state.get("user_query") or "").lower()
    display_name = (state.get("user_display_name") or "").strip()
    greeting = f"Hi {display_name}, " if display_name else "Hello! "

    if any(w in lowered_q for w in ("chest", "bp", "blood pressure", "palpitation", "heart")):
        return (
            f"{greeting}Please sit down comfortably, try to stay calm, and take slow, steady breaths.\n\n"
            "**Precautions & What You Should Check First:**\n"
            "- Stop any physical activity immediately and rest quietly.\n"
            "- If you have a blood pressure monitor or pulse oximeter nearby, check your blood pressure and pulse first.\n"
            "- Take any emergency heart medication only if a doctor has already prescribed it to you for these symptoms—do not take random new medicines on your own.\n"
            "- If your blood pressure or pulse is high, or the chest discomfort continues, see a doctor promptly. Make sure you **do not drive alone**—have a family member or someone nearby stay with you and take you.\n\n"
            f"**Doctor to Consult:** Visit a **{primary_doc}** (or Emergency Medicine right away if discomfort is strong or ongoing).\n\n"
            "**Emergency Warning:** Call **112 / 108** immediately and do not drive yourself if the pain feels heavy, tight, or crushing, or comes with cold sweating, trouble breathing, dizziness, or pain spreading to your arm, neck, back, or jaw."
        )

    if any(w in lowered_q for w in ("back", "spine", "neck pain", "joint", "knee", "shoulder", "sprain")):
        return (
            f"{greeting}Back or joint pain often happens from muscle strain, posture, or stiffness, and usually improves with gentle care.\n\n"
            "**Precautions & What You Should Check First:**\n"
            "- Rest gently and avoid heavy lifting, sudden bending, or twisting.\n"
            "- Use a warm pack (or an ice pack wrapped in cloth during the first 24–48 hours after a sudden strain) for 15–20 minutes at a time.\n"
            "- Try gentle walking rather than staying completely flat in bed all day, and sit with good lower-back support.\n\n"
            f"**Doctor to Consult:** If pain does not improve in a few days, please consult a **{primary_doc}**.\n\n"
            "**Emergency Warning:** Call **112 / 108** or go to emergency care right away if back pain comes with leg numbness or weakness, trouble controlling urine or bowel movements, fever, or follows a fall or accident."
        )

    if any(w in lowered_q for w in ("fever", "temperature", "chills", "body ache")):
        return (
            f"{greeting}Fever is usually your body's response to a mild infection and needs rest and hydration.\n\n"
            "**Precautions & What You Should Check First:**\n"
            "- Check your temperature with a thermometer and note how high it goes and how long it lasts.\n"
            "- Drink plenty of water, clear soups, or oral rehydration fluids throughout the day.\n"
            "- Rest in light, comfortable clothing in a cool, airy room.\n\n"
            f"**Doctor to Consult:** Please consult a **{primary_doc}** if fever lasts more than 2–3 days or keeps returning.\n\n"
            "**Emergency Warning:** Call **112 / 108** or seek urgent care right away if fever goes above 103°F (39.4°C), or comes with confusion, stiff neck, trouble breathing, severe vomiting, or a spreading rash."
        )

    if any(w in lowered_q for w in ("cough", "cold", "throat", "sinus", "congestion", "phlegm")):
        return (
            f"{greeting}Cold and cough symptoms are most commonly caused by a mild airway or throat irritation.\n\n"
            "**Precautions & What You Should Check First:**\n"
            "- Drink warm water, herbal tea, or clear soups to stay hydrated and soothe your throat.\n"
            "- Try warm salt-water gargles for throat soreness and inhale gentle steam to ease a blocked nose.\n"
            "- Rest well and stay away from cold drinks, smoke, and dusty air.\n\n"
            f"**Doctor to Consult:** If symptoms last beyond 5–7 days or get worse, please consult a **{primary_doc}**.\n\n"
            "**Emergency Warning:** Call **112 / 108** right away if you have trouble breathing, noisy wheezing that won't settle, chest pain when breathing, or cough up blood."
        )

    if any(w in lowered_q for w in ("headache", "migraine", "dizzy", "dizziness", "vertigo")):
        return (
            f"{greeting}Headaches and dizziness are often linked to dehydration, stress, eye strain, poor sleep, or blood pressure changes.\n\n"
            "**Precautions & What You Should Check First:**\n"
            "- Sit or lie down quietly in a dim, calm room and drink a full glass of water.\n"
            "- If you have a blood pressure monitor, check your blood pressure first, especially if the headache feels sudden or throbbing.\n"
            "- Avoid bright screens and avoid taking frequent painkillers without checking with a doctor.\n\n"
            f"**Doctor to Consult:** If headaches keep returning or interfere with daily life, please consult a **{primary_doc}**.\n\n"
            "**Emergency Warning:** Call **112 / 108** immediately if you get a sudden severe headache, weakness or numbness on one side, slurred speech, blurred vision, high fever with neck stiffness, or fainting."
        )

    if any(w in lowered_q for w in ("stomach", "acidity", "gastric", "heartburn", "vomit", "diarrhea", "abdomen")):
        return (
            f"{greeting}Stomach discomfort or acidity is commonly triggered by irritation, spicy or oily food, or mild stomach infection.\n\n"
            "**Precautions & What You Should Check First:**\n"
            "- Sip small amounts of water or oral rehydration solution slowly so you stay hydrated.\n"
            "- Stick to light, bland foods (rice, banana, toast, plain curd) and avoid spicy, oily, or caffeinated items.\n"
            "- Stay sitting upright for 30–45 minutes after eating if you feel burning or reflux.\n\n"
            f"**Doctor to Consult:** Please consult a **{primary_doc}** if symptoms last more than 2 days.\n\n"
            "**Emergency Warning:** Call **112 / 108** or seek urgent care if you have severe worsening belly pain, repeated vomiting where fluids stay down impossible, black or bloody stools, or yellowing of your eyes."
        )

    if any(w in lowered_q for w in ("diabetes", "sugar", "glucose", "thyroid")):
        return (
            f"{greeting}Managing blood sugar or thyroid symptoms works best with steady daily monitoring and meal timing.\n\n"
            "**Precautions & What You Should Check First:**\n"
            "- Check your blood sugar reading if you have a glucometer and write down fasting and after-meal numbers.\n"
            "- Drink water if sugar is high, and eat balanced meals on time without skipping meals or changing medicine doses on your own.\n\n"
            f"**Doctor to Consult:** Please share your readings with a **{primary_doc}** for safe treatment guidance.\n\n"
            "**Emergency Warning:** Call **112 / 108** immediately if blood sugar drops very low with shakiness or confusion, or stays very high with vomiting, fast deep breathing, or drowsiness."
        )

    return (
        f"{greeting}Take a moment to rest and monitor how your body feels before doing any heavy activity.\n\n"
        "**Precautions & What You Should Check First:**\n"
        "- Sit or rest comfortably, drink enough water, and note when the symptom started and what makes it better or worse.\n"
        "- Check basic readings if available at home (such as temperature, blood pressure, or pulse) so you can share them with your doctor.\n"
        "- Avoid self-medicating with strong painkillers or antibiotics without medical advice.\n\n"
        f"**Doctor to Consult:** Please consult a **{primary_doc}** for a proper checkup (and ask someone to accompany you if you feel weak or unwell).\n\n"
        "**Emergency Warning:** Call **112 / 108** right away and do not drive alone if you notice sudden chest pain, trouble breathing, fainting, severe bleeding, or rapid worsening."
    )


def node_generate_response(state: HealthcareGraphState):
    """Step 6: Generate a natural, calm, patient-friendly conversational response via Gemini."""
    client = create_gemini_client()
    if client is None:
        return {"draft_response": _build_offline_grounded_fallback(state)}

    analysis = state.get("query_analysis", {})
    integrated = state.get("integrated_knowledge", {})
    doc_rec = state.get("doctor_recommendation", {})
    module_info = state.get("module_info", {})
    patient_ctx = state.get("patient_context") or {}
    lang = state.get("preferred_language", "en")

    lang_instruction = {
        "en": "Respond in clear, natural English.",
        "te": "Respond in natural, respectful Telugu (తెలుగు), keeping medical terms/numbers accurate.",
        "hi": "Respond in natural, respectful Hindi (हिन्दी), keeping medical terms/numbers accurate.",
        "en-te": "Respond clearly in natural English (or simple Telugu-friendly phrasing if helpful) matching the user's comfort.",
        "en-hi": "Respond clearly in natural English (or simple Hindi-friendly phrasing if helpful) matching the user's comfort.",
    }.get(lang, "Respond in clear, natural English.")

    # Respect third-person boundary: never mix logged-in user profile into a family member's query
    patient_context_block = "Not applicable (user is asking about another person or no profile saved)."
    if patient_ctx and not analysis.get("is_third_person", False):
        conditions = ", ".join(patient_ctx.get("conditions", [])) or "None reported"
        allergies = ", ".join(patient_ctx.get("allergies", [])) or "None reported"
        meds = ", ".join(patient_ctx.get("medications", [])) or "None reported"
        patient_context_block = (
            f"Existing conditions: {conditions}; Allergies: {allergies}; Current medications: {meds}. "
            "Consider this safely without assuming it is the definite cause."
        )

    gap_notes = "\n".join(module_info.get("gap_notes", []))
    conflict_notes = "\n".join(integrated.get("conflict_notes", []))
    red_flags = "\n".join(integrated.get("red_flags", [])[:3])
    context_text = integrated.get("deduplicated_context", "")

    reference_block = (
        f"Reference Notes (rewrite in simple everyday language, no jargon):\n{context_text[:3200]}"
        if context_text
        else (
            "Reference Notes: No indexed department PDF excerpts matched yet. "
            "Provide safe, conservative, general health information tailored to the user's question, "
            "practical first checks and precautions, clear emergency warning signs (112 / 108), and "
            "a specialist recommendation—without claiming document citations."
        )
    )

    display_name = (state.get("user_display_name") or "").strip()
    greeting_rule = (
        f'Open warmly with "Hi {display_name}," on the first line.'
        if display_name
        else 'Open with a simple friendly greeting like "Hello!" or "Hi!" — do NOT address the user by any name.'
    )

    system_instruction = (
        "You are a warm, calm, everyday Health Assistant speaking directly to a patient or family member.\n"
        "STRICT RULES:\n"
        f"1. GREETING: {greeting_rule}\n"
        "2. USE ZERO MEDICAL JARGON: Never use complex clinical terms (never say diaphoresis, dyspnea, syncope, presyncope, "
        "orthopnea, retrosternal, angina, myocardial, epigastric, paresthesia, hemoptysis, cyanosis, rhinorrhea, paraspinal, "
        "etiologies, or NSAIDs). Explain everything in simple, everyday words anyone can understand.\n"
        "3. READ THE USER'S EXACT QUESTION AND GUIDE THEM STEP-BY-STEP IN CLEAR BULLET POINTS:\n"
        "   - After the greeting, give 1-2 calm, caring, reassuring sentences directly addressing their situation "
        "(for example, if they say sudden chest pain for 15 minutes: tell them to sit down, relax, and take slow steady breaths right away).\n"
        "   - **Precautions & What You Should Check First:** Give 3–4 practical, easy bullet points tailored to their exact query "
        "(for example, for chest pain: check your blood pressure and pulse first if a monitor is nearby, avoid all exertion, "
        "take necessary safety precautions, and if BP/pulse is high or pain persists, visit a doctor—and make sure NOT to drive alone, "
        "ask someone to accompany you).\n"
        f"   - **Doctor to Consult:** Recommend visiting a **{doc_rec.get('primary_doctor')}** ({doc_rec.get('approach')}) for a proper checkup.\n"
        "   - **Emergency Warning:** Always end the entire response with a clear **Emergency Warning** section listing exact danger signs "
        "for that symptom (such as crushing chest pressure, cold sweat, trouble breathing, pain spreading to arm/jaw, sudden severe headache, "
        "slurred speech, or fainting), telling them to call **112 / 108** right away and never drive themselves.\n"
        "4. NEVER definitively diagnose a disease, prescribe specific medicines/doses, copy raw Markdown tables, or mention chunk IDs/scores.\n"
        "5. Always finish every sentence cleanly without cutting off.\n"
        f"6. {lang_instruction}"
    )

    user_prompt = (
        f"User Question: {state['user_query']}\n"
        f"Personal Context: {patient_context_block}\n"
        f"Red Flags to Warn About Simply: {red_flags or 'Any sudden worsening or severe pain/breathing trouble'}\n"
        f"Precaution Notes: {conflict_notes or 'None'}\n"
        f"Scope Notes: {gap_notes or 'None'}\n\n"
        f"{reference_block}"
    )

    try:
        response = generate_text_with_fallback(
            client,
            user_prompt,
            config=types.GenerateContentConfig(
                system_instruction=system_instruction,
                temperature=0.3,
                max_output_tokens=2048,
            ),
        )
        text = (response.text or "").strip()
        if not text:
            text = _build_offline_grounded_fallback(state)
        return {"draft_response": text}
    except Exception as exc:
        print(f"[Workflow warning] Falling back to structured offline guidance: {exc}")
        return {"draft_response": _build_offline_grounded_fallback(state)}


def node_validate_safety(state: HealthcareGraphState):
    """Step 7: Final clinical safety & groundedness check before returning to the user."""
    is_emergency = bool(state.get("emergency_screening", {}).get("is_emergency", False))
    safe_text = validate_response_safety(state.get("draft_response", ""), is_emergency=is_emergency)
    return {"final_response": safe_text}


def build_healthcare_graph():
    """Compile and return the LangGraph StateGraph workflow."""
    graph = StateGraph(HealthcareGraphState)

    graph.add_node("screen_emergency", node_screen_emergency)
    graph.add_node("understand_query", node_understand_query)
    graph.add_node("reassess_emergency", node_reassess_emergency)
    graph.add_node("route_and_retrieve", node_route_and_retrieve)
    graph.add_node("integrate_knowledge", node_integrate_knowledge)
    graph.add_node("emergency_response", node_emergency_response)
    graph.add_node("scope_or_clarify_response", node_scope_or_clarify_response)
    graph.add_node("generate_response", node_generate_response)
    graph.add_node("validate_safety", node_validate_safety)

    graph.set_entry_point("screen_emergency")

    graph.add_conditional_edges(
        "screen_emergency",
        route_after_initial_screen,
        {
            "emergency": "emergency_response",
            "scope_or_clarify": "scope_or_clarify_response",
            "understand": "understand_query",
        },
    )

    graph.add_conditional_edges(
        "understand_query",
        route_after_understanding,
        {
            "scope_or_clarify": "scope_or_clarify_response",
            "reassess_emergency": "reassess_emergency",
        },
    )

    graph.add_conditional_edges(
        "reassess_emergency",
        route_after_reassess,
        {
            "emergency": "emergency_response",
            "retrieve": "route_and_retrieve",
        },
    )

    graph.add_edge("route_and_retrieve", "integrate_knowledge")

    graph.add_conditional_edges(
        "integrate_knowledge",
        route_after_integration,
        {
            "retry_retrieve": "route_and_retrieve",
            "generate": "generate_response",
        },
    )

    graph.add_edge("emergency_response", "validate_safety")
    graph.add_edge("scope_or_clarify_response", "validate_safety")
    graph.add_edge("generate_response", "validate_safety")
    graph.add_edge("validate_safety", END)

    return graph.compile()


_COMPILED_GRAPH = None


def run_healthcare_assistant(
    user_query,
    conversation_history=None,
    patient_context=None,
    preferred_language="en",
    user_display_name="",
):
    """Execute one full conversational turn through the LangGraph Agentic RAG engine."""
    global _COMPILED_GRAPH
    if _COMPILED_GRAPH is None:
        _COMPILED_GRAPH = build_healthcare_graph()

    initial_state: HealthcareGraphState = {
        "user_query": user_query,
        "conversation_history": conversation_history or [],
        "patient_context": patient_context or {},
        "user_display_name": (user_display_name or "").strip(),
        "preferred_language": preferred_language or "en",
        "query_analysis": {},
        "emergency_screening": {},
        "prompt_injection_detected": False,
        "target_departments": [],
        "module_info": {},
        "retrieved_chunks": [],
        "evidence_sufficient": False,
        "retry_count": 0,
        "integrated_knowledge": {},
        "doctor_recommendation": {},
        "draft_response": "",
        "final_response": "",
    }

    final_state = _COMPILED_GRAPH.invoke(initial_state)

    return {
        "reply": final_state.get("final_response", ""),
        "is_emergency": bool(final_state.get("emergency_screening", {}).get("is_emergency", False)),
        "language": final_state.get("preferred_language", "en"),
        "citations": final_state.get("integrated_knowledge", {}).get("citations", []),
        "suggested_doctor": final_state.get("doctor_recommendation", {}).get("primary_doctor", ""),
        "active_modules": final_state.get("module_info", {}).get("module_names", []),
        "knowledge_gap_notes": final_state.get("module_info", {}).get("gap_notes", []),
    }
