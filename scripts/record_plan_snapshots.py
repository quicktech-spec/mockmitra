import os
import sys

project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

import json
from backend.interview.planner import InterviewPlanner

def main():
    planner = InterviewPlanner()
    snapshots = {}
    roles = ['Customer Support', 'Software Developer', 'Sales Executive', 'HR']
    diffs = ['easy', 'medium', 'hard', 'adaptive']
    ns = [3, 4, 6]

    for role_name in roles:
        snapshots[role_name] = {}
        for diff in diffs:
            snapshots[role_name][diff] = {}
            for n in ns:
                plan = planner.plan_interview(role=role_name, difficulty_mode=diff, n_main_questions=n)
                snapshots[role_name][diff][str(n)] = [q.text for q in plan.questions]

    out_dir = os.path.join(project_root, "tests", "fixtures")
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, "unpersonalized_plan_snapshots.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(snapshots, f, indent=2)
    print(f"Successfully recorded plan snapshots to {out_path}")

if __name__ == "__main__":
    main()
