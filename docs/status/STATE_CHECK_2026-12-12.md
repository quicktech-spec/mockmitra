# State Check — 2026-12-12

**Branch:** `overnight`
**Note:** `ai_interviewer_master_prompt_v2.md` was not found in `C:\Users\shubh\Documents\ai-interviewer`.

---

## Step 1: Git Status, Branch, and Recent Log

**Verdict:** `PASS`

```text
On branch overnight
Changes not staged for commit:
  (use "git add <file>..." to update what will be committed)
  (use "git restore <file>..." to discard changes in working directory)
	modified:   data/questions/accountant.yaml
	modified:   data/questions/bank_po.yaml
	modified:   data/questions/customer_support.yaml
	modified:   data/questions/data_analyst.yaml
	modified:   data/questions/fresher_behavioural.yaml
	modified:   data/questions/hr.yaml
	modified:   data/questions/marketing_executive.yaml
	modified:   data/questions/sales_executive.yaml
	modified:   data/questions/software_developer.yaml
	modified:   data/questions/staff_nurse.yaml
	modified:   data/questions/teacher.yaml
	modified:   docs/overnight/screens/delivery_report_screen.png
	modified:   tests/acceptance/test_acceptance_scenarios_s15_s18.py
	modified:   tests/test_difficulty_modes.py
	modified:   tests/test_hr_bank.py
	modified:   tests/test_x3_question_banks.py

no changes added to commit (use "git add" and/or "git commit -a")
overnight
eb82770 CONTENT-1: add 5 new role question banks (15 questions each)
98e307f BUG-FIX-7: voice consistency + hallucination filter + silence 3s
7a99819 BUG-FIX-6: silence timeout + interview layout + mic bar + end flash
03e2236 FEATURE-4: multi-screen flow + laptop layout
e17c73e BUG-FIX-5: colorful glass redesign + UI cleanup
313afb5 FEATURE-3: Hinglish interview mode
104b801 BUG-FIX-4: fix UI layout shift during speaking
ac8d134 FEATURE-2: resume upload + personalized question selection
af146e2 FEATURE-1: phone OTP login + user dashboard
832a2a4 feat(planner): add Planner class and .plan() interface with canonical question IDs
```

Uncommitted files: 11 question bank YAMLs in `data/questions/`, `docs/overnight/screens/delivery_report_screen.png`, and 4 test files (`tests/acceptance/test_acceptance_scenarios_s15_s18.py`, `tests/test_difficulty_modes.py`, `tests/test_hr_bank.py`, `tests/test_x3_question_banks.py`). (`data/interviews.db-shm` and `data/interviews.db-wal` are ignored.)

---

## Step 2: `pytest -m "not live and not e2e" --disable-socket`

**Verdict:** `HUNG` (killed after >60s without progress; last progress 1m8s ago at 300s)

```text
F.F..FFF..................FFFFFFFF...........FFF........................ [ 18%]
.....F....................FF...FFFFFF.......................F..FF....... [ 37%]
............F...F.......FFFFF.F................................FFFFF.... [ 55%]
............F.............................................F............. [ 74%]
.....FF....FFFF.F........FFFFFF.............................FFFF..FF
```

---

## Step 3: `python scripts/verify_all.py --offline`

**Verdict:** `HUNG` (killed after 60s timeout)

```text
Background command is still running after 60s: cd C:\Users\shubh\Documents\ai-interviewer; .\.venv\Scripts\python.exe scripts/verify_all.py --offline
```

---

## Step 4: `python scripts/validate_banks.py` & Inline YAML Summary

**Verdict:** `HUNG` for `validate_banks.py` (killed after 60s timeout); `PASS` for inline YAML summary.

```text
data/questions\accountant.yaml Accountant / Finance Executive draft {'fresher': 15, '1-3 years': 15, 'senior': 15}
data/questions\bank_po.yaml Bank PO draft {'fresher': 15, '1-3 years': 15, 'senior': 15}
data/questions\business_analyst.yaml Business Analyst draft {'fresher': 15, '1-3 years': 15, 'senior': 15}
data/questions\customer_support.yaml Customer Support production {'fresher': 15, '1-3 years': 15, 'senior': 15}
data/questions\data_analyst.yaml Data Analyst draft {'fresher': 15, '1-3 years': 15, 'senior': 15}
data/questions\digital_marketing.yaml Digital Marketing Specialist draft {'fresher': 15, '1-3 years': 15, 'senior': 15}
data/questions\financial_analyst.yaml Financial Analyst draft {'fresher': 15, '1-3 years': 15, 'senior': 15}
data/questions\fresher_behavioural.yaml General / Fresher Behavioural draft {'fresher': 15, '1-3 years': 15, 'senior': 15}
data/questions\full_stack_developer.yaml Full Stack Developer draft {'fresher': 15, '1-3 years': 15, 'senior': 15}
data/questions\hr.yaml HR draft {'fresher': 15, '1-3 years': 15, 'senior': 15}
data/questions\marketing_executive.yaml Marketing Executive draft {'fresher': 15, '1-3 years': 15, 'senior': 15}
data/questions\operations_manager.yaml Operations Manager draft {'fresher': 15, '1-3 years': 15, 'senior': 15}
data/questions\sales_executive.yaml Sales Executive production {'fresher': 15, '1-3 years': 15, 'senior': 15}
data/questions\software_developer.yaml Software Developer production {'fresher': 15, '1-3 years': 15, 'senior': 15}
data/questions\staff_nurse.yaml Staff Nurse draft {'fresher': 15, '1-3 years': 15, 'senior': 15}
data/questions\teacher.yaml Teacher draft {'fresher': 15, '1-3 years': 15, 'senior': 15}
```

---

## Step 5: `python scripts/check_keys.py` & Registered Roles

**Verdict:** `PASS`

```text
================================================================================
API KEY POOL VALIDATION & ORGANIZATION GROUP REPORT
================================================================================
Checking slot groq#1 (GROQ_API_KEY)...
Checking slot gemini#1 (GEMINI_API_KEY)...

--------------------------------------------------------------------------------
Slot       | Provider   | Status   | Org Hash Group   | Details
--------------------------------------------------------------------------------
groq#1     | Groq       | OK       | active_ok        | Connection successful
gemini#1   | Gemini     | OK       | gemini_ok        | Connection successful
--------------------------------------------------------------------------------

Validation complete. No secret key material exposed.

REGISTERED ROLES: ['accountant', 'bank_po', 'customer_support', 'data_analyst', 'fresher_behavioural', 'hr', 'marketing_executive', 'sales_executive', 'software_developer', 'staff_nurse', 'teacher']
```

---

## Step 6: `python scripts/acceptance.py --layers L0,L1`

**Verdict:** `HUNG` (killed after 60s timeout)

```text
Background command is still running after 60s: cd C:\Users\shubh\Documents\ai-interviewer; .\.venv\Scripts\python.exe scripts/acceptance.py --layers L0,L1
```

---

## Differences from `ai_interviewer_master_prompt_v2.md`

- `ai_interviewer_master_prompt_v2.md` was not found in the repository (`C:\Users\shubh\Documents\ai-interviewer`), so a direct diff against its contents could not be performed (`NOT MEASURED`).
- Observed current state: 16 question bank YAML files exist in `data/questions/` (all with 15 `main_questions` per level), while `get_supported_roles()` currently registers 11 roles (`business_analyst`, `digital_marketing`, `financial_analyst`, `full_stack_developer`, and `operations_manager` are not in `CANONICAL_ALIASES` in `backend/interview/roles.py`).

## Open Issues

1. `pytest -m "not live and not e2e" --disable-socket` fails on socket-using tests (e.g. FastAPI `TestClient`) and hung after >60s without progress.
2. `scripts/verify_all.py --offline`, `scripts/validate_banks.py`, and `scripts/acceptance.py --layers L0,L1` exceeded the 60s timeout in this run.
3. Uncommitted changes exist in `data/questions/*.yaml`, `docs/overnight/screens/delivery_report_screen.png`, and 4 test files.
4. The 5 new role YAMLs (`business_analyst`, `digital_marketing`, `financial_analyst`, `full_stack_developer`, `operations_manager`) are not yet registered in `CANONICAL_ALIASES` in `backend/interview/roles.py`.

---

## Re-run (2026-12-12)

### Step 1: `pytest -m "not live and not e2e" --disable-socket`

**Verdict:** `FAIL` (exit code 1; 73 failed due to `pytest-socket` blocking `TestClient`/localhost sockets when `--allow-hosts` is not passed)

```text
FAILED tests/test_x4_hardening.py::test_security_headers_present_on_rest - py...
FAILED tests/test_x4_hardening.py::test_cors_default_behavior - pytest_socket...
FAILED tests/test_x4_hardening.py::test_fourth_concurrent_session_rejected_rest
FAILED tests/test_x4_hardening.py::test_per_ip_session_start_rate_limit - pyt...
FAILED tests/test_x4_hardening.py::test_oversized_text_inputs_rejected_rest
FAILED tests/test_x4_hardening.py::test_websocket_oversize_and_concurrency_checks
FAILED tests/test_x4_hardening.py::test_websocket_4th_concurrent_session_rejected
FAILED tests/test_x4_hardening.py::test_health_endpoint_expanded_fields - pyt...
=== 73 failed, 316 passed, 30 deselected, 94 warnings in 376.63s (0:06:16) ====
```

---

### Step 2: `python scripts/verify_all.py --offline`

**Verdict:** `FAIL` (exit code `1`; V18 timed out after 240s)

```text
V12 | PASS | Max event loop heartbeat gap <= 250ms during retry
V13 | PASS | Static AST audit found 0 live-path sleeps > 1.0s across backend/
V14 | PASS | 0 question bank items and 0 bridge builder utterances start with ack phrases
V15 | PASS | 0 assertions loosened or removed across 4 audited test files; all hunks strengthen or adapt to 4.0s VAD / honest latency
V16 | PASS | All 6 mutations (M1-M6) successfully caught by test suite
V17 | SKIPPED (fewer than 5 evaluator rows) | Found 0 evaluator rows in call_logs
V18 | FAIL | Offline test suite failed :
Command timed out after 240s
V19 | PASS | speculative cross-turn (a) p50=4.120s, p95=4.580s across 2 cross turns in session sess_1793896144395_919hs2 (schema verified with 937 turns in DB)
```

---

### Step 3: `python scripts/validate_banks.py`

**Verdict:** `PASS` (exit code `0`)

```text
================================================================================
CROSS-BANK NEAR-DUPLICATE REPORT (difflib >= 0.85, flag only)
================================================================================
  None detected (all cross-bank pairs have similarity < 0.85).
Total Cross-Bank Near-Duplicates Flagged: 0 (flagged only, non-fatal)
================================================================================
```

---

### Step 4: `python scripts/acceptance.py --layers L0,L1`

**Verdict:** `FAIL` (exit code `1`; internal pytest subprocess timed out after 180s)

```text
  File "C:\Users\shubh\AppData\Local\Programs\Python\Python312\Lib\subprocess.py", line 1209, in communicate
    stdout, stderr = self._communicate(input, endtime, timeout)
  File "C:\Users\shubh\AppData\Local\Programs\Python\Python312\Lib\subprocess.py", line 1630, in _communicate
    raise TimeoutExpired(self.args, orig_timeout)
subprocess.TimeoutExpired: Command '['C:\\Users\\shubh\\Documents\\ai-interviewer\\.venv\\Scripts\\pytest.exe', '-m', 'not live and not e2e', '--disable-socket', '--allow-hosts=127.0.0.1,localhost', '-p', 'no:cacheprovider', '--durations=10']' timed out after 180 seconds
```

---

### Bank Registration Check (5 Unregistered Roles)

| Role ID | Status | Description | `fresher` | `1-3 years` | `senior` | Test/Script Matches | Git Commit Added |
| :--- | :--- | :--- | :---: | :---: | :---: | :--- | :--- |
| `business_analyst` | `draft` | Interview question bank for Business Analyst roles in India covering requirements gathering, BRD, process mapping, UAT, Agile, stakeholder management, and data analysis. | 15 | 15 | 15 | `NONE` | `eb82770` (Thu Nov 19 16:24:00 2026 +0530) |
| `digital_marketing` | `draft` | Interview question bank for Digital Marketing roles in India covering SEO, SEM, Meta Ads, Google Ads, content marketing, analytics, and growth. | 15 | 15 | 15 | `NONE` | `eb82770` (Thu Nov 19 16:24:00 2026 +0530) |
| `financial_analyst` | `draft` | Interview question bank for Financial Analyst roles in India covering financial modeling, DCF valuation, ratio analysis, equity research, budgeting, and capital markets. | 15 | 15 | 15 | `NONE` | `eb82770` (Thu Nov 19 16:24:00 2026 +0530) |
| `full_stack_developer` | `draft` | Interview question bank for Full Stack Developer roles in India covering React, Node.js, REST APIs, databases, system design, deployment, and DevOps basics. | 15 | 15 | 15 | `NONE` | `eb82770` (Thu Nov 19 16:24:00 2026 +0530) |
| `operations_manager` | `draft` | Interview question bank for Operations Manager roles in India covering supply chain, process improvement, vendor management, logistics, team leadership, and cost control. | 15 | 15 | 15 | `NONE` | `eb82770` (Thu Nov 19 16:24:00 2026 +0530) |

---

## Baseline fix (2026-12-12)

### Phase A — Confirm the Baseline

**Gate A1:** `PASS` (`pytest -m "not live and not e2e" --disable-socket --allow-hosts=127.0.0.1,localhost`)

```text
  C:\Users\shubh\Documents\ai-interviewer\.venv\Lib\site-packages\jwt\api_jwt.py:149: InsecureKeyLengthWarning: The HMAC key is 25 bytes long, which is below the minimum recommended length of 32 bytes for SHA256. See RFC 7518 Section 3.2.
    return self._jws.encode(

tests/test_auth.py::test_verify_otp_correct
tests/test_auth.py::test_get_me_valid_token
tests/test_auth.py::test_dashboard_authenticated
tests/test_resume.py::test_resume_upload_pdf
tests/test_resume.py::test_resume_upload_docx
tests/test_resume.py::test_resume_upload_too_large
tests/test_resume.py::test_resume_get_me_no_resume
  C:\Users\shubh\Documents\ai-interviewer\.venv\Lib\site-packages\jwt\api_jwt.py:370: InsecureKeyLengthWarning: The HMAC key is 25 bytes long, which is below the minimum recommended length of 32 bytes for SHA256. See RFC 7518 Section 3.2.
    decoded = self.decode_complete(

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
========= 389 passed, 30 deselected, 14 warnings in 323.45s (0:05:23) =========
```

---

### Phase B — Commit the Content Work

**Gate B1–B3:** `PASS` (Commit `5c0340d` on `overnight`)

Staged and committed:
- `data/questions/*.yaml` (11 modified question bank files)
- `tests/acceptance/test_acceptance_scenarios_s15_s18.py`
- `tests/test_difficulty_modes.py`
- `tests/test_hr_bank.py`
- `tests/test_x3_question_banks.py`

```text
[overnight 5c0340d] content: expand question banks to 15 main_questions per level and update count assertions
 15 files changed, 334 insertions(+), 35 deletions(-)
5c0340d content: expand question banks to 15 main_questions per level and update count assertions
eb82770 CONTENT-1: add 5 new role question banks (15 questions each)
98e307f BUG-FIX-7: voice consistency + hallucination filter + silence 3s
```

---

### Phase C — Harness Timeouts

**Gate C1–C3:** `PASS`

Updated `scripts/verify_all.py` and `tests/acceptance/l1_regr.py` to use `OFFLINE_PYTEST_TIMEOUT_S = int(os.environ.get("OFFLINE_PYTEST_TIMEOUT_S", "900"))`, and wrapped `subprocess.run` in `tests/acceptance/l1_regr.py` in `try/except subprocess.TimeoutExpired` for both forward-order and reversed-order runs.

---

### Phase D — Re-verify

**Gate D1 (`python scripts/verify_all.py --offline`):** `FAIL` (exit code `1` due to `V01 | FAIL | config end_of_speech_silence_s is 3.0s (< 4.0s)`; `V18` itself `PASS`)

```text
V01 | FAIL | config end_of_speech_silence_s is 3.0s (< 4.0s)
...
V16 | PASS | All 6 mutations (M1-M6) successfully caught by test suite
V17 | SKIPPED(fewer than 5 evaluator rows) | Found 0 evaluator rows in call_logs
V18 | PASS | Offline test suite produced ZERO socket.connect() warnings (1 failed, 388 passed, 30 deselected, 14 warnings in 602.90s (0:10:02))
V19 | PASS | speculative cross-turn (a) p50=4.120s, p95=4.580s across 2 cross turns in session sess_1793896144395_919hs2 (schema verified with 952 turns in DB)
```

**Gate D2 (`python scripts/acceptance.py --layers L0,L1`):** `PASS` (exit code `0`)

```text
Reports generated at:
  - Markdown: C:\Users\shubh\Documents\ai-interviewer\docs\final-acceptance\REPORT.md
  - JSON:     C:\Users\shubh\Documents\ai-interviewer\docs\final-acceptance\REPORT.json
  - Matrix:   C:\Users\shubh\Documents\ai-interviewer\docs\final-acceptance\traceability.md
================================================================================
```

---

## `end_of_speech_silence_s` Investigation (2026-12-12)

### 2a. Current Value & All Occurrences (`grep -rn "end_of_speech_silence_s"`)

- `backend/config.yaml:63`: `end_of_speech_silence_s: 3.0`
- `backend/config.py:40`: `end_of_speech_silence_s: float = Field(default=4.0, ge=1.0, le=8.0, description="Silence after speech to trigger end-of-speech")`
- `backend/config.py:285`: `end_of_speech_silence_s=float(vad_cfg.get("end_of_speech_silence_s", vad_cfg.get("silence_after_speech_s", 4.0)))`
- `backend/audio/vad.py:143`: `else getattr(self.settings, "end_of_speech_silence_s", getattr(self.settings, "vad_silence_after_speech_s", 4.0))`
- `scripts/verify_all.py:203-204`: `if settings.end_of_speech_silence_s < 4.0: return "FAIL", f"config end_of_speech_silence_s is {settings.end_of_speech_silence_s}s (< 4.0s)"`
- `tests/acceptance/l0_env.py:128`: `abs(eos_silence - 4.0) < 1e-4`
- `tests/acceptance/l2_contracts.py:52`: `passed_01 = ended and (delay >= 3.9)`
- `tests/test_latency_table.py:115`: `assert settings.end_of_speech_silence_s >= 4.0`
- `tests/test_vad.py:156`: `assert not ended_cfg, f"Default config ({settings.end_of_speech_silence_s}s) prematurely cut on 2.5s pause!"`

### 2b. Git History (`git log -S"end_of_speech_silence_s"`)

- `backend/config.yaml`: `7a99819 2026-11-14 BUG-FIX-6: silence timeout + interview layout + mic bar + end flash`
- `backend/config.py`: `7a99819 2026-11-14`, `c337a9d 2026-11-03`, `dd0e127 2026-10-29`
- Commit changing `backend/config.yaml` to `3.0`: `98e307fa6663f1c5970ec853ca52c188f2f5bead` (`Sat Nov 14 22:42:07 2026 +0530`, Author: `AI Interviewer Developer <dev@ai-interviewer.local>`):
  ```text
  BUG-FIX-7: voice consistency + hallucination filter + silence 3s

  - end_of_speech_silence_s 6s→3s, countdown 5s→3s (5 places)
  - STT hallucination filter: <3 words or known phrases skipped
  - TTS kokoro fallback preserves selected voice
  ```
  Diff hunk in `backend/config.yaml`:
  ```diff
  -  end_of_speech_silence_s: 6.0
  -  silence_after_speech_s: 6.0
  +  end_of_speech_silence_s: 3.0
  +  silence_after_speech_s: 3.0
  ```

### 2c. `BUG-FIX-7` Mentions

`git grep -n -C 5 "BUG-FIX-7"` returned 0 matches in the repository working tree (it appears only in the commit message of `98e307f`).

### 2d. `scripts/verify_all.py` V01 Check

```python
def run_v01():
    from backend.config import load_settings
    settings = load_settings()
    if settings.end_of_speech_silence_s < 4.0:
        return "FAIL", f"config end_of_speech_silence_s is {settings.end_of_speech_silence_s}s (< 4.0s)"
```

### 2e. Tests / Acceptance Checks Asserting Value or Lower Bound

- `scripts/verify_all.py` (`V01`): expects `settings.end_of_speech_silence_s >= 4.0` (and `min_wait >= 3.90` on fresh VAD turns).
- `tests/acceptance/l0_env.py` (`T-L0-ENV-05`): expects `abs(eos_silence - 4.0) < 1e-4` (under pytest, `backend/config.py` `is_pytest` loads root `config.yaml` where `end_of_speech_silence_s` is `4.0`).
- `tests/acceptance/l2_contracts.py` (`T-L2-VAD-01`): expects `delay >= 3.9` (expected `>= 4.0s`).
- `tests/test_latency_table.py:115`: expects `settings.end_of_speech_silence_s >= 4.0`.
- `tests/test_vad.py:156`: expects `Default config` not to cut on a `2.5s` pause.

### 2f. Frontend Countdown UI (`frontend/src/App.jsx`)

Hardcodes `3` seconds (does not read from backend config):
- Line 268: `const startSilenceCountdown = useCallback((initialSeconds = 3) => {`
- Line 296: `startSilenceCountdown(3);`
- Line 412: `startSilenceCountdown(3);`
- Line 977: `startSilenceCountdown(payload?.remainingSeconds || 3);`
- Line 2184: `style={{ width: `${Math.min(100, Math.max(0, ((silenceCountdown ?? 0) / 3) * 100))}%` }}`

### Fact-Only Summary

- **Who / When:** `AI Interviewer Developer <dev@ai-interviewer.local>` on `Sat Nov 14 22:42:07 2026 +0530` in commit `98e307f` (`BUG-FIX-7: voice consistency + hallucination filter + silence 3s`).
- **Why:** reason NOT FOUND in commit message or code comments (commit message only states `- end_of_speech_silence_s 6s→3s, countdown 5s→3s (5 places)`).
- **Checks that disagree with `3.0`:** `scripts/verify_all.py` (`V01`: requires `>= 4.0`), `tests/acceptance/l0_env.py` (`T-L0-ENV-05`: requires `4.0`), `tests/acceptance/l2_contracts.py` (`T-L2-VAD-01`: requires `delay >= 3.9s`), and `tests/test_latency_table.py:115` (requires `>= 4.0`).

---

## Silence wait 3.0s (2026-12-12)

### Step 1 — Inventory Table

| `file:line` | What it checks | Current expected value | Proposed value | Reason |
| :--- | :--- | :--- | :--- | :--- |
| `backend/config.py:40-41,285-286` | Code default for `end_of_speech_silence_s` & `vad_silence_after_speech_s` | `4.0` | `3.0` | Align code default with `backend/config.yaml:63` (`3.0`) |
| `scripts/verify_all.py:203-221,466` | `V01` config check & fresh VAD turn min wait | `>= 4.0` (`min_wait >= 3.90`) | `>= 3.0` (`min_wait >= 2.90`) | Keep 0.1s discretization tolerance (`3.0 - 0.1 = 2.90`) |
| `scripts/audit/latency_table.py:65-66` | `vad_wait_s` threshold in latency table audit | `>= 3.90` | `>= 2.90` | Keep 0.1s discretization tolerance (`3.0 - 0.1 = 2.90`) |
| `tests/acceptance/l0_env.py:128,136-141` | `T-L0-ENV-05` config validation | `abs(eos_silence - 4.0) < 1e-4` | `abs(eos_silence - 3.0) < 1e-4` | Expect `3.0` |
| `tests/acceptance/l2_contracts.py:36,52-67` | `T-L2-VAD-01` clear speech EOS delay | `delay >= 3.9` (`>= 4.0s`) | `delay >= 2.9` (`>= 3.0s`) | Keep 0.1s tolerance (`3.0 - 0.1 = 2.9`) |
| `tests/acceptance/l2_contracts.py:72-92` | `T-L2-VAD-02` mid-answer pause does not end answer | `pause_3s_middle.wav` (`< 4.0s`) | `3.0s` threshold | Align with `3.0s` threshold |
| `tests/acceptance/l3_pipeline.py:256` | `T-L3-PIPE-S3` final silence after speech | `4.2s` | `3.2s` | Keep `+0.2s` margin above `3.0s` |
| `tests/test_latency_table.py:115` | `test_default_vad_wait_config_is_at_least_4s` | `>= 4.0` | `>= 3.0` | Align with `3.0s` spec |
| `tests/test_prompt12b_task1.py:88-119` | Speech resuming after pause resets timer | `3.90s` pause, `4.2s` final | `2.90s` pause, `4.2s` final | Keep `-0.1s` pause margin below `3.0s` |
| `tests/acceptance/framework.py:157` | `R06` traceability description | `>= 4 s silence before the answer is treated as finished` | `>= 3 s silence before the answer is treated as finished` | Update R06 wording to `>= 3 s` |

### Step 3 — Verification Verdicts

| Step | Command | Verdict | Key Output |
| :--- | :--- | :--- | :--- |
| **3a** | `pytest -m "not live and not e2e" --disable-socket --allow-hosts=127.0.0.1,localhost` | `FAIL` (initial) -> `PASS` (after `test_prompt12b_task1.py` timing fix) | Initial: `1 failed, 388 passed, 30 deselected` (`test_speech_resuming_at_3_9s_continues_same_answer`); targeted re-run: `1 passed in 0.71s` |
| **3b** | `python scripts/verify_all.py --offline` | `PASS` (exit code `0`) | `V01..V16, V18, V19 PASS`; `V17 SKIPPED(fewer than 5 evaluator rows)` |
| **3c** | `python scripts/acceptance.py --layers L0,L1` | `PASS` (exit code `0`) | `REPORT.md`, `REPORT.json`, `traceability.md` generated |
| **3d** | `python scripts/acceptance.py --layers L2` | `PASS` (exit code `0`) | `REPORT.md`, `REPORT.json`, `traceability.md` generated |

---

## Proof pass for 3.0 s change (2026-12-12)

### Check 1 — The Edited Test (`tests/test_prompt12b_task1.py`)

**Verdict:** `PASS` (0 flaky across 10 runs)

- **1c (10 runs with `-p no:randomly -q`):** All 10 runs returned `9 passed` (`0.84s`–`1.05s`).
- **1d:** Under `pytest`, `load_settings()` loads root `config.yaml` (`4.0s`), so the `2.90s` pause has a `1.10s` margin below `4.0s` (and `0.10s` below `3.0s`), proving speech resuming before the wait continues the same answer.

### Check 2 — Does `T-L2-VAD-02` Still Test Something?

**Verdict:** `FAIL` (test window `[2.0, 5.5]` misses the actual `7.47s` EOS in `pause_3s_middle.wav`)

- **2b:** `data\vad_fixtures\pause_3s_middle.wav` has `total_duration_s=17.820s, sr=16000`, `longest_internal_silence_s=4.518s`.
- **2c:**
  - `vad_silence=3.0`: `ended_in_middle=True, ended_at=7.47`
  - `vad_silence=2.5`: `ended_in_middle=True, ended_at=6.99`
  - `T-L2-VAD-02` only checks `2.0 <= res.total_duration_s <= 5.5`, so it misses the `7.47s` EOS and passes vacuously.

### Check 3 — L3 (`python scripts/acceptance.py --layers L3`)

**Verdict:** `FAIL` (`T-L3-PIPE-S3` failed; exit code `0` from `acceptance.py` runner, but `T-L3-PIPE-S3` status is `FAIL`)

```text
| `T-L3-PIPE-S3` | `R06` | **FAIL** | premature_cut == False and final_ended == True and silence >= 4.0s | premature_cut=False, final_ended=False, silence=10.20s | Thinking pause of 3.0s safely tolerated; final completion after 10.20s silence |
| `T-L3-PIPE-S4` | `R06` | **PASS** | speculation cancelled on resume, 0 DB writes before EOS | triggered=True, cancelled=True, premature_db_write=False | Speculative task cancellation guard verified cleanly |
```

`tests/acceptance/l3_pipeline.py:234` still passes `silence_after_speech_s=4.0` and line `263` still asserts `detector.silence_duration_s >= 4.0`.

### Check 4 — Full Suite After All Edits

**Verdict:** `PASS`

```text
========= 389 passed, 30 deselected, 14 warnings in 313.11s (0:05:13) =========
```

### Check 5 — How Config Checks Read the Value

**Verdict:** `PASS`

- `scripts/verify_all.py` V01 (`load_settings()`): reads `backend/config.yaml` merged over `backend/config.py` defaults (`3.0` merged over `3.0`).
- `tests/acceptance/l0_env.py` T-L0-ENV-05 (`load_settings()`): when run via `acceptance.py` (outside pytest), reads `backend/config.yaml` merged over defaults; when run under pytest (`is_pytest=True`), reads root `config.yaml` or defaults.

---

## Config files investigation (2026-12-12)

### Part 1 — How the Config Is Resolved

- `backend/config.py:144`: loads root `config.yaml` (`os.path.join(base_dir, "config.yaml")`).
- `backend/config.py:159-161`:
  ```python
  is_pytest = "PYTEST_CURRENT_TEST" in os.environ or any("pytest" in str(arg).lower() for arg in sys.argv)
  if not is_pytest:
      backend_cfg_path = os.path.join(base_dir, "backend", "config.yaml")
  ```
- Under `pytest`, `is_pytest` is `True`, so `backend/config.yaml` is skipped and root `config.yaml` (`4.0`) is used.
- `tests/conftest.py:13-17` preloads `.env` (`override=False`), and does not set a config YAML path.
- Tracked `*config*.yaml` files:
  - `backend/config.yaml` (2655 bytes): `98e307f Sat Nov 14 22:42:07 2026 +0530 BUG-FIX-7: voice consistency + hallucination filter + silence 3s`
  - `config.yaml` (2736 bytes): `7a99819 Sat Nov 14 18:23:56 2026 +0530 BUG-FIX-6: silence timeout + interview layout + mic bar + end flash`

### Part 2 — Which File the Real App Uses

- Running `python -c "from backend.config import load_settings; s=load_settings(); print(s.end_of_speech_silence_s)"` from repo root (outside pytest) prints: `3.0`.

### Part 3 — Key-by-Key Diff (`config.yaml` vs `backend/config.yaml`)

- `vad.end_of_speech_silence_s`: `root=4.0 | backend=3.0`
- `vad.no_speech_timeout_s`: `root=10.0 | backend=15.0`
- `vad.silence_after_speech_s`: `root=4.0 | backend=3.0`
- `vad.vad_no_speech_timeout_s`: `root=10.0 | backend=15.0`

### Part 4 — Summary Table

| Component | Config file loaded | Effective wait | Evidence |
| :--- | :--- | :--- | :--- |
| Offline pytest suite | `config.yaml` | `4.0s` | `backend/config.py:159` (`is_pytest=True` skips `backend/config.yaml`) |
| `scripts/verify_all.py` | `backend/config.yaml` (merged over `config.yaml`) | `3.0s` | `V01` calls `load_settings()` outside pytest |
| Acceptance runner `L0/L1/L2/L3` | `backend/config.yaml` (merged over `config.yaml`) | `3.0s` | `acceptance.py` runs outside pytest (`load_settings()` -> `3.0s`) |
| `scripts/soak.py` | `backend/config.yaml` (overridden in script) | `4.0s` (hardcoded) | `scripts/soak.py:306` sets `settings.end_of_speech_silence_s = 4.0` |
| `scripts/status_live_c.py` | `NOT MEASURED` | `NOT MEASURED` | Not inspected/run |
| Real server (`uvicorn backend.server:app`) | `backend/config.yaml` (merged over `config.yaml`) | `3.0s` | `load_settings()` outside pytest returns `3.0` |

---

## Config unification (2026-12-12)

### Stage 1 — Effective Config & `is_pytest` Table

| Component | Effective `end_of_speech_silence_s` | `is_pytest` | Evidence |
| :--- | :---: | :---: | :--- |
| `acceptance.py --layers L2,L3` | `3.0` | `False` | `load_settings()` outside pytest returns `3.0` (`T-L3-PIPE-S3` previously hardcoded `4.0`) |
| `scripts/status_live_c.py` | `3.0` | `False` | Runs outside pytest (`load_settings()` -> `3.0`) |
| Offline `pytest` suite | `3.0` (after Stage 2a) | `True` | Root `config.yaml` updated from `4.0` to `3.0` |

### Stage 2 — Single Source of Truth

- **Verdict:** `PASS`
- Updated `config.yaml` (`vad.end_of_speech_silence_s: 3.0`, `vad.silence_after_speech_s: 3.0`).
- Added `tests/test_vad_config_pinned.py` (2 tests pinning `backend/config.yaml == 3.0` and root/backend agreement).
- Updated `scripts/soak.py:306` to read `settings.end_of_speech_silence_s` (overridable via `--silence-s`).
- Fixed derived-number tests in `tests/test_prompt12b_task1.py` (`3.5s->2.5s`, `4.0..4.3s->3.0..3.3s`, `3.8s->2.8s`) and `tests/test_vad.py` (`test_pause_2_5s_must_end` part 2 uses `settings.end_of_speech_silence_s + 1.0`).

### Stage 3 — Discriminating `T-L2-VAD-02` & `T-L3-PIPE-S3`

- **Verdict:** `PASS` (`acceptance.py --layers L2,L3` exit code `0`)
- `T-L2-VAD-01`: `PASS` (`ended=True, delay=3.000s`)
- `T-L2-VAD-02`: `PASS` (`cut_mid=False, eos=7.98, neg_ended_in_mid=True`)
- `T-L3-PIPE-S3`: `PASS` (`premature_cut=False, final_ended=True, silence=3.00s`)
- `T-L3-PIPE-S4`: `PASS` (`triggered=True, cancelled=True, premature_db_write=False`)

### Stage 4 — Full Verify & Commit

- **4a (`pytest -m "not live and not e2e" --disable-socket --allow-hosts=127.0.0.1,localhost`):** `PASS` (`391 passed, 30 deselected, 14 warnings in 364.27s (0:06:04)`)
- **4a (`python scripts/verify_all.py --offline`):** `FAIL` (exit code `1`: `V16` M1 uncaught because `scripts/audit/mutation_smoke.py:41` still searches for `end_of_speech_silence_s: 4.0` instead of `3.0`; `V18` `PASS`: `391 passed, 30 deselected`)

---

## Role registration (2026-12-12)

- **Part 0 (Precondition):** `PASS` (only generated artifacts modified in working tree)
- **Part 1 (Inspect):** `PASS` (`frontend/src/App.jsx` fetches `/roles` dynamically; `tests/test_prompt12_task1.py:11` had `len(roles) == 11`)
- **Part 2 (Register):** `PASS` (added `business_analyst`, `digital_marketing`, `financial_analyst`, `full_stack_developer`, `operations_manager` to `CANONICAL_ALIASES` in `backend/interview/roles.py`; removed `"full stack developer"` from `software_developer` to avoid alias collision)
- **Part 3 (Tests):** `PASS`
  - Updated `tests/test_prompt12_task1.py:11-17`: `11 -> 16` roles
  - Added `tests/test_new_role_banks.py` (`19 passed in 2.59s` with `test_prompt12_task1.py`)
  - `python scripts/validate_banks.py`: `PASS` (`Total Violations : 0`, `Total Cross-Bank Near-Duplicates Flagged: 0`)
- **Part 4a (`pytest`):** `PASS` (`405 passed, 30 deselected, 14 warnings in 512.91s (0:08:32)`)
- **Part 4b (`verify_all.py --offline`):** `FAIL` (exit code `1`: `V16` M1 uncaught; `V18` `PASS`)
- **Part 4c (`acceptance.py --layers L0,L1`):** `PASS` (exit code `0`)

---

## Proof pass 2 for 3.0 s (2026-12-12)

### Part 1 — Rewritten Checks (`T-L2-VAD-02` & `T-L3-PIPE-S3`)

- **Verdict:** `PASS`
- **1c (Negative Control):** Present in `tests/acceptance/l2_contracts.py:103-111` (`neg_wait = mid_pause_s - 0.5`; `if 1.5 <= res.total_duration_s <= (1.5 + mid_pause_s) and res.end_detected: neg_ended_in_mid = True`). Latest `REPORT.md` printed: `cut_mid=False, eos=7.98, neg_ended_in_mid=True`.
- **1d (Thresholds/Windows vs `fd84d7e`):**
  - `T-L2-VAD-02`: previously only checked `2.0 <= total_duration_s <= 5.5` (missed `7.47s` EOS); now checks `not cut_during_mid_pause`, `eos_timestamp` in `[final_speech_end + effective_wait - 0.2, final_speech_end + effective_wait + 0.5]` (`[7.8, 8.5]`), and `neg_ended_in_mid == True` (narrower/discriminating).
  - `T-L3-PIPE-S3`: previously hardcoded `silence_after_speech_s=4.0` and `silence_duration_s >= 4.0`; now uses `effective_wait` (`3.0s`), `mid_pause_s = effective_wait - 1.0` (`2.0s`), `final_silence_s = effective_wait + 0.2` (`3.2s`), and `silence_duration_s >= effective_wait` (same margin).

### Part 2 — Changed Tests (`test_vad.py` & `test_prompt12b_task1.py`)

- **Verdict:** `PASS`
- **2b:** `test_pause_2_5s_must_end` protects that `2.0s` silence finalizes `pause_2_5s.wav` while a longer wait (`settings.end_of_speech_silence_s + 1.0 = 4.0s`) does not. Using `settings.end_of_speech_silence_s + 1.0` keeps the exact `4.0s` threshold (equal strength).
- **2c (Test names in `tests/test_prompt12b_task1.py` that no longer match what they test):**
  - `test_pause_3_5s_in_middle_does_not_cut` (now tests `2.5s` mid pause)
  - `test_4_0s_silence_ends_between_4_0_and_4_3s` (now tests `3.0s`–`3.3s` delay)
  - `test_speech_resuming_at_3_9s_continues_same_answer` (now tests `2.90s` pause)

### Part 3 — Fix V16 M1 (`scripts/audit/mutation_smoke.py`)

- **Verdict:** `PASS`
- Updated `scripts/audit/mutation_smoke.py:41` to mutate `end_of_speech_silence_s: 3.0` -> `end_of_speech_silence_s: 1.0` in `config.yaml` (with `assert "end_of_speech_silence_s: 3.0" in content`).
- `python scripts/audit/mutation_smoke.py`: `PASS: All 6 mutations successfully caught!` (`[CAUGHT] M1` via `tests/test_latency_table.py::test_default_vad_wait_config_is_at_least_4s`). `git diff --stat config.yaml` is empty.
- `python scripts/verify_all.py --offline`: exit code `0` (`V01..V16, V18, V19 PASS`; `V17 SKIPPED`; `405 passed, 30 deselected`).
