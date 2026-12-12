"""
tests/acceptance/framework.py

Core test harness, data models, log interceptor, and report generation utilities
for the final full-system acceptance test suite (Prompt N10).
"""

import os
import sys
import time
import json
import yaml
import logging
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field, asdict

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
MAP_PATH = os.path.join(REPO_ROOT, "tests", "acceptance", "component_map.yaml")

# Ring buffer log handler to capture recent logs
class RingBufferLogHandler(logging.Handler):
    def __init__(self, capacity: int = 150):
        super().__init__()
        self.capacity = capacity
        self.buffer: List[str] = []

    def emit(self, record):
        try:
            msg = self.format(record)
            # Ensure no secret keys ever leak into log buffer
            for token in ["gsk_", "AIza", "Bearer "]:
                if token in msg:
                    parts = msg.split(token)
                    msg = parts[0] + token + "[REDACTED]"
            self.buffer.append(msg)
            if len(self.buffer) > self.capacity:
                self.buffer.pop(0)
        except Exception:
            pass

    def get_recent(self, n: int = 20, filter_substr: Optional[str] = None) -> List[str]:
        if filter_substr:
            filtered = [l for l in self.buffer if filter_substr in l]
            return filtered[-n:]
        return self.buffer[-n:]

log_handler = RingBufferLogHandler()
log_handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s"))
root_logger = logging.getLogger()
root_logger.addHandler(log_handler)

@dataclass
class TestRecord:
    id: str
    requirement_id: str
    component: str
    layer: str
    purpose: str
    status: str  # "PASS", "FAIL", "SKIPPED(<reason>)"
    expected: str
    actual: str
    evidence: str
    failing_assertion: Optional[str] = None
    mapped_files: List[str] = field(default_factory=list)
    recent_logs: List[str] = field(default_factory=list)
    session_call_logs: List[Dict[str, Any]] = field(default_factory=list)
    tokens_used: int = 0
    duration_s: float = 0.0

def load_component_map() -> Dict[str, Any]:
    if os.path.exists(MAP_PATH):
        try:
            with open(MAP_PATH, "r", encoding="utf-8") as f:
                return yaml.safe_load(f) or {}
        except Exception:
            pass
    return {}

COMPONENT_MAP = load_component_map()

def get_mapped_files(component: str) -> List[str]:
    entry = COMPONENT_MAP.get(component, {})
    return entry.get("files", [])

def print_test_record(r: TestRecord):
    """Prints test result line according to prompt specification."""
    print(f"{r.id} | {r.status} | {r.expected} | {r.actual} | {r.evidence}")
    if r.status.startswith("FAIL"):
        print(f"  [FAIL DETAILS for {r.id}]")
        if r.failing_assertion:
            print(f"    First Failing Assertion: {r.failing_assertion}")
        print(f"    Expected: {r.expected}")
        print(f"    Actual:   {r.actual}")
        print(f"    Mapped Files: {', '.join(r.mapped_files) if r.mapped_files else 'None'}")
        if r.recent_logs:
            print(f"    Last {len(r.recent_logs)} Relevant Log Lines:")
            for l in r.recent_logs:
                print(f"      {l}")
        if r.session_call_logs:
            print(f"    Session call_logs entries ({len(r.session_call_logs)} rows):")
            for c in r.session_call_logs:
                # Never print key
                clean_entry = {k: v for k, v in c.items() if "key" not in k.lower() and "token" != k.lower()}
                print(f"      {clean_entry}")

LAYER_ORDER = ["L0", "L1", "L2", "L3", "L4", "L5", "L6"]

def analyze_first_failing_layer(records: List[TestRecord]) -> List[str]:
    """
    Computes first-failing-layer localisation:
    If a higher layer fails, lists lower-layer tests covering the same component.
    """
    insights = []
    component_by_layer: Dict[str, Dict[str, List[TestRecord]]] = {l: {} for l in LAYER_ORDER}
    for r in records:
        if r.layer in component_by_layer:
            component_by_layer[r.layer].setdefault(r.component, []).append(r)

    failing_records = [r for r in records if r.status.startswith("FAIL")]
    for fail_r in failing_records:
        current_layer_idx = LAYER_ORDER.index(fail_r.layer) if fail_r.layer in LAYER_ORDER else -1
        lower_results = []
        for l_idx in range(current_layer_idx):
            l_name = LAYER_ORDER[l_idx]
            same_comp_tests = component_by_layer[l_name].get(fail_r.component, [])
            for s_test in same_comp_tests:
                lower_results.append(s_test)

        if lower_results:
            passed_lower = [t for t in lower_results if t.status == "PASS"]
            failed_lower = [t for t in lower_results if t.status.startswith("FAIL")]
            if passed_lower and not failed_lower:
                insights.append(
                    f"Test {fail_r.id} ({fail_r.component}) fails at {fail_r.layer}, but earlier {passed_lower[0].layer} "
                    f"contracts for '{fail_r.component}' PASSED => problem is in integration glue/timing/orchestration, "
                    f"not in isolated component contract. Look at: {', '.join(fail_r.mapped_files)}"
                )
            elif failed_lower:
                insights.append(
                    f"Test {fail_r.id} ({fail_r.component}) fails at {fail_r.layer}, and earlier {failed_lower[0].layer} "
                    f"test ({failed_lower[0].id}) ALSO FAILED => root cause is upstream in component contract. "
                    f"Look at: {', '.join(failed_lower[0].mapped_files)}"
                )
        else:
            insights.append(
                f"Test {fail_r.id} fails at {fail_r.layer} (no lower layer contract for '{fail_r.component}'). "
                f"Inspect: {', '.join(fail_r.mapped_files)}"
            )
    return insights

REQUIREMENTS_DESCRIPTIONS = {
    "R01": "score out of 10 per question and per dimension",
    "R02": "all N planned questions listed",
    "R03": "unanswered = 0/10 and counted in the headline",
    "R04": "strengths, improvements and coaching never empty",
    "R05": "exactly one cross-question per scorable main answer",
    "R06": ">= 3 s silence before the answer is treated as finished",
    "R07": "response speed targets",
    "R08": "neutral acknowledgements only",
    "R09": "role selection incl. HR and draft-bank disclosure",
    "R10": "difficulty modes",
    "R11": "scoring fairness bands and ordering",
    "R12": "prompt-injection resistance",
    "R13": "provider failure resilience",
    "R14": "no secrets in logs/UI",
    "R15": "report export/print",
    "R16": "persistence across restart",
    "R17": "concurrency",
    "R18": "accessibility/mobile layout",
    "R19": "retention and launcher",
    "R20": "practice history, persistence and deletion",
    "R21": "resume / JD personalisation and privacy"
}

def generate_traceability_table(records: List[TestRecord]) -> str:
    """Generates traceability markdown matrix mapping R01..R21 to tests."""
    lines = []
    lines.append("| Req ID | Requirement Description | Proving Tests | Status | First Failing Test |")
    lines.append("| :--- | :--- | :--- | :--- | :--- |")

    req_map: Dict[str, List[TestRecord]] = {f"R{i:02d}": [] for i in range(1, 22)}
    for r in records:
        req_id = r.requirement_id
        if req_id in req_map:
            req_map[req_id].append(r)

    for req_id in sorted(req_map.keys()):
        desc = REQUIREMENTS_DESCRIPTIONS.get(req_id, "Unknown requirement")
        proving = req_map[req_id]
        if not proving:
            lines.append(f"| **{req_id}** | {desc} | *None* | **UNCOVERED** | - |")
            continue

        test_ids_str = ", ".join([f"`{t.id}`" for t in proving])
        failing = [t for t in proving if t.status.startswith("FAIL")]
        skipped = [t for t in proving if t.status.startswith("SKIPPED")]
        if failing:
            status = "**FAIL**"
            first_fail = f"`{failing[0].id}`"
        elif skipped and len(skipped) == len(proving):
            status = "SKIPPED"
            first_fail = f"`{skipped[0].id}`"
        else:
            status = "PASS"
            first_fail = "-"

        lines.append(f"| **{req_id}** | {desc} | {test_ids_str} | {status} | {first_fail} |")

    return "\n".join(lines)

def generate_backlog(records: List[TestRecord]) -> List[Dict[str, str]]:
    """Generates ranked backlog items from failed, skipped, not-built or uncovered tests."""
    items = []

    # Check for UNCOVERED requirements across R01..R21
    req_map: Dict[str, List[TestRecord]] = {f"R{i:02d}": [] for i in range(1, 22)}
    for r in records:
        req_id = r.requirement_id
        if req_id in req_map:
            req_map[req_id].append(r)

    for req_id, proving in sorted(req_map.items()):
        if not proving:
            desc = REQUIREMENTS_DESCRIPTIONS.get(req_id, "Unknown requirement")
            items.append({
                "test_id": f"REQ-{req_id}",
                "severity": "blocker",
                "component": "uncovered_requirement",
                "files": "tests/acceptance/",
                "summary": f"Requirement {req_id} ({desc}) is UNCOVERED (has no proving test)",
                "suggested_prompt": f"Implement acceptance tests for requirement {req_id}: {desc}"
            })

    non_passing = [r for r in records if not r.status == "PASS"]
    for r in non_passing:
        if r.status.startswith("FAIL"):
            if r.layer in ("L0", "L1") or "S1" in r.id or "S2" in r.id:
                sev = "blocker"
            elif r.layer in ("L2", "L3", "L4"):
                sev = "major"
            else:
                sev = "minor"
        elif r.status.startswith("NOT BUILT"):
            sev = "major"
        else:
            # SKIPPED
            sev = "minor" if "offline" in r.status.lower() or "not specified" in r.status.lower() else "major"

        files_str = ", ".join(r.mapped_files) if r.mapped_files else "backend/config.py"
        if r.status.startswith("FAIL"):
            next_prompt = f"Diagnose and fix {r.component} failure in {r.id}"
        elif r.status.startswith("NOT BUILT"):
            next_prompt = f"Build missing artifact/feature for {r.component} ({r.id})"
        else:
            next_prompt = f"Run live verification for {r.component} contract ({r.id})"
        items.append({
            "test_id": r.id,
            "severity": sev,
            "component": r.component,
            "files": files_str,
            "summary": f"{r.purpose} (Actual: {r.actual}; Expected: {r.expected})",
            "suggested_prompt": next_prompt
        })

    # Sort blocker > major > minor
    sev_rank = {"blocker": 0, "major": 1, "minor": 2}
    items.sort(key=lambda x: sev_rank.get(x["severity"], 3))
    return items
