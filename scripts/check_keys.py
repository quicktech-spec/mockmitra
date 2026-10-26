"""
scripts/check_keys.py
Performs a single tiny validation call per configured API key slot.
Reports slot, status (OK / 429 / FAIL), and organization-hash group.
Never logs or displays raw API keys.
"""

import os
import sys
import re
import hashlib
from dotenv import load_dotenv

project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

load_dotenv(os.path.join(project_root, ".env"))

def hash_org(org_str: str) -> str:
    if not org_str:
        return "N/A"
    return hashlib.sha256(org_str.strip().encode("utf-8")).hexdigest()[:8]

def check_groq_key(slot_id: str, api_key: str):
    from groq import Groq
    try:
        client = Groq(api_key=api_key, timeout=6.0, max_retries=0)
        resp = client.chat.completions.create(
            model="qwen/qwen3.8-27b",
            messages=[{"role": "user", "content": "ping"}],
            max_tokens=2
        )
        return {
            "slot": slot_id,
            "provider": "Groq",
            "status": "OK",
            "org_group": "active_ok",
            "details": "Connection successful"
        }
    except Exception as e:
        err = str(e)
        m_org = re.search(r"organization\s+[`'\"]?([a-zA-Z0-9_\-]+)[`'\"]?", err, re.IGNORECASE)
        org_id = m_org.group(1).strip() if m_org else ""
        org_group = hash_org(org_id) if org_id else "unknown"

        if "429" in err or "rate_limit" in err.lower():
            if "tpd" in err.lower() or "tokens per day" in err.lower():
                details = "429 Rate Limit (Daily TPD exhausted)"
            else:
                details = "429 Rate Limit (Per-minute limit)"
            return {
                "slot": slot_id,
                "provider": "Groq",
                "status": "429",
                "org_group": org_group,
                "details": details
            }
        else:
            return {
                "slot": slot_id,
                "provider": "Groq",
                "status": "FAIL",
                "org_group": org_group,
                "details": f"Error: {type(e).__name__}"
            }

def check_gemini_key(slot_id: str, api_key: str):
    from google import genai
    try:
        client = genai.Client(api_key=api_key)
        resp = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents="ping"
        )
        return {
            "slot": slot_id,
            "provider": "Gemini",
            "status": "OK",
            "org_group": "gemini_ok",
            "details": "Connection successful"
        }
    except Exception as e:
        err = str(e)
        if "429" in err or "RESOURCE_EXHAUSTED" in err:
            return {
                "slot": slot_id,
                "provider": "Gemini",
                "status": "429",
                "org_group": "gemini_quota",
                "details": "429 Resource Exhausted"
            }
        else:
            return {
                "slot": slot_id,
                "provider": "Gemini",
                "status": "FAIL",
                "org_group": "unknown",
                "details": f"Error: {type(e).__name__}"
            }

def main():
    keys_to_check = [
        ("groq#1", "GROQ_API_KEY", "groq"),
        ("groq#2", "GROQ_API_KEY_2", "groq"),
        ("groq#3", "GROQ_API_KEY_3", "groq"),
        ("gemini#1", "GEMINI_API_KEY", "gemini"),
        ("gemini#2", "GEMINI_API_KEY_2", "gemini"),
        ("gemini#3", "GEMINI_API_KEY_3", "gemini"),
    ]

    results = []
    print("\n" + "=" * 80)
    print("API KEY POOL VALIDATION & ORGANIZATION GROUP REPORT")
    print("=" * 80)

    for slot, env_var, provider in keys_to_check:
        key_val = (os.getenv(env_var) or "").strip()
        if not key_val:
            continue
        print(f"Checking slot {slot} ({env_var})...")
        if provider == "groq":
            res = check_groq_key(slot, key_val)
        else:
            res = check_gemini_key(slot, key_val)
        results.append(res)

    if not results:
        print("No API keys found in environment or .env.")
        return

    print("\n" + "-" * 80)
    print(f"{'Slot':<10} | {'Provider':<10} | {'Status':<8} | {'Org Hash Group':<16} | Details")
    print("-" * 80)
    for r in results:
        print(f"{r['slot']:<10} | {r['provider']:<10} | {r['status']:<8} | {r['org_group']:<16} | {r['details']}")
    print("-" * 80)

    # Check for shared organization groups
    groq_groups = {}
    for r in results:
        if r["provider"] == "Groq" and r["org_group"] not in ("N/A", "unknown", "active_ok"):
            groq_groups.setdefault(r["org_group"], []).append(r["slot"])

    for grp, slots in groq_groups.items():
        if len(slots) > 1:
            print(f"\n[!] WARNING: Slots {slots} share the same organization hash ({grp}).")
            print("    They share a single daily token limit (TPD); rotation will not add daily capacity.")

    print("\nValidation complete. No secret key material exposed.\n")

if __name__ == "__main__":
    main()
