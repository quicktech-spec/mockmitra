import os

env_path = r"C:\Users\shubh\Documents\ai-interviewer\.env"
keys = []
if os.path.exists(env_path):
    with open(env_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if "=" in line and not line.startswith("#"):
                k, v = line.split("=", 1)
                v = v.strip().strip("\"'")
                if len(v) > 10 and ("gsk_" in v or "AIza" in v or "AQ." in v):
                    keys.append(v)

base_dir = r"C:\Users\shubh\Documents\ai-interviewer"
found_leaks = []

for root, dirs, files in os.walk(base_dir):
    if ".venv" in root or ".git" in root or ".pytest_cache" in root:
        continue
    for file in files:
        if file == ".env":
            continue
        filepath = os.path.join(root, file)
        try:
            with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
                content = f.read()
                for key in keys:
                    if key in content:
                        found_leaks.append(filepath)
        except Exception:
            pass

if not found_leaks:
    print("API_KEY_APPEARS_ANYWHERE: NO")
else:
    print(f"API_KEY_APPEARS_ANYWHERE: YES (found in {found_leaks})")
