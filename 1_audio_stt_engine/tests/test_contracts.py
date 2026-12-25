"""Unit tests for strict CONTRACTS.md Section 1 schema compliance."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from audio_stt_engine import (
    EXPECTED_SEGMENT_KEYS,
    EXPECTED_TOP_LEVEL_KEYS,
    Module1Payload,
    SpeechSegment,
    avg_logprob_to_confidence,
    generate_call_id,
    validate_module1_payload,
)


def test_exact_contract_keys():
    assert EXPECTED_TOP_LEVEL_KEYS == {
        "call_id",
        "transcript",
        "detected_language",
        "speech_segments",
        "stage_latency_ms",
    }
    assert EXPECTED_SEGMENT_KEYS == {"start_ms", "end_ms", "text", "confidence"}


def test_valid_payload_passes():
    payload = Module1Payload(
        call_id="CALL-20261225-001",
        transcript="Fire on second floor of Block B.",
        detected_language="en",
        speech_segments=[
            SpeechSegment(start_ms=120, end_ms=2450, text="Fire on second floor of Block B.", confidence=0.93)
        ],
        stage_latency_ms=684.5,
    ).to_dict()
    assert validate_module1_payload(payload) == []


def test_legacy_renamed_keys_rejected():
    bad = {
        "call_id": "CALL-1",
        "transcript": "help",
        "language": "en",  # legacy wrong name
        "speech_segments": [],
        "stt_latency_ms": 100.0,  # legacy wrong name
    }
    errs = validate_module1_payload(bad)
    assert any("Missing required keys" in e for e in errs)
    assert any("Unexpected keys" in e for e in errs)


def test_negative_latency_and_bad_segment_range_rejected():
    bad = {
        "call_id": "CALL-2",
        "transcript": "test",
        "detected_language": "hi",
        "speech_segments": [
            {"start_ms": 1000, "end_ms": 500, "text": "oops", "confidence": 1.2}
        ],
        "stage_latency_ms": -5.0,
    }
    errs = validate_module1_payload(bad)
    assert any("stage_latency_ms" in e for e in errs)
    assert any("end_ms" in e for e in errs)
    assert any("confidence" in e for e in errs)


def test_invalid_language_code_rejected():
    bad = {
        "call_id": "CALL-3",
        "transcript": "test",
        "detected_language": "English",
        "speech_segments": [],
        "stage_latency_ms": 12.0,
    }
    errs = validate_module1_payload(bad)
    assert any("detected_language" in e for e in errs)


def test_null_confidence_allowed():
    payload = {
        "call_id": "CALL-4",
        "transcript": "silent check",
        "detected_language": "en",
        "speech_segments": [{"start_ms": 0, "end_ms": 400, "text": "silent check", "confidence": None}],
        "stage_latency_ms": 50.0,
    }
    assert validate_module1_payload(payload) == []


def test_generate_call_id_format():
    cid1 = generate_call_id()
    cid2 = generate_call_id()
    assert cid1.startswith("CALL-")
    assert cid1 != cid2


def test_avg_logprob_to_confidence_clamping():
    assert avg_logprob_to_confidence(None) is None
    assert avg_logprob_to_confidence(float("nan")) is None
    assert avg_logprob_to_confidence(0.0) == 1.0
    assert avg_logprob_to_confidence(2.0) == 1.0
    assert 0.0 <= avg_logprob_to_confidence(-0.1) <= 1.0
    assert 0.0 <= avg_logprob_to_confidence(-100.0) <= 1.0
