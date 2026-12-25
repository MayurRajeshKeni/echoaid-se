# Module 1: Bilingual Audio Intake & Offline STT (`1_audio_stt_engine/`)

- **Owner:** Mayur R Keni (`mayur-audio-stt`)
- **Stack:** Silero VAD (bundled ONNX via `onnxruntime`, **zero PyTorch required**) + `faster-whisper` (`base` multilingual, `int8` CPU fallback) + `soundfile` + `sounddevice`
- **Output Contract:** Strict [`../CONTRACTS.md`](../CONTRACTS.md) Section 1 JSON (`call_id`, `transcript`, `detected_language`, `speech_segments`, `stage_latency_ms`)

## Architecture

```text
1_audio_stt_engine/
├── audio_stt_engine/
│   ├── config.py        # AudioIntakeConfig + ECHOAID_* env overrides
│   ├── contracts.py     # SpeechSegment, Module1Payload, strict validator
│   ├── audio_loader.py  # WAV/FLAC/OGG loader, mono downmix, 16 kHz resampler
│   ├── vad.py           # SileroVADFilter (silero-onnx + RMS energy fallback)
│   ├── transcriber.py   # Lazy-loading WhisperTranscriber (int8 CPU, offline-ready)
│   ├── mic_stream.py    # LiveMicStream with silence flush & Voice Ring states
│   └── pipeline.py      # AudioIntakePipeline + StageTelemetry breakdown
├── cli.py               # Single WAV, batch benchmark, and live mic CLI
├── samples/             # 16 kHz mono emergency test WAV clips (EN + silence)
└── tests/               # 28 pytest tests (contracts, loader, VAD, mic, pipeline, real E2E)
```

## Quick Start

Install dependencies (no PyTorch needed for Module 1):
```bash
pip install faster-whisper soundfile sounddevice numpy pytest
```

First run caches `faster-whisper` `base` (~145 MB) locally; after that, pass `--offline` (or set `ECHOAID_OFFLINE_ONLY=1`) for strict zero-network operation:

```bash
# Single WAV -> strict CONTRACTS.md JSON
python 1_audio_stt_engine/cli.py --wav 1_audio_stt_engine/samples/sample_01_fire_chem_lab_en.wav --offline --warmup --show-telemetry --pretty

# Batch benchmark all sample WAVs
python 1_audio_stt_engine/cli.py --batch-dir 1_audio_stt_engine/samples --offline --cpu-threads 8 --pretty

# Live microphone streaming mode
python 1_audio_stt_engine/cli.py --mic --offline --max-utterances 3 --out-dir outputs
```

## Python Integration (For Module 2 / Module 3)

```python
import sys
sys.path.insert(0, "1_audio_stt_engine")

from audio_stt_engine import AudioIntakeConfig, AudioIntakePipeline

cfg = AudioIntakeConfig(model_size="base", compute_type="int8", local_files_only=True)
pipeline = AudioIntakePipeline(config=cfg, on_state_change=print)  # Idle / Listening / Transcribing
pipeline.warmup()

payload = pipeline.process_wav("1_audio_stt_engine/samples/sample_01_fire_chem_lab_en.wav")
telemetry = pipeline.get_last_telemetry()  # capture_ms, vad_ms, asr_ms, total_ms, realtime_factor
```

## Verified Offline Benchmark (Laptop CPU, `base` `int8`, `cpu_threads=8`)

| Sample File | Audio Len | `capture_ms` | `vad_ms` | `asr_ms` | `stage_latency_ms` | RTF | `< 2s` Budget |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | :---: |
| `sample_01_fire_chem_lab_en.wav` | `7.51 s` | `1.92` | `67.05` | `883.52` | **`952.53`** | `0.13×` | PASS |
| `sample_02_gas_leak_hostel_en.wav` | `6.22 s` | `1.47` | `9.87` | `879.98` | **`891.38`** | `0.14×` | PASS |
| `sample_03_medical_gate_en.wav` | `7.59 s` | `1.73` | `11.91` | `881.82` | **`895.51`** | `0.12×` | PASS |
| `sample_04_silence_noise.wav` | `3.00 s` | `1.12` | `5.03` | `0.01` | **`6.21`** | `0.002×` | PASS |

- **Model warmup (cached offline):** `~1.52 s`
- **Known real-world ASR note:** On `sample_02_gas_leak_hostel_en.wav`, the US SAPI voice phrasing `"Hostel C"` transcribes as `"hostile sea"` — a useful real-world homophone example for Exp 9 WER notes and why human-in-the-loop review stays enabled.
- **Note on Hindi/regional speech:** `faster-whisper` `base` is multilingual and auto-detects `hi`, `ta`, etc.; pass `--language hi` if you want to pin a regional language during noisy calls.

## Running Tests

```bash
python -m pytest 1_audio_stt_engine/tests -v
```
