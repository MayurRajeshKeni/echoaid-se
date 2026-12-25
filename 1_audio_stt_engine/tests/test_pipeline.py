"""Fast unit tests for AudioIntakePipeline and CLI using an injected mock model."""

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import cli
from audio_stt_engine import (
    AudioIntakeConfig,
    AudioIntakePipeline,
    WhisperTranscriber,
    validate_module1_payload,
    write_wav_16k,
)


class _FakeModel:
    def transcribe(self, audio, **kwargs):
        del audio, kwargs
        segs = [
            SimpleNamespace(start=0.0, end=0.8, text="Heavy smoke in Block B.", avg_logprob=-0.08),
            SimpleNamespace(start=0.8, end=1.4, text="Two students trapped.", avg_logprob=-0.12),
        ]
        info = SimpleNamespace(language="en", language_probability=0.98)
        return iter(segs), info


def test_pipeline_emits_valid_contract_and_state_sequence(tmp_path: Path):
    states: list[str] = []
    cfg = AudioIntakeConfig(disable_vad=True)
    transcriber = WhisperTranscriber(cfg, model_factory=lambda _: _FakeModel())
    pipeline = AudioIntakePipeline(config=cfg, transcriber=transcriber, on_state_change=states.append)

    wav = write_wav_16k(
        tmp_path / "test.wav",
        0.2 * np.sin(np.linspace(0, 400, 16000 * 2, dtype=np.float32)),
    )
    payload = pipeline.process_wav(wav, call_id="CALL-TEST-001")

    assert validate_module1_payload(payload) == []
    assert payload["call_id"] == "CALL-TEST-001"
    assert payload["detected_language"] == "en"
    assert payload["transcript"] == "Heavy smoke in Block B. Two students trapped."
    assert len(payload["speech_segments"]) == 2
    assert states == ["Listening", "Transcribing", "Idle"]

    tel = pipeline.get_last_telemetry()
    assert tel is not None
    assert tel["call_id"] == "CALL-TEST-001"
    assert "vad_ms" in tel and "asr_ms" in tel and "within_2s_budget" in tel


def test_pipeline_handles_silence_without_invoking_whisper():
    called = False

    def _boom(_cfg):
        nonlocal called
        called = True
        raise AssertionError("Whisper model must not be called on pure silence!")

    cfg = AudioIntakeConfig()
    transcriber = WhisperTranscriber(cfg, model_factory=_boom)
    pipeline = AudioIntakePipeline(config=cfg, transcriber=transcriber)

    silent = np.zeros(16000 * 2, dtype=np.float32)
    payload = pipeline.process_audio_array(silent, sample_rate=16000, call_id="CALL-SILENT-001")

    assert not called
    assert validate_module1_payload(payload) == []
    assert payload["transcript"] == ""
    assert payload["speech_segments"] == []


def test_cli_single_wav_outputs_valid_json(capsys):
    sample = Path(__file__).resolve().parents[1] / "samples" / "sample_04_silence_noise.wav"
    if not sample.exists():
        return
    rc = cli.main(["--wav", str(sample), "--call-id", "CALL-CLI-SILENT"])
    assert rc == 0
    out = capsys.readouterr().out
    data = json.loads(out)
    assert validate_module1_payload(data) == []
    assert data["call_id"] == "CALL-CLI-SILENT"
    assert data["transcript"] == ""
