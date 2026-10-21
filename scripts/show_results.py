import os
import sys
import glob

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

def main():
    reports_dir = os.path.join(BASE_DIR, "reports")
    os.makedirs(reports_dir, exist_ok=True)

    if len(sys.argv) < 2:
        print("Usage: python scripts/show_results.py <session_id>")
        print("\nAvailable Saved Session Reports in reports/:")
        md_files = glob.glob(os.path.join(reports_dir, "session_*.md"))
        if not md_files:
            print("  (No saved session reports found yet in reports/)")
            return
        for f in sorted(md_files, key=os.path.getmtime, reverse=True)[:10]:
            print(f"  - {os.path.basename(f)}")
        return

    session_id = sys.argv[1].strip()
    if session_id.startswith("session_"):
        filename = f"{session_id}.md"
    else:
        filename = f"session_{session_id}.md"

    filepath = os.path.join(reports_dir, filename)

    if os.path.exists(filepath):
        print("=" * 80)
        print(f"DISPLAYING SESSION REPORT: {filename}")
        print("=" * 80 + "\n")
        with open(filepath, "r", encoding="utf-8") as f:
            print(f.read())
        print("=" * 80)
    else:
        print(f"Report not found at {filepath}")
        # Try checking DB
        try:
            from backend.db.database import get_db_session
            from backend.db.models import InterviewEvaluation, InterviewSession
            db = get_db_session()
            eval_rec = db.query(InterviewEvaluation).filter(InterviewEvaluation.session_id.like(f"%{session_id}%")).first()
            if eval_rec:
                sess_rec = db.query(InterviewSession).filter_by(id=eval_rec.session_id).first()
                print("Found evaluation in SQLite database:")
                print(f"Session ID: {eval_rec.session_id}")
                if sess_rec:
                    print(f"Role: {sess_rec.role} | Level: {sess_rec.level} | Language: {sess_rec.language}")
                print(f"Scores: {eval_rec.scores}")
                print(f"Strengths: {eval_rec.strengths}")
                print(f"Improvements: {eval_rec.improvements}")
                print(f"Rewritten STAR Answer: {eval_rec.rewritten_answer}")
            else:
                print(f"No database record found for session ID: {session_id}")
        except Exception as e:
            print(f"Could not query database: {e}")

if __name__ == "__main__":
    main()
