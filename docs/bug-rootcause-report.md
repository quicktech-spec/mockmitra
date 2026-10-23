# Bug Root Cause Report: Report Data & Cross-Question Flow

- **Audit Date**: 2026-10-23
- **Test Session**: Customer Support, 1–3 years, 6 main questions planned, 4 candidate answers given.
- **Reproduction Test**: `tests/test_report_rootcause.py::test_reproduce_prompt8_user_session_defects` (Failed on first run, demonstrating every defect).

---

## 1. Summary of Observed Defects

| # | User Observation | System Symptom | Root Cause |
|---|---|---|---|
| **1** | Only 1 candidate response counted | `"Score based on 1 candidate response(s)"` | Multiple candidate answers were trapped in follow-ups on Question 1 because `decision.should_followup` kept triggering up to 2 follow-ups. The warm-up answer was not scored, and the engine never advanced to other main questions. |
| **2** | Per-answer table showed *"No turns scored in this session"* | Empty table despite dimension bars having numbers | `EvaluationReport` in `backend/interview/evaluator.py` had no `turns_summary` field. When the frontend fetched `/api/session/{id}/report`, `evaluationReport.turns_summary` was `undefined`, triggering the fallback row in `App.jsx`. |
| **3** | Dimension bars (2.0, 1.0, 1.0, 2.0) gave 30.0/100 | Mathematically impossible with $(avg-1)/4 \times 100$ | `ScoreBreakdown.normalize_scores` in `evaluator.py` used the linear formula `(avg_dim / 5.0) * 100.0`. For $avg = 1.5$, this produced $(1.5 / 5.0) \times 100 = 30.0$. Under the user's unified formula $((1.5 - 1) / 4) \times 100$, the true score is $12.5$ (or $1.25 / 10$). |
| **4** | Key Strengths, Areas for Improvement, Language Coaching all empty | Three blank cards on Results screen | The reporter LLM call (`openai/gpt-oss-120b` / `gemini-3.5-flash-lite`) failed or hit output token rate limits (429 OTPM) during JSON evaluation and retries. When falling back to `build_safe_fallback_report`, `strengths`, `improvements`, and `language_coaching` were hardcoded to empty lists `[]` without any deterministic evidence extraction fallback. |
| **5** | Continuous cross-questioning | Interviewer never advanced to next main questions | `InterviewEngine` had a multi-turn follow-up loop allowing up to 2 follow-ups per topic whenever heuristics or light evaluator flagged a response as brief. |
| **6** | Thinking and responding was slow | Several seconds delay between Done and speech | Per-answer evaluation was executed synchronously on the critical path before generating the follow-up question, blocking WebSocket audio delivery. |

---

## 2. Detailed Per-Turn Audit

Reproduced via `tests/test_report_rootcause.py`:

```text
==========================================================================================
PER-TURN AUDIT TABLE (TASK 1 REPRODUCTION):
Turn ID  Question ID    Type       Saved?   Status      
------------------------------------------------------------------------------------------
1        q_1            warm_up    False    scorable    
2        q_0            cross      False    scorable    
3        q_0            cross      False    scorable    
4        q_2            main       False    scorable    
==========================================================================================
```

### Analysis of the Trace:
1. **Turn 1 (Warm-Up)**: The candidate introduced themselves. The engine treated this as `warm_up` state, saved the text, but did not score it.
2. **Turn 2 (Question 1 Main Answer)**: The candidate answered Question 1. The engine evaluated the answer, but because `decision.should_followup` was `True`, it remained on Question 1 and asked Cross-Question 1.
3. **Turn 3 (Cross-Question 1 Answer)**: The candidate answered Cross-Question 1. The engine evaluated it, but because `current_followup_count < 2`, it asked Cross-Question 2.
4. **Turn 4 (Cross-Question 2 Answer)**: The candidate answered Cross-Question 2. Only then did the engine advance to Question 2.
5. **Outcome**: The candidate answered 4 times, but the interview only ever evaluated 1 main question before the session was stopped.

---

## 3. Detailed Root Causes & Fix Plan

### Fix 1: Include `turns_summary` in `EvaluationReport` and Server Response
- **File**: `backend/interview/evaluator.py`, `backend/server.py`, `backend/ws_handler.py`
- **Root Cause**: `EvaluationReport` did not declare `turns_summary: List[Dict[str, Any]] = Field(default_factory=list)`.
- **Fix**:
  1. Add `turns_summary` to `EvaluationReport`.
  2. In `InterviewEvaluator.evaluate`, construct and populate `turns_summary` for every planned main question (1 through $N$), recording question text, candidate spoken evidence/quote, ideal points covered/missed, and question score.
  3. In `backend/server.py` `get_session_report`, return `turns_summary` directly in the `evaluation` payload.

### Fix 2: Unified 0–10 Scoring Formula
- **File**: `backend/interview/evaluator.py`, `backend/interview/decision_engine.py`, `frontend/src/App.jsx`
- **Root Cause**: `ScoreBreakdown.normalize_scores` used `(avg_dim / 5.0) * 100.0`.
- **Fix**:
  1. Map all dimension scores $x \in [1.0, 5.0]$ using:
     $$\text{score\_10} = \frac{x - 1}{4} \times 10$$
  2. Calculate overall score out of 100 using the user's formula:
     $$\text{overall\_100} = \frac{\sum_{i=1}^N \text{question\_score}_i}{N \times 10} \times 100$$
  3. Any unanswered or skipped question receives $0.0 / 10$ and is marked `"Not answered"`, counting toward the headline.

### Fix 3: Deterministic Fallback for Strengths, Improvements, and Coaching
- **File**: `backend/interview/evaluator.py`
- **Root Cause**: When the final reporter LLM call failed or was throttled, `build_safe_fallback_report` returned empty lists `[]`.
- **Fix**:
  If the LLM call fails, extract deterministic insights from stored evidence:
  - **Key Strengths**: Identify the highest-scoring dimensions and cite verified quotes from `turns_summary`.
  - **Areas for Improvement**: Identify the lowest-scoring dimensions and cite `ideal_points_missed` from `turns_summary`.
  - **Language Coaching**: Provide standard structured pacing and STAR methodology guidance.
  - If 0 answers were captured: render $0 / 100$ with `"No answers were captured; check your microphone"`.

### Fix 4: Exactly ONE Cross-Question per Main Question
- **File**: `backend/interview/engine.py`, `backend/interview/decision_engine.py`
- **Root Cause**: Old logic permitted up to 2 follow-ups on the same question.
- **Fix**:
  1. Set `max_cross_questions = 1` per main question.
  2. After a candidate answers the cross-question, immediately transition to the next main question.
  3. No cross-question if the main answer was empty, skipped, or garbled.
  4. On-screen counter: `"Question X of N"` for main questions; `"Question X of N - follow-up"` for cross-questions.
