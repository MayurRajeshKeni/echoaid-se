"""Unit tests for WAV loading, stereo downmixing, resampling, and error handling."""

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from audio_stt_engine import load_wav_audio, normalize_audio_chunk, write_wav_16k


def test_normalize_int16_stereo_resamples_to_16k():
    sr_in = 48000
    t = np.linspace(0, 1.0, sr_in, endpoint=False)
    left = (np.sin(2 * np.pi * 440 * t) * 16000).astype(np.int16)
    right = (np.sin(2 * np.pi * 440 * t) * 16000).astype(np.int16)
    stereo = np.stack([left, right], axis=1)

    mono = normalize_audio_chunk(stereo, sample_rate=sr_in, target_sr=16000)
    assert mono.ndim == 1
    assert mono.dtype == np.float32
    assert mono.size == 16000
    assert np.max(np.abs(mono)) <= 1.0


def test_write_and_load_roundtrip(tmp_path: Path):
    sr = 16000
    t = np.linspace(0, 0.5, sr // 2, endpoint=False)
    wave_arr = (0.4 * np.sin(2 * np.pi * 300 * t)).astype(np.float32)
    out = write_wav_16k(tmp_path / "roundtrip.wav", wave_arr, sample_rate=sr)

    loaded, loaded_sr = load_wav_audio(out, target_sr=16000)
    assert loaded_sr == 16000
    assert loaded.dtype == np.float32
    assert loaded.size == wave_arr.size
    assert np.allclose(loaded, wave_arr, atol=1e-3)


def test_missing_file_raises():
    with pytest.raises(FileNotFoundError):
        load_wav_audio("does_not_exist_12345.wav")


def test_empty_file_raises(tmp_path: Path):
    empty = tmp_path / "empty.wav"
    empty.write_bytes(b"")
    with pytest.raises(ValueError, match="empty"):
        load_wav_audio(empty)


def test_corrupt_file_raises(tmp_path: Path):
    bad = tmp_path / "corrupt.wav"
    bad.write_bytes(b"NOT_A_VALID_WAV_HEADER")
    with pytest.raises(ValueError):
        load_wav_audio(bad)


def test_nan_and_inf_sanitized():
    arr = np.array([0.0, np.nan, np.inf, -np.inf, 0.5], dtype=np.float32)
    out = normalize_audio_chunk(arr, sample_rate=16000, target_sr=16000)
    assert np.isfinite(out).all()
    assert np.max(np.abs(out)) <= 1.0
