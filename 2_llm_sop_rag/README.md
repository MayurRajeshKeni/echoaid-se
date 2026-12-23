# Module 2: Local LLM Triage & SOP RAG (`2_llm_sop_rag/`)

- **Owner:** Siddharth (`siddharth-llm-rag`)
- **Stack:** Ollama (local quantized LLM) + ChromaDB + `ingest_sop(file_path, category)`
- **Input / Output contracts:** See root [`../CONTRACTS.md`](../CONTRACTS.md) Sections 1 & 2 (`hazard_type`, `location`, `predicted_severity`, `confidence`, `sop_matches`, `stage_latency_ms`).
- **Modelio Alignment:** See [`../SCHEMA_AND_STATES.md`](../SCHEMA_AND_STATES.md).
