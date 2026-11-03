"""
tests/test_collect_overnight.py

Tests for scripts/collect_overnight.py:
1. Verifies collect_overnight_data handles a missing report file gracefully by marking it "NOT RUN".
2. Verifies collect_overnight_data parses existing reports into markdown table with N1..N8.
"""

import os
import sys
import pytest
from pathlib import Path

# Add project root to path
REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from scripts.collect_overnight import collect_overnight_data, parse_report_status


def test_missing_report_file_handled_gracefully(tmp_path):
    """Missing report files should be reported as NOT RUN without crashing."""
    # Create empty directory with only N1-report.md
    n1_file = tmp_path / "N1-report.md"
    n1_file.write_text("# N1 Report\nBaseline: **GREEN** (200 passed)\nAll tasks passed\n", encoding="utf-8")

    # Run collect_overnight_data on this directory
    summary = collect_overnight_data(overnight_dir=str(tmp_path))

    assert summary is not None
    assert "| **N1** |" in summary
    assert "| **N2** |" in summary
    assert "NOT RUN" in summary
    assert "Report file missing" in summary


def test_collect_overnight_real_reports():
    """Real docs/overnight reports should all parse into valid statuses."""
    summary = collect_overnight_data()

    assert "# Overnight Execution Summary (Prompts N1 - N8)" in summary
    for prompt_id in ["N1", "N2", "N3", "N4", "N5", "N6", "N7", "N8"]:
        assert f"| **{prompt_id}** |" in summary
    assert "Deduplicated NEEDS HUMAN Review Items" in summary
    assert "Five Biggest Remaining Risks" in summary
