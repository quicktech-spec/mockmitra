import os
import yaml
import pytest
from backend.interview.roles import get_supported_roles, resolve_role

def test_no_greeting_or_intro_in_bank_main_questions():
    """Fails if any main question across any question bank starts with a greeting or asks for an introduction."""
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    qdir = os.path.join(base_dir, "data", "questions")
    
    greetings = ("hello", "welcome", "hi ", "hi!", "hi,", "good morning", "good afternoon")
    intro_phrases = ("introduce yourself", "introduce yourself,", "introduce yourself.")

    violations = []
    for f in os.listdir(qdir):
        if not f.endswith(".yaml"):
            continue
        p = os.path.join(qdir, f)
        with open(p, "r", encoding="utf-8") as yf:
            data = yaml.safe_load(yf) or {}
        for lvl_name, lvl_data in data.get("levels", {}).items():
            for idx, q_text in enumerate(lvl_data.get("main_questions", []), 1):
                ql = q_text.lower().strip()
                if any(ql.startswith(g) for g in greetings):
                    violations.append(f"{f} [{lvl_name}] Q{idx} starts with greeting: '{q_text}'")
                if any(ip in ql for ip in intro_phrases):
                    violations.append(f"{f} [{lvl_name}] Q{idx} contains introduction request: '{q_text}'")

    assert not violations, f"Greeting/intro violations found in main questions:\n" + "\n".join(violations)


def test_role_picker_uses_canonical_roles_and_excludes_hr():
    """Verifies that /roles only exposes canonical roles with banks, excluding HR."""
    roles = get_supported_roles()
    role_ids = [r["id"] for r in roles]
    role_names = [r["display_name"].lower() for r in roles]

    # HR must NOT be offered while it has no bank
    assert "hr" not in role_ids
    assert "human_resources" not in role_ids
    assert "hr" not in role_names
    assert "human resources" not in role_names

    # All 6 canonical roles must be present
    assert "bank_po" in role_ids
    assert "customer_support" in role_ids
    assert "sales_executive" in role_ids
    assert "software_developer" in role_ids
    assert "staff_nurse" in role_ids
    assert "teacher" in role_ids

    # Unknown role HR is rejected
    assert resolve_role("HR") is None
    assert resolve_role("Human Resources") is None
