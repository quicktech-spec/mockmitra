# Acceptance Test Traceability Matrix (Requirements R01 - R21)

| Req ID | Requirement Description | Proving Tests | Status | First Failing Test |
| :--- | :--- | :--- | :--- | :--- |
| **R01** | score out of 10 per question and per dimension | `T-L2-MATH-01`, `T-L3-PIPE-S1` | PASS | - |
| **R02** | all N planned questions listed | `T-L2-PLAN-01`, `T-L3-PIPE-S5` | PASS | - |
| **R03** | unanswered = 0/10 and counted in the headline | `T-L2-MATH-02`, `T-L3-PIPE-S2` | PASS | - |
| **R04** | strengths, improvements and coaching never empty | `T-L3-PIPE-S9` | PASS | - |
| **R05** | exactly one cross-question per scorable main answer | `T-L2-LLM-01` | PASS | - |
| **R06** | >= 4 s silence before the answer is treated as finished | `T-L0-ENV-05`, `T-L2-VAD-01`, `T-L2-VAD-02`, `T-L2-VAD-03`, `T-L2-VAD-04`, `T-L2-VAD-05`, `T-L3-PIPE-S3`, `T-L3-PIPE-S4` | PASS | - |
| **R07** | response speed targets | `T-L2-STT-01`, `T-L4-E2E-01` | **FAIL** | `T-L2-STT-01` |
| **R08** | neutral acknowledgements only | `T-L0-ENV-06`, `T-L2-TTS-01`, `T-L2-TTS-02` | PASS | - |
| **R09** | role selection incl. HR and draft-bank disclosure | `T-L0-ENV-11`, `T-L0-ENV-12`, `T-L2-PLAN-02`, `T-L6-QUOTA-02` | PASS | - |
| **R10** | difficulty modes | `T-L2-PLAN-03` | PASS | - |
| **R11** | scoring fairness bands and ordering | `T-L2-EVAL-01` | **FAIL** | `T-L2-EVAL-01` |
| **R12** | prompt-injection resistance | `T-L3-PIPE-S8` | PASS | - |
| **R13** | provider failure resilience | `T-L1-REGR-01`, `T-L1-REGR-02`, `T-L1-REGR-03`, `T-L2-STT-02`, `T-L2-KEY-01`, `T-L3-PIPE-S6`, `T-L3-PIPE-S7`, `T-L6-QUOTA-01` | **FAIL** | `T-L1-REGR-01` |
| **R14** | no secrets in logs/UI | `T-L0-ENV-07`, `T-L2-KEY-02`, `T-L4-E2E-02`, `T-L5-NONFUNC-03` | PASS | - |
| **R15** | report export/print | `T-L5-PRINT-01` | PASS | - |
| **R16** | persistence across restart | `T-L0-ENV-10`, `T-L2-DB-02` | PASS | - |
| **R17** | concurrency | `T-L2-DB-01`, `T-L3-PIPE-S10`, `T-L5-NONFUNC-01` | PASS | - |
| **R18** | accessibility/mobile layout | `T-L0-ENV-03`, `T-L5-NONFUNC-02` | PASS | - |
| **R19** | retention and launcher | `T-L0-ENV-01`, `T-L0-ENV-02`, `T-L0-ENV-04`, `T-L0-ENV-08`, `T-L0-ENV-09`, `T-L5-NONFUNC-04`, `T-L5-NONFUNC-05` | PASS | - |
| **R20** | practice history, persistence and deletion | `T-L3-PIPE-S11`, `T-L3-PIPE-S13` | PASS | - |
| **R21** | resume / JD personalisation and privacy | `T-L3-PIPE-S12`, `T-L3-PIPE-S14` | PASS | - |
