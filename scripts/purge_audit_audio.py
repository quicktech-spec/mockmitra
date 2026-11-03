"""
scripts/purge_audit_audio.py

Purges turn audio files in data/audit_runs/ older than the configured retention period.
- Defaults to retention.audio_days from config.yaml (default: 7 days).
- Runs in DRY-RUN mode by default. Pass --apply to execute actual deletion.
- Never touches or modifies the database (preserves CallLog and Session metadata).
"""

import os
import sys
import time
import argparse
import json
from datetime import datetime, timezone, timedelta
from typing import Dict, Any, List

AUDIO_EXTENSIONS = {".wav", ".mp3", ".ogg", ".webm", ".m4a"}

def get_default_retention_days() -> int:
    """Reads retention.audio_days from config.yaml or returns 7."""
    try:
        import yaml
        repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
        config_path = os.path.join(repo_root, "config.yaml")
        if os.path.exists(config_path):
            with open(config_path, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f) or {}
                return int(data.get("retention", {}).get("audio_days", 7))
    except Exception:
        pass
    return 7

def purge_audit_audio(
    audit_dir: str,
    retention_days: int,
    apply_delete: bool = False
) -> Dict[str, Any]:
    """
    Scans audit_dir for audio files older than retention_days.
    If apply_delete is True, deletes matching files and cleans empty directories.
    Returns audit summary dictionary.
    """
    now = time.time()
    cutoff_epoch = now - (retention_days * 86400)
    cutoff_dt = datetime.fromtimestamp(cutoff_epoch, tz=timezone.utc).isoformat()

    total_scanned = 0
    eligible_files: List[Dict[str, Any]] = []
    total_bytes = 0

    if not os.path.exists(audit_dir):
        return {
            "mode": "APPLY" if apply_delete else "DRY-RUN",
            "audit_dir": audit_dir,
            "retention_days": retention_days,
            "cutoff_timestamp": cutoff_dt,
            "total_audio_scanned": 0,
            "purged_files_count": 0,
            "bytes_freed": 0,
            "files": []
        }

    for root, dirs, files in os.walk(audit_dir):
        for f in files:
            ext = os.path.splitext(f)[1].lower()
            if ext in AUDIO_EXTENSIONS:
                total_scanned += 1
                full_path = os.path.join(root, f)
                try:
                    stat = os.stat(full_path)
                    if stat.st_mtime < cutoff_epoch:
                        age_days = round((now - stat.st_mtime) / 86400, 2)
                        eligible_files.append({
                            "path": full_path,
                            "size_bytes": stat.st_size,
                            "age_days": age_days,
                            "mtime": datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc).isoformat()
                        })
                        total_bytes += stat.st_size
                except OSError:
                    pass

    deleted_count = 0
    deleted_bytes = 0

    if apply_delete:
        for item in eligible_files:
            try:
                os.remove(item["path"])
                deleted_count += 1
                deleted_bytes += item["size_bytes"]
            except OSError as err:
                item["error"] = str(err)

        # Clean empty subdirectories
        for root, dirs, files in os.walk(audit_dir, topdown=False):
            if root != audit_dir and not dirs and not files:
                try:
                    os.rmdir(root)
                except OSError:
                    pass
    else:
        deleted_count = len(eligible_files)
        deleted_bytes = total_bytes

    return {
        "mode": "APPLY" if apply_delete else "DRY-RUN",
        "audit_dir": audit_dir,
        "retention_days": retention_days,
        "cutoff_timestamp": cutoff_dt,
        "total_audio_scanned": total_scanned,
        "purged_files_count": deleted_count,
        "bytes_freed": deleted_bytes,
        "files": eligible_files
    }

def main():
    parser = argparse.ArgumentParser(description="Purge audit run turn audio older than retention threshold.")
    parser.add_argument("--days", type=int, default=None, help="Retention period in days (defaults to config.yaml)")
    parser.add_argument("--apply", action="store_true", help="Execute actual deletion (default: dry-run)")
    parser.add_argument("--dir", type=str, default=None, help="Custom audit runs directory (default: data/audit_runs)")
    parser.add_argument("--json", action="store_true", help="Output results as JSON")

    args = parser.parse_args()

    repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    audit_dir = args.dir or os.path.join(repo_root, "data", "audit_runs")
    days = args.days if args.days is not None else get_default_retention_days()

    result = purge_audit_audio(
        audit_dir=audit_dir,
        retention_days=days,
        apply_delete=args.apply
    )

    if args.json:
        print(json.dumps(result, indent=2))
        sys.exit(0)

    print("=" * 80)
    print("AUDIT AUDIO RETENTION PURGE")
    print("=" * 80)
    print(f"Target Directory:      {result['audit_dir']}")
    print(f"Retention Threshold:   {result['retention_days']} days (Cutoff: {result['cutoff_timestamp']})")
    print(f"Execution Mode:        {result['mode']}")
    print(f"Audio Files Scanned:   {result['total_audio_scanned']}")
    action_word = "Deleted" if args.apply else "Eligible for Deletion"
    print(f"Files {action_word}: {result['purged_files_count']}")
    print(f"Bytes Freed:           {result['bytes_freed'] / (1024 * 1024):.2f} MB ({result['bytes_freed']:,} bytes)")
    print("=" * 80)

    if not args.apply and result["purged_files_count"] > 0:
        print("[NOTICE] This was a DRY-RUN. No files were deleted.")
        print("To permanently delete expired audit turn audio, re-run with --apply:")
        print(f"  python scripts/purge_audit_audio.py --apply --days {days}\n")

    sys.exit(0)

if __name__ == "__main__":
    main()
