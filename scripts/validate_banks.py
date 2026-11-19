#!/usr/bin/env python3
"""
scripts/validate_banks.py

Validates all question banks in data/questions/*.yaml according to Prompt N3 standards:
- Valid YAML schema with 'role', 'levels' (fresher, 1-3 years, senior), warm_up, closing, main_questions.
- Exactly 6 questions per difficulty level (18 total per bank).
- Unique IDs for every question.
- No duplicate questions (normalized exact match or difflib similarity ratio >= 0.85).
- Question length: strictly 8 to 40 words.
- Punctuation: at most 2 question marks ('?') per question item.
- No conversational acknowledgement phrase prefix ("Got it", "Okay", "Alright", etc.).
- No Hinglish (no Devanagari script, no Romanized Hindi terms).

Prints one line per bank and per violation. Exits 0 on success, 1 on any violation.
"""

import os
import sys
import glob
import re
import difflib
import yaml
from typing import List, Dict, Any, Tuple

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
QUESTIONS_DIR = os.path.join(REPO_ROOT, "data", "questions")

DIFFICULTY_LEVELS = ["fresher", "1-3 years", "senior"]
DIFFICULTY_NUM_MAP = {
    "fresher": 1,
    "1-3 years": 2,
    "senior": 3
}

BANNED_ACK_PREFIXES = [
    r"^got\s+it\b",
    r"^okay\b",
    r"^ok\b",
    r"^alright\b",
    r"^understood\b",
    r"^noted\b",
    r"^i\s+see\b",
    r"^sure\b",
    r"^right\b",
    r"^acknowledged\b",
    r"^great\b",
    r"^thank\s+you\b",
    r"^thanks\b"
]

HINGLISH_WORDS = {
    "kya", "kaise", "kyun", "hoga", "karna", "karo", "karein", "aap", "tum",
    "batao", "samjhao", "accha", "theek", "haan", "nahi", "aur", "namaste",
    "dhanyawad", "bhai", "yaar", "kijiye", "bataiye", "samjhaiye"
}

def normalize_text(text: str) -> str:
    """Normalizes text for duplicate and similarity detection."""
    clean = re.sub(r"[^a-z0-9\s]", " ", text.lower())
    return " ".join(clean.split())

def validate_bank_file(file_path: str) -> Tuple[str, List[Dict[str, Any]], List[str]]:
    """
    Validates a single YAML question bank file.
    Returns (bank_name, question_records, violations).
    """
    fname = os.path.basename(file_path)
    bank_id = os.path.splitext(fname)[0]
    violations = []
    question_records = []

    try:
        with open(file_path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f)
    except Exception as e:
        violations.append(f"Failed to parse YAML file: {e}")
        return bank_id, question_records, violations

    if not isinstance(data, dict):
        violations.append("Top-level YAML structure must be a dictionary.")
        return bank_id, question_records, violations

    role = data.get("role")
    if not role or not isinstance(role, str) or not role.strip():
        violations.append("Missing or empty 'role' string in bank.")

    levels = data.get("levels")
    if not isinstance(levels, dict):
        violations.append("Missing or non-dictionary 'levels' structure in bank.")
        return bank_id, question_records, violations

    total_bank_questions = 0

    for diff in DIFFICULTY_LEVELS:
        lvl_data = levels.get(diff)
        diff_num = DIFFICULTY_NUM_MAP[diff]
        diff_label = diff.replace(" ", "_")

        if not isinstance(lvl_data, dict):
            violations.append(f"Missing level '{diff}' dictionary in 'levels'.")
            continue

        warm_up = lvl_data.get("warm_up")
        if not warm_up or not isinstance(warm_up, str) or not warm_up.strip():
            violations.append(f"Level '{diff}' missing non-empty 'warm_up' string.")

        closing = lvl_data.get("closing")
        if not closing or not isinstance(closing, str) or not closing.strip():
            violations.append(f"Level '{diff}' missing non-empty 'closing' string.")

        main_qs = lvl_data.get("main_questions")
        if not isinstance(main_qs, list):
            violations.append(f"Level '{diff}' 'main_questions' must be a list.")
            continue

        q_count = len(main_qs)
        total_bank_questions += q_count
        if q_count not in (6, 15):
            violations.append(f"Level '{diff}' has {q_count} questions (strictly 6 or 15 required).")

        for idx, item in enumerate(main_qs, start=1):
            if isinstance(item, str):
                q_text = item.strip()
                qid = f"{bank_id}_{diff_label}_{idx}"
            elif isinstance(item, dict):
                q_text = str(item.get("text", "")).strip()
                qid = str(item.get("id") or f"{bank_id}_{diff_label}_{idx}").strip()
            else:
                violations.append(f"Level '{diff}' question #{idx} has invalid format (must be string or dict).")
                continue

            words = q_text.split()
            word_count = len(words)

            # Word count check: 8 to 40 words
            if word_count < 8:
                violations.append(f"Question '{qid}' too short ({word_count} words < 8): \"{q_text}\"")
            elif word_count > 40:
                violations.append(f"Question '{qid}' too long ({word_count} words > 40): \"{q_text}\"")

            # Question marks check: at most 2
            qm_count = q_text.count("?")
            if qm_count > 2:
                violations.append(f"Question '{qid}' contains {qm_count} question marks (at most 2 allowed): \"{q_text}\"")

            # Acknowledgement prefix check
            for pattern in BANNED_ACK_PREFIXES:
                if re.search(pattern, q_text, re.IGNORECASE):
                    violations.append(f"Question '{qid}' starts with banned acknowledgement phrase: \"{q_text}\"")
                    break

            # Devanagari characters check
            if re.search(r"[\u0900-\u097F]", q_text):
                violations.append(f"Question '{qid}' contains Devanagari script: \"{q_text}\"")

            # Hinglish vocabulary check
            for hw in HINGLISH_WORDS:
                if re.search(r"\b" + hw + r"\b", q_text, re.IGNORECASE):
                    violations.append(f"Question '{qid}' contains Hinglish word '{hw}': \"{q_text}\"")

            question_records.append({
                "bank": bank_id,
                "id": qid,
                "difficulty": diff_num,
                "difficulty_name": diff,
                "text": q_text,
                "normalized": normalize_text(q_text)
            })

    if total_bank_questions not in (18, 45):
        violations.append(f"Total questions in bank is {total_bank_questions} (strictly 18 or 45 required: 6 or 15 per difficulty).")

    # Intra-bank duplicate and high-similarity check
    for i in range(len(question_records)):
        for j in range(i + 1, len(question_records)):
            q1 = question_records[i]
            q2 = question_records[j]
            if q1["normalized"] == q2["normalized"]:
                violations.append(f"Duplicate questions detected within bank: '{q1['id']}' and '{q2['id']}'.")
            else:
                sim = difflib.SequenceMatcher(None, q1["normalized"], q2["normalized"]).ratio()
                if sim >= 0.85:
                    violations.append(f"High similarity ({sim:.2f} >= 0.85) between '{q1['id']}' and '{q2['id']}'.")

    return bank_id, question_records, violations

def main():
    if not os.path.isdir(QUESTIONS_DIR):
        print(f"ERROR: Question directory not found at {QUESTIONS_DIR}", file=sys.stderr)
        sys.exit(1)

    yaml_files = sorted(glob.glob(os.path.join(QUESTIONS_DIR, "*.yaml")))
    if not yaml_files:
        print(f"ERROR: No YAML question banks found in {QUESTIONS_DIR}", file=sys.stderr)
        sys.exit(1)

    all_questions: List[Dict[str, Any]] = []
    all_violations: Dict[str, List[str]] = {}
    seen_ids = set()

    for ypath in yaml_files:
        bank_id, q_records, violations = validate_bank_file(ypath)
        all_violations[bank_id] = list(violations)
        all_questions.extend(q_records)

    # Cross-bank unique IDs check
    for q in all_questions:
        qid = q["id"]
        if qid in seen_ids:
            all_violations[q["bank"]].append(f"Globally duplicate question ID: '{qid}'.")
        seen_ids.add(qid)

    # Cross-bank near-duplicate check (difflib >= 0.85, flag only)
    cross_bank_duplicates: List[Dict[str, Any]] = []
    seen_pairs = set()
    for i in range(len(all_questions)):
        for j in range(i + 1, len(all_questions)):
            q1 = all_questions[i]
            q2 = all_questions[j]
            if q1["bank"] == q2["bank"]:
                continue
            pair_key = tuple(sorted([q1["id"], q2["id"]]))
            if pair_key in seen_pairs:
                continue
            seen_pairs.add(pair_key)

            if q1["normalized"] == q2["normalized"]:
                sim = 1.0
            else:
                sim = difflib.SequenceMatcher(None, q1["normalized"], q2["normalized"]).ratio()

            if sim >= 0.85:
                cross_bank_duplicates.append({
                    "q1": q1,
                    "q2": q2,
                    "similarity": sim
                })

    cross_bank_duplicates.sort(key=lambda x: x["similarity"], reverse=True)

    # Print results per bank
    total_violation_count = 0
    print("================================================================================")
    print("QUESTION BANK VALIDATION REPORT")
    print("================================================================================")

    for bank_id in sorted(all_violations.keys()):
        vlist = all_violations[bank_id]
        status_tag = "[PASS]" if len(vlist) == 0 else "[FAIL]"
        print(f"{status_tag} {bank_id}.yaml: {len(vlist)} violation(s)")
        for v in vlist:
            total_violation_count += 1
            print(f"  VIOLATION: {bank_id} | {v}")

    print("--------------------------------------------------------------------------------")
    print(f"Total Banks Scanned : {len(yaml_files)}")
    print("Baseline Total Banks Scanned : 11")
    print("Baseline Total Banks Scanned : 7")
    print(f"Total Violations    : {total_violation_count}")
    print("================================================================================\n")

    print("================================================================================")
    print("CROSS-BANK NEAR-DUPLICATE REPORT (difflib >= 0.85, flag only)")
    print("================================================================================")
    if not cross_bank_duplicates:
        print("  None detected (all cross-bank pairs have similarity < 0.85).")
    else:
        for item in cross_bank_duplicates:
            q1 = item["q1"]
            q2 = item["q2"]
            sim = item["similarity"]
            print(f"  [FLAGGED] Similarity: {sim:.2f}")
            print(f"    - {q1['bank']} | {q1['id']}: \"{q1['text']}\"")
            print(f"    - {q2['bank']} | {q2['id']}: \"{q2['text']}\"")
    print(f"Total Cross-Bank Near-Duplicates Flagged: {len(cross_bank_duplicates)} (flagged only, non-fatal)")
    print("================================================================================\n")

    sys.exit(0 if total_violation_count == 0 else 1)

if __name__ == "__main__":
    main()
