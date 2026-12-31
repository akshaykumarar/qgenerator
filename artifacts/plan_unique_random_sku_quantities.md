# Implementation Plan: Unique Per-SKU Quantities, Realistic Pricing & Pack/Bundle Alignment

Full interactive plan: `<Artifact Directory>/plan_unique_random_sku_quantities.md`.

## Summary of Scope
1. **Unique random per-SKU quantities (`src/generator/presets.py`, `src/generator/rfx_builder.py`):** Expand `TRADE_QUANTITIES` from 33 to 116 natural B2B trade numbers (zero odd primes), deduplicate `CORRUGATED_PACKAGING_SEED`, add `pick_unique_trade_quantity()`, enforce uniqueness in `build_new_rfx()` (seed & AI paths), `_apply_feedback_to_lines()`, and missing-qty fallbacks.
2. **Exact user-input quantity & `"Pack of N"` parsing (`src/models/rfx_benchmark_schemas.py`, `src/generator/rfx_builder.py`, `src/ui/steps.py`):** Add optional `RfxLineItem.pack_size`, extract `"Pack of N"` without confusing it with `annual_qty`, extract inline plain-text qty/uom, preserve all explicit user quantities verbatim, and seed Step 1 preview parsing to prevent rerun flicker.
3. **Realistic pricing, pack/bundle & MOQ alignment (`src/generator/presets.py`, `src/generator/benchmark_generator.py`, `src/generator/doc_renderers.py`, `src/generator/adversarial_builder.py`):** Calibrate corrugated seed ₹/kg and `CP-030` weight; replace flat `₹50`/`₹25`/`₹20`/`Rs. 999.00` fallbacks with `estimate_realistic_ref_price_inr()` and relative draft pricing; prevent `per_pack` double-multiplication on `uom == "Pack"`; bound `pack_size` and `moq` to `<= annual_qty`; align all three contradicting rate-card rules (`68/72/+8/kg`).
4. **Legacy consistency (`src/generator/packaging_generator.py`, `src/tools/llm_client.py`):** Enforce unique `annual_volume` in `[50, 500]`.
5. **Tests & Documentation (`tests/`, `README.md`, `architecture.md`, `AI_context.md`):** Add targeted unit/integration tests, log full `pytest` output to `artifacts/logs/test_run.log`, and perform a lean, high-signal documentation update & restructure.
