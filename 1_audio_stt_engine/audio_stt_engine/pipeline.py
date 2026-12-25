"""Main EchoAid Module 1 pipeline orchestrating Load -> Silero VAD -> Whisper -> JSON."""

from __future__ import annotations

import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Callable, Optional

import numpy as np

from .audio_loader import load_wav_audio, normalize_audio_chunk
from .config import AudioIntakeConfig
from .contracts import Module1Payload, generate_call_id, validate_module1_payload
from .transcriber import WhisperTranscriber
from .vad import SileroVADFilter

StateCallback = Callable[[str], None]


@dataclass
class StageTelemetry:
    """Internal per-stage timing breakdown (kept separate from CONTRACTS.md payload)."""

    call_id: str
    capture_ms: float
    vad_ms: float
    asr_ms: float
    total_ms: float
    audio_duration_ms: float
    speech_ratio: float
    num_vad_spans: int
    vad_backend: str
    model_size: str
    compute_type: str
    language_probability: Optional[float] = None

    @property
    def realtime_factor(self) -> float:
        if self.audio_duration_ms <= 0:
            return 0.0
        return round(self.total_ms / self.audio_duration_ms, 4)

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["realtime_factor"] = self.realtime_factor
        data["within_2s_budget"] = self.total_ms < 2000.0
        return data


class AudioIntakePipeline:
    """End-to-end offline Module 1 engine outputting strict CONTRACTS.md JSON."""

    def __init__(
        self,
        config: Optional[AudioIntakeConfig] = None,
        vad: Optional[SileroVADFilter] = None,
        transcriber: Optional[WhisperTranscriber] = None,
        on_state_change: Optional[StateCallback] = None,
    ) -> None:
        self.config = config or AudioIntakeConfig()
        self.vad = vad or SileroVADFilter(self.config)
        self.transcriber = transcriber or WhisperTranscriber(self.config)
        self._on_state = on_state_change
        self.last_telemetry: Optional[StageTelemetry] = None

    def _emit_state(self, state: str) -> None:
        if self._on_state is not None:
            self._on_state(state)

    def warmup(self) -> float:
        """Warm up local Whisper model so live triage calls stay within latency budget."""
        return self.transcriber.warmup()

    def process_audio_array(
        self,
        audio: np.ndarray,
        sample_rate: int = 16000,
        call_id: Optional[str] = None,
        language: Optional[str] = None,
        capture_ms: float = 0.0,
    ) -> dict[str, Any]:
        """Process an in-memory audio chunk and return a validated CONTRACTS.md dict."""
        cid = (call_id or generate_call_id()).strip()
        t_start = time.perf_counter()

        self._emit_state("Listening")
        t_norm = time.perf_counter()
        mono = normalize_audio_chunk(
            audio, sample_rate=sample_rate, target_sr=self.config.sample_rate
        )
        norm_ms = (time.perf_counter() - t_norm) * 1000.0
        total_capture_ms = round(max(0.0, capture_ms) + norm_ms, 2)
        duration_ms = round(mono.size * 1000.0 / self.config.sample_rate, 2)

        vad_res = self.vad.detect(mono, sample_rate=self.config.sample_rate)

        self._emit_state("Transcribing")
        asr_res = self.transcriber.transcribe(
            vad_res.stitched_audio,
            vad_result=vad_res,
            language=language,
        )

        # Total stage_latency_ms reflects full Module 1 processing (capture + VAD + ASR)
        stage_ms = round(
            max(0.0, capture_ms) + (time.perf_counter() - t_start) * 1000.0, 2
        )

        payload = Module1Payload(
            call_id=cid,
            transcript=asr_res.transcript,
            detected_language=asr_res.detected_language,
            speech_segments=asr_res.speech_segments,
            stage_latency_ms=stage_ms,
        )
        result = payload.to_dict()
        errors = validate_module1_payload(result)
        if errors:
            raise ValueError(f"Generated invalid Module 1 payload: {errors}")

        self.last_telemetry = StageTelemetry(
            call_id=cid,
            capture_ms=total_capture_ms,
            vad_ms=vad_res.latency_ms,
            asr_ms=asr_res.latency_ms,
            total_ms=stage_ms,
            audio_duration_ms=duration_ms,
            speech_ratio=vad_res.speech_ratio,
            num_vad_spans=len(vad_res.spans),
            vad_backend=vad_res.backend,
            model_size=self.config.model_size,
            compute_type=self.config.compute_type,
            language_probability=asr_res.language_probability,
        )

        self._emit_state("Idle")
        return result

    def process_wav(
        self,
        wav_path: str | Path,
        call_id: Optional[str] = None,
        language: Optional[str] = None,
    ) -> dict[str, Any]:
        """Load a WAV/audio file from disk and return a validated CONTRACTS.md dict."""
        t_cap = time.perf_counter()
        mono, sr = load_wav_audio(wav_path, target_sr=self.config.sample_rate)
        capture_ms = (time.perf_counter() - t_cap) * 1000.0
        return self.process_audio_array(
            mono,
            sample_rate=sr,
            call_id=call_id,
            language=language,
            capture_ms=capture_ms,
        )

    def get_last_telemetry(self) -> Optional[dict[str, Any]]:
        """Return detailed timing breakdown for the most recent call."""
        return None if self.last_telemetry is None else self.last_telemetry.to_dict()


def transcribe_wav_to_json(
    wav_path: str | Path,
    call_id: Optional[str] = None,
    language: Optional[str] = None,
    config: Optional[AudioIntakeConfig] = None,
) -> dict[str, Any]:
    """One-call convenience helper returning a validated Module 1 JSON dict."""
    pipeline = AudioIntakePipeline(config=config)
    return pipeline.process_wav(wav_path, call_id=call_id, language=language)
