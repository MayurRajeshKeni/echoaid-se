"""Live microphone utterance capture with Silero VAD flushing."""

from __future__ import annotations

import queue
import time
from typing import Callable, Iterator, Optional

import numpy as np

from .audio_loader import normalize_audio_chunk
from .config import AudioIntakeConfig
from .vad import SileroVADFilter

StateCallback = Callable[[str], None]


class LiveMicStream:
    """Streams live microphone audio and yields complete speech utterances.

    Emits Voice Ring state transitions via `on_state_change`:
      'Idle' (VAD standby) -> 'Listening' (speech captured) -> 'Idle' (flushed)
    """

    def __init__(
        self,
        config: Optional[AudioIntakeConfig] = None,
        vad: Optional[SileroVADFilter] = None,
        on_state_change: Optional[StateCallback] = None,
    ) -> None:
        self.config = config or AudioIntakeConfig()
        self.vad = vad or SileroVADFilter(self.config)
        self._on_state = on_state_change
        self._queue: queue.Queue[np.ndarray] = queue.Queue()
        self._stream = None
        self._running = False

    def _emit_state(self, state: str) -> None:
        if self._on_state is not None:
            self._on_state(state)

    def _audio_callback(self, indata, frames, time_info, status) -> None:  # pragma: no cover
        del frames, time_info, status
        mono = normalize_audio_chunk(
            indata.copy(),
            sample_rate=self.config.sample_rate,
            target_sr=self.config.sample_rate,
        )
        self._queue.put(mono)

    def start(self) -> None:
        try:
            import sounddevice as sd
        except ImportError as exc:
            raise RuntimeError(
                "sounddevice is required for live microphone capture. "
                "Install with: pip install sounddevice"
            ) from exc

        blocksize = max(
            1, int(self.config.sample_rate * self.config.mic_block_ms / 1000.0)
        )
        self._running = True
        self._emit_state("Idle")
        self._stream = sd.InputStream(
            samplerate=self.config.sample_rate,
            channels=1,
            dtype="float32",
            blocksize=blocksize,
            device=self.config.mic_device,
            callback=self._audio_callback,
        )
        self._stream.start()

    def stop(self) -> None:
        self._running = False
        if self._stream is not None:
            try:
                self._stream.stop()
                self._stream.close()
            finally:
                self._stream = None
        self._emit_state("Idle")

    def __enter__(self) -> "LiveMicStream":
        self.start()
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        del exc_type, exc, tb
        self.stop()

    def iter_utterances(
        self, max_utterances: Optional[int] = None
    ) -> Iterator[np.ndarray]:
        """Yield normalized 16 kHz mono float32 utterances on silence boundaries."""
        sr = self.config.sample_rate
        min_samples = int(sr * self.config.mic_min_utterance_ms / 1000.0)
        max_samples = int(sr * self.config.mic_max_utterance_s)
        flush_silence_s = self.config.mic_silence_flush_ms / 1000.0

        buffer: list[np.ndarray] = []
        buf_samples = 0
        in_speech = False
        last_voice_t = 0.0
        emitted = 0

        while self._running:
            if max_utterances is not None and emitted >= max_utterances:
                break
            try:
                block = self._queue.get(timeout=0.25)
            except queue.Empty:
                if in_speech and (time.monotonic() - last_voice_t) >= flush_silence_s:
                    utterance = np.concatenate(buffer) if buffer else np.zeros(0, dtype=np.float32)
                    buffer.clear()
                    buf_samples = 0
                    in_speech = False
                    if utterance.size >= min_samples:
                        emitted += 1
                        yield np.ascontiguousarray(utterance, dtype=np.float32)
                    else:
                        self._emit_state("Idle")
                continue

            rms = float(np.sqrt(np.mean(block * block))) if block.size else 0.0
            is_active = rms >= self.config.energy_rms_threshold

            if is_active:
                if not in_speech:
                    in_speech = True
                    self._emit_state("Listening")
                last_voice_t = time.monotonic()
                buffer.append(block)
                buf_samples += block.size
            elif in_speech:
                buffer.append(block)
                buf_samples += block.size
                timed_out = (time.monotonic() - last_voice_t) >= flush_silence_s
                too_long = buf_samples >= max_samples
                if timed_out or too_long:
                    utterance = np.concatenate(buffer)
                    buffer.clear()
                    buf_samples = 0
                    in_speech = False
                    if utterance.size >= min_samples:
                        emitted += 1
                        yield np.ascontiguousarray(utterance, dtype=np.float32)
                    else:
                        self._emit_state("Idle")
