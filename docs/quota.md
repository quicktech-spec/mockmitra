# Quota & Capacity Analysis (Groq Production Limits)

**Generated**: 2026-11-05 02:47:44 UTC  
**Status**: **LOW CONFIDENCE** (Fewer than 5 completed sessions with call_logs entries exist locally; telemetry table added in N7/N8).  
**Working Budget**: 85% of upstream limits (leaving 15% headroom for retry spikes and health probes).  

## 1. Upstream Limits vs 85% Working Budget

| Model | Role | TPM Limit | TPM Budget | RPM Limit | RPM Budget | Daily Limit | Daily Budget (85%) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `openai/gpt-oss-20b` | Cross-Question (Live) | 8,000 | 6,800 | 30 | 25 | 200,000 tok | 170,000 tok |
| `qwen/qwen3.8-27b` | Evaluator (Per-Answer) | 8,000 | 6,800 | 30 | 25 | 200,000 tok | 170,000 tok |
| `openai/gpt-oss-120b` | Final Report Text | 8,000 | 6,800 | 30 | 25 | 200,000 tok | 170,000 tok |
| `whisper-large-v3-turbo` | Audio Transcription (STT) | — | — | 20 | 17 | 28,800 sec | 24,000 sec |

## 2. Recomputed Per-Interview Consumption & Daily Capacity

| Model | Role | Calls/Int | Mean Cost | Median Cost | 85% Daily Budget | Interviews / Day | Formula |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| `qwen/qwen3.8-27b` | Evaluator (Per-Answer) | 5 | 3,000 tokens | **3,000 tokens** | 170,000 tokens | **56** | `floor(0.85 * 200,000 / 3,000)` |
| `openai/gpt-oss-120b` | Final Report Text | 1 | 2,600 tokens | **2,600 tokens** | 170,000 tokens | **65** | `floor(0.85 * 200,000 / 2,600)` |
| `openai/gpt-oss-20b` | Cross-Question (Live) | 5 | 2,000 tokens | **2,000 tokens** | 170,000 tokens | **85** | `floor(0.85 * 200,000 / 2,000)` |
| `whisper-large-v3-turbo` | Speech-To-Text (STT) | 5 | 90 audio sec | **90 audio sec** | 24,480 audio sec | **272** | `floor(0.85 * 28,800 / 90)` |

## 3. Discrepancy Analysis (Local call_logs vs Upstream Groq Console)

- **Groq Console Nov 3 (UTC) Reported Volume**: ~**145,000** Qwen tokens.
- **Local `call_logs` 7-Day Total (Nov 5)**: **357** Qwen tokens.
- **Unrecorded Delta**: **144,643** tokens (99.8% discrepancy).
- **Root Cause**: `call_logs` telemetry was implemented on Nov 4/5 (N7/N8). Pre-N7 historical sessions and automated test batches did not write to `call_logs`. Only recent test executions and probes are captured.

## 4. Key Takeaways

- **Overall Daily Interview Bottleneck**: **56 completed interviews / day**, limited by `qwen/qwen3.8-27b` per-answer evaluation token quota.
- **Automatic UTC Budget Reset**: Quota tracking resets every day at `00:00:00 UTC` automatically.
- **Zero 429 Live Experience**: The client rate limiter skips exhausted models immediately (< 1.0s) and routes to the secondary provider in the fallback chain without freezing the candidate's conversation.
