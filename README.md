# Autonomous RFx Normalization & Interrogation Engine

An enterprise B2B SaaS application for strategic procurement teams. Ingests unstructured, multi-format vendor proposals (Excel, PDF, Word, 2-Part Angled Smartphone Photo, USD Email) generated synchronously from a **Master RFI Baseline Specification** (50-500 order volume range, diverse UOMs including Kg, Metre, Piece, Roll, Pack), normalizes rates into standard INR and UOMs, provides line-level visual audit proof, and enables natural language split-award interrogation.

---

## 🌟 Key Features

1. **Autonomous 6-File RFx & 5-Vendor Multi-Format Generator**:
   - **Master RFI Baseline Specification (6th File)**: Generates official enterprise RFI & BOQ (`rfi_baseline_specification.xlsx` & `rfi_procurement_prompt.txt`) establishing baseline item specifications, target quantities (50 - 500 units), standard UOMs (`Piece`, `Kg`, `Metre`, `Roll`, `Pack`), and bidding instructions.
   - **Synchronous Realistic Vendor Bids**: Generates 5 realistic vendor proposals responding to the RFI with realistic market noise:
     - **Vendor 1 (Excel)**: Custom headers, MOQs, BOQ quantity variances, freight terms, and volume tier duplicates.
     - **Vendor 2 (Vector PDF)**: Tabular rate card, BOQ quantities, MOQs, and buried footnote discount clause (*"5% Volume Discount if PO > 1,500 units"*).
     - **Vendor 3 (Word DOCX)**: Embedded table, prose SLA (*"100% quality replacement warranty"*), freight extra (~3%), and unrequested extra accessory line item.
     - **Vendor 4 (Angled Smartphone Photos)**: Physical rate card snapshots generated in **2 distinct parts** (`Part 1: Cartons & Tapes`, `Part 2: Films & Specialty`) with realistic perspective distortion.
     - **Vendor 5 (Raw USD Email)**: International export quote in USD ($) with flat ocean freight ($350) and out-of-stock unquoted lines (27/30 quoted).
   - **Zero-Latency In-Memory Caching & Instant Downloads**: Download any individual file directly or download the complete 6-file dataset as a ZIP bundle (`RFx_and_5_Vendor_Dataset.zip`).
   - **Auto-Archiving**: Automatically archives previous dataset runs into `vendor_dataset/archive/dataset_YYYYMMDD_HHMMSS/` upon generating a fresh set, while keeping datasets strictly out of git.

2. **Multimodal Extraction & Normalization Engine**:
   - Deterministic and vision-powered parsers extract structured line items, MOQs, freight terms, currency conversions, and commercial clauses.
   - Converts foreign currency quotes from USD ($) to INR (₹) at standard conversion rate (₹84.0/USD).

3. **Line-Level Visual Proof & Deal Auditability**:
   - Ground truth inspection drawer displaying exact verbatim snippets, page numbers, row coordinates, AI confidence scores, and raw 2-part rate card photo previews.

4. **Modular Light-Canvas UI & How-to-Use Popup Modal**:
   - Follows the crisp light-canvas design system defined in [UI - DESIGN.md](file:///Users/akshaykumar/code/qgenerator/UI%20-%20DESIGN.md) (white canvas, `#1C1C1E` black-pill primary CTAs, restrained `#FFD02F` brand mark, `#4262FF` focus/link accents, pastel semantic chips, hairline borders).
   - Compact layout with collapsed-by-default sidebar and **Dataset Studio** expander so KPIs and the 30-SKU comparison matrix appear immediately above the fold without wasted space.
   - Built-in **How to Use** pop-up modal (`@st.dialog` in Streamlit, accessible overlay modal with `Esc`/backdrop close in the static web app) accessible from the header bar and sidebar.

5. **AI-Powered Dataset Generation, Feedback & Web-UI-Only Ephemeral API Keys**:
   - Pluggable support for **OpenAI** (default: `gpt-6.2-sol`), **Google Gemini**, **OpenRouter**, and **Ollama** (Local).
   - Built-in model catalogs live in [settings.py](file:///Users/akshaykumar/code/qgenerator/src/config/settings.py), plus custom model string entry in the sidebar.
   - Selected provider and model power **fresh catalog generation**, **natural-language feedback mutation** (with Pydantic validation and deterministic category-scoped fallback), and **matrix interrogation**.
   - **No `.env` & Strictly Ephemeral API Keys**: There is no `.env` file and no environment variable lookup. Only the API key entered directly in the Web UI is used — it stays strictly in memory for the current session and clears on every refresh.

---

## 🚀 Quickstart Guide

### 1. Environment Setup
```bash
# Create and activate virtual environment
python3 -m venv .venv
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### 2. Launch Web Application (Local Streamlit)
No `.env` file is required or used. Launch Streamlit directly and optionally paste your API key in the sidebar (cleared on every refresh):
```bash
.venv/bin/streamlit run app.py
```
Open your browser at `http://localhost:8501`.

### 4. Deploy to Hostinger
The repository is 100% Hostinger-compatible out of the box:
- **Hostinger Standard Git Deployment**: Hostinger automatically serves [index.html](file:///Users/akshaykumar/code/qgenerator/index.html) (with [index.php](file:///Users/akshaykumar/code/qgenerator/index.php) and [.htaccess](file:///Users/akshaykumar/code/qgenerator/.htaccess) fallbacks) directly at your domain (e.g. `qgenerator.elimenots.xyz`) with zero server configuration and zero 403 errors.

### 5. Run Automated Tests
```bash
.venv/bin/pytest -v
```

---

## ⚙️ Model Provider Reference

| Provider | Default Models | Auth |
| :--- | :--- | :--- |
| **OpenAI (Default)** | `gpt-6.2-sol`, `gpt-6.1-sol`, `gpt-6-sol`, `gpt-5.6-sol`, `gpt-6.3-astra`, `gpt-6.1-terra`, `gpt-6-luna`, `gpt-4o`, `gpt-4o-mini` | Session-only key entered in Web UI |
| **Google Gemini** | `gemini-2.5-flash`, `gemini-2.5-pro`, `gemini-1.5-pro`, `gemini-1.5-flash` | Session-only key entered in Web UI |
| **OpenRouter** | `anthropic/claude-3.5-sonnet`, `deepseek/deepseek-r1`, `meta-llama/llama-3.3-70b-instruct` | Session-only key entered in Web UI |
| **Ollama (Local)** | `llama3.2`, `mistral`, `qwen2.5:7b`, `deepseek-r1:8b` | Local endpoint (`http://localhost:11434/v1`), no key needed |
| **Custom Model** | Any free-form model ID in sidebar | Session-only key entered in Web UI |
| **Offline Mode** | Fallback Deterministic Engine | No key required |

---

## 📁 Repository Structure
```
qgenerator/
├── app.py                     # Slim Streamlit orchestrator
├── index.html                 # Modular Hostinger SPA entrypoint
├── assets/
│   ├── styles.css             # Light-canvas design-system CSS (UI - DESIGN.md)
│   ├── data.js                # Master 30-SKU catalog & generator
│   └── app.js                 # SPA UI controller, modals & copilot
├── src/
│   ├── config/settings.py     # App settings & dynamic multi-provider model loader
│   ├── generator/packaging_generator.py # Master RFI & 5-Vendor Document Generator
│   ├── extractor/
│   │   ├── multimodal_engine.py # Multimodal routing engine
│   │   └── local_parsers.py     # Deterministic parsers with line-level proof
│   ├── analytics/
│   │   ├── matrix_builder.py    # Side-by-side normalizer & deal totals
│   │   └── optimizer.py         # Split-award L1 mathematical solver
│   ├── models/schemas.py        # Pydantic data schemas
│   ├── tools/llm_client.py      # Unified LLM provider client (Gemini/OpenAI/OpenRouter/Ollama)
│   └── ui/
│       ├── styles.py          # Light-canvas CSS tokens & header markup
│       ├── sidebar.py         # Compact sidebar config (Pydantic SidebarConfig)
│       ├── how_to_use.py      # @st.dialog How-to-Use popup modal
│       ├── dataset_panel.py   # Collapsed-by-default Dataset Studio bar
│       ├── components.py      # KPI strip, artifact cards, 3-col proofs, charts
│       └── views.py           # Tab renderers (Matrix, Audit, Terms, Copilot)
├── tests/
│   └── test_procurement_engine.py # Complete test suite
├── artifacts/
│   ├── plan_*.md                # Planning & implementation artifacts
│   └── logs/test_run.log        # Test execution logs
└── vendor_dataset/              # Generated RFI & vendor proposals (git-ignored)
```
