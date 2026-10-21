# AGENTS.md: Standing Project Rules & Quality Standards

Follow these standing quality rules in every task without exception.

## QUALITY RULES

1. **A task is done only when it is built, has tests, and the tests ran with real evidence** (the command and a short piece of its output).
2. **Never weaken, skip or delete a test, loosen a threshold, or change a pass rule to make something pass.** If a rule looks wrong, say so and ask me.
3. **If a test fails:** find the cause, fix it, and re-run. If the same problem still fails after 3 attempts, stop and report the exact error and what you tried.
4. **Never write PASS without evidence.** Estimates must be labeled as estimates. No projected numbers.
5. **Live-model tests:** pace the calls to stay inside free-tier limits. On a 429, wait and retry, and report 429s separately from code failures.
6. **Before the final report of any prompt, re-run the whole pytest suite and the old regression checks (fairness, calibration, length-bias) and report any change.**
7. **Check what already exists before writing new code.** Do not duplicate. Keep modules small.
8. **Never print, log or commit secrets.** Use test data only, no real personal data.
9. **If a task needs me (microphone, listening), prepare everything, mark it NEEDS HUMAN, and continue with the other tasks.**
10. **Settings and thresholds live in config.yaml. Secrets live only in .env.**
11. **Interview questions must never touch protected topics** (age, marital status, religion, caste, health, family plans). Scoring judges content only, never accent, grammar, Hinglish, name, gender or college.
12. **End of every prompt: a PASS/FAIL table per task with evidence, a summary of 12 lines or less, update docs/test-report.md, and STOP.**
13. **A task is PASS only if the exact test the prompt specified was run in full. A smaller or different test = PARTIAL, and say what is missing. TTS-generated audio and agent-written 'provisional' scores are never evidence of real-world accuracy.**
