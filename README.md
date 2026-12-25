# EchoAid — Offline Local Real-Time Emergency Triage Assistant

Offline, real-time voice intelligence prototype for emergency dispatchers and field command posts (VIT `BCSE301L` / `BCSE301P` Software Engineering Lab).

## Team & Branch Map

| Member | Branch | Module Folder | Lab Experiments |
| --- | --- | --- | --- |
| Mayur R Keni | `mayur-audio-stt` | `1_audio_stt_engine/` | Exps 1, 4, 10 (Process Model, DFDs, UI Wireframes) |
| Siddharth | `siddharth-llm-rag` | `2_llm_sop_rag/` | Exps 3, 5, 6, 7 (ERD/Dict, State, Use Case/Class, Interaction) |
| Aadesh | `aadesh-hud-tests` | `3_dispatch_hud_tests/` | Exps 2, 8, 9 (WBS/COCOMO, Deployment, Pytest/Locust) |

- Default integration branch: `main`
- Merge via pull requests once module outputs conform to [`CONTRACTS.md`](CONTRACTS.md) and [`SCHEMA_AND_STATES.md`](SCHEMA_AND_STATES.md).

## Key Alignment Documents

- [`CONTRACTS.md`](CONTRACTS.md) — Exact JSON payloads passed between Module 1 → Module 2 and Module 2 → Module 3.
- [`SCHEMA_AND_STATES.md`](SCHEMA_AND_STATES.md) — Confirmed 6-table 3NF SQLite schema, 7 ticket state names, and transition guards.
- [`docs/wireframes/enhanced/`](docs/wireframes/enhanced/) — Final monochrome 4-screen Dispatcher HUD wireframes, Voice Ring reference, and `SKETCH_BLUEPRINT.md` (Exp 10 handoff for Aadesh).
- [`docs/wbs/`](docs/wbs/) — Zoomed Process WBS branch `1.1 Planning and Risk Management` PNG.

## Module Quick Summary

1. **`1_audio_stt_engine/`** — Silero VAD (ONNX) + `faster-whisper` (multilingual, `int8` CPU) outputting strict Module 1 → Module 2 JSON *(implemented & verified — 28/28 pytest tests passing, `< 1s` per clip).*
2. **`2_llm_sop_rag/`** — Local Ollama entity extraction + ChromaDB Top-K SOP retrieval + `ingest_sop(file_path, category)` offline upload helper.
3. **`3_dispatch_hud_tests/`** — FastAPI + SQLite backend, HITL Dispatcher HUD (with Severity Override, interactive SOP checklist, Admin SOP Upload modal, and CAD JSON export), Pytest suite, and Locust load tests.
