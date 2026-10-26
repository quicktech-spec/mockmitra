import sqlite3
import json

if __name__ == "__main__":
    con = sqlite3.connect('data/interviews.db')
    cur = con.cursor()
    sess = 'sess_1792892855568_hv242p'

    print('=== INTERVIEW TURNS ===')
    print('=== TURNS COLS ===', [d[0] for d in cur.execute('SELECT * FROM interview_turns LIMIT 1').description])
    turns = cur.execute('SELECT * FROM interview_turns WHERE session_id=? ORDER BY id', (sess,)).fetchall()
    cols = [d[0] for d in cur.description]
    for t in turns:
        row = dict(zip(cols, t))
        print(f"Turn id={row.get('id')}: q_text={str(row.get('question_text'))[:40]}..., resp={str(row.get('candidate_response'))[:50]}..., scores={row.get('scores')}")


    print('\n=== FULL TURNS SUMMARY DETAILS ===')
    ev = cur.execute('SELECT raw_json FROM interview_evaluations WHERE session_id=?', (sess,)).fetchone()
    if ev:
        d = json.loads(ev[0])
        ts = d.get('turns_summary', [])
        for i, row in enumerate(ts):
            print(f"\n--- Turn index {i} (Q#{row.get('question_number')}, id={row.get('question_id')}) ---")
            print(f"Question Asked: {row.get('question')}")
            print(f"Candidate Answer: {row.get('answer')}")
            print(f"Evidence Quote: {row.get('evidence_quote')}")
            print(f"Score: {row.get('score')} | Score 10: {row.get('score_10')}")
            print(f"Dimensions: {row.get('dimensions')}")
            print(f"Status: {row.get('status')}")
            print(f"Model Used: {row.get('model_used')} | Had Fallback: {row.get('had_fallback')}")

