# EchoAid Inter-Module JSON Contracts

This file is the **single source of truth** for the JSON payloads passed across EchoAid's offline pipeline (`1_audio_stt_engine/` → `2_llm_sop_rag/` → `3_dispatch_hud_tests/`).  
Database tables and ticket lifecycle states are defined in [`SCHEMA_AND_STATES.md`](SCHEMA_AND_STATES.md).

---

## 1. Module 1 → Module 2 (`Audio STT Engine` → `LLM Triage & SOP RAG`)

Produced by `1_audio_stt_engine/` (Silero VAD + `faster-whisper` multilingual `int8`) and consumed by `2_llm_sop_rag/`.

### Required Fields

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `call_id` | `string` | Yes | Unique call correlation ID (e.g., `"CALL-20261223-001"` or UUIDv4). |
| `transcript` | `string` | Yes | Full UTF-8 stitched transcript of detected speech for the call chunk. |
| `detected_language` | `string` | Yes | ISO-639-1 language code from `faster-whisper` (e.g., `"en"`, `"hi"`, `"ta"`). |
| `speech_segments` | `array<object>` | Yes | Time-stamped VAD/ASR segments (`start_ms`, `end_ms`, `text`, `confidence`). |
| `stage_latency_ms` | `number` | Yes | Total elapsed VAD + STT runtime in milliseconds (`>= 0`). |

### `speech_segments[]` Item Shape

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `start_ms` | `integer` | Yes | Segment start offset in milliseconds (`>= 0`). |
| `end_ms` | `integer` | Yes | Segment end offset in milliseconds (`>= start_ms`). |
| `text` | `string` | Yes | Transcribed text for this speech segment. |
| `confidence` | `number` | No | Average segment confidence normalized to `[0.0, 1.0]` (`null` if unavailable). |

### Example Payload (Module 1 → Module 2)

```json
{
  "call_id": "CALL-20261223-001",
  "transcript": "There is heavy smoke and fire on the second floor of Block B near the chemistry lab. Two students are trapped.",
  "detected_language": "en",
  "speech_segments": [
    {
      "start_ms": 180,
      "end_ms": 3420,
      "text": "There is heavy smoke and fire on the second floor of Block B near the chemistry lab.",
      "confidence": 0.94
    },
    {
      "start_ms": 3690,
      "end_ms": 5110,
      "text": "Two students are trapped.",
      "confidence": 0.91
    }
  ],
  "stage_latency_ms": 684.5
}
```

---

## 2. Module 2 → Module 3 (`LLM Triage & SOP RAG` → `FastAPI Backend & Dispatcher HUD`)

Produced by `2_llm_sop_rag/` (local Ollama structured extraction + ChromaDB SOP retrieval) and consumed by `3_dispatch_hud_tests/`.

> **Correlation note:** Keep `call_id` passed through as the request/wrapper key (or HTTP path param `POST /api/tickets/{call_id}/triage`) so Module 3 links the triage result to the exact `Audio_Transcripts` and `Incidents` row.

### Required Fields

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `hazard_type` | `string` | Yes | Normalized category: `"Fire"`, `"Medical"`, `"Flood"`, `"Gas Leak"`, `"Rescue"`, or `"Other"`. |
| `location` | `string \| null` | Yes | Extracted address, landmark, floor, or sector (`null` if caller did not state one). |
| `predicted_severity` | `string` | Yes | Strictly one of `"CRITICAL"`, `"HIGH"`, `"MEDIUM"`, `"LOW"`. |
| `confidence` | `number` | Yes | Extraction confidence score normalized to `[0.0, 1.0]`. |
| `sop_matches` | `array<object>` | Yes | Ranked Top-K matching SOP checklists from local ChromaDB (target Top-2). |
| `stage_latency_ms` | `number` | Yes | Total elapsed Ollama extraction + ChromaDB retrieval time in milliseconds (`>= 0`). |

### `sop_matches[]` Item Shape

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `sop_id` | `string` | Yes | Matches `SOP_Documents.sop_id` in SQLite (e.g., `"SOP-FIRE-01"`). |
| `title` | `string` | Yes | Human-readable SOP title shown on Dispatcher HUD. |
| `category` | `string` | Yes | SOP hazard category (e.g., `"Fire"`). |
| `score` | `number` | Yes | Vector similarity score normalized to `[0.0, 1.0]` (higher = better match). |
| `checklist_steps` | `array<string>` | Yes | Ordered verification steps rendered as checkboxes in Screen 3. |

### Example Payload (Module 2 → Module 3)

```json
{
  "hazard_type": "Fire",
  "location": "Block B, 2nd Floor, near Chemistry Lab",
  "predicted_severity": "CRITICAL",
  "confidence": 0.92,
  "sop_matches": [
    {
      "sop_id": "SOP-FIRE-01",
      "title": "Structural Fire & Chemical Lab Evacuation",
      "category": "Fire",
      "score": 0.89,
      "checklist_steps": [
        "Confirm caller safety and exact floor/room number.",
        "Ask whether chemicals or gas cylinders are near the fire.",
        "Dispatch fire engine and hazmat-capable unit.",
        "Instruct occupants to avoid elevators and seal doors from smoke."
      ]
    },
    {
      "sop_id": "SOP-RESCUE-02",
      "title": "Trapped Occupant Triage Protocol",
      "category": "Rescue",
      "score": 0.77,
      "checklist_steps": [
        "Record exact headcount and injuries of trapped persons.",
        "Keep caller on line and guide them to a window/ventilation source."
      ]
    }
  ],
  "stage_latency_ms": 942.8
}
```

---

## 3. Shared Guardrails & Fallback Rules

- **Latency budget:** Target `module1.stage_latency_ms + module2.stage_latency_ms < 2000 ms` on laptop CPU fallback (`int8`).
- **Severity Override:** Module 2 never mutates `final_severity`; only a Dispatcher can override severity via Module 3, which writes to `Audit_Logs`.
- **Empty/low-confidence handling:** If speech is silent/unintelligible or Ollama JSON parsing fails after 1 retry, emit `hazard_type: "Other"`, `location: null`, `predicted_severity: "HIGH"` (safe escalation default), `confidence: 0.0`, and `sop_matches: []` so the human dispatcher reviews immediately.
- **No extra renaming:** Do **not** rename `stage_latency_ms` to `stt_latency_ms` or `rag_latency_ms` inside inter-module JSON; map them into DB columns only inside Module 3 persistence.
- **Offline Admin SOP Upload:** `ingest_sop(file_path, category)` indexes `.txt`/`.pdf` locally into ChromaDB and persists matching metadata in `SOP_Documents`.
