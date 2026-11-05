"""
scripts/generate_review_sheet.py

Regenerates docs/question-bank-review-sheet.csv containing all question items
across all question banks in data/questions/*.yaml.
Columns: bank, id, difficulty, text, reviewer_ok (blank), comment (blank)
"""

import os
import glob
import csv
import yaml

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
QUESTIONS_DIR = os.path.join(REPO_ROOT, "data", "questions")
OUTPUT_CSV = os.path.join(REPO_ROOT, "docs", "question-bank-review-sheet.csv")

DIFFICULTY_LEVELS = [
    ("fresher", 1),
    ("1-3 years", 2),
    ("senior", 3)
]

def generate_sheet():
    yaml_files = sorted(glob.glob(os.path.join(QUESTIONS_DIR, "*.yaml")))
    rows = []

    for ypath in yaml_files:
        bank_id = os.path.splitext(os.path.basename(ypath))[0]
        with open(ypath, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}

        levels = data.get("levels", {})
        for diff_name, diff_num in DIFFICULTY_LEVELS:
            lvl_data = levels.get(diff_name, {})
            main_qs = lvl_data.get("main_questions", [])
            diff_label = diff_name.replace(" ", "_")

            for idx, item in enumerate(main_qs, start=1):
                if isinstance(item, dict):
                    q_text = str(item.get("text", "")).strip()
                    qid = str(item.get("id") or f"{bank_id}_{diff_label}_{idx}").strip()
                else:
                    q_text = str(item).strip()
                    qid = f"{bank_id}_{diff_label}_{idx}"

                rows.append({
                    "bank": bank_id,
                    "id": qid,
                    "difficulty": diff_num,
                    "text": q_text,
                    "reviewer_ok": "",
                    "comment": ""
                })

    with open(OUTPUT_CSV, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=["bank", "id", "difficulty", "text", "reviewer_ok", "comment"]
        )
        writer.writeheader()
        writer.writerows(rows)

    print(f"Successfully generated {OUTPUT_CSV} with {len(rows)} questions across {len(yaml_files)} banks.")

if __name__ == "__main__":
    generate_sheet()
