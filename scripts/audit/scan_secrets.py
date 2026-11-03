"""
scripts/audit/scan_secrets.py

Searches git history and the working tree for secret and API key patterns.
Patterns detected:
- Groq API keys (gsk_...)
- Google API keys (AIza...)
- OpenAI / generic API keys (sk-...)
- Bearer tokens (Bearer ...)
- Long hex/base64 strings assigned near KEY/TOKEN/SECRET

NEVER prints the matched secret values.
Reports only: Commit Hash | File Path | Pattern Name
"""

import os
import sys
import subprocess
import re
from typing import List, Tuple, Dict, Set

PATTERNS = {
    "Groq Key (gsk_)": re.compile(r"gsk_[a-zA-Z0-9_\-]{16,}"),
    "Google API Key (AIza)": re.compile(r"AIza[0-9A-Za-z_\-]{20,}"),
    "OpenAI Key (sk-)": re.compile(r"sk-[a-zA-Z0-9_\-]{16,}"),
    "Bearer Token": re.compile(r"Bearer\s+[a-zA-Z0-9_\-\.]{16,}", re.IGNORECASE),
    "Token/Key Assignment": re.compile(r"(?i)(?:key|token|secret|password)\s*[:=]\s*['\"][0-9a-zA-Z\-_]{20,}['\"]"),
}

EXCLUDE_DIRS = {
    ".git",
    ".venv",
    "venv",
    "node_modules",
    ".pytest_cache",
    "__pycache__",
    "models",
    "dist",
    "build",
}

EXCLUDE_FILES = {
    ".env",  # Local developer environment file (git-ignored)
}

def scan_git_history(repo_root: str) -> List[Tuple[str, str, str]]:
    """Scans git diff history for secrets in commits."""
    results: List[Tuple[str, str, str]] = []
    try:
        proc = subprocess.run(
            ["git", "log", "-p", "--all", "--full-history"],
            cwd=repo_root,
            capture_output=True,
            text=True,
            errors="replace",
        )
        if proc.returncode != 0:
            return results

        current_commit = "UNKNOWN"
        current_file = "UNKNOWN"

        for line in proc.stdout.splitlines():
            if line.startswith("commit "):
                current_commit = line.split()[1][:10]
            elif line.startswith("+++ b/"):
                current_file = line[6:].strip()
            elif line.startswith("+") and not line.startswith("+++"):
                added_line = line[1:]
                for pat_name, regex in PATTERNS.items():
                    if regex.search(added_line):
                        results.append((current_commit, current_file, pat_name))
    except Exception as e:
        print(f"[Error] Git history scan failed: {e}", file=sys.stderr)

    return results

def scan_working_tree(repo_root: str) -> List[Tuple[str, str, str]]:
    """Scans current files in the working directory (excluding ignored dirs and .env)."""
    results: List[Tuple[str, str, str]] = []

    for root, dirs, files in os.walk(repo_root):
        # Exclude directories
        dirs[:] = [d for d in dirs if d not in EXCLUDE_DIRS and not d.startswith(".")]

        for f in files:
            if f in EXCLUDE_FILES or f.endswith(".pyc") or f.endswith(".png") or f.endswith(".onnx"):
                continue

            rel_file = os.path.relpath(os.path.join(root, f), repo_root).replace("\\", "/")
            full_path = os.path.join(root, f)

            try:
                with open(full_path, "r", encoding="utf-8", errors="ignore") as fh:
                    for line in fh:
                        for pat_name, regex in PATTERNS.items():
                            if regex.search(line):
                                results.append(("WORKING_TREE", rel_file, pat_name))
            except Exception:
                pass

    return results

def main():
    repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))

    print("=" * 80)
    print("SECRET SCAN AUDIT REPORT (WORKING TREE & GIT HISTORY)")
    print("=" * 80)

    git_matches = scan_git_history(repo_root)
    tree_matches = scan_working_tree(repo_root)

    # Deduplicate entries: (commit/ref, file, pattern)
    unique_git: Set[Tuple[str, str, str]] = set(git_matches)
    unique_tree: Set[Tuple[str, str, str]] = set(tree_matches)

    print(f"\n1. Git Commit History Matches: {len(unique_git)}")
    if unique_git:
        for commit, file_path, pat in sorted(unique_git):
            print(f"   [GIT COMMIT] {commit} | File: {file_path:<40} | Pattern: {pat}")
    else:
        print("   No secret patterns found in git history.")

    print(f"\n2. Working Tree Matches: {len(unique_tree)}")
    if unique_tree:
        for ref, file_path, pat in sorted(unique_tree):
            print(f"   [{ref}]        File: {file_path:<40} | Pattern: {pat}")
    else:
        print("   No secret patterns found in working tree.")

    print("\n" + "=" * 80)
    print("AUDIT FINDINGS SUMMARY (VALUES REDACTED)")
    print("=" * 80)

    # Classify matches
    # Real risk vs test fixtures (e.g. tests/test_call_logger.py fake keys)
    test_matches = [m for m in (unique_git | unique_tree) if "test" in m[1].lower() or "mock" in m[1].lower()]
    prod_matches = [m for m in (unique_git | unique_tree) if m not in test_matches]

    print(f"Total Test Fixture Matches (synthetic test keys): {len(test_matches)}")
    print(f"Total Non-Test Matches (requires security review):  {len(prod_matches)}")

    if prod_matches:
        print("\n[NEEDS HUMAN] Security Review & Key Rotation Advice:")
        print("The following non-test files in git history or working tree matched key-like patterns:")
        for ref, f, pat in sorted(prod_matches):
            print(f"  - Ref: {ref} | File: {f} | Pattern: {pat}")
        print("\nAdvice: If any of these commits contained active production credentials,")
        print("immediately revoke and rotate them in the Groq/Google Cloud console.")
        print("Do NOT rewrite public git history unless coordinated with the team.")
    else:
        print("\n[PASS] No non-test credentials detected in working tree or git history.")

    print("=" * 80)
    sys.exit(0)

if __name__ == "__main__":
    main()
