# Plan: Expose Agent-Ready APIs for RFx Quote Dataset Studio (`plan_expose_agent_api`)

Finalized choice: **Single-Port `st.App` mounting FastAPI at `/api` (`server.py` on `:8501`) + Headless `api_server.py` (`:8000`) + Domain FastMCP Server (`src/api/mcp_server.py`)** so any agent (including Antigravity, Claude, Cursor, LangGraph, OpenAI, curl, Python scripts) can run the app cleanly.

## Phase 1 — Preparation
- Inspect Streamlit `1.69.0` ASGI (`st.App`) and `enableAgentApi` options (confirmed `st.App` supports `routes=[Mount("/api", ...)]`).
- Install `fastapi>=0.115.0`, `httpx>=0.27.0`, `mcp>=1.6.0` into `.venv` and update `requirements.txt`.
- Keep `enableAgentApi` disabled to avoid experimental widget-driving, anonymous `0.0.0.0` exposure, shared `./vendor_dataset` race conditions, and GT leakage.

## Phase 2 — Implementation
- Modify `src/config/settings.py` with non-secret API settings (`api_host`, `api_port`, `api_runs_dir`, `api_max_vendors`, `api_max_upload_bytes`, `api_run_ttl_hours`, `api_max_workers`).
- Create `src/api/__init__.py`, `src/api/schemas.py`, `src/api/security.py`, `src/api/service.py`, `src/api/app.py`, `src/api/mcp_server.py`.
- Create root entry points: `server.py` (`st.App` mounting FastAPI at `/api` on port `8501`) and `api_server.py` (headless FastAPI on port `8000`).
- Keep `app.py`, `generator.py`, `src/generator/*`, `src/models/*`, `src/tools/*`, `src/ui/*`, and `vendor_dataset/` untouched.

## Phase 3 — Testing
- Create `tests/test_api.py` covering:
  - `/health` and `/api/v1/presets` (verify no `FIXED_BUYER_NOTES` leakage)
  - Sync & async `POST /api/v1/runs`, polling, deterministic seed
  - Multipart `POST /api/v1/runs/from-upload` + extension/size rejection
  - Zero-leakage barrier & path-traversal rejection
  - Optional `X-API-Key` and `X-Scoring-Key` gating
  - Concurrent run isolation (parallel generation runs)
  - Ephemeral `X-LLM-API-Key` never persisted
  - Run deletion
  - `server.py` ASGI mount verification (`/` + `/api/openapi.json` + `/api/docs`)
  - MCP tool registration and `MCP_ENABLE_SCORING_TOOLS=false` gating
- Run `.venv/bin/pytest -v` and save to `artifacts/logs/test_run.log`.

## Phase 4 — Documentation
- Update `README.md`, `architecture.md`, and `AI_context.md` (including Antigravity MCP config snippet and single-port `server.py` quickstart).
- Create `walkthrough.md` summarizing changes and verification results.

## Impacted Components
- Modified: `requirements.txt`, `src/config/settings.py`, `README.md`, `architecture.md`, `AI_context.md`
- Added: `src/api/{__init__,schemas,security,service,app,mcp_server}.py`, `server.py`, `api_server.py`, `tests/test_api.py`
- Unchanged: `app.py`, `generator.py`, `src/generator/*`, `src/models/*`, `src/tools/*`, `src/ui/*`, `.streamlit/config.toml`
