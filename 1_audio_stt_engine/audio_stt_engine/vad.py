"""Offline Silero VAD (ONNX via faster_whisper.vad) with energy RMS fallback.

Runs 100% on CPU with onnxruntime — zero PyTorch dependency required.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import List, Optional

import numpy as np

from .config import AudioIntakeConfig


@dataclass(frozen=True)
class VADSpan:
    """Speech interval detected inside the original audio timeline."""

    start_sample: int
    end_sample: int
    sample_rate: int = 16000

    @property
    def start_ms(self) -> int:
        return int(round(self.start_sample * 1000.0 / self.sample_rate))

    @property
    def end_ms(self) -> int:
        return int(round(self.end_sample * 1000.0 / self.sample_rate))

    @property
    def duration_ms(self) -> int:
        return max(0, self.end_ms - self.start_ms)


@dataclass
class VADResult:
    """Output of Silero VAD segmentation plus timeline mapping metadata."""

    spans: List[VADSpan] = field(default_factory=list)
    stitched_audio: np.ndarray = field(default_factory=lambda: np.zeros(0, dtype=np.float32))
    total_samples: int = 0
    sample_rate: int = 16000
    backend: str = "silero-onnx"
    latency_ms: float = 0.0

    @property
    def has_speech(self) -> bool:
        return len(self.spans) > 0 and self.stitched_audio.size > 0

    @property
    def speech_samples(self) -> int:
        return sum(max(0, s.end_sample - s.start_sample) for s in self.spans)

    @property
    def speech_ratio(self) -> float:
        if self.total_samples <= 0:
            return 0.0
        return round(min(1.0, self.speech_samples / float(self.total_samples)), 4)

    def map_stitched_ms_to_original(self, stitched_ms: float) -> int:
        """Map a timestamp (ms) in stitched speech-only audio back to original ms."""
        if not self.spans:
            return max(0, int(round(stitched_ms)))
        target_sample = int(round(max(0.0, stitched_ms) * self.sample_rate / 1000.0))
        cursor = 0
        for span in self.spans:
            span_len = max(0, span.end_sample - span.start_sample)
            if target_sample <= cursor + span_len:
                orig_sample = span.start_sample + (target_sample - cursor)
                return int(round(orig_sample * 1000.0 / self.sample_rate))
            cursor += span_len
        return self.spans[-1].end_ms


class SileroVADFilter:
    """Voice Activity Detection using faster-whisper's bundled Silero ONNX model."""

    def __init__(self, config: Optional[AudioIntakeConfig] = None) -> None:
        self.config = config or AudioIntakeConfig()
        self._silero_available: Optional[bool] = None
        self._get_speech_ts = None
        self._vad_options_cls = None

    def _ensure_silero(self) -> bool:
        if self._silero_available is not None:
            return self._silero_available
        try:
            from faster_whisper.vad import VadOptions, get_speech_timestamps

            self._get_speech_ts = get_speech_timestamps
            self._vad_options_cls = VadOptions
            self._silero_available = True
        except Exception:
            self._silero_available = False
        return self._silero_available

    def _detect_with_energy(self, audio: np.ndarray, sample_rate: int) -> List[VADSpan]:
        """Lightweight RMS energy gate fallback when Silero ONNX is unavailable."""
        frame_len = max(1, int(sample_rate * 0.03))  # 30 ms frames
        min_speech_frames = max(1, int(self.config.min_speech_ms / 30))
        min_silence_frames = max(1, int(self.config.min_silence_ms / 30))
        pad_samples = int(self.config.speech_pad_ms * sample_rate / 1000.0)

        n_frames = audio.size // frame_len
        if n_frames == 0:
            rms = float(np.sqrt(np.mean(audio * audio))) if audio.size else 0.0
            if rms >= self.config.energy_rms_threshold:
                return [VADSpan(0, audio.size, sample_rate)]
            return []

        frames = audio[: n_frames * frame_len].reshape(n_frames, frame_len)
        rms = np.sqrt(np.mean(frames * frames, axis=1))
        active = rms >= self.config.energy_rms_threshold

        raw_spans: List[VADSpan] = []
        in_speech = False
        start_f = 0
        silence_run = 0
        for i, is_active in enumerate(active):
            if is_active:
                if not in_speech:
                    in_speech = True
                    start_f = i
                silence_run = 0
            elif in_speech:
                silence_run += 1
                if silence_run >= min_silence_frames:
                    end_f = i - silence_run + 1
                    if end_f - start_f >= min_speech_frames:
                        raw_spans.append(
                            VADSpan(
                                max(0, start_f * frame_len - pad_samples),
                                min(audio.size, end_f * frame_len + pad_samples),
                                sample_rate,
                            )
                        )
                    in_speech = False
                    silence_run = 0
        if in_speech:
            end_f = n_frames - silence_run
            if end_f - start_f >= min_speech_frames:
                raw_spans.append(
                    VADSpan(
                        max(0, start_f * frame_len - pad_samples),
                        min(audio.size, end_f * frame_len + pad_samples),
                        sample_rate,
                    )
                )
        return self._merge_overlapping(raw_spans)

    @staticmethod
    def _merge_overlapping(spans: List[VADSpan]) -> List[VADSpan]:
        if not spans:
            return []
        ordered = sorted(spans, key=lambda s: s.start_sample)
        merged: List[VADSpan] = [ordered[0]]
        for cur in ordered[1:]:
            prev = merged[-1]
            if cur.start_sample <= prev.end_sample:
                merged[-1] = VADSpan(
                    prev.start_sample,
                    max(prev.end_sample, cur.end_sample),
                    prev.sample_rate,
                )
            else:
                merged.append(cur)
        return merged

    def detect(self, audio: np.ndarray, sample_rate: Optional[int] = None) -> VADResult:
        """Detect speech spans and return stitched speech-only audio with timeline map."""
        t0 = time.perf_counter()
        sr = int(sample_rate or self.config.sample_rate)
        arr = np.ascontiguousarray(audio, dtype=np.float32)

        if arr.size == 0:
            return VADResult(
                spans=[],
                stitched_audio=np.zeros(0, dtype=np.float32),
                total_samples=0,
                sample_rate=sr,
                backend="bypass" if self.config.disable_vad else "silero-onnx",
                latency_ms=round((time.perf_counter() - t0) * 1000.0, 2),
            )

        if self.config.disable_vad:
            return VADResult(
                spans=[VADSpan(0, arr.size, sr)],
                stitched_audio=arr,
                total_samples=arr.size,
                sample_rate=sr,
                backend="bypass",
                latency_ms=round((time.perf_counter() - t0) * 1000.0, 2),
            )

        backend = "silero-onnx"
        spans: List[VADSpan] = []

        if self._ensure_silero():
            try:
                opts = self._vad_options_cls(
                    threshold=self.config.vad_threshold,
                    neg_threshold=self.config.vad_neg_threshold,
                    min_speech_duration_ms=self.config.min_speech_ms,
                    max_speech_duration_s=self.config.max_speech_duration_s,
                    min_silence_duration_ms=self.config.min_silence_ms,
                    speech_pad_ms=self.config.speech_pad_ms,
                )
                raw = self._get_speech_ts(arr, vad_options=opts, sampling_rate=sr)
                spans = self._merge_overlapping(
                    [
                        VADSpan(
                            max(0, int(seg["start"])),
                            min(arr.size, int(seg["end"])),
                            sr,
                        )
                        for seg in raw
                        if int(seg["end"]) > int(seg["start"])
                    ]
                )
            except Exception:
                if not self.config.enable_energy_fallback:
                    raise
                backend = "energy-fallback"
                spans = self._detect_with_energy(arr, sr)
        else:
            if not self.config.enable_energy_fallback:
                raise RuntimeError(
                    "Silero VAD (faster_whisper.vad) unavailable and energy fallback disabled."
                )
            backend = "energy-fallback"
            spans = self._detect_with_energy(arr, sr)

        if spans:
            stitched = np.ascontiguousarray(
                np.concatenate([arr[s.start_sample : s.end_sample] for s in spans]),
                dtype=np.float32,
            )
        else:
            stitched = np.zeros(0, dtype=np.float32)

        return VADResult(
            spans=spans,
            stitched_audio=stitched,
            total_samples=arr.size,
            sample_rate=sr,
            backend=backend,
            latency_ms=round((time.perf_counter() - t0) * 1000.0, 2),
        )

    def is_speech_present(self, audio: np.ndarray, sample_rate: Optional[int] = None) -> bool:
        """Fast check whether a live microphone block contains speech."""
        arr = np.asarray(audio, dtype=np.float32)
        if arr.size == 0:
            return False
        rms = float(np.sqrt(np.mean(arr * arr)))
        if rms < self.config.energy_rms_threshold * 0.65:
            return False
        return self.detect(arr, sample_rate=sample_rate).has_speech
