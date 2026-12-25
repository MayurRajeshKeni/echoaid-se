"""End-to-end REAL offline integration test with Silero VAD ONNX + faster-whisper (base, int8)."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from audio_stt_engine import (
    AudioIntakeConfig,
    AudioIntakePipeline,
    validate_module1_payload,
)

SAMPLES_DIR = Path(__file__).resolve().parents[1] / "samples"


@pytest.fixture(scope="module")
def real_pipeline() -> AudioIntakePipeline:
    cfg = AudioIntakeConfig(
        model_size="base",
        device="cpu",
        compute_type="int8",
        cpu_threads=4,
        beam_size=1,
    )
    pipe = AudioIntakePipeline(config=cfg)
    pipe.warmup()
    return pipe


def test_real_fire_emergency_clip_transcribes_accurately(real_pipeline: AudioIntakePipeline):
    wav = SAMPLES_DIR / "sample_01_fire_chem_lab_en.wav"
    if not wav.exists():
        pytest.skip("Sample WAV missing")
    payload = real_pipeline.process_wav(wav, call_id="CALL-INT-001")
    tel = real_pipeline.get_last_telemetry()

    assert validate_module1_payload(payload) == []
    assert payload["detected_language"] == "en"
    assert len(payload["speech_segments"]) >= 1
    lower = payload["transcript"].lower()
    assert "smoke" in lower or "fire" in lower
    assert "lab" in lower or "block" in lower
    assert tel is not None
    assert tel["vad_backend"] == "silero-onnx"
    assert tel["within_2s_budget"] is True, f"Exceeded 2s budget: {tel['total_ms']} ms"


def test_real_gas_leak_clip(real_pipeline: AudioIntakePipeline):
    wav = SAMPLES_DIR / "sample_02_gas_leak_hostel_en.wav"
    if not wav.exists():
        pytest.skip("Sample WAV missing")
    payload = real_pipeline.process_wav(wav, call_id="CALL-INT-002")
    assert validate_module1_payload(payload) == []
    lower = payload["transcript"].lower()
    assert "gas" in lower or "leak" in lower or "kitchen" in lower


def test_real_medical_clip(real_pipeline: AudioIntakePipeline):
    wav = SAMPLES_DIR / "sample_03_medical_gate_en.wav"
    if not wav.exists():
        pytest.skip("Sample WAV missing")
    payload = real_pipeline.process_wav(wav, call_id="CALL-INT-003")
    assert validate_module1_payload(payload) == []
    lower = payload["transcript"].lower()
    assert "collapse" in lower or "ambulance" in lower or "gate" in lower


def test_real_silence_produces_zero_hallucination(real_pipeline: AudioIntakePipeline):
    wav = SAMPLES_DIR / "sample_04_silence_noise.wav"
    if not wav.exists():
        pytest.skip("Sample WAV missing")
    payload = real_pipeline.process_wav(wav, call_id="CALL-INT-004")
    assert validate_module1_payload(payload) == []
    assert payload["transcript"] == ""
    assert payload["speech_segments"] == []
