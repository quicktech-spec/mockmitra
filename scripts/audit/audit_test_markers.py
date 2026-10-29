import os
import ast

tests_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "tests")
files = [f for f in os.listdir(tests_dir) if f.startswith("test_") and f.endswith(".py")]

print(f"Auditing markers in {len(files)} test files...")
for fname in sorted(files):
    fpath = os.path.join(tests_dir, fname)
    with open(fpath, "r", encoding="utf-8") as f:
        content = f.read()
    
    has_live = "@pytest.mark.live" in content
    has_e2e = "@pytest.mark.e2e" in content
    has_groq_call = "client.generate" in content or "evaluator.evaluate_answer" in content or "transcribe" in content
    uses_mock = "mock" in content.lower() or "patch" in content or "unittest.mock" in content
    
    marks = []
    if has_live: marks.append("live")
    if has_e2e: marks.append("e2e")
    mark_str = ", ".join(marks) if marks else "offline/unmarked"
    
    print(f"{fname:<40} | marks: {mark_str:<15} | live_calls: {has_groq_call!s:<5} | mocks: {uses_mock!s:<5}")
