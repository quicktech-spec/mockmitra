import os
import sys

base_dir = r"C:\Users\shubh\Documents\ai-interviewer"

checklist = [
    ("Planner (role + CV)", "backend/interview/planner.py"),
    ("per-answer evaluator with 1-5 rubric and quoted evidence", "backend/interview/evaluator.py"),
    ("decision engine in plain code with score thresholds", "backend/interview/decision_engine.py"),
    ("config.yaml for thresholds", "config.yaml"),
    ("question_bank.json with 40 questions", "data/question_bank.json"),
    ("docs/rubric.md", "docs/rubric.md"),
    ("golden set and error-checking harness", "data/golden_set.json"),
    ("organization_id on every table", "backend/db/models.py"),
    ("logging of provider/tokens/latency/cost for each LLM call", "backend/llm/client.py"),
    ("consent screen and delete-my-data", "backend/api/privacy.py"),
    ("AGENTS.md", "AGENTS.md"),
    ("README with PowerShell commands", "README.md"),
    ("docs/architecture and interview-logic", "docs/architecture.md"),
    ("web UI", "frontend/index.html"),
    ("WebSocket audio", "backend/api/websocket.py"),
    ("VAD end-of-speech detection", "backend/audio/vad.py"),
    ("barge-in", "backend/audio/barge_in.py"),
    ("Ollama fallback adapter", "backend/llm/ollama_adapter.py"),
]

print("=" * 70)
print("CHECKLIST AUDIT AGAINST MASTER PLAN")
print("=" * 70)

for item_name, rel_path in checklist:
    full_path = os.path.join(base_dir, rel_path)
    exists = os.path.exists(full_path)
    
    # Specific inspection for partial items
    status = "NOT BUILT"
    notes = ""

    if item_name == "organization_id on every table":
        if os.path.exists(full_path):
            with open(full_path, "r", encoding="utf-8") as f:
                code = f.read()
                if "organization_id" in code:
                    status = "BUILT"
                else:
                    status = "NOT BUILT"
                    notes = "Tables exist (InterviewSession, Turn, Evaluation) but lack organization_id column"
    elif item_name == "per-answer evaluator with 1-5 rubric and quoted evidence":
        if os.path.exists(full_path):
            with open(full_path, "r", encoding="utf-8") as f:
                code = f.read()
                # Check if per-answer or 1-5 rubric
                status = "PARTIAL"
                notes = "Built end-of-interview 1-10 evaluator; per-answer 1-5 rubric evaluator not built"
    elif item_name == "logging of provider/tokens/latency/cost for each LLM call":
        client_path = os.path.join(base_dir, "backend", "llm", "client.py")
        if os.path.exists(client_path):
            with open(client_path, "r", encoding="utf-8") as f:
                code = f.read()
                has_tokens = "usage" in code or "tokens" in code
                has_cost = "cost" in code
                if has_tokens and has_cost:
                    status = "BUILT"
                else:
                    status = "PARTIAL"
                    notes = f"Logs provider and latency_ms, but tokens/cost logging is missing (tokens: {has_tokens}, cost: {has_cost})"
    elif item_name == "VAD end-of-speech detection":
        stt_path = os.path.join(base_dir, "backend", "audio", "stt.py")
        if os.path.exists(stt_path):
            with open(stt_path, "r", encoding="utf-8") as f:
                code = f.read()
                status = "PARTIAL"
                notes = "Fixed duration wait_time_s / RMS silence gate; dynamic real-time VAD end-pointing not built"
    elif item_name == "Ollama fallback adapter":
        client_path = os.path.join(base_dir, "backend", "llm", "client.py")
        test_ollama = os.path.join(base_dir, "scripts", "test_ollama.py")
        if os.path.exists(test_ollama):
            status = "PARTIAL"
            notes = "Ollama test script and daemon exist, but Ollama is not integrated into MultiProviderLLMClient fallback chain"
    elif item_name == "web UI":
        fe_dir = os.path.join(base_dir, "frontend")
        if os.path.exists(fe_dir) and len(os.listdir(fe_dir)) > 0:
            status = "PARTIAL"
        else:
            status = "NOT BUILT"
            notes = "Directory frontend/ exists but is empty"
    elif item_name == "question_bank.json with 40 questions":
        data_q = os.path.join(base_dir, "data", "questions")
        if os.path.exists(data_q):
            status = "PARTIAL"
            notes = "Built YAML banks (sales_executive.yaml & software_developer.yaml, 18 questions each); question_bank.json with 40 questions not built"
    elif exists:
        status = "BUILT"
    else:
        status = "NOT BUILT"

    print(f"{item_name:<45} | {status:<10} | {rel_path} {notes}")
