# AI Context: Autonomous RFx Normalization & Interrogation Engine

## Project Identity & Mission
The Intelligent Procurement Assistant is an enterprise B2B SaaS web application designed for strategic sourcing teams. It synchronizes a **Master RFI Baseline Specification (6th File)** with unstructured, multi-format vendor bid documents (Excel, PDF, Word, 2-Part Angled Smartphone Photos, USD Email) for a 30-SKU packaging consumables catalog (order volumes: 50 to 500 units, diverse UOMs: Kg, Metre, Piece, Roll, Pack), normalizes rates into INR, reconciles non-standard UOMs, injects realistic market noise (MOQs, BOQ variances, freight terms, duplicates, extra items, out-of-stock unquoted lines, USD foreign currency), provides line-level visual audit proof, and enables natural language split-award interrogation.

## Key Components & Paths
- **Hostinger Static Web App Entrypoint**: [index.html](file:///Users/akshaykumar/code/qgenerator/index.html), [assets/styles.css](file:///Users/akshaykumar/code/qgenerator/assets/styles.css), [assets/data.js](file:///Users/akshaykumar/code/qgenerator/assets/data.js), [assets/app.js](file:///Users/akshaykumar/code/qgenerator/assets/app.js), [index.php](file:///Users/akshaykumar/code/qgenerator/index.php), [.htaccess](file:///Users/akshaykumar/code/qgenerator/.htaccess) (Modular client-side SPA with light-canvas design, How-to-Use modal, audit proof modal, Chart.js optimizer, and XSS-safe rendering).
- **Streamlit Local Web Application Entry Point**: [app.py](file:///Users/akshaykumar/code/qgenerator/app.py) & [.streamlit/config.toml](file:///Users/akshaykumar/code/qgenerator/.streamlit/config.toml)
- **Configuration & Provider Settings**: [src/config/settings.py](file:///Users/akshaykumar/code/qgenerator/src/config/settings.py)
- **Pydantic Data Models**: [src/models/schemas.py](file:///Users/akshaykumar/code/qgenerator/src/models/schemas.py)
- **Multi-Provider LLM Client** (Gemini, OpenAI, OpenRouter, Ollama): [src/tools/llm_client.py](file:///Users/akshaykumar/code/qgenerator/src/tools/llm_client.py)
- **Packaging Dataset & RFI Generator** (6 Files): [src/generator/packaging_generator.py](file:///Users/akshaykumar/code/qgenerator/src/generator/packaging_generator.py) (Includes in-memory zero-latency cache `_DATASET_CACHE`, auto-archiving to `vendor_dataset/archive/dataset_YYYYMMDD_HHMMSS/`, dual-part image renderer, and single-click ZIP bundle generator `create_dataset_zip`).
- **Git Protection**: `.gitignore` ensures `vendor_dataset/`, `archive/`, `*.zip`, `.env`, and virtual environment artifacts never enter version control.
- **Multimodal Extraction Engine & Local Parsers**: [src/extractor/multimodal_engine.py](file:///Users/akshaykumar/code/qgenerator/src/extractor/multimodal_engine.py), [src/extractor/local_parsers.py](file:///Users/akshaykumar/code/qgenerator/src/extractor/local_parsers.py)
- **Matrix Builder & Split-Award Optimizer**: [src/analytics/matrix_builder.py](file:///Users/akshaykumar/code/qgenerator/src/analytics/matrix_builder.py), [src/analytics/optimizer.py](file:///Users/akshaykumar/code/qgenerator/src/analytics/optimizer.py)
- **UI Design System & Modular Views**: [src/ui/styles.py](file:///Users/akshaykumar/code/qgenerator/src/ui/styles.py), [src/ui/sidebar.py](file:///Users/akshaykumar/code/qgenerator/src/ui/sidebar.py), [src/ui/how_to_use.py](file:///Users/akshaykumar/code/qgenerator/src/ui/how_to_use.py), [src/ui/dataset_panel.py](file:///Users/akshaykumar/code/qgenerator/src/ui/dataset_panel.py), [src/ui/components.py](file:///Users/akshaykumar/code/qgenerator/src/ui/components.py), [src/ui/views.py](file:///Users/akshaykumar/code/qgenerator/src/ui/views.py) (Aligned to [UI - DESIGN.md](file:///Users/akshaykumar/code/qgenerator/UI%20-%20DESIGN.md), `.streamlit/config.toml` light theme, zero `use_container_width` deprecation warnings).

## Multi-Provider Support & Ephemeral Key Architecture (No `.env`)
1. **OpenAI (Default)**: Default provider `openai` and default model `gpt-6.2-sol` (`gpt-6.2-sol`, `gpt-6.1-sol`, `gpt-6-sol`, `gpt-5.6-sol`, `gpt-6.3-astra`, `gpt-6.1-terra`, `gpt-6-luna`, `gpt-4o`, `gpt-4o-mini`). Reasoning-tier models (`-sol`, `-astra`, `o1`, `o3`, `o4`) omit explicit `temperature`.
2. **Google Gemini**: Built-in catalog (`gemini-2.5-flash`, `gemini-2.5-pro`, `gemini-1.5-pro`, `gemini-1.5-flash`).
3. **OpenRouter**: Built-in catalog (`anthropic/claude-3.5-sonnet`, `deepseek/deepseek-r1`, `meta-llama/llama-3.3-70b-instruct`, `google/gemini-2.5-flash`, `mistralai/mistral-large-2411`).
4. **Ollama (Local)**: Built-in catalog (`llama3.2`, `mistral`, `qwen2.5:7b`, `deepseek-r1:8b`, `phi4`, `llava`) via `http://localhost:11434/v1` (no API key required).
5. **Custom Model Input**: Fully supported via UI free-form input mode.
6. **AI Data Generation & Feedback**: `UnifiedProcurementLLM.generate_catalog_with_ai()` and `apply_feedback_with_ai()` drive catalog creation and feedback mutation using Pydantic validation (`GeneratedCatalogResponse`), falling back cleanly to deterministic generation/category-scoped feedback.
7. **No `.env` / Web-UI-Only Ephemeral Keys**: `.env` and `.env.example` have been removed. `AppSettings` is a plain Pydantic `BaseModel` with zero API key fields and zero env-var loading. `UnifiedProcurementLLM` and `GeminiProcurementClient` accept only the explicit in-memory API key typed into the Web UI — lost on every page refresh.

## Recent Fixes & Current State (Python 3.12.16 `.venv`)
- Rebuilt broken Python 3.14 `.venv` using Python 3.12.16 and reinstalled `requirements.txt`.
- Fixed `vendor2_beta_box_clean_table.pdf` missing `₹` glyph (`■`) by switching to `INR` and wrapped descriptions via ReportLab `Paragraph`.
- Upgraded `vendor4_delta_angled_ratecard*.png` to high-res TrueType rendering with zero truncation, accurate part labels, stitched composite image, and rendered-metadata alignment in `parse_vendor4_photo()`.
- Fixed numeric Excel baseline formatting + `load_skus_from_rfi_excel()` round-trip, Vendor 1 BOQ variance & duplicate tier tracking, Vendor 3 `PKG-SUP-01` separation into `extra_items`, Vendor 5 dynamic `usd_inr_rate` / MOQ / OOS UOMs, and removed stale `₹4.2 Cr` / `>5,000 units` / `PKG-003` hardcoded strings across UI, analytics, and copilot.
- Modularized both Streamlit (`app.py` slimmed from 457 → 165 lines + 6 `src/ui/` modules) and Hostinger static SPA (`index.html` split into `assets/styles.css`, `assets/data.js`, `assets/app.js`), adopted the light-canvas system from `UI - DESIGN.md`, collapsed Dataset Studio & sidebar by default, added **How to Use** pop-up modal to both UIs, and migrated all Streamlit `use_container_width=True` calls to `width="stretch"`.
- Completed visual responsive audit (1280px, 900px, 480px) and fixed header overlap, unified header card (`st.container(border=True)`), tab wrap/chevron/highlight artifacts, chart legends/donut 360° rendering (`animation: false`), sticky mobile topbar overlap, filename wrapping, and responsive column stacking breakpoints.
- Verified with `AppTest` (including clicking `? How to Use` dialog trigger with zero exceptions/warnings), JS VM syntax validation, and 11/11 passing tests in [tests/test_procurement_engine.py](file:///Users/akshaykumar/code/qgenerator/tests/test_procurement_engine.py).

## Testing & Validation
All unit and integration tests are in [tests/test_procurement_engine.py](file:///Users/akshaykumar/code/qgenerator/tests/test_procurement_engine.py), logged in [artifacts/logs/test_run.log](file:///Users/akshaykumar/code/qgenerator/artifacts/logs/test_run.log).

