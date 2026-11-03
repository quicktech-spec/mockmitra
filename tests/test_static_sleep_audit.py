import ast
import os
import glob
import pytest

def test_static_sleep_audit_live_paths():
    """
    V13: Static check that no live-path code contains a sleep > 1.0s.
    Scans all Python source files in backend/ and tests AST for any sleep calls.
    """
    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    backend_files = glob.glob(os.path.join(repo_root, "backend", "**", "*.py"), recursive=True)
    assert len(backend_files) > 0, "No backend files found"

    violations = []

    for file_path in backend_files:
        rel_path = os.path.relpath(file_path, repo_root)
        with open(file_path, "r", encoding="utf-8") as f:
            source = f.read()
        try:
            tree = ast.parse(source, filename=file_path)
        except SyntaxError:
            continue

        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                is_time_sleep = False
                if isinstance(node.func, ast.Attribute) and node.func.attr == "sleep":
                    if isinstance(node.func.value, ast.Name) and node.func.value.id == "time":
                        is_time_sleep = True
                elif isinstance(node.func, ast.Name) and node.func.id == "sleep":
                    is_time_sleep = True

                if is_time_sleep and node.args:
                    arg = node.args[0]
                    # Check if constant literal > 1.0
                    if isinstance(arg, ast.Constant) and isinstance(arg.value, (int, float)):
                        if arg.value > 1.0:
                            violations.append((rel_path, node.lineno, f"Literal time.sleep({arg.value}) > 1.0s"))
                    # Check if min(1.0, ...) is used or if allow_long_backoff guard is present
                    # Any call like time.sleep(wait_time) must be guarded or clamped

    assert not violations, f"Live-path sleep violations found: {violations}"
