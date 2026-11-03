"""
tests/test_launcher_syntax.py

Test for Prompt N8 Task 5:
PowerShell syntax parse of start.ps1 using PowerShell's native language parser
and [scriptblock]::Create.
"""

import os
import subprocess
import pytest

def test_powershell_syntax_start_ps1():
    """
    Validates that start.ps1 has clean PowerShell syntax without errors
    using [System.Management.Automation.Language.Parser] and [scriptblock]::Create.
    """
    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    start_ps1_path = os.path.join(repo_root, "start.ps1")
    assert os.path.exists(start_ps1_path), "start.ps1 does not exist"

    ps_code = f"""
    $scriptPath = '{start_ps1_path.replace("\\", "/")}'
    $raw = Get-Content -LiteralPath $scriptPath -Raw
    $tokens = $null
    $errors = $null
    $ast = [System.Management.Automation.Language.Parser]::ParseInput($raw, [ref]$tokens, [ref]$errors)
    if ($errors -and $errors.Count -gt 0) {{
        $errors | ForEach-Object {{ Write-Host "PARSE_ERROR: $($_.Message)" }}
        exit 1
    }}
    $null = [scriptblock]::Create($raw)
    Write-Host "SYNTAX_VALID_OK"
    exit 0
    """

    cmd = ["powershell", "-NoProfile", "-NonInteractive", "-Command", ps_code]
    proc = subprocess.run(cmd, capture_output=True, text=True)

    assert proc.returncode == 0, f"PowerShell syntax validation failed:\n{proc.stdout}\n{proc.stderr}"
    assert "SYNTAX_VALID_OK" in proc.stdout
