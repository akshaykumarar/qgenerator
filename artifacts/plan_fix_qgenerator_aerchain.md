# Implementation Plan: Fix qgenerator for Aerchain Assignment & AI-Powered Data Generation

## Objective
Fix all broken environment, document-generation, parsing, data-consistency, and UI issues in `qgenerator` while keeping the 6-file RFI + 5-vendor multi-format structure, and add full AI-provider/model-driven data generation & feedback with strictly ephemeral API keys (never persisted, cleared on every browser refresh).

## Root Causes Identified
1. **Broken Virtual Environment**: `.venv/bin/python3.14` points to a missing `/opt/homebrew/opt/python@3.14/bin/python3.14` binary. System has Python 3.12.16 and Python 3.15.3.
2. **Vendor 2 PDF (`vendor2_beta_box_clean_table.pdf`)**:
   - Built-in Helvetica font does not contain `₹` (U+20B9), rendering every price and `₹50,000` clause as `■`.
   - Descriptions are truncated mid-word at 32 chars (`item["name"][:32]`).
3. **Vendor 4 Angled Rate Card PNGs (`vendor4_delta_angled_ratecard*.png`)**:
   - Tiny default bitmap font is hard to read/OCR after perspective warp.
   - Descriptions truncated mid-word at 24 chars (`item["name"][:24]`).
   - `vendor4_delta_angled_ratecard.png` is an exact duplicate of `p1` instead of combining both parts.
   - `parse_vendor4_photo()` ignores the actual generated SKUs/rates/vendor name and hardcodes `"Delta Print & Pack"` with `DEFAULT_PACKAGING_SKUS * 0.99`.
4. **Data & Parser Consistency Bugs**:
   - `rfi_baseline_specification.xlsx` stores `Internal Baseline (INR)` as text strings (`"₹ 17.17"`) rather than numeric floats with currency formatting.
   - `generate_vendor5_email()` hardcodes `USD_INR_RATE = 84.0` instead of using configured `usd_inr_rate`.
   - `parse_vendor5_email()` hardcodes `moq=50` and `raw_uom="Piece"` on out-of-stock rows instead of reading the real MOQ and SKU UOM.
   - `parse_vendor1_excel()` ignores `BOQ Qty Offered` variances and silently overwrites `PKG-001` with the Tier-2 duplicate row.
   - `parse_vendor3_docx()` mixes extra accessory item `PKG-SUP-01` into `line_items` (reporting 31/30 quoted).
   - `apply_user_feedback()` double-applies the global multiplier to category-specific adjustments (e.g., `"15% increase on cartons"` raises all SKUs and double-boosts cartons).
   - `app.py` falls back to `DEFAULT_PACKAGING_SKUS` when loading an existing `vendor_dataset/` from disk instead of reading `rfi_baseline_specification.xlsx`.
   - Stale copy across `app.py`, `src/ui/styles.py`, `src/ui/components.py`, `src/analytics/matrix_builder.py`, and `src/tools/llm_client.py` references `₹4.2 Crore`, `>1,000,000 units`, `>5,000 units`, and hardcoded `"PKG-003: OUT OF STOCK"`.
   - `app.py` Tab 4 Copilot only sends `matrix_rows[:15]` instead of all 30 SKUs.
5. **AI Data Generation & Ephemeral API Key Security**:
   - AI provider/model selection in the sidebar is not wired to generate datasets or apply feedback via LLM.
   - `app.py` pre-populates API key input from `settings.*_api_key` / `os.getenv(...)`, and `UnifiedProcurementLLM` / `GeminiProcurementClient` fall back to env vars even when an empty key is explicitly passed.
   - Requirement: API key must NEVER be saved anywhere (no `.env`, disk, cache, query params, session persistence, or browser storage) and must be lost on every refresh.

## Phased Execution Plan

### Phase 1: Rebuild Python 3.12 Virtual Environment
- Replace broken `.venv` with a clean Python 3.12.16 virtualenv and install `requirements.txt`.

### Phase 2: Schemas & Document Generators (`src/models/schemas.py`, `src/generator/packaging_generator.py`)
- Add Pydantic models `GeneratedSKUItem` and `GeneratedCatalogResponse` for strict AI output validation.
- Fix `rfi_baseline_specification.xlsx`: store `Internal Baseline (INR)` as numeric float with Excel currency format; add `load_skus_from_rfi_excel()`.
- Fix `generate_rfi_prompt_text()`: dynamic SKU count.
- Fix `generate_vendor1_excel()`: numeric rates with currency format, explicit BOQ variance and Tier-2 duplicate rows.
- Fix `generate_vendor2_pdf()`: replace unsupported `₹` glyph in Helvetica with `INR` / `Rs.` so zero `■` glyphs appear; wrap full descriptions with ReportLab `Paragraph` (zero truncation); fix column widths and margins.
- Fix `generate_vendor3_docx()`: keep realistic extra accessory `PKG-SUP-01`, MOQ, freight, and warranty terms cleanly formatted.
- Fix `generate_vendor4_angled_photo()`: load crisp TrueType font cross-platform, render high-res 2-part cards (`p1`, `p2`) with full non-truncated descriptions and accurate part labels, and stitch both parts into `vendor4_delta_angled_ratecard.png`. Track rendered rates & vendor name in memory cache (`_VENDOR4_GENERATED_META`) so parser matches actual images.
- Fix `generate_vendor5_email()`: accept configurable `usd_inr_rate`.
- Fix `apply_user_feedback()`: scope percentage changes to mentioned categories without double-applying global multipliers.
- Update `generate_vendor_dataset()` to accept `usd_inr_rate` and optional `pre_generated_skus`/`pre_generated_vendors` from AI generation.

### Phase 3: Unified AI Client & Ephemeral Key Handling (`src/tools/llm_client.py`, `src/tools/gemini_client.py`)
- Enforce strict ephemeral API key semantics: if `api_key` is explicitly passed (including `""`), NEVER fall back to `os.getenv(...)` or `settings.*_api_key`.
- Add `generate_catalog_with_ai(prompt, count=30, existing_skus=None)` and `apply_feedback_with_ai(existing_skus, feedback_prompt)` with Pydantic validation and safe deterministic fallback.
- Remove hardcoded `₹4.2 Crore` / `>5,000 units` / `>1M units` claims from system prompts and offline fallback messages; compute facts dynamically from `matrix_context`.

### Phase 4: Extraction Engine, Analytics & UI (`src/extractor/*`, `src/analytics/*`, `src/ui/*`, `app.py`, `index.html`)
- Update `local_parsers.py`:
  - `parse_vendor1_excel`: detect BOQ qty variance against active SKUs and preserve primary row while annotating Tier-2 duplicate break in proof.
  - `parse_vendor2_pdf`: support `INR`, `Rs.`, and `₹`; handle wrapped descriptions reliably.
  - `parse_vendor3_docx`: separate extra unrequested items (`PKG-SUP-01`) into `commercial_terms.raw_notes` so `total_items_quoted` reflects requested catalog SKUs (`30/30`).
  - `parse_vendor4_photo`: read actual rendered rates/vendor name (never fabricate from `DEFAULT_PACKAGING_SKUS`).
  - `parse_vendor5_email`: extract actual MOQ, use real SKU UOM on OOS lines, accept dynamic `usd_inr_rate` and SKU list.
- Update `multimodal_engine.py`: accept `active_skus`/`active_vendors` and stop silently loading env API keys when `api_key=""`.
- Update `matrix_builder.py`: check actual Vendor 2 discount threshold (`> 1,500` total units) and remove stale `₹4.2 Crore` / `>1M` comments.
- Update `app.py`, `src/ui/styles.py`, `src/ui/components.py`:
  - Empty API key input (`value=""`) on every refresh, zero disk/env/session persistence, clear security note.
  - Wire sidebar AI provider/model/ephemeral key directly into both fresh dataset generation and feedback mutation (showing AI vs Local mode badge).
  - Load `active_skus` from `rfi_baseline_specification.xlsx` when starting from an existing `vendor_dataset/`.
  - Send all 30 SKUs to Copilot instead of `[:15]`.
  - Pass `active_skus` to `render_line_level_proof_drawer()` and render actual OOS proof snippets.
  - Replace hardcoded `₹4.2 Cr` / `₹ 1,84,000` with live computed portfolio figures.
- Update `index.html`: add `autocomplete="off"` on `#ai-api-key` and clear on load so browser autofill doesn't retain it.

### Phase 5: Verification & Documentation
- Expand `tests/test_procurement_engine.py` covering every fixed bug, AI schema validation, mocked AI generation/feedback, and ephemeral API key isolation.
- Run pytest and save output to `artifacts/logs/test_run.log`.
- Regenerate a fresh clean dataset in `vendor_dataset/` and visually inspect `vendor2_beta_box_clean_table.pdf` and `vendor4_delta_angled_ratecard*.png`.
- Update `README.md`, `architecture.md`, and `AI_context.md`.
