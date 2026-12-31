# Plan: Persist Parsed "Use My Existing RFx" State Across Steps 1–3 (`plan_persist_existing_rfx_state`)

See interactive artifact `implementation_plan.md` in the conversation artifact directory for full code snippets, mermaid diagram, and open questions.

## Root Cause
1. Step 1 binds `st.text_area(..., key="cfg_existing_rfx_text")` in `src/ui/steps.py`. When the user navigates to Step 2 / Step 3, Streamlit garbage-collects unmounted widget keys, so `_build_config_from_state()` reads `existing_rfx_raw = None`.
2. `parsed = parse_existing_rfx(...)` on Step 1 is only stored in a local variable for the preview banner — never persisted to `st.session_state`.
3. `generate_benchmark_dataset()` in `src/generator/benchmark_generator.py:541` silently falls into `else: rfx = build_new_rfx(config, rng)`, generating 25 fresh Corrugated Packaging SKUs instead of the user's 30 pasted SKUs.

## Secondary Defects Found
- `src/generator/rfx_builder.py:535` truncates plain-text fallback lines to `[:20]`.
- Uploaded file bytes (`cfg_existing_rfx_bytes` / `cfg_existing_rfx_name`) have no explicit clear action.
- Other Step 1/2 widget keys share the same Streamlit unmount eviction risk (confirm scope before touching).

## Phase 1 — Preparation
- Confirm Open Questions (plain-text `[:20]` cap, scope for other Step 1/2 keys, uploaded file Clear button, deploy to `main`).

## Phase 2 — Implementation
- `src/generator/benchmark_generator.py`: add optional `parsed_rfx: Optional[RfxPackage] = None` (deep-copied) and raise `ValueError` instead of silently falling back to `build_new_rfx()` when `mode == "quotes_for_existing_rfx"` has no input.
- `src/ui/steps.py`: store existing-RFx state in non-widget keys (`cfg_existing_rfx_raw`, `cfg_existing_rfx_bytes`, `cfg_existing_rfx_name`, `cfg_existing_rfx_parsed`, `cfg_existing_rfx_sig`), separate widget key `cfg_existing_rfx_text_input`, add explicit Clear button for uploaded/cached RFx, pass `parsed_rfx` into `generate_benchmark_dataset()`, and guard Step 3 against generating when no existing RFx is loaded.
- Optional: remove `[:20]` plain-text fallback slice in `src/generator/rfx_builder.py`.

## Phase 3 — Testing
- Add `tests/test_ui_rfx_persistence.py` using `AppTest.from_file("app.py")` verifying:
  - 30-SKU paste persists Step 1 → Step 2 → Step 3 and generates all 30 exact SKUs (never 25 fresh SKUs)
  - Returning to Step 1 re-hydrates pasted text
  - Editing text invalidates `cfg_existing_rfx_sig` and updates `cfg_existing_rfx_parsed`
  - Empty `quotes_for_existing_rfx` raises `ValueError` (no silent fallback)
  - `parsed_rfx` deep-copy safety & Step 4 regeneration preserves all 30 SKUs
- Run `bash -o pipefail -c ".venv/bin/pytest -v | tee artifacts/logs/test_run.log"`.

## Phase 4 — Documentation
- Update `README.md`, `architecture.md`, and `AI_context.md`.
- Create/update `walkthrough.md`.

## Impacted Components
- Modified: `src/ui/steps.py`, `src/generator/benchmark_generator.py` (optional: `src/generator/rfx_builder.py`), `README.md`, `architecture.md`, `AI_context.md`
- Added: `tests/test_ui_rfx_persistence.py`
- Unchanged: `app.py`, `generator.py`, `src/api/*`, `src/models/*`, `src/tools/*`
