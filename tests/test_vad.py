import os
import sys
import soundfile as sf
import numpy as np
import pytest

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from backend.audio.vad import (
    SileroONNXVAD,
    WebRTCVADAdapter,
    StreamingVADDetector,
    VADChunkResult
)

FIXTURES_DIR = os.path.join(BASE_DIR, "data", "vad_fixtures")

def load_fixture(name: str):
    fpath = os.path.join(FIXTURES_DIR, name)
    data, sr = sf.read(fpath, dtype="int16")
    return data, sr

def test_silero_onnx_vad_initialization_and_inference():
    """Verify Silero ONNX VAD runs without PyTorch and produces valid probabilities."""
    vad = SileroONNXVAD(threshold=0.40)
    data, sr = load_fixture("silence.wav")
    is_spk, prob = vad.is_speech(data[:480])
    assert not is_spk
    assert prob < 0.1

def test_webrtc_vad_initialization_and_inference():
    """Verify WebRTC VAD adapter detects speech vs silence."""
    vad = WebRTCVADAdapter(aggressiveness=2)
    silence, sr = load_fixture("silence.wav")
    is_spk_silence, _ = vad.is_speech(silence[:480], sr)
    assert not is_spk_silence

    speech, sr = load_fixture("short_answer.wav")
    is_spk_speech, _ = vad.is_speech(speech[16000:16000+480], sr)
    assert is_spk_speech

@pytest.mark.parametrize("backend", ["silero_onnx", "webrtcvad"])
def test_short_answer_completion(backend):
    """Short answer followed by silence triggers completed."""
    detector = StreamingVADDetector(
        silence_after_speech_s=1.5,
        min_speech_duration_s=0.3,
        vad_backend=backend
    )
    audio, sr = load_fixture("short_answer.wav")
    chunk_size = 480 # 30ms

    ended = False
    delay = 0.0

    for i in range(0, len(audio), chunk_size):
        chunk = audio[i : i + chunk_size]
        res = detector.process_chunk(chunk)
        if res.end_detected:
            ended = True
            delay = res.detection_delay_s
            break

    assert ended, f"Expected end of speech to be detected for {backend}"
    assert 1.4 <= delay <= 1.8, f"Expected delay near 1.5s, got {delay}"
    assert detector.state == "completed"

@pytest.mark.parametrize("backend", ["silero_onnx", "webrtcvad"])
def test_thinking_pause_does_not_cut(backend):
    """
    A 1.2s pause in the middle of speech must NOT finalize the answer!
    Candidate resumes speaking, and finally stops with >= 1.5s silence.
    """
    detector = StreamingVADDetector(
        silence_after_speech_s=1.5,
        min_speech_duration_s=0.3,
        vad_backend=backend
    )
    audio, sr = load_fixture("pause_1_2s.wav")
    chunk_size = 480

    # We track whether it prematurely ended during the first 6 seconds
    # (Speech 1 is ~2.5s, pause is 1.2s, total ~3.7s, Speech 2 starts ~3.8s)
    premature_end = False
    final_end = False
    final_delay = 0.0

    for i in range(0, len(audio), chunk_size):
        chunk = audio[i : i + chunk_size]
        res = detector.process_chunk(chunk)
        elapsed = res.total_duration_s

        if elapsed < 6.0 and res.end_detected:
            premature_end = True
        elif elapsed >= 6.0 and res.end_detected:
            final_end = True
            final_delay = res.detection_delay_s
            break

    assert not premature_end, f"Thinking pause (1.2s) prematurely cut answer on {backend}!"
    assert final_end, f"Failed to detect final end of speech on {backend}!"
    assert 1.4 <= final_delay <= 1.8

@pytest.mark.parametrize("backend", ["silero_onnx", "webrtcvad"])
def test_pause_2_5s_must_end(backend):
    """Answer with a 2.5s pause at the end must finalize within 1.5s - 1.8s."""
    detector = StreamingVADDetector(
        silence_after_speech_s=1.5,
        min_speech_duration_s=0.3,
        vad_backend=backend
    )
    audio, sr = load_fixture("pause_2_5s.wav")
    chunk_size = 480

    ended = False
    delay = 0.0

    for i in range(0, len(audio), chunk_size):
        chunk = audio[i : i + chunk_size]
        res = detector.process_chunk(chunk)
        if res.end_detected:
            ended = True
            delay = res.detection_delay_s
            break

    assert ended, f"Expected 2.5s pause to trigger end of speech on {backend}"
    assert 1.4 <= delay <= 1.8, f"Expected delay near 1.5s, got {delay}"
    assert detector.state == "completed"

@pytest.mark.parametrize("backend", ["silero_onnx", "webrtcvad"])
def test_room_noise_only(backend):
    """Room noise alone (no speech) must never enter speech_active or completed."""
    detector = StreamingVADDetector(
        silence_after_speech_s=1.5,
        min_speech_duration_s=0.3,
        vad_backend=backend
    )
    audio, sr = load_fixture("room_noise.wav")
    chunk_size = 480

    for i in range(0, len(audio), chunk_size):
        res = detector.process_chunk(audio[i : i + chunk_size])
        assert not res.end_detected, "Room noise triggered end_detected!"

    assert detector.state == "idle"

@pytest.mark.parametrize("backend", ["silero_onnx", "webrtcvad"])
def test_silence_only(backend):
    """Pure silence must never enter speech_active or completed."""
    detector = StreamingVADDetector(
        silence_after_speech_s=1.5,
        min_speech_duration_s=0.3,
        vad_backend=backend
    )
    audio, sr = load_fixture("silence.wav")
    chunk_size = 480

    for i in range(0, len(audio), chunk_size):
        res = detector.process_chunk(audio[i : i + chunk_size])
        assert not res.end_detected

    assert detector.speech_chunks_count == 0
    assert detector.state == "idle"

def test_long_answer_continuous():
    """Long answer (~28s) processes continuously without premature cut."""
    detector = StreamingVADDetector(
        silence_after_speech_s=1.5,
        min_speech_duration_s=0.3,
        max_answer_duration_s=120.0,
        vad_backend="silero_onnx"
    )
    audio, sr = load_fixture("long_answer.wav")
    chunk_size = 480

    speech_frames = 0
    for i in range(0, len(audio), chunk_size):
        res = detector.process_chunk(audio[i : i + chunk_size])
        if res.is_speech:
            speech_frames += 1

    assert speech_frames > 150, f"Expected > 150 speech frames in long answer, got {speech_frames}"
    assert detector.speech_duration_s > 5.0
    assert len(detector.get_audio_bytes()) == len(audio) * 2
