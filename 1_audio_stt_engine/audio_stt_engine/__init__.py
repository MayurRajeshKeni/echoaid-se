"""EchoAid Module 1: Offline Bilingual Audio Intake & STT Engine."""

from .audio_loader import load_wav_audio, normalize_audio_chunk, write_wav_16k
from .config import AudioIntakeConfig
from .contracts import (
    EXPECTED_SEGMENT_KEYS,
    EXPECTED_TOP_LEVEL_KEYS,
    Module1Payload,
    SpeechSegment,
    avg_logprob_to_confidence,
    generate_call_id,
    validate_module1_payload,
)
from .mic_stream import LiveMicStream
from .pipeline import AudioIntakePipeline, StageTelemetry, transcribe_wav_to_json
from .transcriber import WhisperTranscriber
from .vad import SileroVADFilter, VADResult, VADSpan

__all__ = [
    "AudioIntakeConfig",
    "AudioIntakePipeline",
    "EXPECTED_SEGMENT_KEYS",
    "EXPECTED_TOP_LEVEL_KEYS",
    "LiveMicStream",
    "Module1Payload",
    "SileroVADFilter",
    "SpeechSegment",
    "StageTelemetry",
    "VADResult",
    "VADSpan",
    "WhisperTranscriber",
    "avg_logprob_to_confidence",
    "generate_call_id",
    "load_wav_audio",
    "normalize_audio_chunk",
    "transcribe_wav_to_json",
    "validate_module1_payload",
    "write_wav_16k",
]
