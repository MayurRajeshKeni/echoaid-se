"""Offline multilingual faster-whisper wrapper (int8 CPU-friendly)."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Callable, List, Optional

import numpy as np

from .config import AudioIntakeConfig
from .contracts import SpeechSegment, avg_logprob_to_confidence
from .vad import VADResult


@dataclass
class TranscriptionResult:
    """Internal result returned by WhisperTranscriber."""

    transcript: str
    detected_language: str
    speech_segments: List[SpeechSegment] = field(default_factory=list)
    latency_ms: float = 0.0
    language_probability: Optional[float] = None


def _default_model_factory(config: AudioIntakeConfig) -> Any:
    """Instantiate faster_whisper.WhisperModel lazily on first inference."""
    from faster_whisper import WhisperModel

    return WhisperModel(
        config.model_size,
        device=config.device,
        compute_type=config.compute_type,
        cpu_threads=config.cpu_threads,
        num_workers=config.num_workers,
        download_root=config.model_cache_dir,
        local_files_only=config.local_files_only,
    )


class WhisperTranscriber:
    """Lazy-loading, CPU-first bilingual faster-whisper transcriber."""

    def __init__(
        self,
        config: Optional[AudioIntakeConfig] = None,
        model_factory: Optional[Callable[[AudioIntakeConfig], Any]] = None,
    ) -> None:
        self.config = config or AudioIntakeConfig()
        self._model_factory = model_factory or _default_model_factory
        self._model: Any = None

    @property
    def is_loaded(self) -> bool:
        return self._model is not None

    def load_model(self) -> Any:
        """Load the Whisper model once and cache it for subsequent calls."""
        if self._model is None:
            self._model = self._model_factory(self.config)
        return self._model

    def warmup(self) -> float:
        """Pre-load model and execute a tiny silent pass to eliminate cold-start spikes."""
        t0 = time.perf_counter()
        model = self.load_model()
        dummy = np.zeros(self.config.sample_rate // 2, dtype=np.float32)
        try:
            segs, _ = model.transcribe(
                dummy,
                language=self.config.language or "en",
                beam_size=1,
                temperature=0.0,
                vad_filter=False,
                without_timestamps=True,
            )
            list(segs)
        except Exception:
            # If a mock or custom backend ignores dummy audio, model load itself succeeded.
            pass
        return round((time.perf_counter() - t0) * 1000.0, 2)

    def transcribe(
        self,
        audio: np.ndarray,
        vad_result: Optional[VADResult] = None,
        language: Optional[str] = None,
    ) -> TranscriptionResult:
        """Transcribe normalized 16 kHz mono float32 audio offline."""
        t0 = time.perf_counter()
        arr = np.ascontiguousarray(audio, dtype=np.float32)

        # Avoid hallucination on silence / empty speech buffer
        if arr.size == 0 or (vad_result is not None and not vad_result.has_speech):
            fallback_lang = (language or self.config.language or "en").lower()
            return TranscriptionResult(
                transcript="",
                detected_language=fallback_lang,
                speech_segments=[],
                latency_ms=round((time.perf_counter() - t0) * 1000.0, 2),
                language_probability=None,
            )

        model = self.load_model()
        lang_arg = language if language is not None else self.config.language

        raw_segments, info = model.transcribe(
            arr,
            language=lang_arg,
            task=self.config.task,
            beam_size=self.config.beam_size,
            best_of=self.config.best_of,
            temperature=self.config.temperature,
            condition_on_previous_text=self.config.condition_on_previous_text,
            vad_filter=False,  # VAD already performed explicitly by SileroVADFilter
        )

        # Consume generator while timing full inference
        parsed_segments: List[SpeechSegment] = []
        texts: List[str] = []
        for seg in raw_segments:
            txt = (getattr(seg, "text", "") or "").strip()
            if not txt:
                continue
            raw_start_ms = max(0.0, float(getattr(seg, "start", 0.0)) * 1000.0)
            raw_end_ms = max(raw_start_ms, float(getattr(seg, "end", 0.0)) * 1000.0)

            if vad_result is not None and vad_result.spans:
                start_ms = vad_result.map_stitched_ms_to_original(raw_start_ms)
                end_ms = max(start_ms, vad_result.map_stitched_ms_to_original(raw_end_ms))
            else:
                start_ms = int(round(raw_start_ms))
                end_ms = max(start_ms, int(round(raw_end_ms)))

            conf = avg_logprob_to_confidence(getattr(seg, "avg_logprob", None))
            parsed_segments.append(
                SpeechSegment(
                    start_ms=start_ms,
                    end_ms=end_ms,
                    text=txt,
                    confidence=conf,
                )
            )
            texts.append(txt)

        detected_lang = (
            getattr(info, "language", None) or lang_arg or "en"
        ).strip().lower()
        lang_prob = getattr(info, "language_probability", None)
        if lang_prob is not None:
            lang_prob = round(min(1.0, max(0.0, float(lang_prob))), 4)

        return TranscriptionResult(
            transcript=" ".join(texts).strip(),
            detected_language=detected_lang,
            speech_segments=parsed_segments,
            latency_ms=round((time.perf_counter() - t0) * 1000.0, 2),
            language_probability=lang_prob,
        )
