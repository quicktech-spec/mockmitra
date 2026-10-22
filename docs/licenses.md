# Licenses and Model Attributions

This document records the licenses, model weights sources, commercial use terms, and regulatory/operational restrictions for all text-to-speech (TTS) engines and libraries utilized in the AI Interviewer platform.

---

## 1. Kokoro TTS (Primary Engine)

- **Repository**: [https://github.com/hexgrad/kokoro](https://github.com/hexgrad/kokoro)
- **Author**: hexgrad
- **Architecture**: 82-million parameter StyleTTS2-derived text-to-speech model.
- **Code License**: **Apache License 2.0**
- **Model Weights License**: **Apache License 2.0**
- **Model Weights Source**: Hugging Face repository `hexgrad/Kokoro-82M` and GitHub release artifacts.
- **Commercial Use**: **Permitted**. Apache 2.0 explicitly grants commercial usage, modification, distribution, and patent rights without royalty fees, provided copyright notice and license text are preserved.
- **Dependencies**: Uses phonemization via eSpeak NG (`espeak-ng`).

---

## 2. kokoro-onnx (ONNX Runtime Wrapper)

- **Repository**: [https://github.com/thewh1teagle/kokoro-onnx](https://github.com/thewh1teagle/kokoro-onnx)
- **Author**: thewh1teagle
- **Purpose**: Fast, PyTorch-free inference for Kokoro models using ONNX Runtime.
- **Code License**: **MIT License**
- **Commercial Use**: **Permitted**. MIT grants royalty-free commercial exploitation, modification, distribution, and sublicensing.
- **Runtime Dependencies**:
  - `onnxruntime` (MIT License)
  - `soundfile` / `libsndfile` (BSD 3-Clause / LGPL)
  - `espeakng-loader` (Python wheels bundling eSpeak NG binaries)

---

## 3. Microsoft Edge-TTS (Fallback Engine)

- **Repository**: [https://github.com/rany2/edge-tts](https://github.com/rany2/edge-tts)
- **Author**: rany2
- **Purpose**: Cloud fallback for same-gender voices and multilingual/Hinglish speech synthesis.
- **Code License**: **GNU Lesser General Public License v3.0 (LGPL-3.0)**
- **Service Endpoint**: Uses Microsoft Edge's online Read Aloud WebSocket service endpoint.
- **Terms Note & Operational Restrictions**:
  > [!WARNING]
  > `edge-tts` communicates with the Microsoft Edge Read Aloud public endpoint without API keys. This is an **unofficial client**.
  > - **Service Agreement**: Usage of Microsoft endpoints is subject to Microsoft Services Agreement and Azure Cognitive Services terms.
  > - **Operational Risk**: Microsoft may throttle, rate-limit, or block automated scraping or high-volume non-browser synthesis.
  > - **Production Deployment Recommendation**: For commercial production systems, replace `edge-tts` with official **Azure Cognitive Services Speech SDK** (`azure-cognitiveservices-speech`) with a provisioned Azure API key and enterprise SLA. In this repository, `edge-tts` is configured strictly as a failover resilience mechanism.

---

## Summary Matrix

| Component | Role | Code License | Weights License | Commercial Use | Production Recommendation |
| :--- | :--- | :---: | :---: | :---: | :--- |
| **Kokoro-82M** | Core Speech Model | Apache 2.0 | Apache 2.0 | Allowed | Local / Self-hosted on-prem or cloud VM |
| **kokoro-onnx** | ONNX Inference | MIT | N/A | Allowed | Local inference with ONNX Runtime |
| **Microsoft Edge-TTS** | Fallback / Hinglish | LGPL-3.0 | Proprietary (MS) | Unofficial API | Swap with Azure Speech SDK for production |
