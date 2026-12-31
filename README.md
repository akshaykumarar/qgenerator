# RFx Quote Dataset Studio

A realistic B2B procurement RFx and vendor quotation generator built for **Streamlit**, **CLI**, **FastAPI**, and **MCP**. Produces clean RFx packages, multi-artifact vendor response packets, isolated adversarial fixtures, and strictly separated exact-`Decimal` ground truth.

---

## Key Capabilities

### 1. RFx Generation & Input Parsing
- **Generate Brand-New RFx:**
  - Uses category-based natural B2B SKU counts (`10, 12, 15, 20, 25, 30, 50` — no odd primes).
  - Assigns every SKU a **random, strictly unique** `annual_qty` from a 116-value trade pool (multiples of `10`, `12`, or `25`), jittered within each SKU’s realistic scale band (`0.4×–2.0×` of seed qty) and deterministic per `seed`.
  - Ships calibrated Indian B2B corrugated & packaging baseline prices (`₹68–₹95/kg` plain corrugated board, higher for print/die-cut/specialty items) plus FY2025-26 historical anchors (3–5 new SKUs with no history, 1–2 with differing `last_quoted` vs `last_awarded`), a 10-question compliance questionnaire, and a 4-tab `standard_template.xlsx`.
- **Use My Existing RFx (Optional):**
  - Accepts JSON, CSV, Markdown table, `.xlsx`, `.docx`, `.pdf`, or plain text with **any SKU count** (no 20-line cap).
  - **Preserves explicit user-supplied quantities verbatim** — including inline plain-text expressions like `"5000 pcs"` or `"qty: 2,500"`.
  - Extracts `"Pack of N"` / `"N pcs/pack"` into `pack_size` without confusing bundle size with order quantity.
  - Synthesizes unique random trade quantities and category-realistic INR reference prices **only** for lines missing explicit qty/pricing (never flat `100` or `₹50.00`).
  - Persists parsed state across Steps 1–4 via durable non-widget session keys (with **Clear RFx** and a Step 3 empty-input guard).

### 2. Vendor Packets & Output Mix
- **Single Fixed Vendor Registry (`10` suppliers):** Defined in [vendor_registry.py](file:///Users/akshaykumar/code/qgenerator/src/generator/vendor_registry.py) (`DEFAULT_VENDOR_COUNT = 5`). Synthesizes brand-new vendors only on demand or overflow beyond 10. Buyer internal notes stay strictly separated.
- **Non-AI Auto-Mix (Default without active API key):** Generates **structured Excel (`.xlsx`), vector PDF (`.pdf`), and clean inline email text (`.eml`)** only — no images or Word docs.
- **AI / Custom Output Mix:** Unlocks all 8 packet formats (`standard_excel_template`, `messy_excel_plus_email`, `clean_pdf_bundle`, `good_email_inline`, `bad_email_with_images`, `rate_card_pdf_or_photo`, `word_prose_bundle`, `combo_everything`), image quality controls (`random` / `good` / `bad` / `combo`), and persona-styled AI Q&A.
- **Commercial Realism:**
  - `pack_size` and `moq` stay bounded by `annual_qty`; `uom == "Pack"` items (e.g., `CP-029`, Pack of 100) are never double-multiplied on `per_pack` quotes.
  - Corrugated rate-card rules stay consistent across image, docx, and email renderers (`3-Ply Plain ₹68/kg | 5-Ply Plain ₹72/kg | Printed +₹6/kg | Die-Cut +₹8/kg`).
  - Hidden stale draft rows scale relative to the quoted line (`~1.18×`) instead of hardcoded placeholders.
  - Covers the 20 procurement edge cases proportionally (applicable subset in non-AI mode; full coverage with AI/custom formats).

### 3. 4-Step Streamlit Flow & 3 Safe ZIP Bundles
- **Step 1 — RFx Setup** → **Step 2 — Vendors & Mix** → **Step 3 — Generate & Inspect** (7-stage progress + inline previews) → **Step 4 — Download & Iterate**.
- Exports three strictly separated ZIPs:
  1. `RFx_and_Vendor_Packets.zip` — evaluator-safe (`rfx/` + `vendors/vendor_*/` only)
  2. `Ground_Truth_and_Notes.zip` — scoring-only (`ground_truth/` + `vendors_master_and_notes.json`)
  3. `Complete_Benchmark_Bundle.zip` — full bundle including `adversarial/`
- Auto-archives prior runs to `vendor_dataset/archive/dataset_YYYYMMDD_HHMMSS_ffffff/`.

### 4. Ephemeral Web-UI API Keys (No `.env`)
- Supports **OpenAI** (default: `gpt-6.2-sol`), **Google Gemini**, **OpenRouter**, and **Ollama** (local). Keys stay strictly in session memory and clear on refresh.

---

## Quickstart

```bash
source .venv/bin/activate
.venv/bin/streamlit run app.py
```

### CLI
```bash
# Default: 5 fixed vendors, non-AI structured Excel/PDF/email auto-mix
.venv/bin/python generator.py

# Deterministic 50-SKU run with custom output types and bad phone photos
.venv/bin/python generator.py --num-vendors 8 --sku-count 50 --packet-mix standard_excel_template,bad_email_with_images --image-quality bad --seed 2026

# Existing RFx input
.venv/bin/python generator.py --mode quotes_for_existing_rfx --existing-rfx my_rfx.xlsx --num-vendors 4
```

### Tests
```bash
.venv/bin/pytest -v 2>&1 | tee artifacts/logs/test_run.log
```
Current status: **39/39 passing** (logged in [artifacts/logs/test_run.log](file:///Users/akshaykumar/code/qgenerator/artifacts/logs/test_run.log)).

---

## Agent-Ready API & MCP Server

### 1. Unified Single-Port Server (UI at `/` + FastAPI at `/api`)
```bash
.venv/bin/python app.py
# or: .venv/bin/uvicorn app:app --host 127.0.0.1 --port 8501
```
- UI: `http://localhost:8501/`
- Swagger UI: `http://localhost:8501/api/docs` (proxy-safe `./openapi.json`)
- OpenAPI 3.1: `http://localhost:8501/api/openapi.json`
- Health: `http://localhost:8501/api/health`

**Streamlit Community Cloud URLs** (use `/~/+/` to bypass Cloud’s outer React shell):
- UI: `https://qgenerator-akshay.streamlit.app/` (top-right `</>` opens `./api/docs`)
- Built-in Agent API OpenAPI / Remote MCP: `/~/+/_stcore/agent/openapi.json`, `/~/+/_stcore/agent/mcp`
- FastAPI: `/~/+/api/health`, `/~/+/api/openapi.json`, `/~/+/api/docs`, `/~/+/api/v1/presets`

```json
{
  "mcpServers": {
    "qgenerator-streamlit": {
      "serverUrl": "https://qgenerator-akshay.streamlit.app/~/+/_stcore/agent/mcp"
    }
  }
}
```

### 2. Headless Standalone API
```bash
.venv/bin/python api_server.py --host 127.0.0.1 --port 8000
```

### 3. Domain MCP Server (`stdio` / `streamable-http`)
```bash
.venv/bin/python -m src.api.mcp_server
.venv/bin/python -m src.api.mcp_server --evaluator-only
.venv/bin/python -m src.api.mcp_server --transport streamable-http --host 127.0.0.1 --port 8001
```
Tools: `list_rfx_presets`, `generate_rfx_benchmark`, `get_run_status`, `list_runs`, `get_public_rfx`, `list_evaluator_files`, and `get_ground_truth_section` (omitted when `--evaluator-only` / `MCP_ENABLE_SCORING_TOOLS=false`).

### REST Examples
```bash
curl http://localhost:8501/api/v1/presets

curl -X POST "http://localhost:8501/api/v1/runs?wait=true" \
  -H "Content-Type: application/json" \
  -d '{"config":{"num_vendors":4,"sku_count":15,"seed":2026}}'

curl -O http://localhost:8501/api/v1/runs/<run_id>/bundles/evaluator
```

### Security & Isolation
- Concurrent API/MCP runs write to `vendor_dataset/api_runs/<run_id>/` (32-hex UUID), leaving Streamlit’s `./vendor_dataset/` untouched.
- Evaluator routes never expose `ground_truth/`, `adversarial/`, `vendors_master_and_notes.json`, or `reference_base_inr_per_piece`.
- Optional `API_KEY` (`X-API-Key` / Bearer) and `SCORING_API_KEY` (`X-Scoring-Key`); per-request `X-LLM-API-Key` stays in memory only.

---

## Output Layout
```text
vendor_dataset/
├── rfx/                         # rfx.json, line_items.json, historical_prices.json, questionnaire.json, standard_template.xlsx, org_profile_and_office.json
├── vendors/
│   ├── vendors_master_and_notes.json  # Profiles + SEPARATE confidential buyer notes
│   └── vendor_<N>_<slug>/             # Multi-file quote packet (xlsx / pdf / eml; optional docx & images in AI/custom mode)
├── adversarial/                 # revised_v2 xlsx, 1-line amendment, SHA-256 dup, prompt-injection eml
├── ground_truth/                # line_truth.json, qualification_truth.json, optimal_scenarios.json, manifests
├── RFx_and_Vendor_Packets.zip   # Evaluator-safe
├── Ground_Truth_and_Notes.zip   # Scoring-only
└── Complete_Benchmark_Bundle.zip
```
