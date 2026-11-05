"""
scripts/live_personalise_test.py

Live acceptance probe for Prompt O3:
- One real profile extraction call (call_type='profile_extract')
- Two real personalised questions calls (call_type='cross_question')
- Prints profile, questions, latency, tokens, and programmatic checks.
- Enforces token budget <= 8,000 tokens.
"""

import os
import sys
import time
import json

project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from backend.config import load_settings
from backend.llm.client import MultiProviderLLMClient
from backend.interview.profile import extract_profile, CandidateProfile
from backend.interview.planner import InterviewPlanner, validate_personalised_question

SAMPLE_RESUME = """John Doe - Senior Software Engineer
Summary: 5 years of professional software development experience specializing in Python, FastAPI, and PostgreSQL.
Professional Experience:
- Senior Backend Developer at Fintech Solutions (3 years): Architected and deployed microservices in FastAPI and Docker on AWS. Built payment processing pipeline handling $2M daily transaction volume with Redis caching.
- Software Engineer at DataCloud Inc (2 years): Developed REST APIs in Django, optimized PostgreSQL database queries, and implemented CI/CD pipelines in GitHub Actions.
Technical Skills: Python, FastAPI, Django, PostgreSQL, Redis, Docker, Kubernetes, AWS, Microservices, Git, System Design.
"""

SAMPLE_JD = """Senior Python Backend Engineer
We are seeking an experienced Backend Engineer to scale our distributed payment and subscription services.
Requirements:
- 4+ years of professional backend development experience in Python
- Production expertise with FastAPI or Django and relational databases (PostgreSQL)
- Experience designing resilient microservices with Redis caching and Docker containerization
- Strong understanding of REST API versioning, asynchronous request processing, and high availability
"""

def main():
    print("=" * 80)
    print("PROMPT O3: LIVE PERSONALISED INTERVIEW PROBE (BUDGET <= 8,000 TOKENS)")
    print("=" * 80)

    settings = load_settings()
    llm_client = MultiProviderLLMClient(settings=settings)
    planner = InterviewPlanner(settings=settings)

    total_tokens_used = 0
    t_start = time.perf_counter()

    # -------------------------------------------------------------------------
    # Probe 1: Live Profile Extraction
    # -------------------------------------------------------------------------
    print("\n[Probe 1] Live Candidate Profile Extraction via routed LLM (call_type='profile_extract')...")
    t0_profile = time.perf_counter()
    profile = extract_profile(
        resume_text=SAMPLE_RESUME,
        jd_text=SAMPLE_JD,
        role="Software Developer",
        llm_client=llm_client,
        settings=settings
    )
    profile_latency_ms = (time.perf_counter() - t0_profile) * 1000

    print(f"Profile Latency: {profile_latency_ms:.1f} ms")
    print("Extracted Candidate Profile:")
    profile_dict = profile.model_dump()
    print(json.dumps(profile_dict, indent=2))

    # Verification of profile schema
    assert isinstance(profile, CandidateProfile), "Profile is not CandidateProfile"
    assert len(profile.skills) > 0, "No skills extracted"
    assert profile.years_experience is not None, "Years of experience not extracted"
    print("  Programmatic check 1 (Profile Schema): PASS")

    # -------------------------------------------------------------------------
    # Probe 2 & 3: Two Live Personalised Questions
    # -------------------------------------------------------------------------
    # Load bank questions for software developer
    import yaml
    yaml_path = os.path.join(project_root, "data", "questions", "software_developer.yaml")
    with open(yaml_path, "r", encoding="utf-8") as f:
        ydata = yaml.safe_load(f)
    bank_questions = ydata.get("levels", {}).get("1-3 years", {}).get("main_questions", [])

    profile_items = list(profile.skills) + list(profile.tools) + list(profile.domains)
    print(f"\nAvailable profile items: {profile_items[:6]}")

    target_items = [profile.skills[0] if profile.skills else "FastAPI",
                    profile.tools[0] if profile.tools else "Docker"]

    personalised_questions = []

    for idx, item in enumerate(target_items, start=1):
        print(f"\n[Probe {idx + 1}] Generating live personalised question for: '{item}'...")
        t0_q = time.perf_counter()
        pq = planner._generate_personalised_question(
            role="Software Developer",
            profile_item=item,
            target_diff_val=2,
            bank_questions=bank_questions,
            all_profile_items=profile_items
        )
        q_latency_ms = (time.perf_counter() - t0_q) * 1000

        assert pq is not None, f"Failed to generate valid personalised question for {item}"
        print(f"  Latency: {q_latency_ms:.1f} ms")
        print(f"  Question: \"{pq.text}\"")
        print(f"  Ideal Points: {pq.ideal_points}")
        print(f"  Word Count: {len(pq.text.split())} words")
        print(f"  Source: {pq.source}")

        # Programmatic checks on question
        is_valid = validate_personalised_question(pq.text, bank_questions, profile_items)
        print(f"  Programmatic check {idx + 1} (Question Validation): {'PASS' if is_valid else 'FAIL'}")
        assert is_valid, f"Personalised question failed validation: {pq.text}"
        assert pq.source == "personalised", "Question source is not 'personalised'"
        personalised_questions.append((pq, q_latency_ms))

    # -------------------------------------------------------------------------
    # Token Consumption Check from call_logs
    # -------------------------------------------------------------------------
    from backend.db.database import SessionLocal
    from backend.db.models import CallLog
    db = SessionLocal()
    try:
        # Fetch the most recent call logs
        recent_logs = db.query(CallLog).order_by(CallLog.id.desc()).limit(10).all()
        # Filter to recent profile_extract and cross_question calls
        probe_logs = [log for log in recent_logs if log.call_type in ("profile_extract", "cross_question")][:3]
        tokens_in_probe = sum(log.total_tokens for log in probe_logs if log.total_tokens)
        print(f"\n[Token Reconciliation] Recent probe calls logged: {len(probe_logs)}")
        for log in probe_logs:
            print(f"  - Provider: {log.provider} | Model: {log.model} | Call Type: {log.call_type} | Tokens: {log.total_tokens} | Latency: {log.latency_ms:.1f}ms")
        print(f"Total Tokens Consumed in Probe: {tokens_in_probe} tokens (Budget limit: 8,000 tokens)")
        assert tokens_in_probe <= 8000, f"Token budget exceeded: {tokens_in_probe} > 8000"
        print("  Programmatic check 4 (Token Budget <= 8,000): PASS")
    finally:
        db.close()

    total_time_s = time.perf_counter() - t_start
    print(f"\nAll live probes completed successfully in {total_time_s:.2f}s (PASS).")
    print("=" * 80)

if __name__ == "__main__":
    main()
