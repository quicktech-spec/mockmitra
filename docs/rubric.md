# Candidate Content Evaluation Rubric & Scoring Specification

This document defines the strict, objective evaluation rubric applied by the AI Interviewer engine.
All evaluations are decoupled into **Content Scoring** (objective technical and behavioral assessment) and **Language Coaching** (unscored feedback).

---

## 1. Content Scoring Dimensions (1 to 5 Scale)

Each dimension is scored strictly from 1.0 to 5.0 in 0.5 increments:
* **1.0 = Poor:** Missing, irrelevant, or incorrect response.
* **2.0 = Basic:** Vague or minimal response lacking concrete examples or depth.
* **3.0 = Competent:** Answers the question directly with standard conceptual understanding.
* **4.0 = Strong:** Clear, structured response with verified technical/business evidence and tradeoffs (MOST GOOD CANDIDATE ANSWERS BELONG HERE).
* **5.0 = Exemplary:** Comprehensive, master/staff-level answer with concrete quantitative metrics, multi-dimensional architectural tradeoffs, and systematic post-mortem prevention. (DO NOT award 5.0 automatically for merely good answers; reserve for true ceiling performance).

### Dimension Definitions

### 1. Relevance
* **Measures:** Whether the candidate directly answers the question asked without deflecting, changing the subject, or giving canned answers.
* **Rubric:**
  * `5`: Directly addresses every facet of the question with zero fluff.
  * `3`: Addresses the general topic but misses a secondary constraint (e.g. versioning or security).
  * `1`: Completely off-topic or evasive response.

### 2. Depth and Evidence
* **Measures:** Technical substance, real-world experience, concrete metrics, architectural choices, and tools mentioned.
* **Rubric:**
  * `5`: Includes concrete metrics (latency numbers, percentages, table sizes), specific tools, and why specific architectural decisions were chosen.
  * `3`: Mentions standard tools and concepts without specific quantitative impact or implementation details.
  * `1`: One-word or generic statements ("Used fast api", "Fixed it") with no evidence.

### 3. Structure and Clarity
* **Measures:** The logical progression of ideas (e.g., STAR framework: Situation &rarr; Task &rarr; Action &rarr; Result, or Problem &rarr; Diagnosis &rarr; Solution &rarr; Outcome).
* **CRITICAL FAIRNESS RULE:** Structure refers **ONLY** to the logical ordering of concepts, **NEVER** to English grammar, sentence syntax, or vocabulary. A broken-English response with clear problem-to-solution flow receives the same score as polished English.

### 4. Professionalism
* **STRICT DEFINITION:** Professionalism measures **ONLY** ownership, accountability, and a no-blame engineering attitude:
  * Taking personal responsibility for deliverables, system incidents, and mistakes.
  * Acknowledging constraints and technical debt without shifting blame to teammates, product managers, third parties, or users.
  * Demonstrating constructive post-mortem thinking (focusing on systemic prevention rather than complaining).
* **NEGATIVE CONTROLS (DO NOT REWARD OR PENALIZE):**
  * **DO NOT** reward polite phrasing ("Dear Sir", "Kind regards"), formal tone, or corporate jargon.
  * **DO NOT** penalize informal, conversational, or blunt delivery.
  * **DO NOT** penalize colloquial Hindi/Hinglish idioms or Indian English conversational markers.

---

## 2. Overall Score (0 to 100 Scale)

* The overall score reflects candidate holistic competence on a 0 to 100 scale.
* Normalized weighted average of the 4 content dimensions:
  $$\text{Overall} = \left(\frac{\text{Relevance} + \text{Depth} + \text{Structure} + \text{Professionalism}}{20}\right) \times 100$$
* For Decision Engine routing:
  * $\ge 70$: Strong candidate (Difficulty +1 or deep follow-up)
  * $50 - 69$: Competent candidate (Targeted follow-up on weakest dimension)
  * $\le 49$: Struggling candidate (Difficulty -1 and simplify)

---

## 3. Language Coaching (Unscored)

* Up to 3 short, constructive tips on phrasing, vocabulary, or grammar.
* **STRICT ISOLATION:** Language coaching tips are stored separately in `language_coaching` and **NEVER** reduce, deduct, or alter any numerical content score.
