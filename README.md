# RFx Quote Dataset Studio

A realistic B2B procurement RFx and heterogeneous vendor quotation generator built for **Streamlit** (with CLI support). Generates clean RFx packages, **multi-artifact vendor response packets** spanning corporate templates down to old-school local wholesalers (emails, Excel, PDF, Word, good/bad/combo rate-card photos, valid/expired certificates), isolated adversarial fixtures, and strictly separated exact-`Decimal` ground truth.

---

## Key Features

1. **Two Dynamic RFx Input Modes**
   - **Generate Brand-New RFx:** Category-based default SKU counts using **natural B2B trade numbers only** (`10, 12 [dozen], 15, 20, 25, 30, 50` — never odd primes like `17` or `23`), delivery office presets (Bangalore HQ, Mysore, Mumbai, Chennai), FY2025-26 historical anchors (3–5 new SKUs with no history, 1–2 with differing `last_quoted` vs `last_awarded`), 10-question compliance questionnaire, and a 4-tab `standard_template.xlsx`.
   - **Use My Existing RFx (Optional):** Upload or paste JSON, CSV, Markdown table, `.xlsx`, `.docx`, `.pdf`, or plain text with **any SKU count** (fewer, equal, or more than 25 — no 20-line truncation). Parsed RFx state persists across Steps 1–4 via durable non-widget session keys (with a **Clear RFx** button and Step 3 guard against accidental fallback). Embedded questions are answered per vendor using **AI** (styled to each vendor's archetype) with deterministic persona fallback when offline.

2. **Single Fixed Vendor Registry (`10` Hardcoded Suppliers)**
   - Defined in one file: [vendor_registry.py](file:///Users/akshaykumar/code/qgenerator/src/generator/vendor_registry.py) (`DEFAULT_VENDOR_COUNT = 5`).
   - Covers same-state, interstate, and international suppliers across `systematic_corporate`, `mid_tier_distributor`, `old_school_wholesaler`, `print_shop_ratecard`, and `international_exporter`.
   - Usual runs reuse fixed vendors; brand-new vendors are synthesized **only** when toggled (or for overflow beyond 10). Rough internal buyer notes stay strictly separate.

3. **Heterogeneous Multi-Artifact Vendor Packets & Image Realism**
   - Keep **Random / Auto-Mix** or explicitly choose packet types: `standard_excel_template`, `messy_excel_plus_email`, `clean_pdf_bundle`, `good_email_inline`, `bad_email_with_images`, `rate_card_pdf_or_photo`, `word_prose_bundle`, and `combo_everything`.
   - Image quality (`random` default, or `good` / `bad` / `combo`): crisp flat scan vs skewed phone photo with uneven shadow, mild blur, JPEG grain, rubber stamp, and handwritten markup.
   - All **20 messy edge cases** scheduled proportionally (rate-card rules, partial coverage, unit/currency mismatches, buried terms, relative clauses & multi-tag collisions, mixed units, rebates & qty breaks, ambiguous lead/validity, internal conflicts, spec deviations, freight/tolls, stale FX, cert/proof gaps, dupes/`[HIDDEN_ROW]`/subtotal, multi-doc bundle, substitutes, ~10x outliers, v2/amendment/SHA-256 dup, European comma decimals, prompt injection).

4. **Clean 4-Step Streamlit Flow & 3 Safe ZIP Downloads**
   - **Step 1 — RFx Setup** → **Step 2 — Vendors & Mix** → **Step 3 — Generate & Inspect** (live 7-stage status + email & image previews) → **Step 4 — Download & Iterate**.
   - Exports **3 strictly separated ZIP bundles**:
     1. `RFx_and_Vendor_Packets.zip` — evaluator-safe (`rfx/` + `vendors/vendor_*/`, zero buyer notes/ground truth)
     2. `Ground_Truth_and_Notes.zip` — scoring-only (`ground_truth/` + `vendors_master_and_notes.json`)
     3. `Complete_Benchmark_Bundle.zip` — everything including `adversarial/`.
   - Auto-archives prior runs into `vendor_dataset/archive/dataset_YYYYMMDD_HHMMSS_ffffff/`.

5. **Ephemeral Web-UI-Only API Keys (No `.env`)**
   - Supports **OpenAI** (default: `gpt-6.2-sol`), **Google Gemini**, **OpenRouter**, and **Ollama** (local). No `.env` file or environment variables are read; keys live strictly in session memory and clear on refresh.

---

## Quickstart

```bash
source .venv/bin/activate
.venv/bin/streamlit run app.py
```

### CLI Usage
```bash
# Default 5 fixed vendors, random packet mix & image quality
.venv/bin/python generator.py

# Custom run: 8 brand-new vendors, Mumbai plant, bad photos, deterministic seed
.venv/bin/python generator.py --num-vendors 8 --new-vendors --office MUM-RO --image-quality bad --seed 2026

# Existing RFx input
.venv/bin/python generator.py --mode quotes_for_existing_rfx --existing-rfx my_rfx.xlsx --num-vendors 4
```

### Tests
```bash
.venv/bin/pytest -v
```
Logs are saved to [artifacts/logs/test_run.log](file:///Users/akshaykumar/code/qgenerator/artifacts/logs/test_run.log) (31/31 passing).

---

## Agent-Ready API & MCP Server

Any AI agent (Antigravity, Claude, Cursor, LangGraph, OpenAI tool-calling agents, scripts, or `curl`) can run the generator without clicking through UI widgets.

### 1. Unified Single-Port Server (Streamlit UI at `/` + FastAPI at `/api`)
```bash
.venv/bin/python app.py
# or: .venv/bin/streamlit run app.py
# or: .venv/bin/uvicorn app:app --host 127.0.0.1 --port 8501
```
- UI: `http://localhost:8501/`
- Interactive Swagger UI: `http://localhost:8501/api/docs` (uses proxy-safe `./openapi.json`)
- OpenAPI 3.1 Schema: `http://localhost:8501/api/openapi.json`
- Health Probe: `http://localhost:8501/api/health`

**Streamlit Community Cloud URLs (bypassing the outer Cloud wrapper iframe):**
- UI: `https://qgenerator-akshay.streamlit.app/` (click the top-right `</>` button to open Swagger API docs in a new tab via proxy-safe `./api/docs`)
- Built-in Agent API OpenAPI (JSON): `https://qgenerator-akshay.streamlit.app/~/+/_stcore/agent/openapi.json`
- Built-in Remote MCP Server (Antigravity / MCP): `https://qgenerator-akshay.streamlit.app/~/+/_stcore/agent/mcp`
- REST Health Probe: `https://qgenerator-akshay.streamlit.app/~/+/api/health`
- REST OpenAPI 3.1 Schema: `https://qgenerator-akshay.streamlit.app/~/+/api/openapi.json`
- REST Interactive Swagger UI: `https://qgenerator-akshay.streamlit.app/~/+/api/docs`
- REST Presets: `https://qgenerator-akshay.streamlit.app/~/+/api/v1/presets`

> Note: Bare `/api/...` URLs without `/~/+/` are intercepted by Streamlit Community Cloud's own outer React wrapper shell (which calls `/api/v2/user/details` and `/api/v2/subdomain/user/details`), so always use `/~/+/api/...` (and `/~/+/_stcore/agent/...`) when calling the deployed Cloud app directly.

### Remote Antigravity MCP Config (Streamlit Community Cloud)
With `enableAgentApi = true` in `.streamlit/config.toml`, Antigravity can connect directly to the live deployed app:
```json
{
  "mcpServers": {
    "qgenerator-streamlit": {
      "serverUrl": "https://qgenerator-akshay.streamlit.app/~/+/_stcore/agent/mcp"
    }
  }
}
```

### 2. Headless Standalone API Server (No Streamlit UI)
```bash
.venv/bin/python api_server.py --host 127.0.0.1 --port 8000
```
Serves the identical `/api/v1/...`, `/api/docs`, and `/api/openapi.json` routes.

### 3. Domain MCP Server (Antigravity, Claude, Cursor)
```bash
# stdio transport (default for local MCP clients)
.venv/bin/python -m src.api.mcp_server

# Evaluator-only mode (omits get_ground_truth_section tool)
.venv/bin/python -m src.api.mcp_server --evaluator-only

# Remote Streamable HTTP transport
.venv/bin/python -m src.api.mcp_server --transport streamable-http --host 127.0.0.1 --port 8001
```
Example `mcp_config.json` entry for Antigravity / Claude / Cursor:
```json
{
  "mcpServers": {
    "rfx-quote-dataset-studio": {
      "command": "/Users/akshaykumar/code/qgenerator/.venv/bin/python",
      "args": ["-m", "src.api.mcp_server"],
      "cwd": "/Users/akshaykumar/code/qgenerator"
    }
  }
}
```
MCP tools exposed: `list_rfx_presets`, `generate_rfx_benchmark`, `get_run_status`, `list_runs`, `get_public_rfx`, `list_evaluator_files`, and `get_ground_truth_section` (omitted when `MCP_ENABLE_SCORING_TOOLS=false` or `--evaluator-only`).

### Quick REST Examples
```bash
# Discover presets & fixed vendors (buyer notes excluded)
curl http://localhost:8501/api/v1/presets

# Generate an isolated run synchronously (omit ?wait=true for async 202 polling)
curl -X POST "http://localhost:8501/api/v1/runs?wait=true" \
  -H "Content-Type: application/json" \
  -d '{"config":{"num_vendors":4,"sku_count":15,"seed":2026}}'

# Download evaluator-safe ZIP (no ground truth / buyer notes / adversarial)
curl -O http://localhost:8501/api/v1/runs/<run_id>/bundles/evaluator
```

### Security & Isolation Controls
- **Concurrent run isolation:** Every API/MCP run writes to `vendor_dataset/api_runs/<run_id>/` (32-hex UUID), leaving Streamlit's `vendor_dataset/` untouched.
- **Zero-leakage barrier:** `/api/v1/runs/{run_id}/rfx`, `/files`, and `/bundles/evaluator` never expose `ground_truth/`, `adversarial/`, `vendors_master_and_notes.json`, or `reference_base_inr_per_piece`.
- **Optional auth:** Set `API_KEY` env var to require `X-API-Key` / `Authorization: Bearer ...` and `SCORING_API_KEY` to require `X-Scoring-Key` on scoring/ground-truth endpoints.
- **Ephemeral LLM keys:** Pass per request via `X-LLM-API-Key` header only — never saved to `run_manifest.json` or logs.

---

## Output Structure
```text
vendor_dataset/
├── rfx/                         # rfx.json, line_items.json, historical_prices.json, questionnaire.json, standard_template.xlsx, org_profile_and_office.json
├── vendors/
│   ├── vendors_master_and_notes.json  # Profiles + SEPARATE rough buyer notes
│   └── vendor_<N>_<slug>/       # Multi-file quote packet (emails, xlsx, pdf, docx, png/jpg, neutral cert PDFs)
├── adversarial/                 # revised_v2 xlsx, 1-line email amendment, SHA-256 duplicate, prompt-injection eml
├── ground_truth/                # line_truth.json, qualification_truth.json, optimal_scenarios.json, manifests
├── RFx_and_Vendor_Packets.zip   # Evaluator-safe
├── Ground_Truth_and_Notes.zip   # Scoring-only
└── Complete_Benchmark_Bundle.zip
```
