"""Audio loading, mono downmixing, 16 kHz resampling, and WAV writing utilities."""

from __future__ import annotations

import wave
from pathlib import Path
from typing import Tuple

import numpy as np

try:
    import soundfile as sf  # type: ignore
except ImportError:  # pragma: no cover - fallback uses stdlib wave
    sf = None


def resample_linear(
    samples: np.ndarray, src_sr: int, target_sr: int
) -> np.ndarray:
    """Fast dependency-free linear resampling to target_sr (float32 mono)."""
    if src_sr <= 0 or target_sr <= 0:
        raise ValueError(f"Sample rates must be > 0, got {src_sr} -> {target_sr}.")
    arr = np.asarray(samples, dtype=np.float32)
    if arr.size == 0 or src_sr == target_sr:
        return np.ascontiguousarray(arr, dtype=np.float32)
    new_len = max(1, int(round(arr.size * (float(target_sr) / float(src_sr)))))
    old_idx = np.linspace(0.0, 1.0, num=arr.size, endpoint=False)
    new_idx = np.linspace(0.0, 1.0, num=new_len, endpoint=False)
    out = np.interp(new_idx, old_idx, arr).astype(np.float32)
    return np.ascontiguousarray(out, dtype=np.float32)


def normalize_audio_chunk(
    samples: np.ndarray,
    sample_rate: int,
    target_sr: int = 16000,
) -> np.ndarray:
    """Convert any PCM/float waveform array into mono 16 kHz float32 in [-1, 1]."""
    arr = np.asarray(samples)
    if arr.size == 0:
        return np.zeros(0, dtype=np.float32)

    # Convert integer PCM to float32 [-1, 1]
    if np.issubdtype(arr.dtype, np.integer):
        if arr.dtype == np.uint8:
            arr = (arr.astype(np.float32) - 128.0) / 128.0
        else:
            max_abs = float(max(abs(np.iinfo(arr.dtype).min), np.iinfo(arr.dtype).max))
            arr = arr.astype(np.float32) / max_abs
    else:
        arr = arr.astype(np.float32)

    # Downmix multi-channel audio (frames, channels) -> mono
    if arr.ndim == 2:
        arr = np.mean(arr, axis=1, dtype=np.float32)
    elif arr.ndim > 2:
        raise ValueError(f"Expected 1D or 2D audio array, got shape {arr.shape}.")

    # Sanitize NaN/Inf and clip safely
    arr = np.nan_to_num(arr, nan=0.0, posinf=1.0, neginf=-1.0)
    arr = np.clip(arr, -1.0, 1.0)

    if sample_rate != target_sr:
        arr = resample_linear(arr, sample_rate, target_sr)
    return np.ascontiguousarray(arr, dtype=np.float32)


def _read_wav_stdlib(path: Path) -> Tuple[np.ndarray, int]:
    """Fallback PCM WAV reader using Python's stdlib wave module."""
    with wave.open(str(path), "rb") as wf:
        sr = wf.getframerate()
        n_channels = wf.getnchannels()
        sampwidth = wf.getsampwidth()
        raw = wf.readframes(wf.getnframes())
    if sampwidth == 1:
        data = np.frombuffer(raw, dtype=np.uint8)
    elif sampwidth == 2:
        data = np.frombuffer(raw, dtype=np.int16)
    elif sampwidth == 4:
        data = np.frombuffer(raw, dtype=np.int32)
    else:
        raise ValueError(f"Unsupported PCM sample width: {sampwidth} bytes.")
    if n_channels > 1:
        data = data.reshape(-1, n_channels)
    return data, sr


def load_wav_audio(
    wav_path: str | Path,
    target_sr: int = 16000,
) -> Tuple[np.ndarray, int]:
    """Load an audio file (.wav/.flac/.ogg via soundfile, PCM .wav via stdlib).

    Returns:
        (audio_mono_float32, target_sr)
    """
    path = Path(wav_path)
    if not path.exists():
        raise FileNotFoundError(f"Audio file not found: {path}")
    if not path.is_file():
        raise ValueError(f"Audio path is not a file: {path}")
    if path.stat().st_size == 0:
        raise ValueError(f"Audio file is empty (0 bytes): {path}")

    if sf is not None:
        try:
            data, sr = sf.read(str(path), dtype="float32", always_2d=False)
        except Exception as exc:
            # Try stdlib fallback strictly for .wav
            if path.suffix.lower() == ".wav":
                try:
                    data, sr = _read_wav_stdlib(path)
                except Exception as inner_exc:
                    raise ValueError(
                        f"Failed to read audio file '{path}': {exc}"
                    ) from inner_exc
            else:
                raise ValueError(f"Failed to read audio file '{path}': {exc}") from exc
    else:
        data, sr = _read_wav_stdlib(path)

    mono = normalize_audio_chunk(data, sample_rate=int(sr), target_sr=target_sr)
    return mono, target_sr


def write_wav_16k(
    out_path: str | Path,
    samples: np.ndarray,
    sample_rate: int = 16000,
) -> Path:
    """Write a mono float32 or int16 array to a PCM_16 WAV file."""
    path = Path(out_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    mono = normalize_audio_chunk(samples, sample_rate=sample_rate, target_sr=sample_rate)
    pcm16 = (np.clip(mono, -1.0, 1.0) * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm16.tobytes())
    return path
