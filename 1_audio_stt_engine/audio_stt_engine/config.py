"""Configuration for EchoAid Module 1 (Silero VAD + faster-whisper)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Optional


def _env_bool(name: str, default: bool = False) -> bool:
    val = os.getenv(name)
    if val is None:
        return default
    return val.strip().lower() in {"1", "true", "yes", "on"}


@dataclass
class AudioIntakeConfig:
    """Runtime settings tuned for offline CPU-friendly emergency triage."""

    # Whisper model settings (multilingual model supports en, hi, ta, etc.)
    model_size: str = "base"
    device: str = "cpu"
    compute_type: str = "int8"
    cpu_threads: int = 4
    num_workers: int = 1
    beam_size: int = 1
    best_of: int = 1
    temperature: float = 0.0
    language: Optional[str] = None  # None = auto-detect language
    task: str = "transcribe"
    condition_on_previous_text: bool = False
    local_files_only: bool = False
    model_cache_dir: Optional[str] = None

    # Audio & Silero VAD settings
    sample_rate: int = 16000
    vad_threshold: float = 0.45
    vad_neg_threshold: Optional[float] = None
    min_speech_ms: int = 200
    min_silence_ms: int = 280
    speech_pad_ms: int = 150
    max_speech_duration_s: float = 30.0
    enable_energy_fallback: bool = True
    energy_rms_threshold: float = 0.012
    disable_vad: bool = False

    # Live microphone streaming settings
    mic_block_ms: int = 100
    mic_silence_flush_ms: int = 750
    mic_max_utterance_s: float = 15.0
    mic_min_utterance_ms: int = 350
    mic_device: Optional[int | str] = None

    @classmethod
    def from_env(cls, **overrides: object) -> "AudioIntakeConfig":
        """Build configuration from environment variables plus explicit overrides."""
        kwargs: dict[str, object] = {
            "model_size": os.getenv("ECHOAID_WHISPER_MODEL", "base"),
            "device": os.getenv("ECHOAID_WHISPER_DEVICE", "cpu"),
            "compute_type": os.getenv("ECHOAID_WHISPER_COMPUTE_TYPE", "int8"),
            "local_files_only": _env_bool("ECHOAID_OFFLINE_ONLY", False),
            "model_cache_dir": os.getenv("ECHOAID_MODEL_CACHE_DIR") or None,
        }
        cpu_env = os.getenv("ECHOAID_CPU_THREADS")
        if cpu_env and cpu_env.isdigit():
            kwargs["cpu_threads"] = max(1, int(cpu_env))
        lang_env = os.getenv("ECHOAID_DEFAULT_LANGUAGE")
        if lang_env:
            kwargs["language"] = lang_env.strip().lower()
        kwargs.update(overrides)
        return cls(**kwargs)
