import os
import sys
import soundfile as sf
import numpy as np
import pytest

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from backend.config import load_settings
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
    """Short answer followed by configured silence triggers completed."""
    settings = load_settings()
    cfg_silence = settings.end_of_speech_silence_s
    detector = StreamingVADDetector(
        settings=settings,
        min_speech_duration_s=0.3,
        vad_backend=backend
    )
    raw_audio, sr = load_fixture("short_answer.wav")
    # Pad trailing silence to allow detector to observe full configured silence (default 4.0s)
    audio = np.concatenate([raw_audio, np.zeros(int(sr * 2.0), dtype=raw_audio.dtype)])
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
    assert cfg_silence - 0.1 <= delay <= cfg_silence + 0.35, f"Expected delay near {cfg_silence}s, got {delay}"
    assert detector.state == "completed"

@pytest.mark.parametrize("backend", ["silero_onnx", "webrtcvad"])
def test_thinking_pause_does_not_cut(backend):
    """
    A 1.2s pause in the middle of speech must NOT finalize the answer!
    Candidate resumes speaking, and finally stops with >= configured silence.
    """
    settings = load_settings()
    cfg_silence = settings.end_of_speech_silence_s
    detector = StreamingVADDetector(
        settings=settings,
        min_speech_duration_s=0.3,
        vad_backend=backend
    )
    raw_audio, sr = load_fixture("pause_1_2s.wav")
    audio = np.concatenate([raw_audio, np.zeros(int(sr * 2.0), dtype=raw_audio.dtype)])
    chunk_size = 480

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
    assert cfg_silence - 0.1 <= final_delay <= cfg_silence + 0.35

@pytest.mark.parametrize("backend", ["silero_onnx", "webrtcvad"])
def test_pause_2_5s_must_end(backend):
    """
    Answer with a 2.5s pause at the end.
    Under configured 2.0s silence, it must finalize within 1.9s - 2.3s.
    Under default 4.0s silence from config, 2.5s pause does NOT prematurely end.
    """
    # 1. With configured 2.0s silence:
    detector_2s = StreamingVADDetector(
        silence_after_speech_s=2.0,
        min_speech_duration_s=0.3,
        vad_backend=backend
    )
    audio, sr = load_fixture("pause_2_5s.wav")
    chunk_size = 480

    ended_2s = False
    delay_2s = 0.0

    for i in range(0, len(audio), chunk_size):
        chunk = audio[i : i + chunk_size]
        res = detector_2s.process_chunk(chunk)
        if res.end_detected:
            ended_2s = True
            delay_2s = res.detection_delay_s
            break

    assert ended_2s, f"Expected 2.0s configured silence to trigger on {backend}"
    assert 1.9 <= delay_2s <= 2.3, f"Expected delay near 2.0s, got {delay_2s}"
    assert detector_2s.state == "completed"

    # 2. With 4.0s silence (default + 1.0s), 2.5s pause must NOT finalize:
    settings = load_settings()
    detector_cfg = StreamingVADDetector(
        silence_after_speech_s=settings.end_of_speech_silence_s + 1.0,
        min_speech_duration_s=0.3,
        vad_backend=backend
    )
    ended_cfg = False
    for i in range(0, len(audio), chunk_size):
        res = detector_cfg.process_chunk(audio[i : i + chunk_size])
        if res.end_detected:
            ended_cfg = True
            break
    assert not ended_cfg, f"Default config ({settings.end_of_speech_silence_s}s) prematurely cut on 2.5s pause!"

@pytest.mark.parametrize("backend", ["silero_onnx", "webrtcvad"])
def test_room_noise_only(backend):
    """Room noise alone (no speech) must never enter speech_active or completed."""
    settings = load_settings()
    detector = StreamingVADDetector(
        settings=settings,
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
    settings = load_settings()
    detector = StreamingVADDetector(
        settings=settings,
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
    settings = load_settings()
    detector = StreamingVADDetector(
        settings=settings,
        min_speech_duration_s=0.3,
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


def test_cross_question_grace_period_suppresses_early_silence():
    """During the 5s grace period on cross-questions, 3s of silence must not end turn or enter pause."""
    settings = load_settings()
    detector = StreamingVADDetector(
        settings=settings,
        min_speech_duration_s=0.3,
        vad_backend="silero_onnx"
    )
    detector.reset(grace_period_s=5.0)
    silence, sr = load_fixture("silence.wav")
    chunk_size = 480  # 30ms

    # Feed 3.0s of silence (100 chunks of 30ms = 3.0s)
    for _ in range(100):
        res = detector.process_chunk(silence[:chunk_size])
        assert not res.end_detected, "Silence within grace period triggered end_detected!"
        assert res.state == "idle", f"Expected state to stay idle in grace period, got {res.state}"
        assert res.silence_duration_s == 0.0, f"Expected 0 silence duration in grace, got {res.silence_duration_s}"
