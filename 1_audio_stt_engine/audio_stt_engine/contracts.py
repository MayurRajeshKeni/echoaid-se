"""Strict CONTRACTS.md Section 1 data models and validator (zero extra deps)."""

from __future__ import annotations

import math
import re
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Optional

EXPECTED_TOP_LEVEL_KEYS: frozenset[str] = frozenset(
    {
        "call_id",
        "transcript",
        "detected_language",
        "speech_segments",
        "stage_latency_ms",
    }
)

EXPECTED_SEGMENT_KEYS: frozenset[str] = frozenset(
    {"start_ms", "end_ms", "text", "confidence"}
)

_LANG_RE = re.compile(r"^[a-z]{2,3}(-[a-z0-9]{2,8})?$")


def generate_call_id(prefix: str = "CALL") -> str:
    """Generate a unique call correlation ID (e.g. CALL-20261225-183045-A1B2)."""
    now = datetime.now(timezone.utc).astimezone()
    suffix = uuid.uuid4().hex[:4].upper()
    return f"{prefix}-{now.strftime('%Y%m%d-%H%M%S')}-{suffix}"


def avg_logprob_to_confidence(avg_logprob: Optional[float]) -> Optional[float]:
    """Convert faster-whisper average log probability to [0.0, 1.0] confidence."""
    if avg_logprob is None:
        return None
    try:
        val = float(avg_logprob)
    except (TypeError, ValueError):
        return None
    if math.isnan(val) or math.isinf(val):
        return None
    prob = math.exp(min(0.0, max(-20.0, val)))
    return round(min(1.0, max(0.0, prob)), 4)


@dataclass(frozen=True)
class SpeechSegment:
    """Single time-stamped speech segment per CONTRACTS.md Section 1."""

    start_ms: int
    end_ms: int
    text: str
    confidence: Optional[float] = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "start_ms": int(self.start_ms),
            "end_ms": int(self.end_ms),
            "text": str(self.text),
            "confidence": None if self.confidence is None else round(float(self.confidence), 4),
        }


@dataclass(frozen=True)
class Module1Payload:
    """Canonical Module 1 -> Module 2 JSON envelope per CONTRACTS.md."""

    call_id: str
    transcript: str
    detected_language: str
    speech_segments: list[SpeechSegment] = field(default_factory=list)
    stage_latency_ms: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "call_id": str(self.call_id),
            "transcript": str(self.transcript),
            "detected_language": str(self.detected_language),
            "speech_segments": [seg.to_dict() for seg in self.speech_segments],
            "stage_latency_ms": round(max(0.0, float(self.stage_latency_ms)), 2),
        }

    def validate(self) -> list[str]:
        return validate_module1_payload(self.to_dict())


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def validate_module1_payload(payload: Any) -> list[str]:
    """Return a list of schema violation messages (empty list == valid)."""
    errors: list[str] = []
    if not isinstance(payload, dict):
        return [f"Payload must be a dict, got {type(payload).__name__}."]

    actual_keys = set(payload.keys())
    missing = EXPECTED_TOP_LEVEL_KEYS - actual_keys
    extra = actual_keys - EXPECTED_TOP_LEVEL_KEYS
    if missing:
        errors.append(f"Missing required keys: {sorted(missing)}")
    if extra:
        errors.append(
            f"Unexpected keys (do not rename contract fields): {sorted(extra)}"
        )

    call_id = payload.get("call_id")
    if not isinstance(call_id, str) or not call_id.strip():
        errors.append("'call_id' must be a non-empty string.")

    transcript = payload.get("transcript")
    if not isinstance(transcript, str):
        errors.append("'transcript' must be a string.")

    lang = payload.get("detected_language")
    if not isinstance(lang, str) or not _LANG_RE.match(lang):
        errors.append(
            f"'detected_language' must be a lowercase ISO-639-1 code, got {lang!r}."
        )

    latency = payload.get("stage_latency_ms")
    if not _is_number(latency) or math.isnan(float(latency)) or math.isinf(float(latency)):
        errors.append("'stage_latency_ms' must be a finite number.")
    elif float(latency) < 0:
        errors.append("'stage_latency_ms' must be >= 0.")

    segments = payload.get("speech_segments")
    if not isinstance(segments, list):
        errors.append("'speech_segments' must be a list.")
    else:
        for idx, seg in enumerate(segments):
            if not isinstance(seg, dict):
                errors.append(f"speech_segments[{idx}] must be an object.")
                continue
            seg_keys = set(seg.keys())
            seg_missing = {"start_ms", "end_ms", "text"} - seg_keys
            seg_extra = seg_keys - EXPECTED_SEGMENT_KEYS
            if seg_missing:
                errors.append(
                    f"speech_segments[{idx}] missing keys: {sorted(seg_missing)}"
                )
            if seg_extra:
                errors.append(
                    f"speech_segments[{idx}] unexpected keys: {sorted(seg_extra)}"
                )
            s_ms = seg.get("start_ms")
            e_ms = seg.get("end_ms")
            if not isinstance(s_ms, int) or isinstance(s_ms, bool) or s_ms < 0:
                errors.append(f"speech_segments[{idx}].start_ms must be int >= 0.")
            if not isinstance(e_ms, int) or isinstance(e_ms, bool) or e_ms < 0:
                errors.append(f"speech_segments[{idx}].end_ms must be int >= 0.")
            if (
                isinstance(s_ms, int)
                and not isinstance(s_ms, bool)
                and isinstance(e_ms, int)
                and not isinstance(e_ms, bool)
                and e_ms < s_ms
            ):
                errors.append(
                    f"speech_segments[{idx}].end_ms ({e_ms}) < start_ms ({s_ms})."
                )
            if not isinstance(seg.get("text"), str):
                errors.append(f"speech_segments[{idx}].text must be a string.")
            conf = seg.get("confidence", None)
            if conf is not None:
                if (
                    not _is_number(conf)
                    or math.isnan(float(conf))
                    or not (0.0 <= float(conf) <= 1.0)
                ):
                    errors.append(
                        f"speech_segments[{idx}].confidence must be in [0.0, 1.0] or null."
                    )

    return errors
