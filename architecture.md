# Architecture & Technical Design: Autonomous RFx Intelligence Engine

## 1. System Architecture Overview

```mermaid
flowchart TD
    subgraph Data Generation ["Synchronous RFx Specification & 5-Vendor Generator"]
        RFI[6th Master RFI Specification: Excel & Prompt\nVolumes: 50-500 | UOMs: Kg, Metre, Piece, Roll, Pack]
        G[Multi-Format Noise Injector] --> |Auto-Archive Prior Runs| ARC[vendor_dataset/archive/timestamp/]
        G --> |In-Memory Python Cache| MEM[_DATASET_CACHE Bytes]
        RFI --> G
        G --> D1[Vendor 1: Custom Excel .xlsx\nMOQs, BOQ variances, freight notes]
        G --> D2[Vendor 2: Vector PDF .pdf\n5% Volume Footnote, BOQ table]
        G --> D3[Vendor 3: Word .docx\n100% SLA warranty, 3% freight, Extra Item]
        G --> D4[Vendor 4: 2-Part Angled Photos .png\nDual rate cards with homography skew]
        G --> D5[Vendor 5: Raw USD Email .txt\nUSD $ quotes, flat $350 freight, 3 unquoted OOS]
        MEM --> DL[ZIP & Individual File Downloads]
    end

    subgraph Multimodal Extraction ["Multimodal Normalization & Ingestion"]
        D1 --> E1[Excel Parser / Gemini Vision]
        D2 --> E2[PDF Tabular & Footnote Extractor]
        D3 --> E3[Word Prose SLA & Table Extractor]
        D4 --> E4[Homography Unwarp & OCR Vision]
        D5 --> E5[USD FX Normalizer & OOS Flagging]
    end

    subgraph Analytical Core ["Analytics & Split-Award Optimization"]
        E1 & E2 & E3 & E4 & E5 --> M[Normalized Comparison Matrix]
        M --> L1[L1 Lowest Quote Selector]
        M --> F[Footnote & Volume Discount Evaluator]
        M --> OPT[Split-Award Allocation Optimizer]
    end

    subgraph AI Interrogation & UI ["B2B SaaS Experience & Copilot"]
        M & OPT --> UI1[Side-by-Side Matrix UI]
        M & OPT --> UI2[Line-Level Visual Proof Drawer]
        M & OPT --> UI3[Footnote & SLA Intelligence Matrix]
        M & OPT --> COPILOT[Unified Multi-Provider Copilot\n(Gemini / OpenAI / OpenRouter / Ollama)]
    end
```

## 2. Master RFI Specification & Multimodal Bid Standards
1. **Master RFI Baseline Specification (6th File)**: Generates `rfi_baseline_specification.xlsx` & `rfi_procurement_prompt.txt` with target order volumes in the **50 to 500** unit range, standard UOMs (`Kg`, `Metre`, `Piece`, `Roll`, `Pack`), and technical bidding instructions.
2. **Vendor 1 (Excel)**: Normalizes non-standard headers (`Item Ref`, `Packaging Specification`, `Rate per Unit (INR)`), sheet notes (`Excludes 18% GST`), MOQ constraints, and BOQ volume offerings.
3. **Vendor 2 (PDF)**: Tabular parsing + buried footnote discount clause (`5% Volume Discount applied to Total PO Value if order quantity exceeds 1,500 units`).
4. **Vendor 3 (Word)**: Extracts structured items from Word tables + prose commercial clauses (`100% quality replacement warranty`, `Freight extra at ~3%`), plus handles unrequested extra accessory items (`PKG-SUP-01`).
5. **Vendor 4 (2-Part Angled Photos)**: Dual-part smartphone photos (`Part 1` and `Part 2`) with perspective correction via 4-point homography transform matrix + Vision OCR coordinate bounding.
6. **Vendor 5 (Email)**: Converts foreign currency quotes from USD ($) to INR (₹) at standard conversion rate (₹84.0/USD), flags out-of-stock unquoted items, and parses ocean freight clauses ($350).

## 3. Data Model Architecture (Pydantic V2)
- `StandardSKU`: Master catalog packaging item with 50-500 order volume, diverse UOMs, and internal baseline.
- `LineProof`: Line-level ground truth trace (snippet, page/row, confidence score, bounding box, normalization math).
- `VendorLineItem`: Individual quoted line item linked to its audit `LineProof`, with MOQ and lead time attributes.
- `CommercialTerms`: Extracted SLAs, warranties, freight rules, and footnote volume discounts.
- `VendorBidResponse`: Complete parsed vendor proposal with parsing status and extraction latency.
- `RFxComparisonRow`: Matrix row comparing all 5 vendors side-by-side with L1 lowest rate badge and price spread.
- `SplitAwardSummary`: Sourcing optimization recommendation with vendor spend and line allocation distributions.

## 4. Multi-Provider LLM Generation & Ephemeral Key Architecture
The system supports pluggable LLM backends via [UnifiedProcurementLLM](file:///Users/akshaykumar/code/qgenerator/src/tools/llm_client.py):
- **Default Provider & Model**: `openai` / `gpt-6.2-sol` (reasoning-tier Sol/Astra models omit explicit `temperature` in Chat Completions calls).
- **Google Gemini / OpenAI / OpenRouter / Ollama**: Built-in model catalogs in [settings.py](file:///Users/akshaykumar/code/qgenerator/src/config/settings.py) plus free-form custom model input strings in the Web UI.
- **AI Data Generation & Feedback**: `generate_catalog_with_ai()` and `apply_feedback_with_ai()` validate structured JSON outputs via Pydantic (`GeneratedCatalogResponse`) before feeding the document generators, with deterministic fallback when offline or on error.
- **No `.env` & Web-UI-Only Ephemeral Keys**: `.env` and `.env.example` are removed. `AppSettings` is a plain Pydantic `BaseModel` with zero API key fields and zero env-var loading. `UnifiedProcurementLLM` and `GeminiProcurementClient` accept only the explicit in-memory key entered in the Web UI (cleared on every refresh).
- **Document Rendering Quality**:
  - `rfi_baseline_specification.xlsx` stores baseline rates as numeric floats (`#,##0.00`) and supports round-trip loading via `load_skus_from_rfi_excel()`.
  - `vendor2_beta_box_clean_table.pdf` uses ASCII `INR` labels (avoiding Helvetica missing `₹` glyphs) and ReportLab `Paragraph` cells (zero mid-word truncation).
  - `vendor4_delta_angled_ratecard*.png` renders high-res TrueType cards (`p1`, `p2`) with word-wrapped full descriptions and stitches both into the composite `vendor4_delta_angled_ratecard.png`.
  - `vendor5_epsilon_global_raw_email.txt` uses configurable `usd_inr_rate`, real MOQ parsing, and real SKU UOMs on OOS lines.

## 5. Hostinger Web Deployment & Modular UI Architecture
- **Design System ([UI - DESIGN.md](file:///Users/akshaykumar/code/qgenerator/UI%20-%20DESIGN.md))**: Both the Streamlit and static web UIs share a crisp light-canvas system (`#FFFFFF` canvas, `#F7F8FA` surface, `#1C1C1E` black-pill primary CTAs, restrained `#FFD02F` brand mark, `#4262FF` focus/links, pastel semantic tags, hairline borders, compact zero-waste spacing).
- **Modular Streamlit UI (`src/ui/`)**:
  - `styles.py` — Design tokens, compact CSS, HTML-escaped header bar (retains `SLATE_CSS` alias).
  - `sidebar.py` — Compact configuration sidebar returning Pydantic `SidebarConfig` (no stock photo).
  - `how_to_use.py` — Native `@st.dialog` 4-step **How to Use** pop-up modal.
  - `dataset_panel.py` — Collapsed-by-default Dataset Studio expander keeping KPIs and Matrix above the fold.
  - `components.py` — Slim 4-card KPI strip, 3x2 compact artifact download grid, responsive 3-column proof cards, light-canvas Plotly charts.
  - `views.py` — Single-responsibility tab view renderers (`Matrix`, `Audit`, `Commercial`, `Copilot`).
  - `app.py` — Slim orchestrator (`initial_sidebar_state="collapsed"`, unified bordered topbar card), `.streamlit/config.toml` aligned to light theme.
  - Responsive layout rules across `1024px` (2-up) and `640px` (1-up) breakpoints with safe tab wrapping (BaseWeb overflow chevrons/highlight bar hidden), `padding-top: 3.75rem` clearing Streamlit's fixed chrome, and bottom-legend Plotly charts.
- **Modular Hostinger Static SPA**:
  - `index.html` (semantic shell with accessible `guide-modal` and `audit-modal`), `assets/styles.css` (responsive breakpoints, non-sticky mobile topbar, horizontally scrollable `min-width: 880px` matrix), `assets/data.js` (`window.RFxData`), and `assets/app.js` (`window.RFxApp` with `escapeHtml()` XSS hardening, instant 360° Chart.js rendering, and ephemeral key handling), served with [index.php](file:///Users/akshaykumar/code/qgenerator/index.php) and [.htaccess](file:///Users/akshaykumar/code/qgenerator/.htaccess) MIME rules.


