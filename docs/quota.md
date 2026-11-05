# Quota & Capacity Analysis (Groq Production Limits)

**Generated**: 2026-11-05 02:13:42 UTC  
**Measurement Baseline**: Empirical calls in `call_logs` over last 7 days; 5 questions/answers per interview  
**Working Budget**: 85% of upstream limits (leaving 15% headroom for retry spikes and health probes)  

## 1. Upstream Limits vs 85% Working Budget

| Model | Role | TPM Limit | TPM Budget | RPM Limit | RPM Budget | Daily Limit | Daily Budget (85%) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `openai/gpt-oss-20b` | Cross-Question (Live) | 8,000 | 6,800 | 30 | 25 | 200,000 tok | 170,000 tok |
| `qwen/qwen3.8-27b` | Evaluator (Per-Answer) | 8,000 | 6,800 | 30 | 25 | 200,000 tok | 170,000 tok |
| `openai/gpt-oss-120b` | Final Report Text | 8,000 | 6,800 | 30 | 25 | 200,000 tok | 170,000 tok |
| `whisper-large-v3-turbo` | Audio Transcription (STT) | — | — | 20 | 17 | 28,800 sec | 24,000 sec |

## 2. Per-Interview Consumption & Daily Capacity

| Model | Role in Interview | Calls / Interview | Cost / Interview | 85% Daily Budget | Est. Interviews / Day | Bottleneck |
| :--- | :--- | :---: | :---: | :---: | :---: | :--- |
| `qwen/qwen3.8-27b` | evaluator | 5 | **288 tok** | 170,000 tokens | **170 interviews** | Daily Requests (RPD) |
| `openai/gpt-oss-120b` | report_text | 1 | **1200 tok** | 170,000 tokens | **141 interviews** | Token Budget (85%) |
| `openai/gpt-oss-20b` | cross_question | 5 | **100 tok** | 170,000 tokens | **170 interviews** | Daily Requests (RPD) |
| `whisper-large-v3-turbo` | stt | 5 | **90s audio** | 24,000 audio sec | **266 interviews** | Token Budget (85%) |

## 3. System-Wide Concurrency & Throughput

- **Overall Daily Interview Ceiling**: **141 completed interviews / day** (governed by the evaluator budget on `qwen/qwen3.8-27b` and `openai/gpt-oss-120b`).
- **Peak Safe Concurrency**: **2 to 3 concurrent live sessions** under the 25 RPM and 6,800 TPM per-model limiters.
- **Automatic UTC Budget Reset**: Quota tracking resets every day at `00:00:00 UTC` automatically without manual intervention.
- **Zero 429 Live Experience**: The client rate limiter skips exhausted models immediately (< 1.0s) and routes to the secondary provider in the fallback chain without freezing the candidate's conversation.
