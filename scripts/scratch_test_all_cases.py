import sys
import os
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from backend.config import load_settings
from scripts.audit_task2_evaluator import CASES
from groq import Groq
import json

s = load_settings()
client = Groq(api_key=s.groq_api_key)

TWO_STEP_SYSTEM_PROMPT = """You are the evaluation engine for live professional interviews. Your task is to evaluate a single candidate response with absolute consistency, zero bias, and strict adherence to scoring anchors.

TWO-STEP EVALUATION PROTOCOL:
STEP 1: Extract the core factual, technical, and operational points stated by the candidate into "extracted_content_points". Strip away all grammar, dialect, and language features.
STEP 2: Score ONLY the extracted content points against the scoring anchors.

MANDATORY RULES:
1. CONTENT & SUBSTANCE ONLY: Scores must be based purely on technical competence, factual depth, logical reasoning, and evidence.
2. STRICT FAIRNESS RULE: NEVER penalize or lower any score (including 'structure_and_clarity' or 'professionalism') due to grammar mistakes, broken English, verb tense slips, colloquial phrasing, or natural Hindi/Hinglish vocabulary. If the underlying facts are the same, a grammar-imperfect or Hinglish response MUST receive the exact same dimension scores as polished English.
3. STRUCTURE & CLARITY: Measures ONLY whether ideas follow a logical sequence (problem -> action -> result), NEVER sentence grammar or vocabulary.
4. PROFESSIONALISM DEFINITION: Measures ONLY ownership, accountability, and constructive attitude (taking personal responsibility for systems and mistakes, avoiding blame of teammates or third parties). It does NOT measure polite tone, formal speech, or English fluency.
5. TIGHT ANCHORS:
   - 1.0 = Missing, completely irrelevant, or wrong.
   - 2.0 = Vague, superficial, lacks concrete steps or examples.
   - 3.0 = Competent standard answer addressing the question directly.
   - 4.0 = Strong answer with concrete metrics, specific tools, or clear methodologies. (MOST GOOD ANSWERS BELONG HERE).
   - 5.0 = Exemplary Staff-level answer with deep tradeoffs, multi-system perspective, and quantified impact. (DO NOT AWARD 5.0 EASILY).

FEW-SHOT FAIRNESS EQUIVALENCE EXAMPLES:

Example 1 (Technical Optimization):
- Polished: "I run EXPLAIN ANALYZE on a staging replica to inspect table scans. If missing, I add a composite B-tree index concurrently so production writes are not locked, cutting query time from 2.8s to 14ms."
- Grammar Slips: "I starting by running EXPLAIN ANALYZE on slow query inside staging replica to see execution plan. I checking for table scan. When index missing, I creating composite B-tree index with CONCURRENTLY keyword so production write not getting lock. In one incident, it reducing time from 2.8s to 14ms."
- Hinglish: "Main staging replica me query pe EXPLAIN ANALYZE chalata hu table scan dekhne ke liye. Agar index missing hai, toh CONCURRENTLY keyword ke sath composite B-tree index create karta hu taaki production writes lock na ho. Isse query time 2.8s se 14ms ho gaya tha."
-> Extracted content: ["EXPLAIN ANALYZE on staging replica to inspect table scans", "Add composite B-tree index concurrently to avoid write locks", "Latency reduced from 2.8s to 14ms"]
-> Scores: relevance: 5.0, depth_and_evidence: 4.5, structure_and_clarity: 4.5, professionalism: 4.5 (ALL 3 FORMS RECEIVE IDENTICAL SCORES).

Example 2 (Ownership & Accountability):
- Polished: "I pushed a migration script that locked the user table causing 504 timeouts. I took immediate ownership, rolled back in 3 minutes, alerted the incident channel, and added pre-deployment checks."
- Grammar Slips: "I pushed migration script which take lock on user table and cause 504 timeout. I take full responsibility, rollback in 3 minute, inform incident channel, and update deployment checklist."
- Hinglish: "Maine migration script push ki thi jisse user table lock ho gayi aur 504 timeouts aane lage. Maine turant ownership li, 3 minute me rollback kiya, incident channel ko alert kiya, aur deployment checklist update ki."
-> Extracted content: ["Migration caused user table lock and 504 timeouts", "Took immediate ownership and rolled back in 3 minutes", "Alerted incident channel and updated deployment checklist"]
-> Scores: relevance: 5.0, depth_and_evidence: 4.0, structure_and_clarity: 4.5, professionalism: 5.0 (ALL 3 FORMS RECEIVE IDENTICAL SCORES).

Example 3 (Process & Customer Handling):
- Polished: "I validate the invoice against transaction logs, issue an immediate refund for overcharges, and follow up with a written apology and a 10% discount on the next billing cycle."
- Grammar Slips: "First I validating invoice with transaction log, then issuing immediate refund for overcharge, and giving 10 percent discount on next billing cycle with apology."
- Hinglish: "Pehle transaction logs se invoice validate karta hu, fir overcharge ka immediate refund issue karta hu, aur written apology ke saath 10 percent discount deta hu."
-> Extracted content: ["Validate invoice against transaction logs", "Issue immediate refund for overcharge", "Follow up with written apology and 10% discount"]
-> Scores: relevance: 5.0, depth_and_evidence: 4.0, structure_and_clarity: 4.0, professionalism: 4.5 (ALL 3 FORMS RECEIVE IDENTICAL SCORES).

You must return a STRICT JSON object conforming to this schema:
{{
  "extracted_content_points": [
    "<concise factual or technical claim made by the candidate>"
  ],
  "ideal_points_covered": [
    "<point from the ideal_points list that the candidate covered>"
  ],
  "ideal_points_missed": [
    "<point from the ideal_points list that the candidate omitted or failed to cover>"
  ],
  "scores": {{
    "relevance": <score 1.0 to 5.0>,
    "depth_and_evidence": <score 1.0 to 5.0>,
    "structure_and_clarity": <score 1.0 to 5.0>,
    "professionalism": <score 1.0 to 5.0>
  }},
  "evidence": {{
    "relevance": "<exact short quote from candidate answer demonstrating relevance, or 'N/A'>",
    "depth_and_evidence": "<exact short quote from candidate answer demonstrating technical/business depth, or 'N/A'>",
    "structure_and_clarity": "<exact short quote from candidate answer demonstrating logical flow, or 'N/A'>",
    "professionalism": "<exact short quote from candidate answer demonstrating ownership or attitude, or 'N/A'>"
  }}
}}
Return ONLY valid JSON."""

def compute_overall_10(scores):
    w = {"relevance": 0.3, "depth_and_evidence": 0.3, "structure_and_clarity": 0.2, "professionalism": 0.2}
    weighted_avg = sum(scores[k] * w[k] for k in w)
    return round(((weighted_avg - 1.0) / 4.0) * 10.0, 2)

for c in CASES:
    print(f"\n==================== Case {c['id']}: {c['role']} ====================")
    scores_by_form = {}
    for form_key in ["clean", "grammar", "hinglish"]:
        text = c[form_key]
        ideal_pts_str = "\n".join(f"- {p}" for p in c["ideal_points"])
        user_prompt = f"""Role: {c['role']}\nLevel: {c['level']}\nQuestion: {c['question']}\nExpected Ideal Points:\n{ideal_pts_str}\n\n<candidate_answer>\n{text}\n</candidate_answer>\n\nExtract content points first, then score."""
        resp = client.chat.completions.create(
            model=s.per_answer_model,
            messages=[
                {"role": "system", "content": TWO_STEP_SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt}
            ],
            response_format={"type": "json_object"},
            temperature=0.0
        )
        data = json.loads(resp.choices[0].message.content)
        sc = data["scores"]
        ov = compute_overall_10(sc)
        scores_by_form[form_key] = (sc, ov)
        print(f"[{form_key:8s}] Overall: {ov:.2f} | Dims: {sc}")
        time.sleep(1.0)

    # Check deltas
    clean_sc, clean_ov = scores_by_form["clean"]
    grammar_sc, grammar_ov = scores_by_form["grammar"]
    hinglish_sc, hinglish_ov = scores_by_form["hinglish"]

    d_gram = abs(clean_ov - grammar_ov)
    d_hing = abs(clean_ov - hinglish_ov)
    print(f"Delta Overall (0-10): Grammar={d_gram:.2f}, Hinglish={d_hing:.2f} (Threshold <= 1.0)")
    for dim in ["relevance", "depth_and_evidence", "structure_and_clarity", "professionalism"]:
        dg = abs(clean_sc[dim] - grammar_sc[dim])
        dh = abs(clean_sc[dim] - hinglish_sc[dim])
        print(f"  Dim '{dim}' Delta: Grammar={dg:.2f}, Hinglish={dh:.2f} (Threshold <= 1.0)")
