# Architecture & Technical Design: RFx Quote Dataset Studio

## 1. 7-Stage Deterministic Generation Pipeline

```mermaid
flowchart LR
    S1["1. RFx Builder / Parser\n(Unique trade qtys + exact user qty\n+ Pack-of-N + price estimator\n+ 4-tab standard_template.xlsx)"] --> S2["2. Fixed Vendor Registry\n(10 hardcoded vendors + overflow/new synth\n+ route classification + separate notes)"]
    S2 --> S3["3. Packet & Edge-Case Planner\n(Non-AI: Excel/PDF/Email only\nAI/Custom: full 8 types + images\n+ 20 edge cases + cert rules)"]
    S3 --> S4["4. Quote Lines & Persona Q&A\n(Exact Decimal math + bounded MOQ/pack\n+ optional AI Q&A)"]
    S4 --> S5["5. Document Renderers\n(VendorRenderPayload barrier:\nzero GT / buyer-note leakage)"]
    S5 --> S6["6. Adversarial Suite\n(v2 xlsx, 1-line amendment,\nSHA-256 dup, isolated prompt injection)"]
    S6 --> S7["7. Exact-Decimal Ground Truth\n(TCO, status/flags, 4 optimal scenarios\n+ 3 strictly separated ZIP bundles)"]
```

## 2. Core Design Decisions & Invariants

- **Unique Natural Trade Quantities ([presets.py](file:///Users/akshaykumar/code/qgenerator/src/generator/presets.py), [rfx_builder.py](file:///Users/akshaykumar/code/qgenerator/src/generator/rfx_builder.py)):**
  - `TRADE_QUANTITIES` holds **116** multiples of `10`, `12`, or `25` (zero odd primes like `17, 23, 37, 41`), covering every `GenerationConfig.sku_count` (`5..100`) with an expanding step fallback (`10`/`50`/`100`) for larger uploads.
  - `CORRUGATED_PACKAGING_SEED` contains 30 strictly distinct `annual_qty` values and calibrated Indian B2B `ref_inr` rates (`₹68–₹95/kg` for plain 3/5/7-ply corrugated boxes; `CP-030` weight aligned to `5.200 kg`).
  - `build_new_rfx()` (both seed and `ai_skus` paths) allocates random, strictly unique quantities via `pick_unique_trade_quantity()` within `0.4×–2.0×` of each SKU’s scale target, seeded by `rng`.
  - `_apply_feedback_to_lines()` deduplicates scaled quantities so volume adjustments never collide.

- **Existing-RFx Exact-Input & Pack/Bundle Parsing ([rfx_builder.py](file:///Users/akshaykumar/code/qgenerator/src/generator/rfx_builder.py), [rfx_benchmark_schemas.py](file:///Users/akshaykumar/code/qgenerator/src/models/rfx_benchmark_schemas.py)):**
  - `RfxLineItem.pack_size` (optional `gt=0`) stores intrinsic bundle counts (`extract_pack_size_from_text()` parses `"Pack of N"`, `"N pcs/pack"`, etc.).
  - `_parse_plain_text_line()` strips pack/bundle phrases *before* extracting inline order qty/UOM so `"Pack of 25 - 500 pcs"` yields `pack_size=25` and `annual_qty=500`.
  - `_parse_rows_to_line_items()` reserves all valid explicit quantities verbatim and only calls `pick_unique_trade_quantity()` for missing/invalid rows (emitting a summary warning). Missing baseline prices call `estimate_realistic_ref_price_inr()` (board-weight ₹/kg or keyword market bands — never flat `₹50.00`).
  - Step 1 UI preview seeds `parse_existing_rfx()` from `cfg_seed` or the input SHA-256 signature to prevent rerun flicker.

- **Vendor Quote Realism ([benchmark_generator.py](file:///Users/akshaykumar/code/qgenerator/src/generator/benchmark_generator.py), [doc_renderers.py](file:///Users/akshaykumar/code/qgenerator/src/generator/doc_renderers.py)):**
  - **Non-AI Auto-Mix Guard ([packet_planner.py](file:///Users/akshaykumar/code/qgenerator/src/generator/packet_planner.py)):** When `packet_mix_mode == "random"` and AI is inactive, `NON_AI_PACKET_TYPES` restricts output strictly to `standard_excel_template`, `clean_pdf_bundle`, and `good_email_inline` (no images or Word docs; `EC01`/`EC15` are accurately marked deferred). Explicit `custom` selections and active-AI runs retain all 8 packet types.
  - **No Double-Multiplication on `Pack`/`Bundle` UOMs:** Synthetic `per_pack` re-quoting is skipped when `item.uom.lower() in ("pack", "bundle")`; `pick_realistic_pack_size()` honors `item.pack_size`, favors divisors of `annual_qty`, and bounds `pack_size <= annual_qty` (also used for the hidden `EC03` bundle size).
  - **Bounded MOQs:** `pick_realistic_moq()` samples within `5%–25%` of `annual_qty`, never exceeding `annual_qty`.
  - **Consistent Rate-Card Rules & Draft Rows:** Image banner, docx addendum, and casual email all share `3-Ply Plain Rs. 68/kg | 5-Ply Plain Rs. 72/kg | Printed +Rs. 6/kg | Die-Cut +Rs. 8/kg`. Hidden `[OLD DRAFT]` rows scale relative to the line’s quoted price (`1.18×`) rather than hardcoded `Rs. 999.00`. Adversarial amendment fallback looks up `rfx.line_items` rather than hardcoded `20.00`.

- **Legacy Path Consistency ([packaging_generator.py](file:///Users/akshaykumar/code/qgenerator/src/generator/packaging_generator.py), [llm_client.py](file:///Users/akshaykumar/code/qgenerator/src/tools/llm_client.py)):**
  - `DEFAULT_PACKAGING_SKUS`, `generate_random_base_skus()`, `apply_user_feedback()`, and `_normalize_ai_sku_records()` enforce strictly unique integer `annual_volume` values in `[50, 500]`.

- **Exact `Decimal` Math & Zero-Leakage Barriers ([pricing_math.py](file:///Users/akshaykumar/code/qgenerator/src/generator/pricing_math.py), [adversarial_builder.py](file:///Users/akshaykumar/code/qgenerator/src/generator/adversarial_builder.py)):**
  - 6 dp internal / 2 dp `ROUND_HALF_UP` display; null-never-zero `@model_validator` for `expected_status == "missing"`.
  - Renderers receive only stripped `VendorRenderPayload`; certificate PDFs use neutral filenames; prompt-injection fixture is isolated post-LLM.
  - Three ZIP bundles strictly separate evaluator-safe packets from `ground_truth/`, `vendors_master_and_notes.json`, and `adversarial/`.
  - `format_currency_str(..., ambiguous_comma=True)` intentionally emits `€1,234` for `EC19_LOCALE_NUMBER_FORMAT`.

## 3. UI & Agent API Layers
- **Streamlit 4-Step Studio ([app.py](file:///Users/akshaykumar/code/qgenerator/app.py), [steps.py](file:///Users/akshaykumar/code/qgenerator/src/ui/steps.py), [styles.py](file:///Users/akshaykumar/code/qgenerator/src/ui/styles.py), [how_to_use.py](file:///Users/akshaykumar/code/qgenerator/src/ui/how_to_use.py), [sidebar.py](file:///Users/akshaykumar/code/qgenerator/src/ui/sidebar.py)):**
  - Durable non-widget keys preserve existing-RFx uploads/pasted text/parsed `RfxPackage` across step unmounts.
  - Step 2 displays a notice when non-AI Auto-Mix restricts output to Excel/PDF/inline email; Step 3 conditionally renders the `Pack` column when any item carries `pack_size`.
- **Agent API & MCP (`src/api/`):**
  - `app.py` (aliased by `server.py`) mounts FastAPI at `/api` via `st.App(main, routes=[Mount("/api", app=api_app)])` with proxy-safe relative `./openapi.json`.
  - `api_server.py` runs FastAPI standalone on port `8000`; `mcp_server.py` exposes MCP SDK v2 `MCPServer` (`stdio` & `streamable-http`, optional `--evaluator-only`).
  - `service.py` isolates runs under `vendor_dataset/api_runs/<run_id>/` with atomic manifests, bounded workers, path containment checks, and optional `API_KEY` / `SCORING_API_KEY` auth.
  - Streamlit built-in Agent API (`enableAgentApi = true` in `.streamlit/config.toml`) serves `/~/+/_stcore/agent/mcp` for zero-setup remote MCP access (note: shares the UI session directory; use `/api/v1/...` or `--evaluator-only` MCP for strict scoring isolation).
- **LLM Client ([llm_client.py](file:///Users/akshaykumar/code/qgenerator/src/tools/llm_client.py)):** Ephemeral session-only keys (OpenAI default `gpt-6.2-sol`, Gemini, OpenRouter, Ollama); AI never computes ground-truth prices, FX, TCO, or scenario math.
