# Full Session Export & Audit Record

**Target Session ID:** `sess_1793243279758_kxyi8y`  
**Role:** Customer Support  
**Seniority Level:** 1-3 years  
**Language:** English (`en`)  
**Voice Pinned:** `af_heart` (Kokoro ONNX)  
**Total Planned Questions:** 6  
**Session Start Time:** `2026-10-29T03:08:00.229784+00:00` (UTC)  
**Session End Time:** `2026-10-29T03:10:35.347878+00:00` (UTC)  
**Termination Trigger / Cause:** Candidate clicked the **"End Interview"** button (`page.click('button:has-text("End Interview")')`). Concluded cleanly, not a timeout or crash.  
**Overall Stored Score:** `14.2 / 100.0` (Partial completion: based on 2 scored answers out of 6 planned questions; 1 unscored/interrupted silence prompt, 3 unasked/unanswered).  

---

## 1. Complete Turn-by-Turn Chronological Record

### Turn 1: Warm-up Question (Interviewer Opening)
- **Turn ID:** 1
- **Exchange ID:** `q_0` (Warm-up)
- **Turn Type:** Warm-up Question (Not counted toward $N=6$ planned questions)
- **Text Asked by Interviewer:**
  > "Hello and welcome! Could you please give an overview of your customer support experience, the communication channels you've handled, and your primary metrics?"
- **Synthesized Voice:** `af_heart` (Kokoro FP32 ONNX, sentences: 2 chunks)
- **Spoken Text at Each Step:**
  - Chunk 0: *"Hello and welcome! Could you please give an overview of your customer support experience, the communication channels you've handled, and your primary metrics?"*
- **Candidate Spoken Answer:** (Collected in Turn 2)

---

### Turn 2: Candidate Warm-up Answer & Transition to Q1
- **Turn ID:** 2
- **Exchange ID:** `q_0` $\to$ `q_1`
- **Turn Type:** Warm-up Candidate Answer
- **Capture Mode:** `vad_end` (Silero ONNX VAD, 1.5s silence wait)
- **Audio Duration:** 17.06 seconds (`546,000` bytes of 16kHz 16-bit mono PCM @ 32,000 B/s)
- **Full Candidate STT Transcript (Whisper Large v3 Turbo):**
  > "So the customer support experience up till now that I had was amazing."
- **Answer Classification:** Answered (Warm-up conversational greeting, unweighted in rubric)
- **Early Conversational Ack Spoken:** `"Okay."`
- **Interviewer Transition & Main Question 1 Text Asked:**
  > "Walk me through how you de-escalate a deeply frustrated customer who threatens to cancel their account or leave a negative review."
- **Evaluator JSON:** Not evaluated (Warm-up turn)
- **Score Stored:** `N/A` (Warm-up)

---

### Turn 3: Main Question 1 (Candidate Answer) & Cross-Question Generation
- **Turn ID:** 3
- **Exchange ID:** `q_1` (Main Question 1)
- **Turn Type:** Main Question Answer
- **Capture Mode:** `vad_end` (Silero ONNX VAD, 1.5s silence wait)
- **Audio Duration:** 30.37 seconds (`971,880` bytes of 16kHz 16-bit mono PCM @ 32,000 B/s)
- **Full Candidate STT Transcript (Whisper Large v3 Turbo):**
  > "So the very first thing that I did with them is I asked them very very calmly that how exactly this thing is happening and what was the issue that you are facing after which when they told me their problem I understood it calmly and I helped them understand what all issues are happening and how we can solve it. Thank you."
- **Answer Classification:** Answered (Scorable main answer)
- **Early Conversational Ack Spoken:** `"Alright."`
- **Interviewer Cross-Question 1 Text Asked (Adaptive Follow-up):**
  > "You mentioned asking them calmly how the issue is happening. What if they refuse to explain and just demand an immediate refund?"
- **Adaptive Rule Applied:** Grounded on candidate's words `"asking them calmly how the issue is happening"`, pushing deeper into the edge case.
- **Background Evaluation Triggered:** Launched asynchronous composite evaluation future for Exchange 1.

---

### Turn 4: Cross-Question 1 (Candidate Answer) & Composite Exchange 1 Evaluation
- **Turn ID:** 4
- **Exchange ID:** `q_1_fu` $\to$ `q_2`
- **Turn Type:** Cross-Question Answer (Follow-up 1)
- **Capture Mode:** `vad_end` (Silero ONNX VAD, 1.5s silence wait)
- **Audio Duration:** 30.03 seconds (`960,960` bytes of 16kHz 16-bit mono PCM @ 32,000 B/s)
- **Full Candidate STT Transcript (Whisper Large v3 Turbo):**
  > "In that case, I would ask them to wait for a few seconds so that I can again try to help them. And if still it is not working, I'll ask my manager to connect with them so that they can probably help them. And if not, then customer is the king. We have to refund. Thank you."
- **Answer Classification:** Answered (Scored composite exchange)
- **Early Conversational Ack Spoken:** `"Mm-hm."`
- **Interviewer Transition & Main Question 2 Text Asked:**
  > "How do you prioritize and triage urgent support tickets when your queue spikes during a major product outage?"
- **Composite Exchange 1 Raw Evaluator JSON (Main Q1 + Cross Q1):**
  ```json
  {
    "turn_order": 1,
    "question_number": 1,
    "question_id": "q_1",
    "question": "Walk me through how you de-escalate a deeply frustrated customer who threatens to cancel their account or leave a negative review.",
    "question_text": "Walk me through how you de-escalate a deeply frustrated customer who threatens to cancel their account or leave a negative review.",
    "answer": "So the very first thing that I did with them is I asked them very very calmly that how exactly this thing is happening and what was the issue that you are facing after which when they told me their problem I understood it calmly and I helped them understand what all issues are happening and how we can solve it. Thank you.",
    "evidence_quote": "So the very first thing that I did with them is I asked them very very calmly that how exactly this thing is happening and what was the issu",
    "score": 4.7,
    "score_10": 4.7,
    "dimensions": {
      "relevance": 5.0,
      "depth_and_evidence": 3.8,
      "structure_and_clarity": 5.0,
      "professionalism": 5.0
    },
    "status": "Scored",
    "ideal_points_covered": [
      "Listen actively and remain calm",
      "Involve a manager or escalate when necessary",
      "Offer a resolution such as a refund"
    ],
    "ideal_points_missed": [
      "Empathize with the customer and acknowledge their frustration directly",
      "Take ownership of the issue rather than passing it immediately",
      "Set clear expectations on follow-up timelines"
    ],
    "model_used": "gemini-3.5-flash-lite",
    "had_fallback": true,
    "had_429_retry": true
  }
  ```
- **Scale of Dimensions:** 0.0 to 10.0 scale (Derived from raw Likert 1-5: Rel 3/5 $\to$ 5.0, Dep 2.5/5 $\to$ 3.8, Str 3/5 $\to$ 5.0, Prof 3/5 $\to$ 5.0).
- **Exchange 1 Mean Score Stored:** `4.7 / 10` (Formula: `(5.0 + 3.8 + 5.0 + 5.0) / 4 = 4.7`).
- **Adaptive Difficulty Decision:** Band `MID` $\to$ Difficulty remained `2`.

---

### Turn 5: Main Question 2 (Candidate Answer) & Cross-Question Generation
- **Turn ID:** 5
- **Exchange ID:** `q_2` (Main Question 2)
- **Turn Type:** Main Question Answer
- **Capture Mode:** `vad_end` (Silero ONNX VAD, 1.5s silence wait)
- **Audio Duration:** 28.24 seconds (`903,630` bytes of 16kHz 16-bit mono PCM @ 32,000 B/s)
- **Full Candidate STT Transcript (Whisper Large v3 Turbo):**
  > "Urgent support is urgent support. We have to focus on them very first, after which I will focus on the second one. Till then, I'll try to find someone who if they are not that busy, I'll ask them to help with me and I'll ask them to support."
- **Answer Classification:** Answered (Scorable main answer)
- **Early Conversational Ack Spoken:** `"Thank you."`
- **Interviewer Cross-Question 2 Text Asked (Adaptive Follow-up):**
  > "On focusing on urgent cases first. But what if that second ticket is from a key enterprise client?"
- **Adaptive Rule Applied:** Grounded on candidate's words `"focusing on urgent cases first"`, pushing into the priority conflict with an enterprise client.
- **Background Evaluation Triggered:** Launched asynchronous composite evaluation future for Exchange 2.

---

### Turn 6: Cross-Question 2 (Candidate Answer) & Composite Exchange 2 Evaluation
- **Turn ID:** 6
- **Exchange ID:** `q_2_fu` $\to$ `q_3`
- **Turn Type:** Cross-Question Answer (Follow-up 2)
- **Capture Mode:** `vad_end` (Silero ONNX VAD, 1.5s silence wait)
- **Audio Duration:** 20.48 seconds (`655,200` bytes of 16kHz 16-bit mono PCM @ 32,000 B/s)
- **Full Candidate STT Transcript (Whisper Large v3 Turbo):**
  > "If that's the scenario, then we have to focus on that one also because of course key enterprise clients are key enterprise clients and they are our biggest partners."
- **Answer Classification:** Answered (Scored composite exchange)
- **Early Conversational Ack Spoken:** `"I see."`
- **Interviewer Transition & Main Question 3 Text Asked:**
  > "Describe a time you identified a recurring product bug or documentation gap based on customer tickets and collaborated with the product team to resolve it."
- **Composite Exchange 2 Raw Evaluator JSON (Main Q2 + Cross Q2):**
  ```json
  {
    "turn_order": 2,
    "question_number": 2,
    "question_id": "q_2",
    "question": "How do you prioritize and triage urgent support tickets when your queue spikes during a major product outage?",
    "question_text": "How do you prioritize and triage urgent support tickets when your queue spikes during a major product outage?",
    "answer": "Urgent support is urgent support. We have to focus on them very first, after which I will focus on the second one. Till then, I'll try to find someone who if they are not that busy, I'll ask them to help with me and I'll ask them to support.",
    "evidence_quote": "Urgent support is urgent support. We have to focus on them very first, after which I will focus on the second one. Till then, I'll try to fi",
    "score": 3.8,
    "score_10": 3.8,
    "dimensions": {
      "relevance": 5.0,
      "depth_and_evidence": 2.5,
      "structure_and_clarity": 2.5,
      "professionalism": 5.0
    },
    "status": "Scored",
    "ideal_points_covered": [
      "Prioritize urgent tickets.",
      "Acknowledge importance of enterprise clients."
    ],
    "ideal_points_missed": [
      "Specific triage criteria (e.g., severity vs. impact).",
      "Communication strategy (status updates, outage page).",
      "Escalation protocols to engineering.",
      "Batching or templating responses for common outage issues.",
      "SLA management or compensation policies."
    ],
    "model_used": "qwen/qwen3.8-27b",
    "had_fallback": false,
    "had_429_retry": false
  }
  ```
- **Scale of Dimensions:** 0.0 to 10.0 scale (Derived from raw Likert 1-5: Rel 3/5 $\to$ 5.0, Dep 2/5 $\to$ 2.5, Str 2/5 $\to$ 2.5, Prof 3/5 $\to$ 5.0).
- **Exchange 2 Mean Score Stored:** `3.8 / 10` (Formula: `(5.0 + 2.5 + 2.5 + 5.0) / 4 = 3.75` rounded to `3.8`).
- **Adaptive Difficulty Decision:** Band `LOW` $\to$ Difficulty decreased from `2` to `1`.

---

### Turn 7: Main Question 3 (Candidate Silence / Done Attempt) & System Repeat Prompt
- **Turn ID:** 7
- **Exchange ID:** `q_3` (Main Question 3)
- **Turn Type:** Main Question Answer Attempt / Awkward Case
- **Capture Mode:** `done_button` (Clicked Done with zero speech detected)
- **Audio Duration:** 3.33 seconds (`106,470` bytes of 16kHz 16-bit mono PCM @ 32,000 B/s)
- **Full Candidate STT Transcript (Whisper Large v3 Turbo):**
  > `""` (Empty string, no speech detected)
- **Answer Classification:** Unscored / Silence
- **Early Conversational Ack Spoken:** `"Noted."`
- **System Repeat Prompt Spoken by Interviewer:**
  > "I didn't catch that. Could you please repeat your answer?"
- **State Transition:** State moved to `speaking`, TTS played repeat prompt, state became `listening` at `03:10:28.941841`.
- **Termination Action:** At `03:10:29.014073` (72 ms later), candidate clicked the **"End Interview"** button on the browser screen.
- **Reporting Status:** Because candidate ended the interview during this turn, Q3 was finalized with status `"Not answered"` and score `0.0`.

---

### Unasked Planned Questions (Q4, Q5, Q6)
Because the candidate clicked "End Interview" on Question 3, the remaining planned questions from the 6-question bank were recorded as unasked/unanswered:
- **Q4 (`q_4`):** *"How do you consistently maintain high Customer Satisfaction (CSAT) and First Contact Resolution (FCR) rates under strict SLA targets?"* $\to$ Status: `"Not answered"`, Score: `0.0 / 10`.
- **Q5 (`q_5`):** *"Share an example of a difficult customer conversation where you had to enforce company policy while keeping the customer satisfied."* $\to$ Status: `"Not answered"`, Score: `0.0 / 10`.
- **Q6 (`q_6`):** *"When a customer reports an intermittent issue that you cannot replicate on your end, what structured troubleshooting steps do you follow?"* $\to$ Status: `"Not answered"`, Score: `0.0 / 10`.

---

## 2. Session Event Timeline & Termination Audit

| Timestamp (UTC) | Event Type | Turn | Question ID | Summary of Interviewer / System Action |
| :--- | :--- | :---: | :---: | :--- |
| `03:08:00.229784` | `SESSION_INIT` | - | - | Session created: Role `Customer Support`, Level `1-3 years`, Voice `af_heart`. |
| `03:08:00.230783` | `START_SESSION_PAYLOAD` | - | - | Received client payload: English, 5 minutes, 6 planned questions, consent=true. |
| `03:08:00.262634` | `INTERVIEWER_QUESTION` | 1 | `q_0` | Spoke warm-up question: *"Hello and welcome! Could you please give an overview..."* |
| `03:08:04.093610` | `STATE_CHANGE` | 1 | `q_0` | Transitioned to `listening`. |
| `03:08:20.894314` | `EARLY_ACK_SENT` | 2 | `q_0` | Candidate finished speech; early ack `"Okay."` dispatched. |
| `03:08:21.912148` | `CANDIDATE_ANSWER` | 2 | `q_0` | STT completed (17.06s audio): *"So the customer support experience up till now that I had was amazing."* |
| `03:08:21.913145` | `INTERVIEWER_REPLY` | 2 | `q_1` | Spoke Main Q1: *"Walk me through how you de-escalate a deeply frustrated customer who threatens..."* |
| `03:08:24.249631` | `STATE_CHANGE` | 2 | `q_1` | Transitioned to `listening`. |
| `03:08:54.346386` | `EARLY_ACK_SENT` | 3 | `q_1` | Candidate finished speech; early ack `"Alright."` dispatched. |
| `03:08:55.073904` | `CANDIDATE_ANSWER` | 3 | `q_1` | STT completed (30.37s audio): *"So the very first thing that I did with them is I asked them very very calmly..."* |
| `03:08:55.729881` | `INTERVIEWER_REPLY` | 3 | `q_1_fu` | Spoke Cross Q1: *"You mentioned asking them calmly how the issue is happening. What if they refuse..."* |
| `03:08:57.805394` | `STATE_CHANGE` | 3 | `q_1_fu` | Transitioned to `listening`. |
| `03:09:27.556443` | `EARLY_ACK_SENT` | 4 | `q_1_fu` | Candidate finished speech; early ack `"Mm-hm."` dispatched. |
| `03:09:28.346454` | `CANDIDATE_ANSWER` | 4 | `q_1_fu` | STT completed (30.03s audio): *"In that case, I would ask them to wait for a few seconds..."* |
| `03:09:28.349444` | `INTERVIEWER_REPLY` | 4 | `q_2` | Spoke Main Q2: *"How do you prioritize and triage urgent support tickets when your queue spikes..."* |
| `03:09:30.284634` | `STATE_CHANGE` | 4 | `q_2` | Transitioned to `listening`. |
| `03:09:58.274829` | `EARLY_ACK_SENT` | 5 | `q_2` | Candidate finished speech; early ack `"Thank you."` dispatched. |
| `03:09:58.998462` | `CANDIDATE_ANSWER` | 5 | `q_2` | STT completed (28.24s audio): *"Urgent support is urgent support. We have to focus on them very first..."* |
| `03:09:59.353286` | `INTERVIEWER_REPLY` | 5 | `q_2_fu` | Spoke Cross Q2: *"On focusing on urgent cases first. But what if that second ticket is from a key enterprise client?"* |
| `03:10:00.822503` | `STATE_CHANGE` | 5 | `q_2_fu` | Transitioned to `listening`. |
| `03:10:20.985511` | `EARLY_ACK_SENT` | 6 | `q_2_fu` | Candidate finished speech; early ack `"I see."` dispatched. |
| `03:10:21.641115` | `CANDIDATE_ANSWER` | 6 | `q_2_fu` | STT completed (20.48s audio): *"If that's the scenario, then we have to focus on that one also..."* |
| `03:10:21.644105` | `INTERVIEWER_REPLY` | 6 | `q_3` | Spoke Main Q3: *"Describe a time you identified a recurring product bug or documentation gap..."* |
| `03:10:24.909682` | `STATE_CHANGE` | 6 | `q_3` | Transitioned to `listening`. |
| `03:10:28.057362` | `EARLY_ACK_SENT` | 7 | `q_3` | Candidate clicked Done without speaking; early ack `"Noted."` dispatched. |
| `03:10:28.058355` | `CANDIDATE_ANSWER` | 7 | `q_3` | STT completed (3.33s audio): `""` (Empty string, silence). |
| `03:10:28.059358` | `INTERVIEWER_REPLY` | 7 | `q_3` | System Repeat Prompt: *"I didn't catch that. Could you please repeat your answer?"* |
| `03:10:28.941841` | `STATE_CHANGE` | 7 | `q_3` | Repeat prompt finished playing; state returned to `listening`. |
| `03:10:29.014073` | `STATE_CHANGE` | 7 | `q_3` | **Candidate clicked "End Interview" button.** State transitioned to `thinking`. |
| `03:10:35.347878` | `INTERVIEW_COMPLETED` | - | - | In-flight futures resolved; report compiled & saved to disk. |
| `03:10:35.349588` | `STATE_CHANGE` | 7 | `q_3` | State set to `idle`. |

---

## 3. Mathematical Consistency & Scoring Verification

### Per-Question Scores
- **Q1 (Main + Cross):** $\text{Rel}=5.0, \text{Dep}=3.8, \text{Str}=5.0, \text{Prof}=5.0 \implies \text{Mean} = \mathbf{4.7} / 10$
- **Q2 (Main + Cross):** $\text{Rel}=5.0, \text{Dep}=2.5, \text{Str}=2.5, \text{Prof}=5.0 \implies \text{Mean} = \mathbf{3.8} / 10$
- **Q3 (Repeat Prompt / Unanswered):** $\text{Rel}=0.0, \text{Dep}=0.0, \text{Str}=0.0, \text{Prof}=0.0 \implies \text{Mean} = \mathbf{0.0} / 10$
- **Q4 (Unasked):** $\mathbf{0.0} / 10$
- **Q5 (Unasked):** $\mathbf{0.0} / 10$
- **Q6 (Unasked):** $\mathbf{0.0} / 10$

### Top Dimension Card Averages (Mean across all $N=6$ planned questions)
- **Relevance:** $(5.0 + 5.0 + 0 + 0 + 0 + 0) / 6 = 10.0 / 6 = \mathbf{1.7} / 10$
- **Depth & Evidence:** $(3.8 + 2.5 + 0 + 0 + 0 + 0) / 6 = 6.3 / 6 = \mathbf{1.1} / 10$
- **Structure & Clarity:** $(5.0 + 2.5 + 0 + 0 + 0 + 0) / 6 = 7.5 / 6 = \mathbf{1.2} / 10$
- **Professionalism:** $(5.0 + 5.0 + 0 + 0 + 0 + 0) / 6 = 10.0 / 6 = \mathbf{1.7} / 10$

### Headline Score ($N=6$)
$$\text{Overall Headline Score} = \frac{\sum_{i=1}^6 Q_i}{6 \times 10} \times 100 = \frac{4.7 + 3.8 + 0 + 0 + 0 + 0}{60} \times 100 = \frac{8.5}{60} \times 100 = \mathbf{14.2} / 100$$
- Stored Database Score: `14.2 / 100.0` (Exact mathematical match; 0.00 pts diff).
- Answered Average (answered questions only): $(4.7 + 3.8) / 2 = \mathbf{4.2} / 10$.
- Scored Turns Count: `2`
- Answered Count: `3` (Turns with candidate voice captured: Q1, Q2, and the empty Q3 turn)
- Unscored Turns Count: `1`
- Total Planned Questions: `6`

---

## 4. Evaluator Telemetry & Model Details

- **Exchange 1:** Evaluated with `gemini-3.5-flash-lite` (Fallback triggered due to 429 rate limit on Groq `qwen/qwen3.8-27b`; `had_fallback: true`, `had_429_retry: true`).
- **Exchange 2:** Evaluated with `qwen/qwen3.8-27b` on Groq (`had_fallback: false`, `had_429_retry: false`).
- **Audit Defect Note:** On Turn 7, the candidate clicked Done without speaking, which invoked the awkward case repeat prompt (*"I didn't catch that. Could you please repeat your answer?"*). When the candidate clicked "End Interview" 72 ms later, `InterviewEngine.get_evaluated_turns_summary()` captured the asked text of Q3 as the repeat prompt text rather than the original planned main question text.
- **Audit Read-Only Confirmation:** No code files under `backend/` or `frontend/` were modified.
