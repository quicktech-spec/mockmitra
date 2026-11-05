# System Architecture & Turn Flow

This document details the high-level system architecture, component relationships, and real-time turn execution flow of the AI Voice Mock-Interviewer application.

---

## 1. High-Level Component Architecture

```mermaid
flowchart TD
    subgraph Client["Browser Client (React + Vite)"]
        UI["Interviewer Web UI"]
        AudioIn["Microphone Capture (16kHz PCM AudioContext)"]
        AudioOut["Audio Queue & Playback Player"]
        WSClient["WebSocket Client (Bidirectional RPC)"]
    end

    subgraph Server["FastAPI Real-Time Backend"]
        FastAPIApp["FastAPI Server (Lifespan, Security Headers, CORS)"]
        WSHandler["InterviewWebSocketHandler (Turn State Machine)"]
        SessionTracker["Session Tracker (Rate Limiting & Device Concurrency)"]
        
        subgraph VADSub["Voice Activity Detection (Streaming)"]
            VADDetector["StreamingVADDetector (Silero ONNX, 512-sample frame)"]
            VADTimer["4.0s Silence EOS Buffer & 1.5s Speculative Trigger"]
        end

        subgraph AudioSub["Speech Processing Pipeline"]
            STT["GroqSTTAdapter (Whisper Large v3 Turbo)"]
            TTS["StreamingTTSManager (Kokoro ONNX Default / Edge-TTS Fallback)"]
            AckMgr["AcknowledgementManager (Prewarmed Neutral Acks <300ms)"]
        end

        subgraph CoreSub["Interview Intelligence & Evaluation"]
            Planner["InterviewPlanner (11 Registered Role Banks, N in {3,6,12,18})"]
            Engine["InterviewEngine (Turn Context & Flow Orchestrator)"]
            Router["Model Router (Qwen-27b, GPT-OSS-20b, GPT-OSS-120b, Gemini-Flash)"]
            Evaluator["InterviewEvaluator (Rubric Scoring & Report Generation)"]
            DeliveryAnalyzer["DeliveryAnalytics (Pace WPM, Fillers, Thinking Latency)"]
        end

        subgraph DataSub["Storage & Persistence"]
            DB[(SQLite Database - Sessions, Turns, Evaluations, Practices)]
            TraceLogs["Session Tracer (Per-turn Latency Breakdown JSON)"]
            ReportDir["Markdown Report Store (/reports/session_*.md)"]
        end
    end

    UI --> AudioIn
    AudioIn --> WSClient
    WSClient <-->|WebSocket wss://| FastAPIApp
    FastAPIApp --> WSHandler
    WSHandler --> SessionTracker
    WSHandler --> VADDetector
    VADDetector --> VADTimer
    WSHandler --> STT
    WSHandler --> TTS
    WSHandler --> AckMgr
    WSHandler --> Engine
    Engine --> Planner
    Engine --> Router
    Engine --> Evaluator
    Evaluator --> DeliveryAnalyzer
    WSHandler --> DB
    WSHandler --> TraceLogs
    Evaluator --> ReportDir
    WSHandler --> AudioOut
    AudioOut --> UI
```

---

## 2. Real-Time Turn Execution Sequence Diagram

The diagram below illustrates the exact conversational turn flow, highlighting:
1. Continuous 16kHz PCM audio streaming from candidate mic.
2. The **1.5s speculative processing trigger** initiating background STT and speculative LLM reply generation.
3. The **4.0s mandatory silence detection window** before declaring End-of-Speech (EOS).
4. Sub-300ms immediate cached acknowledgement playback (`"Right."`, `"Okay."`, `"Got it."`).
5. Streaming sentence-by-sentence TTS delivery from the primary voice engine.

```mermaid
sequenceDiagram
    autonumber
    actor Candidate as Candidate (Microphone)
    participant Client as Browser Audio Player
    participant WS as WebSocket Handler
    participant VAD as Silero VAD (ONNX)
    participant Spec as Speculative Worker
    participant STT as Groq Whisper STT
    participant LLM as Groq/Gemini LLM Router
    participant TTS as Kokoro TTS Engine

    Note over Candidate, Client: Candidate begins answering interview question
    loop Continuous Audio Stream
        Candidate->>Client: Vocal speech input
        Client->>WS: Binary PCM audio chunk (512 samples @ 16kHz)
        WS->>VAD: process_chunk(pcm_bytes)
        VAD-->>WS: VADResult(state='speech_active')
    end

    Note over Candidate: Candidate finishes sentence & pauses (Silence begins)
    Candidate-->>Candidate: Silence = 1.5 seconds

    VAD-->>WS: VADResult(state='pause', silence_duration=1.5s)
    Note over WS, Spec: SPECULATIVE PROCESSING TRIGGERED
    WS->>Spec: Launch background speculation task
    Spec->>STT: Transcribe candidate speech audio captured so far
    STT-->>Spec: Partial transcript ("I used Redis for distributed caching...")
    Spec->>LLM: Stream follow-up query based on partial transcript
    LLM-->>Spec: Speculative interviewer response pre-generated

    Candidate-->>Candidate: Candidate remains silent (Silence reaches 4.0s)
    VAD-->>WS: VADResult(state='completed', silence_duration=4.0s)
    Note over WS: 4.0s VAD End-of-Speech Declared

    par Immediate Early Acknowledgement (<300ms)
        WS->>Client: tts_audio_chunk (is_ack=true, "Got it.")
        Client->>Candidate: Plays immediate neutral acknowledgement audio
    and Final Verification & Response
        WS->>Spec: Verify speculative hypothesis against final speech buffer
        alt Final speech matches speculative window
            Note over WS: Cache Hit - Use speculative response immediately
        else Candidate continued speaking
            WS->>STT: Transcribe complete utterance
            STT-->>WS: Full verified transcript
            WS->>LLM: Generate final interviewer response
            LLM-->>WS: Final response text
        end
    end

    Note over WS, TTS: Sentence-by-sentence streaming synthesis
    WS->>TTS: stream_audio_for_text(response_text, voice='af_heart')
    TTS-->>WS: Synthesized sentence PCM chunk 1
    WS->>Client: tts_audio_chunk (sentence_idx=1)
    Client->>Candidate: Plays next interview question sentence
    TTS-->>WS: Synthesized sentence PCM chunk 2
    WS->>Client: tts_audio_chunk (sentence_idx=2, is_last=true)
    Client->>Candidate: Plays concluding sentence of question
    WS-->>Candidate: State transitions back to 'listening'
```

---

## 3. Resilience and Failover Architecture

1. **Model Fallback Chain**:
   - Primary Evaluator / Cross-questioning: Groq `qwen/qwen3.8-27b`
   - Secondary / Conversational Fallback: Groq `openai/gpt-oss-20b`
   - Complex Report Reasoning: Groq `openai/gpt-oss-120b`
   - Provider Level Fallback: Google Gemini `gemini-3.5-flash-lite`
   - Key Pool Rotation: Automatic per-key round-robin rotation with backoff cooldown upon HTTP 429.

2. **TTS Failover Chain**:
   - Default Engine: Local Kokoro ONNX (`af_heart`) providing deterministic offline synthesis.
   - Secondary Engine: Microsoft Edge-TTS (`en-IN-NeerjaNeural`, `en-IN-PrabhatNeural`, `en-IN-NeerjaExpressiveNeural`) with dynamic 1.5s first-byte timeout failover to local Kokoro.

3. **Protection & Isolation**:
   - Request-level UUID and session tracing.
   - Device-level isolation for practice history.
   - Concurrency bounds: maximum 3 concurrent sessions per device / IP.
   - In-memory rate limiting: 10 session starts per minute per IP.
