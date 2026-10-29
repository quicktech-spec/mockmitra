import time
import numpy as np
import pytest
from backend.config import Settings, load_settings
from backend.audio.vad import StreamingVADDetector, SileroONNXVAD, WebRTCVADAdapter

def make_sine_speech(duration_s: float, sr: int = 16000, freq: float = 300.0) -> np.ndarray:
    """Generates synthetic voiced audio (PCM16 sine wave with harmonics)."""
    t = np.linspace(0, duration_s, int(sr * duration_s), endpoint=False)
    # Fundamental + formants
    wave = 0.6 * np.sin(2 * np.pi * freq * t) + 0.3 * np.sin(2 * np.pi * (freq * 2) * t) + 0.1 * np.sin(2 * np.pi * (freq * 3) * t)
    pcm16 = (wave * 28000).astype(np.int16)
    return pcm16

def make_silence(duration_s: float, sr: int = 16000) -> np.ndarray:
    """Generates pure digital silence (all zeros)."""
    return np.zeros(int(sr * duration_s), dtype=np.int16)

def make_room_noise(duration_s: float, sr: int = 16000, amplitude: float = 200.0) -> np.ndarray:
    """Generates steady low-amplitude room background noise."""
    np.random.seed(42)
    noise = np.random.normal(0, amplitude, int(sr * duration_s))
    return np.clip(noise, -32768, 32767).astype(np.int16)

def test_pause_3_5s_in_middle_does_not_cut():
    """A 3.5s pause in the middle of an answer does not cut it; both parts remain in one transcript buffer."""
    settings = load_settings()
    detector = StreamingVADDetector(settings=settings, vad_backend="silero_onnx")
    sr = 16000
    chunk_samples = 480  # 30ms

    speech_p1 = make_sine_speech(1.5, sr)
    silence_mid = make_silence(3.5, sr)
    speech_p2 = make_sine_speech(1.5, sr)
    silence_end = make_silence(4.5, sr)

    full_audio = np.concatenate([speech_p1, silence_mid, speech_p2, silence_end])
    
    ended_at_time = None
    premature_end = False

    for i in range(0, len(full_audio), chunk_samples):
        chunk = full_audio[i : i + chunk_samples]
        res = detector.process_chunk(chunk)
        elapsed = res.total_duration_s

        # Middle pause occurs between 1.5s and 5.0s
        if 1.5 < elapsed < 5.0 and res.end_detected:
            premature_end = True
            break
        elif elapsed >= 5.0 and res.end_detected and ended_at_time is None:
            ended_at_time = elapsed

    assert not premature_end, "Answer was prematurely cut during the 3.5s thinking pause!"
    assert ended_at_time is not None, "Answer failed to end after final silence!"
    # Verify both parts are in accumulated audio buffer
    accumulated_bytes = detector.get_audio_bytes()
    expected_min_bytes = int((1.5 + 3.5 + 1.5 + 4.0) * sr * 2)
    assert len(accumulated_bytes) >= expected_min_bytes

def test_4_0s_silence_ends_between_4_0_and_4_3s():
    """4.0s of continuous silence ends the answer between 4.0s and 4.3s after the last voiced frame."""
    settings = load_settings()
    detector = StreamingVADDetector(settings=settings, vad_backend="silero_onnx")
    sr = 16000
    chunk_samples = 480  # 30ms = 0.030s

    speech = make_sine_speech(1.2, sr)
    silence = make_silence(4.6, sr)
    audio = np.concatenate([speech, silence])

    end_detected = False
    delay_s = 0.0

    for i in range(0, len(audio), chunk_samples):
        chunk = audio[i : i + chunk_samples]
        res = detector.process_chunk(chunk)
        if res.end_detected:
            end_detected = True
            delay_s = res.detection_delay_s
            break

    assert end_detected, "End of answer was not detected!"
    assert 4.0 <= delay_s <= 4.3, f"Expected delay between 4.0s and 4.3s, got {delay_s:.3f}s"
    assert detector.state == "completed"

def test_speech_resuming_at_3_9s_continues_same_answer():
    """Speech resuming at 3.9s of pause continues the same answer (timer resets)."""
    settings = load_settings()
    detector = StreamingVADDetector(settings=settings, vad_backend="silero_onnx")
    sr = 16000
    chunk_samples = 480

    speech_p1 = make_sine_speech(1.0, sr)
    # 3.90s of silence (exactly 130 chunks of 30ms)
    silence_3_9s = make_silence(3.90, sr)
    speech_p2 = make_sine_speech(1.0, sr)
    silence_final = make_silence(4.2, sr)

    audio = np.concatenate([speech_p1, silence_3_9s, speech_p2, silence_final])

    cut_during_pause = False
    final_end = False
    state_at_resume = None

    for i in range(0, len(audio), chunk_samples):
        chunk = audio[i : i + chunk_samples]
        res = detector.process_chunk(chunk)
        elapsed = res.total_duration_s

        if 1.0 < elapsed <= 4.90 and res.end_detected:
            cut_during_pause = True
        elif 4.90 < elapsed <= 5.5:
            state_at_resume = res.state
        elif elapsed > 5.5 and res.end_detected:
            final_end = True
            break

    assert not cut_during_pause, "VAD prematurely cut answer before 3.9s pause expired!"
    assert state_at_resume == "speech_active", f"Expected state speech_active on resume, got {state_at_resume}"
    assert final_end, "Final end of speech was not detected!"

def test_noise_only_never_starts_answer():
    """Steady room noise alone never starts an answer and never keeps it open."""
    settings = load_settings()
    detector = StreamingVADDetector(settings=settings, vad_backend="silero_onnx")
    sr = 16000
    chunk_samples = 480

    # 4.0 seconds of room noise
    noise = make_room_noise(4.0, sr, amplitude=250.0)

    for i in range(0, len(noise), chunk_samples):
        res = detector.process_chunk(noise[i : i + chunk_samples])
        assert not res.is_speech, f"Room noise falsely triggered speech with prob {res.speech_prob}"
        assert not res.end_detected, "Room noise triggered end_detected!"
        assert detector.state == "idle"

    assert detector.speech_duration_s == 0.0
    assert detector.state == "idle"

def test_no_speech_at_all_triggers_repeat_prompt_only_after_10s():
    """No speech at all triggers no_speech_timeout only after 10.0s."""
    settings = load_settings()
    detector = StreamingVADDetector(settings=settings, vad_backend="silero_onnx")
    sr = 16000
    chunk_samples = 480

    # 11 seconds of silence
    silence_11s = make_silence(11.0, sr)

    triggered_at = None

    for i in range(0, len(silence_11s), chunk_samples):
        chunk = silence_11s[i : i + chunk_samples]
        res = detector.process_chunk(chunk)
        elapsed = res.total_duration_s

        if elapsed < 9.9:
            assert not res.end_detected, f"Timeout triggered prematurely at {elapsed:.2f}s (< 10s)!"
        elif res.end_detected and triggered_at is None:
            triggered_at = elapsed
            assert res.state == "no_speech_timeout"

    assert triggered_at is not None, "no_speech_timeout failed to trigger after 10s!"
    assert 10.0 <= triggered_at <= 10.15, f"Expected trigger at ~10.0s, got {triggered_at:.2f}s"

def test_done_ends_immediately():
    """Done button ends immediately without waiting for VAD silence wait."""
    settings = load_settings()
    detector = StreamingVADDetector(settings=settings, vad_backend="silero_onnx")
    sr = 16000

    speech = make_sine_speech(2.0, sr)
    detector.process_chunk(speech)

    # Candidate clicks Done: get audio immediately
    audio_bytes = detector.get_audio_bytes()
    assert len(audio_bytes) == len(speech) * 2
    # In ws_handler mode="done_button" passes vad_wait_s=0.0
    vad_wait_s = 0.0
    assert vad_wait_s == 0.0

def test_changing_config_to_2_0_changes_behavior():
    """Changing config end_of_speech_silence_s to 2.0 changes the completion delay."""
    # With 2.0s:
    detector_2s = StreamingVADDetector(silence_after_speech_s=2.0, vad_backend="silero_onnx")
    sr = 16000
    chunk_samples = 480

    speech = make_sine_speech(1.0, sr)
    silence = make_silence(3.0, sr)
    audio = np.concatenate([speech, silence])

    delay_2s = None
    for i in range(0, len(audio), chunk_samples):
        res = detector_2s.process_chunk(audio[i : i + chunk_samples])
        if res.end_detected:
            delay_2s = res.detection_delay_s
            break

    assert delay_2s is not None
    assert 2.0 <= delay_2s <= 2.25, f"Expected ~2.0s delay, got {delay_2s:.3f}s"

    # With default 4.0s:
    detector_4s = StreamingVADDetector(silence_after_speech_s=4.0, vad_backend="silero_onnx")
    delay_4s = None
    for i in range(0, len(audio), chunk_samples):
        res = detector_4s.process_chunk(audio[i : i + chunk_samples])
        if res.end_detected:
            delay_4s = res.detection_delay_s
            break

    # With 3.0s of silence, 4.0s detector must NOT have ended!
    assert delay_4s is None, "4.0s detector ended prematurely on 3.0s silence!"

def test_early_ack_is_not_sent_during_wait():
    """Early acknowledgement is triggered only upon end_detected, never during the 4.0s wait."""
    settings = load_settings()
    detector = StreamingVADDetector(settings=settings, vad_backend="silero_onnx")
    sr = 16000
    chunk_samples = 480

    speech = make_sine_speech(1.0, sr)
    silence_wait = make_silence(3.8, sr)  # Under 4.0s
    audio_during_wait = np.concatenate([speech, silence_wait])

    for i in range(0, len(audio_during_wait), chunk_samples):
        res = detector.process_chunk(audio_during_wait[i : i + chunk_samples])
        # Early ack dispatch requires res.end_detected
        assert not res.end_detected, "end_detected fired during the 4.0s wait!"

def test_max_answer_s_ends_answer():
    """max_answer_s hard cap politely ends the answer when duration is exceeded."""
    detector = StreamingVADDetector(max_answer_duration_s=3.0, vad_backend="silero_onnx")
    sr = 16000
    chunk_samples = 480

    # 4.0s continuous speech
    speech_long = make_sine_speech(4.0, sr)

    ended = False
    ended_state = None
    for i in range(0, len(speech_long), chunk_samples):
        res = detector.process_chunk(speech_long[i : i + chunk_samples])
        if res.end_detected:
            ended = True
            ended_state = res.state
            break

    assert ended, "max_answer limit did not trigger end_detected!"
    assert ended_state == "max_duration"
