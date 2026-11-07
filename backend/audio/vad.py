import os
import time
import logging
from typing import Optional, Union, Tuple
from dataclasses import dataclass
import numpy as np
from backend.config import Settings, load_settings

logger = logging.getLogger("ai_interviewer.vad")

@dataclass
class VADChunkResult:
    is_speech: bool
    speech_prob: float
    state: str  # "idle", "speech_active", "pause", "completed", "max_duration"
    speech_duration_s: float
    silence_duration_s: float
    total_duration_s: float
    end_detected: bool
    detection_delay_s: float = 0.0

class BaseVAD:
    """Abstract base interface for Voice Activity Detectors."""
    def is_speech(self, chunk: Union[bytes, np.ndarray], sample_rate: int = 16000) -> Tuple[bool, float]:
        """Returns (is_speech_bool, confidence_or_prob)."""
        raise NotImplementedError

class SileroONNXVAD(BaseVAD):
    """
    Silero VAD using ONNX Runtime (bundled with faster-whisper).
    Zero PyTorch dependency!
    Highly robust against non-speech background noise, clicks, and room reverberation.
    """
    _shared_model = None

    def __init__(self, threshold: float = 0.40):
        self.threshold = threshold
        if SileroONNXVAD._shared_model is None:
            from faster_whisper.vad import get_vad_model
            SileroONNXVAD._shared_model = get_vad_model()
        self.model = SileroONNXVAD._shared_model

    def is_speech(self, chunk: Union[bytes, np.ndarray], sample_rate: int = 16000) -> Tuple[bool, float]:
        if isinstance(chunk, bytes):
            audio = np.frombuffer(chunk, dtype=np.int16).astype(np.float32) / 32768.0
        else:
            audio = chunk.astype(np.float32)
            if audio.ndim > 1:
                audio = np.mean(audio, axis=1)
            if np.max(np.abs(audio)) > 1.0:
                audio = audio / 32768.0

        if len(audio) == 0:
            return False, 0.0

        # Silero expects multiple of 512 samples
        window_size = 512
        rem = len(audio) % window_size
        if rem != 0:
            audio = np.pad(audio, (0, window_size - rem))

        try:
            probs = self.model(audio)
            prob = float(np.mean(probs)) if len(probs) > 0 else 0.0
            return (prob >= self.threshold), prob
        except Exception as e:
            logger.warning("Silero ONNX VAD inference error: %s", e)
            return False, 0.0

class WebRTCVADAdapter(BaseVAD):
    """
    WebRTC VAD wrapper (via webrtcvad).
    Ultra-lightweight GMM-based speech detection.
    Processes 10, 20, or 30ms frames of 16-bit mono PCM.
    """
    def __init__(self, aggressiveness: int = 2):
        import webrtcvad
        self.aggressiveness = max(0, min(3, aggressiveness))
        self.vad = webrtcvad.Vad(self.aggressiveness)

    def is_speech(self, chunk: Union[bytes, np.ndarray], sample_rate: int = 16000) -> Tuple[bool, float]:
        if isinstance(chunk, np.ndarray):
            if chunk.dtype != np.int16:
                if np.max(np.abs(chunk)) <= 1.0:
                    pcm = (chunk * 32767.0).astype(np.int16)
                else:
                    pcm = chunk.astype(np.int16)
            else:
                pcm = chunk
            raw_bytes = pcm.tobytes()
        else:
            raw_bytes = chunk

        if len(raw_bytes) == 0:
            return False, 0.0

        # WebRTC VAD requires exact frame sizes: 10, 20, or 30ms
        # At 16000Hz (2 bytes per sample): 30ms = 480 samples = 960 bytes
        frame_bytes = int(sample_rate * 0.03 * 2)
        n_frames = len(raw_bytes) // frame_bytes
        if n_frames == 0:
            return False, 0.0

        speech_count = 0
        for i in range(n_frames):
            frame = raw_bytes[i * frame_bytes : (i + 1) * frame_bytes]
            try:
                if self.vad.is_speech(frame, sample_rate):
                    speech_count += 1
            except Exception:
                pass

        ratio = speech_count / n_frames
        return (ratio >= 0.5), float(ratio)

class StreamingVADDetector:
    """
    Real-time streaming speech detector with thinking pause tolerance.
    
    States:
      - 'idle': Waiting for candidate to speak.
      - 'speech_active': Candidate is actively speaking.
      - 'pause': Candidate paused speaking (thinking pause up to silence_after_speech_s).
      - 'completed': Candidate finished answer (silence persisted >= silence_after_speech_s, default 4.0s).
      - 'no_speech_timeout': No speech detected within no_speech_timeout_s (default 10.0s).
      - 'max_duration': Candidate reached max answer duration limit (default 180s).
    """
    def __init__(
        self,
        settings: Optional[Settings] = None,
        silence_after_speech_s: Optional[float] = None,
        min_speech_duration_s: Optional[float] = None,
        max_answer_duration_s: Optional[float] = None,
        no_speech_timeout_s: Optional[float] = None,
        sample_rate: int = 16000,
        vad_backend: Optional[str] = None
    ):
        self.settings = settings or load_settings()
        self.sample_rate = sample_rate
        self.silence_after_speech_s = (
            silence_after_speech_s
            if silence_after_speech_s is not None
            else getattr(self.settings, "end_of_speech_silence_s", getattr(self.settings, "vad_silence_after_speech_s", 4.0))
        )
        self.min_speech_duration_s = (
            min_speech_duration_s
            if min_speech_duration_s is not None
            else getattr(self.settings, "vad_min_speech_duration_s", 0.3)
        )
        self.max_answer_duration_s = (
            max_answer_duration_s
            if max_answer_duration_s is not None
            else getattr(self.settings, "max_answer_s", getattr(self.settings, "vad_max_answer_s", getattr(self.settings, "vad_max_answer_duration_s", 180.0)))
        )
        self.max_answer_s = self.max_answer_duration_s
        self.no_speech_timeout_s = (
            no_speech_timeout_s
            if no_speech_timeout_s is not None
            else getattr(self.settings, "no_speech_timeout_s", getattr(self.settings, "vad_no_speech_timeout_s", 10.0))
        )

        backend_name = (
            vad_backend
            or getattr(self.settings, "vad_backend", "silero_onnx")
        ).lower().strip()

        if "webrtc" in backend_name:
            self.vad = WebRTCVADAdapter(aggressiveness=2)
            self.backend_name = "webrtcvad"
        else:
            thresh = getattr(self.settings, "vad_speech_threshold", 0.40)
            self.vad = SileroONNXVAD(threshold=thresh)
            self.backend_name = "silero_onnx"

        # 200ms speech hangover to prevent inter-word phoneme jitter
        self.hangover_s = 0.20
        self.vad_energy_floor = float(getattr(self.settings, "vad_energy_floor", 0.001))
        self.cross_question_grace_s = float(getattr(self.settings, "cross_question_grace_s", 5.0))
        self.grace_period_s = 0.0
        self.grace_period_until = 0.0
        self.reset()

    def reset(self, grace_period_s: float = 0.0):
        """Resets detector state and buffers for a new answer turn."""
        self.state = "idle"
        self.accumulated_pcm: bytearray = bytearray()
        self.speech_chunks_count: int = 0
        self.total_chunks_count: int = 0
        self.consecutive_silence_chunks: int = 0
        self.chunk_duration_s: float = 0.03  # default 30ms chunks
        self.first_speech_time_s: Optional[float] = None
        self.last_speech_time_s: Optional[float] = None
        self.session_start_time = time.perf_counter()
        self.grace_period_s = float(grace_period_s)
        self.grace_period_until = time.perf_counter() + self.grace_period_s
        self.segments: list[tuple[float, float]] = []
        self._current_segment_start: Optional[float] = None

    def process_chunk(self, chunk_pcm: Union[bytes, np.ndarray]) -> VADChunkResult:
        """
        Processes a single audio chunk (typically 20ms - 50ms).
        Returns a VADChunkResult indicating state and end-of-speech status.
        """
        if isinstance(chunk_pcm, np.ndarray):
            if chunk_pcm.dtype != np.int16:
                if np.max(np.abs(chunk_pcm)) <= 1.0:
                    pcm_int16 = (chunk_pcm * 32767.0).astype(np.int16)
                else:
                    pcm_int16 = chunk_pcm.astype(np.int16)
            else:
                pcm_int16 = chunk_pcm
            raw_bytes = pcm_int16.tobytes()
        else:
            raw_bytes = chunk_pcm

        chunk_bytes_len = len(raw_bytes)
        if chunk_bytes_len == 0:
            return VADChunkResult(
                is_speech=False, speech_prob=0.0, state=self.state,
                speech_duration_s=self.speech_chunks_count * self.chunk_duration_s,
                silence_duration_s=self.consecutive_silence_chunks * self.chunk_duration_s,
                total_duration_s=self.total_chunks_count * self.chunk_duration_s,
                end_detected=(self.state in ("completed", "max_duration", "no_speech_timeout")),
                detection_delay_s=0.0
            )

        # Store to accumulated audio buffer
        self.accumulated_pcm.extend(raw_bytes)
        
        # Calculate duration of this chunk
        samples_in_chunk = chunk_bytes_len // 2  # 16-bit mono = 2 bytes/sample
        self.chunk_duration_s = samples_in_chunk / self.sample_rate
        self.total_chunks_count += 1
        total_time_s = self.total_chunks_count * self.chunk_duration_s

        chunk_rms = 0.0
        if chunk_bytes_len > 0:
            pcm_f64 = np.frombuffer(raw_bytes, dtype=np.int16).astype(np.float64) / 32768.0
            chunk_rms = float(np.sqrt(np.mean(pcm_f64 ** 2)))

        is_speech, speech_prob = self.vad.is_speech(raw_bytes, sample_rate=self.sample_rate)

        logger.debug(
            "VAD audio chunk: RMS=%.5f (floor=%.5f), speech_prob=%.3f, is_speech=%s, state=%s",
            chunk_rms, self.vad_energy_floor, speech_prob, is_speech, self.state
        )

        now = time.perf_counter()
        in_grace = (self.grace_period_s > 0) and (total_time_s < self.grace_period_s)

        if is_speech:
            self.speech_chunks_count += 1
            self.consecutive_silence_chunks = 0
            self.last_speech_time_s = total_time_s
            chunk_start = round(total_time_s - self.chunk_duration_s, 3)
            if self._current_segment_start is None:
                self._current_segment_start = chunk_start
            if self.first_speech_time_s is None:
                self.first_speech_time_s = chunk_start

            accumulated_speech_s = self.speech_chunks_count * self.chunk_duration_s
            if accumulated_speech_s >= self.min_speech_duration_s:
                self.state = "speech_active"
            else:
                self.state = "idle"
        else:
            if in_grace:
                # During grace period, do NOT count silence toward end-of-speech timeout or pause
                self.consecutive_silence_chunks = 0
                if self.state != "speech_active":
                    self.state = "idle"
            else:
                self.consecutive_silence_chunks += 1
                silence_duration = self.consecutive_silence_chunks * self.chunk_duration_s

                if self.state in ("speech_active", "pause"):
                    # Transition to pause only after hangover window (200ms)
                    if silence_duration > self.hangover_s:
                        self.state = "pause"
                        if self._current_segment_start is not None and self.last_speech_time_s is not None:
                            if self.last_speech_time_s >= self._current_segment_start:
                                self.segments.append((round(self._current_segment_start, 3), round(self.last_speech_time_s, 3)))
                            self._current_segment_start = None

        speech_duration = self.speech_chunks_count * self.chunk_duration_s
        silence_duration = self.consecutive_silence_chunks * self.chunk_duration_s

        end_detected = False
        detection_delay = 0.0

        # Check for Max Answer Duration Limit (default 180s)
        if total_time_s >= self.max_answer_s:
            self.state = "max_duration"
            end_detected = True
            detection_delay = silence_duration
        # Check for Silence before speech has started (no_speech_timeout_s default 10.0s)
        elif not in_grace and self.first_speech_time_s is None and total_time_s >= (self.grace_period_s + self.no_speech_timeout_s):
            self.state = "no_speech_timeout"
            end_detected = True
            detection_delay = 0.0
        # Check for End of Speech (continuous silence >= silence_after_speech_s after valid speech)
        elif not in_grace and self.state == "pause" and silence_duration >= self.silence_after_speech_s:
            self.state = "completed"
            end_detected = True
            detection_delay = silence_duration

        return VADChunkResult(
            is_speech=is_speech,
            speech_prob=speech_prob,
            state=self.state,
            speech_duration_s=round(speech_duration, 3),
            silence_duration_s=round(silence_duration, 3),
            total_duration_s=round(total_time_s, 3),
            end_detected=end_detected,
            detection_delay_s=round(detection_delay, 3)
        )

    @property
    def speech_duration_s(self) -> float:
        return round(self.speech_chunks_count * self.chunk_duration_s, 3)

    @property
    def silence_duration_s(self) -> float:
        return round(self.consecutive_silence_chunks * self.chunk_duration_s, 3)

    def get_segments(self) -> list[tuple[float, float]]:
        """Returns the list of (start_s, end_s) voiced segments recorded during this turn."""
        segs = list(self.segments)
        if self._current_segment_start is not None and self.last_speech_time_s is not None:
            if self.last_speech_time_s >= self._current_segment_start:
                segs.append((round(self._current_segment_start, 3), round(self.last_speech_time_s, 3)))
        return segs

    def get_audio_bytes(self) -> bytes:
        """Returns the accumulated PCM16 audio bytes."""
        return bytes(self.accumulated_pcm)

    def get_audio_array(self) -> np.ndarray:
        """Returns the accumulated audio as a float32 numpy array normalized to [-1.0, 1.0]."""
        if len(self.accumulated_pcm) == 0:
            return np.array([], dtype=np.float32)
        pcm = np.frombuffer(self.accumulated_pcm, dtype=np.int16)
        return pcm.astype(np.float32) / 32768.0
