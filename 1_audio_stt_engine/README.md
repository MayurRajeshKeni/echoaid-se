# Module 1: Bilingual Audio Intake (`1_audio_stt_engine/`)

- **Owner:** Mayur R Keni (`mayur-audio-stt`)
- **Stack:** Silero VAD + `faster-whisper` (multilingual, `int8` CPU fallback)
- **Output contract:** See root [`../CONTRACTS.md`](../CONTRACTS.md) Section 1 (`call_id`, `transcript`, `detected_language`, `speech_segments`, `stage_latency_ms`).
