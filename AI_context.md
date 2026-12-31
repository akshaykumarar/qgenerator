# AI Context: RFx Quote Dataset Studio

## Project Identity & Mission
Streamlit-first realistic B2B procurement RFx and heterogeneous vendor quotation generator built for testing confidence-aware procurement co-pilots ("Kill the Quote Spreadsheet"). Generates RFx packages (new or parsed from user upload), **multi-artifact vendor packets** (corporate templates through casual old-school local wholesaler emails with good/bad/combo smartphone photos), isolated adversarial fixtures, and strictly separated exact-`Decimal` ground truth.

## Key Modules & Entry Points
- **Streamlit Entry Point + Mounted Agent API:** [app.py](file:///Users/akshaykumar/code/qgenerator/app.py) (defines `st.App(main, routes=[Mount("/api", app=api_app)])`; aliased by [server.py](file:///Users/akshaykumar/code/qgenerator/server.py) to avoid duplicate `st.App` instances)
- **Headless Agent API Entry Point:** [api_server.py](file:///Users/akshaykumar/code/qgenerator/api_server.py) (standalone FastAPI at `/api` on port `8000`)
- **Agent API & MCP Package:** [src/api/app.py](file:///Users/akshaykumar/code/qgenerator/src/api/app.py), [src/api/service.py](file:///Users/akshaykumar/code/qgenerator/src/api/service.py), [src/api/schemas.py](file:///Users/akshaykumar/code/qgenerator/src/api/schemas.py), [src/api/security.py](file:///Users/akshaykumar/code/qgenerator/src/api/security.py), [src/api/mcp_server.py](file:///Users/akshaykumar/code/qgenerator/src/api/mcp_server.py) (MCP SDK v2 `MCPServer`, `stdio` & `streamable-http`)
- **CLI Entry Point:** [generator.py](file:///Users/akshaykumar/code/qgenerator/generator.py)
- **Schemas:** [src/models/rfx_benchmark_schemas.py](file:///Users/akshaykumar/code/qgenerator/src/models/rfx_benchmark_schemas.py)
- **Natural Trade Presets & Seed Bank:** [src/generator/presets.py](file:///Users/akshaykumar/code/qgenerator/src/generator/presets.py) (`10, 12, 15, 20, 25, 30, 50` SKU counts, `6..100` pack sizes, `10..100000` quantities — never odd primes)
- **Fixed 10-Vendor Registry:** [src/generator/vendor_registry.py](file:///Users/akshaykumar/code/qgenerator/src/generator/vendor_registry.py) (`DEFAULT_VENDOR_COUNT = 5`; overflow/new synthesis only on demand; separate `FIXED_BUYER_NOTES`)
- **Exact Decimal Math & Scenario Solver:** [src/generator/pricing_math.py](file:///Users/akshaykumar/code/qgenerator/src/generator/pricing_math.py)
- **RFx Builder & Multi-Format Parser:** [src/generator/rfx_builder.py](file:///Users/akshaykumar/code/qgenerator/src/generator/rfx_builder.py) (JSON, CSV, Markdown, XLSX, DOCX, PDF, plain text + 4-tab `standard_template.xlsx`)
- **Packet & 20-Edge-Case Planner:** [src/generator/packet_planner.py](file:///Users/akshaykumar/code/qgenerator/src/generator/packet_planner.py) (`random` or `custom` packet mix; `random` / `good` / `bad` / `combo` image quality)
- **Heterogeneous Document & Image Renderers:** [src/generator/doc_renderers.py](file:///Users/akshaykumar/code/qgenerator/src/generator/doc_renderers.py) (word-wrapped rate-card tables, bounded bad-photo degradation, neutral certificate PDF filenames, ASCII-safe PDF formatting)
- **Adversarial Suite Builder:** [src/generator/adversarial_builder.py](file:///Users/akshaykumar/code/qgenerator/src/generator/adversarial_builder.py) (`revised_v2`, 1-line amendment, SHA-256 duplicate, isolated prompt injection)
- **Orchestrator:** [src/generator/benchmark_generator.py](file:///Users/akshaykumar/code/qgenerator/src/generator/benchmark_generator.py) (7-stage pipeline, auto-archiving, 3 safe ZIP bundles)
- **UI Modules:** [src/ui/steps.py](file:///Users/akshaykumar/code/qgenerator/src/ui/steps.py), [src/ui/styles.py](file:///Users/akshaykumar/code/qgenerator/src/ui/styles.py), [src/ui/how_to_use.py](file:///Users/akshaykumar/code/qgenerator/src/ui/how_to_use.py), [src/ui/sidebar.py](file:///Users/akshaykumar/code/qgenerator/src/ui/sidebar.py)
- **Multi-Provider Ephemeral LLM Client:** [src/tools/llm_client.py](file:///Users/akshaykumar/code/qgenerator/src/tools/llm_client.py) (OpenAI default `gpt-6.2-sol`, Gemini, OpenRouter, Ollama; NO `.env`; added `answer_rfx_questions_as_vendor()` & `draft_old_school_email_flavor()`)
- **Legacy Modules Retained for Existing Tests:** `src/generator/packaging_generator.py`, `src/extractor/*`, `src/analytics/*`, `tests/test_procurement_engine.py`. Static Hostinger SPA (`index.html`, `assets/*`) untouched.

## Current State & Verification
- Implemented full 4-step Streamlit UI & 7-stage generator pipeline matching [plan_heterogeneous_rfx_benchmark_generator.md](file:///Users/akshaykumar/code/qgenerator/artifacts/plan_heterogeneous_rfx_benchmark_generator.md).
- Fixed two subtle polish issues caught during verification: Arrow `Ply` string casting in [steps.py](file:///Users/akshaykumar/code/qgenerator/src/ui/steps.py) and `Rate` column word-wrapping in [doc_renderers.py](file:///Users/akshaykumar/code/qgenerator/src/generator/doc_renderers.py) (`CP-011` multi-tag collision text no longer overlaps `Unit Basis`).
- Verified visually on rendered `good` PNG and `bad` JPEG smartphone rate-card images.
- Test suite: **31/31 passing** (`tests/test_ui_rfx_persistence.py` + `tests/test_api.py` + `tests/test_benchmark_generator.py` + `tests/test_procurement_engine.py`), logged in [artifacts/logs/test_run.log](file:///Users/akshaykumar/code/qgenerator/artifacts/logs/test_run.log).
- Fixed Step 1 → Step 3 "Use My Existing RFx" state eviction bug: durable non-widget keys (`cfg_existing_rfx_raw`, `cfg_existing_rfx_bytes`, `cfg_existing_rfx_name`, `cfg_existing_rfx_parsed`, `cfg_existing_rfx_sig`), separate text-area widget key (`cfg_existing_rfx_text_input`), **Clear RFx** button with uploader nonce, optional `parsed_rfx` deep-copy hook & no-silent-fallback `ValueError` in `benchmark_generator.py`, and removed the `[:20]` plain-text cap in `rfx_builder.py` so any SKU count (12, 30, 45, 35+ plain lines, etc.) works end-to-end.
- Verified `server.py` (`st.App` mounting FastAPI at `/api`): `/api/health` (`200`), `/api/docs` (`200`), `/api/openapi.json` (`3.1.0`, 13 routes, Swagger UI wired to `/api/openapi.json`).
- Streamlit `AppTest` verified across all 4 steps, `? How to Use` dialog, and live generation with zero exceptions.
- Installed `fastapi>=0.115.0`, `httpx>=0.27.0`, `mcp>=2.0.0` (note: MCP SDK v2 renamed `FastMCP` → `MCPServer` under `mcp.server.mcpserver`).
- Both agent surfaces are now live in `app.py` + `.streamlit/config.toml`:
  - **Custom REST + OpenAPI 3.1 + Swagger UI** mounted at `/api` (on Streamlit Community Cloud: `/~/+/api/docs`, `/~/+/api/openapi.json`, `/~/+/api/v1/...`) with proxy-safe `servers=[{"url": "."}]`, isolated runs in `vendor_dataset/api_runs/<run_id>/`, and a top-right `</>` button in the header opening `./api/docs` in a new tab.
  - **Streamlit built-in Agent API / Remote MCP** (`enableAgentApi = true`) at `/~/+/_stcore/agent/mcp` and `/~/+/_stcore/agent/openapi.json` for zero-setup Antigravity remote connection.
- Note on Streamlit Cloud routing: bare `/api/...` URLs hit Cloud's outer React wrapper shell (which returns 404 on `/api/v2/subdomain/user/details`); direct backend requests use `/~/+/...`.
