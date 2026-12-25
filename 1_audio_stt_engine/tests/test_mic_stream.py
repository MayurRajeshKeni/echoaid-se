"""Deterministic unit tests for LiveMicStream utterance flushing and state callbacks."""

import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from audio_stt_engine import AudioIntakeConfig, LiveMicStream


def test_mic_stream_flushes_utterance_and_emits_states():
    states: list[str] = []
    cfg = AudioIntakeConfig(
        sample_rate=16000,
        mic_block_ms=100,
        mic_silence_flush_ms=150,
        mic_min_utterance_ms=200,
        energy_rms_threshold=0.02,
    )
    mic = LiveMicStream(config=cfg, on_state_change=states.append)
    mic._running = True  # simulate started stream without hardware mic

    sr = 16000
    t = np.linspace(0, 0.1, sr // 10, endpoint=False)
    silence = np.zeros(sr // 10, dtype=np.float32)
    speech = (0.3 * np.sin(2 * np.pi * 440 * t)).astype(np.float32)

    # Push: silence -> 300 ms speech -> silence (wait > flush timeout)
    mic._queue.put(silence)
    for _ in range(3):
        mic._queue.put(speech)
    mic._queue.put(silence)

    # Patch monotonic check by pushing silence after a brief sleep inside test
    # Queue already triggers timeout once consumer hits queue.Empty after 0.25s!
    utterances = list(mic.iter_utterances(max_utterances=1))

    assert len(utterances) == 1
    assert utterances[0].dtype == np.float32
    assert utterances[0].size >= int(sr * 0.2)
    assert states[0] == "Listening"


def test_mic_stream_discards_short_noise_spike():
    states: list[str] = []
    cfg = AudioIntakeConfig(
        sample_rate=16000,
        mic_block_ms=100,
        mic_silence_flush_ms=100,
        mic_min_utterance_ms=500,  # require >= 500 ms
        energy_rms_threshold=0.02,
    )
    mic = LiveMicStream(config=cfg, on_state_change=states.append)
    mic._running = True

    sr = 16000
    t = np.linspace(0, 0.1, sr // 10, endpoint=False)
    short_click = (0.3 * np.sin(2 * np.pi * 440 * t)).astype(np.float32)
    silence = np.zeros(sr // 10, dtype=np.float32)

    mic._queue.put(short_click)  # only 100 ms (< 500 ms min)
    mic._queue.put(silence)

    # Stop loop cleanly after short timeout using a background thread
    import threading

    def _stop_soon():
        time.sleep(0.55)
        mic._running = False

    threading.Thread(target=_stop_soon, daemon=True).start()
    utterances = list(mic.iter_utterances(max_utterances=1))
    assert utterances == []
    assert "Listening" in states and "Idle" in states
