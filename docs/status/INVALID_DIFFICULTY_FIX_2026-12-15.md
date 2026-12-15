# INVALID_DIFFICULTY_FIX_2026-12-15

## Root Cause
- In `frontend/src/App.jsx:1715-1729` (and `1508-1515`), the experience-level chips (`id: 'fresher' | 'standard' | 'senior'`) called `setDifficultyMode(d.id)`.
- At `frontend/src/App.jsx:1033`, `start_session` sent `difficulty: difficultyMode`, resulting in `difficulty: "fresher"`.
- In `backend/ws_handler.py:309-316`, `handle_start_session` rejected `"fresher"` with `INVALID_DIFFICULTY_MODE` and `set_state("error")`.

## Fixes
- **Frontend (`frontend/src/App.jsx`)**: Stopped calling `setDifficultyMode(d.id)` with level IDs; validated `difficulty` against `['adaptive', 'easy', 'medium', 'hard']` with `'adaptive'` fallback at `start_session`.
- **Backend (`backend/ws_handler.py`)**: For invalid string `difficulty` values, log `WARNING` (`INVALID_DIFFICULTY_FALLBACK`), fall back to `"adaptive"`, set `self.difficulty_fallback = True`, and continue. Non-string garbage still returns `INVALID_DIFFICULTY_MODE` + `set_state("error")`.

## Verification
- `tests/test_ws_logging.py`: `2 passed in 1.41s`
- Frontend build (`node node_modules/vite/bin/vite.js build`): `✓ built in 489ms`
- Backend restarted on port 8000: `/health` -> `200`
