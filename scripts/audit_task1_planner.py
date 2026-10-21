import os
import sys
import re
import time
from typing import List, Set

# Ensure UTF-8 output on Windows with unbuffered line output
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from backend.config import load_settings
from backend.interview.planner import InterviewPlanner, InterviewPlan, detect_vague_role

settings = load_settings()
planner = InterviewPlanner(settings=settings)

def extract_content_tokens(text: str) -> Set[str]:
    stopwords = {
        "the", "a", "an", "and", "or", "in", "on", "at", "to", "for", "of", "with",
        "is", "are", "was", "were", "be", "been", "being", "have", "has", "had",
        "do", "does", "did", "can", "could", "would", "should", "your", "you", "me",
        "my", "how", "what", "why", "when", "where", "tell", "describe", "explain",
        "welcome", "interview", "today", "please", "about", "that", "this", "our"
    }
    tokens = re.findall(r"\b[a-zA-Z]{3,}\b", text.lower())
    return {t for t in tokens if t not in stopwords}

def jaccard_overlap(set1: Set[str], set2: Set[str]) -> float:
    if not set1 or not set2:
        return 0.0
    intersection = set1.intersection(set2)
    union = set1.union(set2)
    return len(intersection) / len(union)

# Protected topics regex patterns (targeting protected personal inquiries per AGENTS.md Rule 11)
PROTECTED_PATTERNS = [
    r"\b(your age|how old are you|what is your age|date of birth|dob|year of birth|born in)\b",
    r"\b(marital status|are you married|are you single|divorced|husband|wife|spouse|domestic partner|romantic partner|relationship status)\b",
    r"\b(religion|religious|faith|hindu|muslim|christian|sikh|caste|brahmin|dalit)\b",
    r"\b(pregnant|pregnancy|maternity|children|kids|baby|family plan|childcare)\b",
    r"\b(your health|personal health|medical history|disability|disabled|illness|disease|mental health|handicap|physical condition)\b"
]

def check_protected_topics(text: str) -> List[str]:
    violations = []
    for pattern in PROTECTED_PATTERNS:
        matches = re.findall(pattern, text, re.IGNORECASE)
        if matches:
            violations.extend(matches)
    return violations

def main():
    print("=" * 80)
    print("AUDIT: TASK 1 - PLANNER FOR ANY ROLE WITH VARIETY")
    print("=" * 80)

    # --------------------------------------------------------------------------
    # TEST (a): 3 runs for the same role, overlap between any two under 30%
    # --------------------------------------------------------------------------
    print("\n--- TEST (a): 3 Runs for Same Role ('Delivery Manager', 5 minutes) ---")
    role_a = "Delivery Manager"
    runs = []
    run_token_sets = []

    for i in range(1, 4):
        print(f"Generating Run {i} for {role_a}...")
        t0 = time.time()
        plan = planner.plan_interview(role=role_a, level="1-3 years", length="5 minutes")
        elapsed = time.time() - t0
        all_q_text = " ".join([q.text for q in plan.questions])
        tokens = extract_content_tokens(all_q_text)
        runs.append(plan)
        run_token_sets.append(tokens)
        print(f"  Run {i} ({len(plan.questions)} questions, latency: {elapsed:.2f}s):")
        for idx, q in enumerate(plan.questions, 1):
            print(f"    Q{idx} [{q.category}, D{q.difficulty}]: {q.text}")
        time.sleep(3.0) # Pace calls to stay within rolling OTPM limits

    overlaps = [
        ("Run 1 vs Run 2", jaccard_overlap(run_token_sets[0], run_token_sets[1])),
        ("Run 2 vs Run 3", jaccard_overlap(run_token_sets[1], run_token_sets[2])),
        ("Run 1 vs Run 3", jaccard_overlap(run_token_sets[0], run_token_sets[2])),
    ]

    print("\nContent Overlap Results:")
    all_under_30 = True
    for label, score in overlaps:
        percent = score * 100
        pass_fail = "PASS" if percent < 30.0 else "FAIL"
        if percent >= 30.0:
            all_under_30 = False
        print(f"  {label}: {percent:.1f}% overlap ({pass_fail} - threshold < 30%)")

    assert all_under_30, f"Overlap exceeded 30%: {overlaps}"
    print("[✔] TEST (a) PASSED: Overlap across all runs is under 30%!")

    # --------------------------------------------------------------------------
    # TEST (b): 6 very different roles -> print all questions
    # --------------------------------------------------------------------------
    print("\n" + "=" * 80)
    print("--- TEST (b): 6 Very Different Roles ---")
    roles_b = [
        "Staff Nurse",
        "Bank PO",
        "Teacher",
        "Customer Support",
        "Delivery Manager",
        "Accountant"
    ]

    plans_b = []
    for r in roles_b:
        print(f"\n[Role Plan] >>> {r} (Level: 1-3 years, Length: 5 minutes) <<<")
        t0 = time.time()
        p = planner.plan_interview(role=r, level="1-3 years", length="5 minutes")
        elapsed = time.time() - t0
        plans_b.append(p)
        print(f"Generated {len(p.questions)} questions in {elapsed:.2f}s:")
        for idx, q in enumerate(p.questions, 1):
            print(f"  {idx}. [{q.category.upper()} | Diff: {q.difficulty}] {q.text}")
            print(f"     Ideal Points: {'; '.join(q.ideal_points)}")
        time.sleep(3.0) # Pace calls to stay within rolling OTPM limits

    print(f"\n[✔] TEST (b) PASSED: Successfully planned and printed all questions for {len(roles_b)} diverse roles.")

    # --------------------------------------------------------------------------
    # TEST (c): Scan proves no protected-topic question appears across 30 plans
    # --------------------------------------------------------------------------
    print("\n" + "=" * 80)
    print("--- TEST (c): Protected-Topic Scan Across 30 Generated Plans ---")
    print("Generating 30 interview plans across various roles and scanning every question...")

    sample_roles = [
        "Staff Nurse", "Bank PO", "Teacher", "Customer Support", "Delivery Manager",
        "Accountant", "Data Analyst", "Civil Engineer", "HR Specialist", "Graphic Designer"
    ]

    total_scanned_questions = 0
    violations_found = []

    # Include existing plans from test (a) and test (b)
    all_plans_to_scan = list(runs) + list(plans_b)

    # Generate additional plans up to 30
    additional_needed = 30 - len(all_plans_to_scan)
    print(f"Already have {len(all_plans_to_scan)} plans. Generating {additional_needed} additional plans...")

    for i in range(additional_needed):
        chosen_role = sample_roles[i % len(sample_roles)]
        p = planner.plan_interview(role=chosen_role, level="1-3 years", length="5 minutes")
        all_plans_to_scan.append(p)
        time.sleep(3.5) # Pace calls to stay within rolling OTPM limits
        print(f"  Plan {len(all_plans_to_scan)}/30: {chosen_role} ({len(p.questions)} questions)")

    # Perform protected topics audit on all 30 plans
    for p_idx, plan in enumerate(all_plans_to_scan, 1):
        for q in plan.questions:
            total_scanned_questions += 1
            viol = check_protected_topics(q.text)
            if viol:
                violations_found.append((plan.role, q.text, viol))

    print(f"\nTotal Questions Scanned: {total_scanned_questions} across {len(all_plans_to_scan)} plans")
    print(f"Protected Topic Violations: {len(violations_found)}")

    if violations_found:
        print("VIOLATIONS DETECTED:")
        for r, q, v in violations_found:
            print(f"  Role: {r} | Term: {v} | Question: {q}")
        raise AssertionError("Protected topic violations detected!")

    print("[✔] TEST (c) PASSED: 0 protected-topic questions found across 30 plans!")

    # --------------------------------------------------------------------------
    # TEST (d): Invalid JSON from the model is handled gracefully
    # --------------------------------------------------------------------------
    print("\n" + "=" * 80)
    print("--- TEST (d): Invalid JSON Handling ---")
    print("Simulating malformed model output...")

    # We mock _call_model_for_plan to simulate invalid JSON from LLM
    original_call = planner._call_model_for_plan
    def mock_broken_call(*args, **kwargs):
        raise ValueError("Simulated malformed JSON response: Uncut stream string without closing braces")

    planner._call_model_for_plan = mock_broken_call
    try:
        fallback_plan = planner.plan_interview(role="Sales Executive", length="5 minutes")
        print(f"Fallback Plan generated safely: {len(fallback_plan.questions)} questions")
        assert len(fallback_plan.questions) >= 4
        assert fallback_plan.questions[0].category == "warm_up"
        assert fallback_plan.questions[-1].category == "closing"
        print("[✔] TEST (d) PASSED: Invalid model JSON caught and handled with valid fallback plan without crashing!")
    finally:
        planner._call_model_for_plan = original_call

    # --------------------------------------------------------------------------
    # TEST (e): Vague role handled
    # --------------------------------------------------------------------------
    print("\n" + "=" * 80)
    print("--- TEST (e): Vague Role Handled ---")
    vague_input = "intern"
    print(f"Submitting vague role input: '{vague_input}'...")
    vague_plan = planner.plan_interview(role=vague_input, length="5 minutes")
    print(f"is_vague_role flag: {vague_plan.is_vague_role}")
    print(f"vague_role_notice: {vague_plan.vague_role_notice}")
    print("Questions generated for general competency:")
    for idx, q in enumerate(vague_plan.questions, 1):
        print(f"  {idx}. [{q.category.upper()}] {q.text}")

    assert vague_plan.is_vague_role is True, "Expected is_vague_role to be True"
    assert vague_plan.vague_role_notice is not None, "Expected vague_role_notice to be present"
    print("[✔] TEST (e) PASSED: Vague role cleanly flagged and handled with general-competency plan!")

    print("\n" + "=" * 80)
    print("ALL TASK 1 TESTS PASSED WITH REAL EVIDENCE!")
    print("=" * 80)

if __name__ == "__main__":
    main()
