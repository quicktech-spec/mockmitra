# Candidate Content Evaluation Rubric & Scoring Specification

**Decision Date:** 2026-10-23 (Prompt 8 Harmonization)

This document defines the strict, objective evaluation rubric applied by the AI Interviewer engine.
All evaluations are decoupled into **Content Scoring** (objective technical and behavioral assessment) and **Language Coaching** (unscored feedback).

---

## 1. Unified 0–10 Scale Conversion & Dimension Definitions

Per the 2026-10-23 specification, all content dimensions and per-question evaluations are presented on a unified 0 to 10 scale using the deterministic mapping:

$$\text{score\_10} = \frac{x - 1.0}{4.0} \times 10.0$$

Where $x \in [1.0, 5.0]$:
* **1.0 $\to$ 0.0 / 10:** Missing, irrelevant, or incorrect response / Not answered.
* **2.0 $\to$ 2.5 / 10:** Basic response lacking concrete examples or depth.
* **3.0 $\to$ 5.0 / 10:** Competent response answering the question directly with standard conceptual understanding.
* **4.0 $\to$ 7.5 / 10:** Strong response with clear, structured reasoning, verified technical/business evidence, and tradeoffs.
* **5.0 $\to$ 10.0 / 10:** Exemplary, staff-level response with concrete quantitative metrics, multi-dimensional architectural tradeoffs, and systematic post-mortem prevention.

### Dimension Definitions

#### 1. Relevance (Weight: 30%)
* **Measures:** Whether the candidate directly answers the question asked without deflecting, changing the subject, or giving canned answers.
* **Scale (0–10):**
  * `10.0` (5.0 raw): Directly addresses every facet of the question with zero fluff.
  * `5.0` (3.0 raw): Addresses the general topic but misses a secondary constraint (e.g. versioning or security).
  * `0.0` (1.0 raw): Completely off-topic or evasive response.

#### 2. Depth and Evidence (Weight: 30%)
* **Measures:** Technical substance, real-world experience, concrete metrics, architectural choices, and tools mentioned.
* **Scale (0–10):**
  * `10.0` (5.0 raw): Includes concrete metrics (latency numbers, percentages, table sizes), specific tools, and why specific architectural decisions were chosen.
  * `5.0` (3.0 raw): Mentions standard tools and concepts without specific quantitative impact or implementation details.
  * `0.0` (1.0 raw): One-word or generic statements ("Used fast api", "Fixed it") with no evidence.

#### 3. Structure and Clarity (Weight: 20%)
* **Measures:** The logical progression of ideas (e.g., STAR framework: Situation &rarr; Task &rarr; Action &rarr; Result, or Problem &rarr; Diagnosis &rarr; Solution &rarr; Outcome).
* **CRITICAL FAIRNESS RULE:** Structure refers **ONLY** to the logical ordering of concepts, **NEVER** to English grammar, sentence syntax, or vocabulary. A broken-English response with clear problem-to-solution flow receives the same score as polished English.

#### 4. Professionalism (Weight: 20%)
* **STRICT DEFINITION:** Professionalism measures **ONLY** ownership, accountability, and a no-blame engineering attitude:
  * Taking personal responsibility for deliverables, system incidents, and mistakes.
  * Acknowledging constraints and technical debt without shifting blame to teammates, product managers, third parties, or users.
  * Demonstrating constructive post-mortem thinking (focusing on systemic prevention rather than complaining).
* **NEGATIVE CONTROLS (DO NOT REWARD OR PENALIZE):**
  * **DO NOT** reward polite phrasing ("Dear Sir", "Kind regards"), formal tone, or corporate jargon.
  * **DO NOT** penalize informal, conversational, or blunt delivery.
  * **DO NOT** penalize colloquial Hindi/Hinglish idioms or Indian English conversational markers.

---

## 2. Overall Score & Calculation Formula

### Definition of $N$
* $N$ represents the **Total Planned Main Questions** (e.g., $N = 6$ for a 10-minute session).
* **Warm-up does NOT count in $N$:** The introductory warm-up is Question 0 and serves to establish microphone audio and candidate comfort. It is unscored and excluded from $N$.
* "Question X of N" on screen and $N$ in the evaluation report headline are guaranteed to be the exact same number.

### Deterministic Headline Formula
The overall score is calculated directly from the per-question table so it can be verified by hand:

$$\text{Overall Score (/100)} = \frac{\sum_{i=1}^N \text{score\_10}_i}{N \times 10} \times 100$$

* **Unanswered or Skipped Questions:**
  * Any planned question that was skipped, silent, or unreached counts as **0.0 / 10** with status `"Not answered"`.
  * Unanswered questions **ARE** counted in the denominator ($N \times 10$), directly impacting the headline score.
* **Secondary Metric (Answered Only):**
  * The report displays a secondary line:
    $$\text{"Average on answered questions only: } X/10 \text{ (} M \text{ of } N \text{ answered)}"$$
    Where $M$ is the count of answered questions and $X = \frac{\sum_{\text{answered}} \text{score\_10}}{M}$.
* **Zero Answers Case:**
  * If zero candidate answers were recorded, the headline score is **0.0 / 100** and the report clearly displays:
    `"No answers were captured; check your microphone"`.

---

## 3. Language Coaching (Unscored)

* Up to 3 short, constructive tips on phrasing, vocabulary, or pacing.
* **STRICT ISOLATION:** Language coaching tips are stored separately in `language_coaching` and **NEVER** reduce, deduct, or alter any numerical content score.
