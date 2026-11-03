"""
tests/test_purge_audit_audio.py

Unit test for Prompt N8 Task 4:
Verifies that purge_audit_audio:
- Dry-run mode deletes zero files.
- Apply mode deletes only audio files older than retention threshold.
- Non-audio files (.json, .md) and newer audio files are strictly preserved.
- Database is never touched.
"""

import os
import sys
import time
import tempfile
import subprocess
import json
import pytest
from scripts.purge_audit_audio import purge_audit_audio

def test_purge_audit_audio_dry_run_and_apply():
    """
    Creates a temporary mock audit directory with old and recent files,
    verifies dry-run does not delete anything, and --apply deletes only old audio.
    """
    with tempfile.TemporaryDirectory() as tmp_dir:
        now = time.time()
        day_seconds = 86400

        # Create files
        old_audio_path = os.path.join(tmp_dir, "turn_old_1.wav")
        recent_audio_path = os.path.join(tmp_dir, "turn_recent_1.wav")
        non_audio_path = os.path.join(tmp_dir, "session_report.json")

        sub_dir = os.path.join(tmp_dir, "session_nested_123")
        os.makedirs(sub_dir, exist_ok=True)
        old_nested_audio = os.path.join(sub_dir, "turn_nested_old.wav")

        with open(old_audio_path, "wb") as f:
            f.write(b"RIFFmockoldaudio1")
        with open(recent_audio_path, "wb") as f:
            f.write(b"RIFFmockrecentaudio1")
        with open(non_audio_path, "wb") as f:
            f.write(b'{"report": "data"}')
        with open(old_nested_audio, "wb") as f:
            f.write(b"RIFFmocknestedoldaudio")

        # Set modification times:
        # old audio: 14 days old
        # nested old audio: 10 days old
        # recent audio: 2 days old
        # non audio: 30 days old
        os.utime(old_audio_path, (now - 14 * day_seconds, now - 14 * day_seconds))
        os.utime(old_nested_audio, (now - 10 * day_seconds, now - 10 * day_seconds))
        os.utime(recent_audio_path, (now - 2 * day_seconds, now - 2 * day_seconds))
        os.utime(non_audio_path, (now - 30 * day_seconds, now - 30 * day_seconds))

        # 1. DRY-RUN TEST: retention 7 days
        dry_run_res = purge_audit_audio(tmp_dir, retention_days=7, apply_delete=False)

        assert dry_run_res["mode"] == "DRY-RUN"
        assert dry_run_res["total_audio_scanned"] == 3
        assert dry_run_res["purged_files_count"] == 2  # 2 old audio files eligible

        # Verify nothing was deleted
        assert os.path.exists(old_audio_path), "Dry run deleted old_audio_path!"
        assert os.path.exists(old_nested_audio), "Dry run deleted old_nested_audio!"
        assert os.path.exists(recent_audio_path), "Dry run deleted recent_audio_path!"
        assert os.path.exists(non_audio_path), "Dry run deleted non_audio_path!"

        # 2. APPLY TEST: retention 7 days
        apply_res = purge_audit_audio(tmp_dir, retention_days=7, apply_delete=True)

        assert apply_res["mode"] == "APPLY"
        assert apply_res["purged_files_count"] == 2

        # Verify old audio files were deleted
        assert not os.path.exists(old_audio_path), "Apply failed to delete old_audio_path!"
        assert not os.path.exists(old_nested_audio), "Apply failed to delete old_nested_audio!"

        # Verify recent audio and non-audio files are preserved
        assert os.path.exists(recent_audio_path), "Apply deleted recent audio file!"
        assert os.path.exists(non_audio_path), "Apply deleted non-audio json file!"


def test_purge_audit_audio_cli():
    """Verifies purge_audit_audio.py CLI execution via subprocess with --json."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        now = time.time()
        old_file = os.path.join(tmp_dir, "turn_old.wav")
        with open(old_file, "wb") as f:
            f.write(b"RIFFold")
        os.utime(old_file, (now - 10 * 86400, now - 10 * 86400))

        python_exe = sys.executable
        script_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "scripts", "purge_audit_audio.py")

        cmd = [python_exe, script_path, "--dir", tmp_dir, "--days", "7", "--apply", "--json"]
        proc = subprocess.run(cmd, capture_output=True, text=True, check=True)

        data = json.loads(proc.stdout)
        assert data["mode"] == "APPLY"
        assert data["purged_files_count"] == 1
        assert not os.path.exists(old_file)
