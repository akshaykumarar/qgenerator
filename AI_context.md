# AI Context: RFx Quote Dataset Studio

## Mission
Streamlit-first B2B procurement RFx and vendor quotation generator for testing confidence-aware procurement co-pilots. Outputs RFx packages (new or parsed from upload), vendor packets (structured Excel/PDF/email in non-AI auto-mix; full 8-type heterogeneity with AI or explicit custom selection), isolated adversarial fixtures, and strictly separated exact-`Decimal` ground truth.

## Module Map
- **Entry Points:** [app.py](file:///Users/akshaykumar/code/qgenerator/app.py) (Streamlit + mounted FastAPI `/api`; aliased by [server.py](file:///Users/akshaykumar/code/qgenerator/server.py)), [api_server.py](file:///Users/akshaykumar/code/qgenerator/api_server.py) (headless FastAPI), [generator.py](file:///Users/akshaykumar/code/qgenerator/generator.py) (CLI)
- **API & MCP (`src/api/`):** `app.py`, `service.py`, `schemas.py`, `security.py`, `mcp_server.py` (MCP SDK v2 `MCPServer`)
- **Schemas:** [src/models/rfx_benchmark_schemas.py](file:///Users/akshaykumar/code/qgenerator/src/models/rfx_benchmark_schemas.py) (includes optional `RfxLineItem.pack_size`)
- **Presets & Realism Helpers:** [src/generator/presets.py](file:///Users/akshaykumar/code/qgenerator/src/generator/presets.py) — 116 natural `TRADE_QUANTITIES`, unique calibrated `CORRUGATED_PACKAGING_SEED`, `extract_pack_size_from_text()`, `pick_unique_trade_quantity()`, `pick_realistic_pack_size()`, `pick_realistic_moq()`, `estimate_realistic_ref_price_inr()`
- **RFx Builder & Parser:** [src/generator/rfx_builder.py](file:///Users/akshaykumar/code/qgenerator/src/generator/rfx_builder.py) — unique random qty on new RFx & feedback scaling; exact user qty preservation + inline plain-text qty/pack extraction + category price estimation on existing RFx; 4-tab `standard_template.xlsx`
- **Packet Planner:** [src/generator/packet_planner.py](file:///Users/akshaykumar/code/qgenerator/src/generator/packet_planner.py) — `NON_AI_PACKET_TYPES` (`standard_excel_template`, `clean_pdf_bundle`, `good_email_inline`) for non-AI auto-mix; full 8 types for AI or explicit `custom` selection
- **Renderers, Vendors, Math, Adversarial & Orchestrator:** [doc_renderers.py](file:///Users/akshaykumar/code/qgenerator/src/generator/doc_renderers.py), [vendor_registry.py](file:///Users/akshaykumar/code/qgenerator/src/generator/vendor_registry.py), [pricing_math.py](file:///Users/akshaykumar/code/qgenerator/src/generator/pricing_math.py), [adversarial_builder.py](file:///Users/akshaykumar/code/qgenerator/src/generator/adversarial_builder.py), [benchmark_generator.py](file:///Users/akshaykumar/code/qgenerator/src/generator/benchmark_generator.py)
- **UI & LLM:** [src/ui/steps.py](file:///Users/akshaykumar/code/qgenerator/src/ui/steps.py), [styles.py](file:///Users/akshaykumar/code/qgenerator/src/ui/styles.py), [how_to_use.py](file:///Users/akshaykumar/code/qgenerator/src/ui/how_to_use.py), [sidebar.py](file:///Users/akshaykumar/code/qgenerator/src/ui/sidebar.py), [src/tools/llm_client.py](file:///Users/akshaykumar/code/qgenerator/src/tools/llm_client.py)
- **Legacy Modules Retained:** `src/generator/packaging_generator.py` (now enforces unique `annual_volume` in `50..500`), `src/extractor/*`, `src/analytics/*`, `tests/test_procurement_engine.py`. Static Hostinger SPA (`index.html`, `assets/*`) untouched.

## Current State & Verification
- **Tests:** **39/39 passing** (`test_api.py`, `test_benchmark_generator.py`, `test_procurement_engine.py`, `test_ui_rfx_persistence.py`), logged in [artifacts/logs/test_run.log](file:///Users/akshaykumar/code/qgenerator/artifacts/logs/test_run.log).
- **Verified Invariants:**
  - Unique random natural trade `annual_qty` across `sku_count` = 10, 25, 30, 50, 100 (deterministic per seed; differs across seeds; feedback scaling stays unique).
  - Existing-RFx explicit user quantities preserved verbatim; `"Pack of N"` mapped to `pack_size` without overriding qty; missing qty/price synthesized uniquely/realistically (zero flat `100` or `₹50.00`).
  - Plain 3/5/7-ply corrugated seed rates sit within `₹60–₹95/kg`; `CP-030` weight calibrated to `5.200 kg`; `moq <= annual_qty`; `pack_size <= annual_qty`; `uom == "Pack"` never double-multiplied.
  - Rate-card rules aligned across image/docx/email (`68/72/+6/+8 INR/kg`); hidden draft rows scale `1.18×` (zero `Rs. 999.00`); adversarial fallback reads `rfx.line_items`.
  - Non-AI auto-mix produces strictly Excel (`.xlsx`), PDF (`.pdf`), and inline email (`.eml`) packets (plus `.txt` questionnaire); explicit `custom` selections and active-AI runs keep full 8-packet heterogeneity.
- **Deployment Notes:** On Streamlit Community Cloud, bare `/api/...` routes hit the outer React wrapper shell; direct backend endpoints live under `/~/+/api/...` and `/~/+/_stcore/agent/...`.
