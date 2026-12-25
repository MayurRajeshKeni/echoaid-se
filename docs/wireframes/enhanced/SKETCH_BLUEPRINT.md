# EchoAid Dispatcher HUD — Hand-Drawing Sketch Blueprint (`Exp 10`)

Practical ruler-and-pen blueprint to copy the enhanced monochrome wireframes cleanly onto **A4 landscape graph/plain paper** for the `BCSE301P` Exercise 10 lab record.

> **Authoritative Sources:**
> - JSON fields: [`../../../CONTRACTS.md`](../../../CONTRACTS.md)
> - 6 SQLite tables & 7 exact ticket states: [`../../../SCHEMA_AND_STATES.md`](../../../SCHEMA_AND_STATES.md)
> - Reference PNGs: [`00_overview_enhanced.png`](00_overview_enhanced.png) through [`04_admin_sop_upload_modal_enhanced.png`](04_admin_sop_upload_modal_enhanced.png) + [`05_voice_ring_states_reference.png`](05_voice_ring_states_reference.png)
> - Stitch MCP companion HTML/PNG concepts: [`stitch/`](stitch/)

---

## 1. Universal Paper Grid & Line-Weight Rules

- **Outer Aspect Ratio:** **16:9 landscape** (`1600 × 900 px` digital reference).
  - Recommended A4 landscape draw box: **24.0 cm × 13.5 cm** (1 cm = ~67 px) or **16.0 cm × 9.0 cm** (1 cm = 100 px) if stacking 2 screens per page.
- **Outer Shell Split (all 4 screens share identical chrome):**
  - **Left Navigation Rail:** **11% width** (`2.6 cm` on 24 cm frame) — Brand square `[EA]`, nav items `[01] Live Intake`, `[02] Ticket Review`, `[03] SOP Checklist`, dashed `+ Admin SOP Upload` (`ROLE GATE: ADMIN`), compact `7 TICKET STATES` legend, bottom operator badge (`MK | M. Keni | DSP-001 | ADMIN / DISP`).
  - **Main Content Area:** **89% width** (`21.4 cm` on 24 cm frame) subdivided vertically into:
    - **Top Header Bar:** **7% height** (`0.95 cm`) — Screen title + subtitle on left; `SCREEN 0X / 04` hollow pill + `■ OFFLINE LOCAL MODE` solid black pill on right.
    - **Main Body Workspace:** **89% height** (`12.0 cm`) — 12-column inner grid with ~0.2 cm gutters.
    - **Bottom Local Stack Status Strip:** **4% height** (`0.55 cm`) — Lists `Silero VAD | faster-whisper (int8 CPU) | Ollama (llama3.2) | ChromaDB (10 SOPs) | SQLite (6 tables: Dispatchers, Incidents, Audio_Transcripts, SOP_Documents, Dispatch_Tickets, Audit_Logs)`.
- **Line Weights (use 2 pens: 0.3 mm fineliner + 0.7 mm bold marker):**
  - `Thin solid (0.3 mm)`: standard cards, text inputs, table grid, quiet state pills.
  - `Bold solid (0.7 mm)`: outer frame, active/selected ticket (`TKT-001`), HITL Override panel, Modal border, `[EA]` rail divider.
  - `Dashed line`: dropzone, inactive zero-count state filter tabs, Admin trigger button, read-only transcript snippet, toast preview, Voice Ring `Transcribing` outer ring.
  - `Diagonal 45° hatching`: `[sopVerified == false]` guard banner, locked/disabled dispatch button, VAD Gate track bar, ChromaDB indexing progress bar.
  - `Solid black fill + white text`: active nav tab, `OFFLINE LOCAL MODE`, active ticket state pill, `CRITICAL` badge, primary action buttons.

---

## 2. Dedicated Voice Ring Sketching Guide (Compass / Coin + Ruler)

Reference image: [`05_voice_ring_states_reference.png`](05_voice_ring_states_reference.png)

Draw the **inner mic icon** at the center first (vertical rounded capsule + `U` cradle + stem + flat base), then draw concentric rings relative to **outer radius `R`** (recommended **`R = 1.2 cm`** on a 24 cm wide Screen 01):

| Proportion | Radius (if `R = 1.2 cm`) | Line Style |
| --- | --- | --- |
| Inner mic circle (`0.45R`) | `0.54 cm` | Solid bold (`0.7 mm`) circle in **all 3 states** |
| Mid ring (`0.72R`) | `0.86 cm` | Varies by state (see table below) |
| Outer reactive ring (`1.00R`) | `1.20 cm` | Varies by state (see table below) |

| State | Inner Mic Circle (`0.45R`) | Mid Ring (`0.72R`) | Outer Ring (`1.00R`) | Tick Pattern | Exact Meaning |
| --- | --- | --- | --- | --- | --- |
| **Idle** *(VAD standby)* | Solid bold | Solid thin (`0.3 mm` gray/light) | **None** (leave blank) | **None** | Audio-engine standby **before** ticket state `1. Listening` |
| **Listening** | Solid bold | Solid thin (`0.3 mm`) | **2 dashed arcs** (`110°` dashed spans, left/right, `12°` dash / `8°` gap) | **24 short radial ticks** every `15°` outside `0.72R` (longer ticks at `0°/90°/180°/270°`) | Active speech detected (`Ticket: Listening`) |
| **Transcribing** | Solid bold | **Bold partial arc (~68%)** clockwise from 12 o'clock + thin faint remainder | **Full dashed ring** (`12°` dash / `8°` gap) | Short progress ticks along the bold `68%` arc | `faster-whisper` decoding (`Ticket: Transcribing`) |

---

## 3. Box-by-Box Drawing Order & Grid Splits (Screens 01–04)

### Screen 01 — Live Intake & Priority Queue
- **Inner Split:** Top **KPI strip (`10%` h)** → Below it: **Left `7/12` (`58%` w)** | **Right `5/12` (`42%` w)**.
- **Draw Order:**
  1. Outer 16:9 frame + left rail (`11%`) + header (`7%`) + bottom local-stack bar (`4%`).
  2. **4 equal KPI boxes** across top (`25%` each):
     - `ACTIVE QUEUE` → `04` (`Sorted: CRITICAL → LOW`)
     - `PENDING APPROVAL` → `01` (`HITL review required (TKT-001)`)
     - `AVG E2E LATENCY` → `1,520 ms` (`Avg of TKT-001 & 002 (< 2000)`) + **SLA ring gauge** (`76%` filled arc)
     - `OFFLINE LOCAL NODE` → `OFFLINE LOCAL` (`100% on-device • SQLite 6 tbls`) + solid `LOCAL` pill
  3. **Left top (`~41%` body h) — Audio Intake Card:**
     - Header bar: `AUDIO INTAKE | call_id: CALL-004 (TKT-004) | dur: 00:05 | detected_language: hi` + pill `Listening`.
     - Sub-split: left `30%` = **Voice Ring** (mini-pills: `Idle`, `Listening` active solid, dashed `Transcribing`); right `70%` = buttons `● Stop / Mic` (solid), `Load .WAV Clip`, pill `lang: en / hi`, **Silero VAD Waveform** (vertical bars + playhead triangle at `00:03.42`), **2 `SPEECH_SEGMENTS` horizontal tracks** (`Caller` = solid blocks; `VAD Gate` = hatched blocks) with timestamps `00:00 | 00:03.42 | 00:05`.
  4. **Left middle (`~43%` body h) — Live Transcript Stream:**
     - Stacked bilingual cards with timestamps: `[00:00 – 00:03]` (`conf: 0.94 | lang: hi`, romanized Hindi, bold active border) and `[00:03 – 00:05]` (`conf: 0.91 | lang: en`).
     - Footer note: `emits Mod 1 JSON (call_id, transcript, detected_language, speech_segments, stage_latency_ms)`.
  5. **Left bottom (`~14%` body h) — `stage_latency_ms` Breakdown Bar (`CALL-004`):**
     - Single horizontal bar segmented: **■ Capture (`94 ms`)** | **▤ Silero VAD (`68 ms`)** | **□ faster-whisper ASR (`380.0 ms`)** + `542.0 / 2000 ms`.
  6. **Right full height (`5/12`) — Priority Incident Queue (`Dispatch_Tickets`):**
     - Header + `SORT: SEV ↓`.
     - 2-row **tabbed state-filter bar** with inline counts for **all 7 states** (sums to 4): Row 1 `All (4)` (solid), `Pending_Approval (1)`, `SOP_Matched (1)`, `Listening (1)`; Row 2 (dashed) `Transcribing (0)`, `Extracting_Entities (0)`, `Dispatched (1)`, `Resolved (0)`.
     - 4 stacked ticket cards (`TKT-001` CRITICAL `Pending_Approval` bold `3px` selected for Screen 02, `TKT-002` HIGH `SOP_Matched`, `TKT-003` MEDIUM `Dispatched`, `TKT-004` LOW `Listening` synced to Audio Intake!) + thin scrollbar strip on right.
     - Bottom solid primary button: `Open Selected Ticket (TKT-001) → Screen 02: Ticket Review`.

### Screen 02 — Ticket Review + Manual Severity Override
- **Inner Split:** Top **Context bar (`8%` h)** → Below it: **Left `7/12` (`58%` w)** | **Right `5/12` (`42%` w)**.
- **Draw Order:**
  1. Outer shell (`[02] Ticket Review` solid active).
  2. Context bar: `TKT-001 | Incidents.incident_id: INC-001 | call_id: CALL-001` + `STATE: Pending_Approval` pill.
  3. **Left top (`~40%` body h) — Active Incident Card (`Incidents`, pill: `AI FIELDS LOCKED`):**
     - 4 equal entity tiles: `hazard_type` (`Fire`), `predicted_severity` (`HIGH (LOCKED)` solid pill), `confidence` (`0.92 (92%)`), `final_severity` (`CRITICAL*` solid pill, bold box).
     - `location:` row (`Block B, 2nd Floor, near Chemistry Lab`).
     - Dashed read-only box: `LINKED TRANSCRIPT SNIPPET (Audio_Transcripts • read-only)`.
  4. **Left bottom (`~50%` body h) — Bold HITL Severity Override Panel:**
     - Solid black header strip: `[!] HUMAN-IN-THE-LOOP SEVERITY OVERRIDE — overrideSeverity / logAudit()`.
     - 4-option horizontal selector: `● CRITICAL` (solid), `○ HIGH`, `○ MEDIUM`, `○ LOW`.
     - Mandatory reason textarea (`Audit_Logs.reason`): `"Caller confirmed 2 students trapped near flammable lab chemicals."` (identical text in timeline card!).
     - **Inline Confirmation Box** (thick left bar): `Pending_Approval → Pending_Approval`, checks `[OK] reason  [OK] changed  [OK] confirmed (logged)`, right-aligned solid button `Update Override & Log`.
  5. Bottom nav dual buttons: `← 01: Back to Queue` | `Proceed to 03: SOP Checklist →`.
  6. **Right full height (`5/12`) — Vertical Dot `Audit_Logs` Timeline (IST timestamps):**
     - One continuous vertical line (`spine`) on left with 4 circle nodes (`○`, `○`, `●`, `○`).
     - 4 stacked event cards: `TICKET_CREATED` (`SYSTEM | (automated)`), `TRIAGE_INGESTED` (`SYSTEM | (automated)`), **`SEVERITY_OVERRIDE (logged)`** (`DSP-001 | Dispatcher FK: DSP-001`, bold border, filled black dot `●`, `HIGH → CRITICAL`, matching reason word-for-word), and dashed `SOP_VERIFIED → DISPATCHED` (`DSP-001 | Dispatcher FK: DSP-001`, `NEXT EVENT`).
     - Compact bottom `TABLE SYNC` box citing `Dispatch_Tickets`, `Incidents`, `Audit_Logs`.

### Screen 03 — Interactive SOP Checklist
- **Inner Split:** Top **Context bar (`68%` w) + Toast cue (`32%` w)** → Below it: **Left `8/12` (`67%` w)** | **Right `4/12` (`33%` w)**.
- **Draw Order:**
  1. Outer shell (`[03] SOP Checklist` solid active).
  2. Context bar: `CRITICAL* | TKT-001 | Fire — Block B, 2nd Floor Chem Lab` + pill `4 / 6 VERIFIED`.
  3. Right dashed **Toast Cue** box: `[OK] Dispatched & CAD JSON exported locally`.
  4. **Left top — Hatched Guard Banner:** `[!] GUARD ACTIVE: [sopVerified == false] — Complete remaining 2 required checklist steps to unlock Dispatch.`
  5. **Left cards (`sop_matches`):**
     - Card `#1 SOP-FIRE-01` (`SCORE: 0.89`, `CAT: Fire`) with 4 rows (`01–03` filled black `✓` box + `OK` timestamp; `04` empty `☐` bold border + solid `REQUIRED` pill).
     - Card `#2 SOP-RESCUE-02` (`SCORE: 0.77`, `CAT: Rescue`) with 2 rows (`01` checked; `02` empty `☐` bold border + `REQUIRED`).
  6. **Left bottom action bar:** `← 02: Override` + **hatched dashed disabled button** `[LOCKED] dispatcherConfirm [sopVerified] / exportCAD()`.
  7. **Right column (`4/12`):**
     - **Circular Progress Ring** (`4 / 6` filled `67%`) + **6-segment progress bar** (4 black, 2 white).
     - `DISPATCHER NOTES (optional)` box.
     - Read-only `CAD-COMPATIBLE JSON PREVIEW` (`ticket_id`, `call_id`, `hazard_type`, `location`, `predicted_severity`, `final_severity`, `overridden_by`, `override_reason`, `confidence`, `primary_sop_id`, `sop_verified`, `ticket_state`, `total_latency_ms`).
     - Bottom button: `Copy JSON Preview (No Export)` (does **not** export until `[sopVerified]` unlocks the guarded button).

### Screen 04 — Admin SOP Upload Modal
- **Inner Split:** Dimmed 3-column wireframe skeleton backdrop + **Centered Modal Overlay (`~76%` w × `~88%` h, bold `3px` border, NO shadow)**.
- **Inside Modal Split:** **Left `57%`** (Dropzone + Metadata + Indexing Status) | **Right `43%`** (`SOP_Documents` Table).
- **Draw Order:**
  1. Outer shell (`[04] SOP Upload` solid active) + faint 3-column background rectangles.
  2. Centered modal box + header: `Upload & Index Emergency SOP (Offline Local Store)`, subtitle `ingest_sop(file_path, category) → ChromaDB + SQLite SOP_Documents + Audit_Logs (SOP_UPLOADED)`, solid pill `■ ROLE GATE: ADMIN`, close `X`.
  3. **Left top:** Large dashed dropzone `[^] DROP LOCAL .TXT OR .PDF SOP FILE HERE` + solid pill `SELECTED: SOP_GasFume_v2.pdf (420 KB)`.
  4. **Left middle:** Form grid (`SOP TITLE *` `"Gas Leak & Lab Fume Containment Protocol"`, `CATEGORY *` `Gas Leak` dropdown, `SOP ID` `SOP-GAS-02`, `VERSION`, checked box `Auto-extract checklist steps`).
  5. **Left bottom:** **Inline Local ChromaDB Indexing Status Card**:
     - 3-step horizontal flow: `1. Idle` (dashed) → **`2. Chunking & Embedding Locally`** (solid black) → `3. Indexed` (dashed).
     - **Hatched progress bar** (~71% filled, `Chunks: 10 / 14 • 380 ms elapsed`).
     - Dashed completion preview: `[OK] ON COMPLETION: indexed_in_chroma = 1 | Audit_Logs action = 'SOP_UPLOADED', uploaded_by = 'DSP-001'`.
  6. **Right full height:** `SOP_DOCUMENTS (10 Indexed Offline)` table with black header row (`FILENAME | CATEGORY | CHUNKS | STATUS`) and 7 rows (6 `Indexed` + active bold `SOP_GasFume_v2.pdf` `10/14` solid pill `Indexing`).
  7. Modal footer: `Cancel` (secondary) | `Indexing... (10/14)` (hatched/dashed disabled while mid-indexing!).

---

## 4. Component Pattern Inspiration Mapping

| Pattern | Source Reference | Where Applied |
| --- | --- | --- |
| Slim left rail, bottom operator badge, 4-card KPI strip, light monochrome card rhythm | Tasker (described layout) | Global shell + Screen 01 KPI strip |
| Call metadata header, bar waveform + playhead, speaker/VAD horizontal tracks, stacked transcript cards | Call Recording / Lantern AI (described layout) | Screen 01 Audio Intake & Transcript Stream |
| Bold active-ticket border, state pill badge, vertical dot Activity timeline | Routo (described layout, **no online map**) | Screen 01 Queue + Screen 02 `Audit_Logs` Timeline |
| Tabbed state-filter bar w/ counts, compact entity tiles, dual actions, top-right confirmation toast | Offers: Pending (described layout) | Screen 01 Filter Tabs, Screen 02 Entities, Screen 03 Toast |
| Centered overlay dialog, inline override confirmation box, 3-step indexing status & success card | Modal / Dialog component sheet (described layout) | Screen 02 Inline Confirm + Screen 04 Modal |
| SLA target ring (`< 2s`), high-contrast focus card, hatched guard banner, `✓/☐` checklist row rhythm | Hospital ER / Holistic / Traffic / Quantro (described layout) | Screen 01 Latency Ring, Screen 02 Override, Screen 03 Checklist & Guard |
| *Note on `componentary.dev`* | Checked via web search — `componentary.dev` is a Framer Motion/Tailwind animated visual micro-interaction library (magnetic docks, hero backgrounds, 3D cards) rather than standard low-fi wireframe primitives (split panes, modals, timelines, checklists). | Documented honestly; standard accessible primitives (`shadcn/ui`-style anatomy) guided modal/checklist/dropzone structure instead. |
