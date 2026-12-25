# EchoAid 6-Table SQLite Schema & Ticket State Sync

Reference specification to keep **Siddharth's Modelio ERD (Exp 3) & State Machine (Exp 5)** synced with **Aadesh's SQLite database & FastAPI enums (`3_dispatch_hud_tests/`)**.

> **Important mismatch caught in the proposal doc:**
> - **Exp 3 & Section 8** specify **6 tables** (`Dispatchers`, `Incidents`, `Audio_Transcripts`, `SOP_Documents`, `Dispatch_Tickets`, `Audit_Logs`).
> - **Section 7 (Aadesh's prompt)** listed only 5 tables and omitted `Dispatchers`.
> - **Locked decision:** Keep **all 6 tables** below in both Modelio and SQLite so FK references (`uploaded_by`, `dispatcher_id`) stay valid in 3NF.

---

## 1. Confirmed 6-Table 3NF SQLite Schema

### 1.1 `Dispatchers`
Stores operator and admin identities for HITL actions and SOP uploads.

| Column | SQLite Type | Constraints | Notes |
| --- | --- | --- | --- |
| `dispatcher_id` | `TEXT` | `PRIMARY KEY` | e.g., `"DSP-001"` |
| `full_name` | `TEXT` | `NOT NULL` | Display name in HUD header |
| `badge_code` | `TEXT` | `NOT NULL UNIQUE` | Login/operator identifier |
| `role` | `TEXT` | `NOT NULL CHECK(role IN ('DISPATCHER','ADMIN'))` | Gates Admin SOP Upload modal |
| `is_active` | `INTEGER` | `NOT NULL DEFAULT 1` | `1` = active, `0` = disabled |
| `created_at` | `TEXT` | `NOT NULL` | ISO-8601 local timestamp (IST, +05:30) |

### 1.2 `Incidents`
Core structured emergency record derived from Module 2 output + human override.

| Column | SQLite Type | Constraints | Notes |
| --- | --- | --- | --- |
| `incident_id` | `TEXT` | `PRIMARY KEY` | e.g., `"INC-001"` |
| `call_id` | `TEXT` | `NOT NULL UNIQUE` | Matches Module 1 `call_id` |
| `hazard_type` | `TEXT` | `NOT NULL CHECK(hazard_type IN ('Fire','Medical','Flood','Gas Leak','Rescue','Other'))` | From Module 2 |
| `location` | `TEXT` | `NULL` | Extracted landmark/address |
| `summary` | `TEXT` | `NULL` | Short incident summary |
| `predicted_severity` | `TEXT` | `NOT NULL CHECK(predicted_severity IN ('CRITICAL','HIGH','MEDIUM','LOW'))` | Immutable AI prediction |
| `final_severity` | `TEXT` | `NOT NULL CHECK(final_severity IN ('CRITICAL','HIGH','MEDIUM','LOW'))` | Starts = `predicted_severity`; updated on override |
| `confidence` | `REAL` | `NOT NULL CHECK(confidence >= 0.0 AND confidence <= 1.0)` | From Module 2 |
| `triage_latency_ms` | `REAL` | `NOT NULL DEFAULT 0.0` | Mapped from Module 2 `stage_latency_ms` |
| `created_at` | `TEXT` | `NOT NULL` | ISO-8601 local timestamp (IST, +05:30) |

### 1.3 `Audio_Transcripts`
Stores raw offline speech-to-text output from Module 1 (1..* per Incident supported for follow-up chunks).

| Column | SQLite Type | Constraints | Notes |
| --- | --- | --- | --- |
| `transcript_id` | `TEXT` | `PRIMARY KEY` | e.g., `"TRN-001"` |
| `incident_id` | `TEXT` | `NOT NULL REFERENCES Incidents(incident_id)` | FK |
| `detected_language` | `TEXT` | `NOT NULL` | ISO-639-1 (`en`, `hi`, `ta`, etc.) |
| `transcript_text` | `TEXT` | `NOT NULL` | From Module 1 `transcript` |
| `speech_segments_json` | `TEXT` | `NOT NULL` | JSON array from Module 1 `speech_segments` |
| `stt_latency_ms` | `REAL` | `NOT NULL` | Mapped from Module 1 `stage_latency_ms` |
| `audio_source` | `TEXT` | `NOT NULL DEFAULT 'wav'` | `'mic'` or `'wav'` |
| `captured_at` | `TEXT` | `NOT NULL` | ISO-8601 local timestamp (IST, +05:30) |

### 1.4 `SOP_Documents`
Metadata catalog for emergency SOPs indexed in local ChromaDB.

| Column | SQLite Type | Constraints | Notes |
| --- | --- | --- | --- |
| `sop_id` | `TEXT` | `PRIMARY KEY` | e.g., `"SOP-FIRE-01"` |
| `title` | `TEXT` | `NOT NULL` | Displayed on HUD Screen 3 |
| `category` | `TEXT` | `NOT NULL` | e.g., `'Fire'`, `'Medical'`, `'Flood'`, `'Gas Leak'` |
| `version` | `TEXT` | `NOT NULL DEFAULT '1.0'` | SOP revision tag |
| `source_file` | `TEXT` | `NOT NULL` | Local filename (`.txt`/`.pdf`) |
| `checklist_steps_json` | `TEXT` | `NOT NULL` | JSON array of step strings |
| `uploaded_by` | `TEXT` | `NULL REFERENCES Dispatchers(dispatcher_id)` | Null for seeded baseline SOPs |
| `indexed_in_chroma` | `INTEGER` | `NOT NULL DEFAULT 1` | `1` = ready for RAG |
| `created_at` | `TEXT` | `NOT NULL` | ISO-8601 local timestamp (IST, +05:30) |

### 1.5 `Dispatch_Tickets`
Operational ticket entity driving the Dispatcher HUD queue and Exp 5 state machine.

| Column | SQLite Type | Constraints | Notes |
| --- | --- | --- | --- |
| `ticket_id` | `TEXT` | `PRIMARY KEY` | e.g., `"TKT-001"` |
| `incident_id` | `TEXT` | `NOT NULL UNIQUE REFERENCES Incidents(incident_id)` | 1:1 with Incident |
| `dispatcher_id` | `TEXT` | `NULL REFERENCES Dispatchers(dispatcher_id)` | Assigned/confirming operator |
| `primary_sop_id` | `TEXT` | `NULL REFERENCES SOP_Documents(sop_id)` | Top matched SOP FK |
| `sop_matches_json` | `TEXT` | `NOT NULL DEFAULT '[]'` | Snapshot of Module 2 `sop_matches` |
| `ticket_state` | `TEXT` | `NOT NULL CHECK(ticket_state IN ('Listening','Transcribing','Extracting_Entities','SOP_Matched','Pending_Approval','Dispatched','Resolved'))` | Exact Exp 5 state enum |
| `sop_verified` | `INTEGER` | `NOT NULL DEFAULT 0` | Guard for `Confirm & Dispatch` |
| `total_latency_ms` | `REAL` | `NOT NULL DEFAULT 0.0` | End-to-end Module 1 + 2 latency |
| `cad_exported_at` | `TEXT` | `NULL` | Timestamp of CAD JSON export |
| `created_at` | `TEXT` | `NOT NULL` | ISO-8601 local timestamp (IST, +05:30) |
| `updated_at` | `TEXT` | `NOT NULL` | ISO-8601 local timestamp (IST, +05:30) |

### 1.6 `Audit_Logs`
Immutable compliance trail for overrides, SOP verification, dispatches, exports, and Admin uploads.

| Column | SQLite Type | Constraints | Notes |
| --- | --- | --- | --- |
| `audit_id` | `TEXT` | `PRIMARY KEY` | UUID or sequential ID |
| `ticket_id` | `TEXT` | `NULL REFERENCES Dispatch_Tickets(ticket_id)` | Nullable for Admin SOP upload events |
| `dispatcher_id` | `TEXT` | `NULL REFERENCES Dispatchers(dispatcher_id)` | Acting operator/admin |
| `action` | `TEXT` | `NOT NULL` | e.g., `SEVERITY_OVERRIDE`, `SOP_VERIFIED`, `TICKET_DISPATCHED`, `CAD_EXPORTED`, `SOP_UPLOADED` |
| `previous_value` | `TEXT` | `NULL` | e.g., `'HIGH'` or `'Pending_Approval'` |
| `new_value` | `TEXT` | `NULL` | e.g., `'CRITICAL'` or `'Dispatched'` |
| `reason` | `TEXT` | `NULL` | Mandatory for `SEVERITY_OVERRIDE` |
| `created_at` | `TEXT` | `NOT NULL` | ISO-8601 local timestamp (IST, +05:30) |

---

## 2. Confirmed Ticket State Names (Exact Casing)

Use these **exact 7 string values** everywhere (Modelio Exp 5 State Machine, SQLite `CHECK`, FastAPI `Literal`/`Enum`, Pytest assertions, and HUD badges):

1. `Listening`
2. `Transcribing`
3. `Extracting_Entities`
4. `SOP_Matched`
5. `Pending_Approval`
6. `Dispatched`
7. `Resolved`

### Allowed State Transitions & Guards

| From State | Event / Trigger | Guard | Action | To State |
| --- | --- | --- | --- | --- |
| *(Initial)* | `callDetected` | `vadActive` | `openCallSession()` | `Listening` |
| `Listening` | `speechEnded` | `audioChunkReady` | `runWhisperSTT()` | `Transcribing` |
| `Transcribing` | `transcriptReady` | `nonEmptyText` | `sendToOllama()` | `Extracting_Entities` |
| `Extracting_Entities` | `entitiesExtracted` | `validJSON` | `queryChromaDB()` | `SOP_Matched` |
| `SOP_Matched` | `ticketQueued` | `topKReturned` | `enqueueOnHUD()` | `Pending_Approval` |
| `Pending_Approval` | `overrideSeverity` | `reasonProvided` | `updateFinalSeverity(); logAudit()` | `Pending_Approval` *(self-loop)* |
| `Pending_Approval` | `dispatcherConfirm` | `[sopVerified == true]` | `logAudit(); exportCAD()` | `Dispatched` |
| `Dispatched` | `unitClosed` | `incidentComplete` | `closeTicket(); logAudit()` | `Resolved` |

*(Fallback path: if extraction/RAG fails or returns empty, transition directly to `Pending_Approval` with `hazard_type='Other'`, `predicted_severity='HIGH'`, `confidence=0.0`, and `sop_matches=[]` so a human always reviews the call.)*

---

## 3. Quick Sync Message Template for Siddharth (and Aadesh)

> Hey Siddharth, quick sync to keep Modelio (Exps 3 & 5), our SQLite schema, and FastAPI states identical before coding:
>
> 1. **6 Tables (3NF):** `Dispatchers`, `Incidents`, `Audio_Transcripts`, `SOP_Documents`, `Dispatch_Tickets`, `Audit_Logs` (heads-up: the proposal's Aadesh prompt skipped `Dispatchers`, so let's explicitly keep all 6!).
> 2. **7 Ticket States (exact casing):** `Listening` → `Transcribing` → `Extracting_Entities` → `SOP_Matched` → `Pending_Approval` (self-loop: `overrideSeverity / logAudit()`) → `Dispatched` (guard: `[sopVerified]`) → `Resolved`.
> 3. **Inter-module JSON:** Committed in `CONTRACTS.md` on the repo (`call_id`, `transcript`, `detected_language`, `speech_segments`, `stage_latency_ms` for Mod 1→2; `hazard_type`, `location`, `predicted_severity`, `confidence`, `sop_matches`, `stage_latency_ms` for Mod 2→3).
>
> Can you reply with a quick 👍 if this matches your Modelio ERD & State Machine, or flag any column/state you want tweaked?
