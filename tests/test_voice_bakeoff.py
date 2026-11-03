"""
tests/test_voice_bakeoff.py

Unit tests for Prompt N5:
1. Metric functions:
   - Peak dBFS
   - RMS dBFS
   - Clipping %
   - Leading & trailing silence trimming
   Tested against synthetic sine waves, silence arrays, and clipped signals.
2. Listening sheet structure & row count:
   - data/voice_bakeoff/listening_sheet.csv has required columns and 112 rows.
   - All referenced audio files exist and are non-empty.
3. Shuffled order sheet structure:
   - data/voice_bakeoff/shuffled_order.csv has unique blind IDs.
"""

import os
import csv
import pytest
import numpy as np

from scripts.voice_bakeoff import (
    calculate_peak_dbfs,
    calculate_rms_dbfs,
    calculate_clipping_percent,
    calculate_silence_ms,
    CANDIDATE_VOICES,
    LINES
)

def test_peak_and_rms_dbfs_synthetic_sine():
    """
    Tests peak and RMS dBFS on pure mathematical sine waves.
    For a full-scale sine (amplitude 1.0):
      peak = 1.0 -> 0.0 dBFS
      RMS = 1/sqrt(2) ≈ 0.7071 -> 20 * log10(0.7071) ≈ -3.01 dBFS
    For half-scale sine (amplitude 0.5):
      peak = 0.5 -> 20 * log10(0.5) ≈ -6.02 dBFS
      RMS = 0.5/sqrt(2) ≈ 0.3536 -> 20 * log10(0.3536) ≈ -9.03 dBFS
    """
    sr = 24000
    t = np.linspace(0, 1.0, sr, endpoint=False)
    freq = 440.0  # 440 Hz A tone

    # 1. Full-scale sine
    sine_full = np.sin(2 * np.pi * freq * t).astype(np.float32)
    peak_full = calculate_peak_dbfs(sine_full)
    rms_full = calculate_rms_dbfs(sine_full)

    assert abs(peak_full - 0.0) <= 0.05, f"Expected 0.0 dBFS peak, got {peak_full}"
    assert abs(rms_full - (-3.01)) <= 0.05, f"Expected -3.01 dBFS RMS, got {rms_full}"

    # 2. Half-scale sine
    sine_half = (0.5 * np.sin(2 * np.pi * freq * t)).astype(np.float32)
    peak_half = calculate_peak_dbfs(sine_half)
    rms_half = calculate_rms_dbfs(sine_half)

    assert abs(peak_half - (-6.02)) <= 0.05, f"Expected -6.02 dBFS peak, got {peak_half}"
    assert abs(rms_half - (-9.03)) <= 0.05, f"Expected -9.03 dBFS RMS, got {rms_half}"

    # 3. Pure silence array
    silence = np.zeros(24000, dtype=np.float32)
    assert calculate_peak_dbfs(silence) == -96.0
    assert calculate_rms_dbfs(silence) == -96.0

def test_clipping_percent_synthetic():
    """
    Tests clipping percentage calculation.
    """
    # 1. Clean sine wave: 0% clipping
    sr = 24000
    t = np.linspace(0, 1.0, sr, endpoint=False)
    sine = (0.95 * np.sin(2 * np.pi * 200.0 * t)).astype(np.float32)
    clip_clean = calculate_clipping_percent(sine)
    assert clip_clean == 0.0

    # 2. Saturated signal where exactly 25% of samples exceed 0.999
    arr = np.zeros(1000, dtype=np.float32)
    arr[:250] = 1.0  # 250 / 1000 = 25%
    clip_sat = calculate_clipping_percent(arr)
    assert clip_sat == 25.0

    # 3. Empty array
    assert calculate_clipping_percent(np.array([], dtype=np.float32)) == 0.0

def test_silence_detection_synthetic():
    """
    Tests silence detection:
    200 ms silence (4800 samples), 600 ms tone at 24 kHz (14400 samples), 300 ms silence (7200 samples).
    Expected leading silence ≈ 200 ms, trailing silence ≈ 300 ms.
    """
    sr = 24000
    sil_lead = np.zeros(int(0.200 * sr), dtype=np.float32)
    t = np.linspace(0, 0.600, int(0.600 * sr), endpoint=False)
    tone = (0.5 * np.sin(2 * np.pi * 440.0 * t)).astype(np.float32)  # -9.0 dBFS
    sil_trail = np.zeros(int(0.300 * sr), dtype=np.float32)

    synthetic_audio = np.concatenate([sil_lead, tone, sil_trail])
    lead_ms, trail_ms = calculate_silence_ms(synthetic_audio, sr, threshold_db=-45.0)

    assert abs(lead_ms - 200.0) <= 20.0, f"Expected ~200 ms leading silence, got {lead_ms}"
    assert abs(trail_ms - 300.0) <= 20.0, f"Expected ~300 ms trailing silence, got {trail_ms}"

    # Pure silence returns total duration for both
    all_silence = np.zeros(24000, dtype=np.float32)
    l_all, t_all = calculate_silence_ms(all_silence, sr)
    assert l_all == 1000.0
    assert t_all == 1000.0

def test_listening_sheet_and_generated_files_integrity():
    """
    Tests that:
    - data/voice_bakeoff/listening_sheet.csv exists with correct columns.
    - Exactly 112 rows (14 voices * 8 lines).
    - Every referenced audio file exists on disk and is non-empty.
    - docs/voice-bakeoff.md exists and contains required sections.
    """
    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    sheet_path = os.path.join(repo_root, "data", "voice_bakeoff", "listening_sheet.csv")
    shuffled_path = os.path.join(repo_root, "data", "voice_bakeoff", "shuffled_order.csv")
    doc_path = os.path.join(repo_root, "docs", "voice-bakeoff.md")

    assert os.path.exists(sheet_path), f"Missing listening sheet at {sheet_path}"
    assert os.path.exists(shuffled_path), f"Missing shuffled blind sheet at {shuffled_path}"
    assert os.path.exists(doc_path), f"Missing voice bakeoff markdown doc at {doc_path}"

    expected_cols = [
        "voice_id", "engine", "line_idx", "line_name", "file_path",
        "naturalness_1_5", "indian_accent_fit_1_5", "emotion_1_5", "clarity_1_5", "comments"
    ]

    with open(sheet_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        assert reader.fieldnames == expected_cols
        rows = list(reader)

    expected_row_count = len(CANDIDATE_VOICES) * len(LINES)
    assert len(rows) == expected_row_count, f"Expected {expected_row_count} rows, got {len(rows)}"

    # Verify each audio file exists and has valid audio bytes
    for r in rows:
        audio_full_path = os.path.join(repo_root, r["file_path"])
        assert os.path.exists(audio_full_path), f"Audio file not found: {audio_full_path}"
        assert os.path.getsize(audio_full_path) > 1000, f"Audio file is too small / corrupt: {audio_full_path}"

    # Verify shuffled blind sheet
    with open(shuffled_path, "r", encoding="utf-8") as f:
        shuffled_reader = csv.DictReader(f)
        shuffled_rows = list(shuffled_reader)

    assert len(shuffled_rows) == expected_row_count
    blind_ids = [sr["blind_id"] for sr in shuffled_rows]
    assert len(blind_ids) == len(set(blind_ids)), "Blind IDs are not unique"

    # Verify docs/voice-bakeoff.md contains objective metrics and protocol
    with open(doc_path, "r", encoding="utf-8") as f:
        doc_text = f.read()

    assert "Objective Performance Metrics" in doc_text
    assert "Live Suitability" in doc_text
    assert "How to Listen & Blind Evaluation Protocol" in doc_text
    assert "NEEDS HUMAN" in doc_text
