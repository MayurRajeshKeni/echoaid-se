"""Tests for Silero VAD ONNX filter, timeline mapping, and silence rejection."""

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from audio_stt_engine import AudioIntakeConfig, SileroVADFilter, VADResult, VADSpan, load_wav_audio

SAMPLES_DIR = Path(__file__).resolve().parents[1] / "samples"


def test_vad_rejects_empty_and_pure_silence():
    vad = SileroVADFilter(AudioIntakeConfig())
    empty_res = vad.detect(np.zeros(0, dtype=np.float32), sample_rate=16000)
    assert not empty_res.has_speech
    assert empty_res.spans == []

    silent = np.zeros(16000 * 2, dtype=np.float32)
    res = vad.detect(silent, sample_rate=16000)
    assert res.backend == "silero-onnx"
    assert not res.has_speech
    assert res.speech_ratio == 0.0


def test_vad_timeline_mapping_restores_original_offsets():
    # Two 1-second speech spans separated by 2 seconds of silence
    spans = [VADSpan(16000, 32000, 16000), VADSpan(64000, 80000, 16000)]
    res = VADResult(
        spans=spans,
        stitched_audio=np.ones(32000, dtype=np.float32),
        total_samples=96000,
        sample_rate=16000,
    )
    assert res.map_stitched_ms_to_original(0) == 1000
    assert res.map_stitched_ms_to_original(500) == 1500
    assert res.map_stitched_ms_to_original(1500) == 4500
    assert res.map_stitched_ms_to_original(2000) == 5000


def test_energy_fallback_detects_burst():
    cfg = AudioIntakeConfig()
    vad = SileroVADFilter(cfg)
    sr = 16000
    audio = np.zeros(sr * 3, dtype=np.float32)
    t = np.linspace(0, 1.0, sr, endpoint=False)
    audio[sr : 2 * sr] = 0.25 * np.sin(2 * np.pi * 440 * t)
    spans = vad._detect_with_energy(audio, sr)
    assert len(spans) == 1
    assert 800 <= spans[0].start_ms <= 1050
    assert 1950 <= spans[0].end_ms <= 2200


def test_silero_vad_detects_real_speech_sample():
    sample = SAMPLES_DIR / "sample_01_fire_chem_lab_en.wav"
    if not sample.exists():
        return
    audio, sr = load_wav_audio(sample, target_sr=16000)
    vad = SileroVADFilter(AudioIntakeConfig())
    res = vad.detect(audio, sample_rate=sr)
    assert res.backend == "silero-onnx"
    assert res.has_speech
    assert res.speech_ratio > 0.25


def test_silero_vad_rejects_silence_noise_sample():
    sample = SAMPLES_DIR / "sample_04_silence_noise.wav"
    if not sample.exists():
        return
    audio, sr = load_wav_audio(sample, target_sr=16000)
    vad = SileroVADFilter(AudioIntakeConfig())
    res = vad.detect(audio, sample_rate=sr)
    assert res.backend == "silero-onnx"
    assert not res.has_speech
