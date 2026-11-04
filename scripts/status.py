#!/usr/bin/env python3
"""
scripts/status.py
Status & Performance Scorecard Generator for Prompt S1.
Reads and prints docs/status/SCORECARD.md or runs status validation.
"""

import os
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCORECARD_PATH = os.path.join(REPO_ROOT, "docs", "status", "SCORECARD.md")

def main():
    if not os.path.exists(SCORECARD_PATH):
        print(f"ERROR: Scorecard not found at {SCORECARD_PATH}", file=sys.stderr)
        sys.exit(1)
    
    with open(SCORECARD_PATH, "r", encoding="utf-8") as f:
        content = f.read()
    
    print(content)

if __name__ == "__main__":
    main()
