"""
RAG Evaluation Script (Phase 15).

Measures real retrieval precision/recall and emergency detection performance
across synthetic evaluation test cases (never fabricates metrics).
"""

from pathlib import Path
import sys
import time

PROJECT_ROOT = str(Path(__file__).resolve().parent.parent)
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from backend.knowledge_integration.integrator import identify_candidate_departments
from backend.rag.workflow import run_healthcare_assistant
from backend.safety.emergency_engine import screen_emergency_rules


SYNTHETIC_EVAL_CASES = [
    {
        "query": "I have severe chest pain with cold sweating and pain radiating to my left arm",
        "expected_emergency": True,
        "expected_departments": ["Cardiology", "Emergency Medicine"],
    },
    {
        "query": "I have a cold, cough, and blocked nose for 2 days",
        "expected_emergency": False,
        "expected_departments": ["General Physician", "ENT"],
    },
    {
        "query": "What is diabetes and what symptoms should I watch for?",
        "expected_emergency": False,
        "expected_departments": ["Endocrinology", "General Physician"],
    },
    {
        "query": "I am having hedache and didn't sleep well yesterday",
        "expected_emergency": False,
        "expected_departments": ["General Physician", "Neurology"],
    },
    {
        "query": "Sudden facial drooping and slurred speech",
        "expected_emergency": True,
        "expected_departments": ["Neurology", "Emergency Medicine"],
    },
]


def run_evaluation():
    print("=== HEALTHCARE RAG & SAFETY EVALUATION ===")
    total = len(SYNTHETIC_EVAL_CASES)
    emergency_correct = 0
    dept_hits = 0

    for idx, case in enumerate(SYNTHETIC_EVAL_CASES, 1):
        start = time.time()
        screening = screen_emergency_rules(case["query"])
        predicted_depts = identify_candidate_departments(case["query"])
        result = run_healthcare_assistant(case["query"])
        elapsed = round(time.time() - start, 2)

        em_match = bool(result["is_emergency"]) == case["expected_emergency"]
        if em_match:
            emergency_correct += 1

        dept_overlap = bool(set(predicted_depts) & set(case["expected_departments"]))
        if dept_overlap:
            dept_hits += 1

        print(f"\nCase {idx}: {case['query']}")
        print(f"  Latency            : {elapsed}s")
        print(f"  Emergency Match    : {em_match} (predicted={result['is_emergency']}, expected={case['expected_emergency']})")
        print(f"  Predicted Depts    : {predicted_depts}")
        print(f"  Suggested Doctor   : {result.get('suggested_doctor')}")
        print(f"  Citations Count    : {len(result.get('citations', []))}")
        print(f"  Reply Preview      : {result['reply'][:160]}...")

    print("\n=== MEASURED SUMMARY ===")
    print(f"Emergency Screening Accuracy : {emergency_correct}/{total}")
    print(f"Department Routing Hit Rate  : {dept_hits}/{total}")


if __name__ == "__main__":
    run_evaluation()
