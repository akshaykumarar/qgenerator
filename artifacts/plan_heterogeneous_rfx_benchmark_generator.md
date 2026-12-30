# Updated Plan: Realistic B2B RFx & Old-School Heterogeneous Vendor Quote Generator

**Task ID:** `heterogeneous_rfx_benchmark_generator`  
**Product Focus:** Pure **Streamlit data generator** (randomness + natural-language feedback) producing realistic RFx packages, **multi-artifact heterogeneous vendor response packets** (corporate to old-school local wholesaler), adversarial fixtures, and strictly separated exact-decimal ground truth. Downstream evaluation/optimization dashboards are intentionally out of scope.

---

## 1. Key Changes From Prior Plan (Based on Your Input)

1. **Clean single pipeline (no redundant legacy branch):** Retire the old hardcoded 5-vendor-only generation path in favor of one unified, modular generator pipeline powering the Streamlit app and CLI.
2. **Natural B2B trade numbers only:** Default SKU count depends on category (e.g., `20`, `25`, `30`; never `17` or `23`). Every `pack_size`, `annual_qty`, `moq`, and `qty_break` snaps strictly to real trade increments (`6, 10, 12 [dozen], 15, 16, 20, 24, 25, 30, 50, 100, 120, 150, 200, 250, 500, 1000, 2000, 5000...`).
3. **Streamlit-first & untouched hosting:** Keep [app.py](file:///Users/akshaykumar/code/qgenerator/app.py), [.streamlit/config.toml](file:///Users/akshaykumar/code/qgenerator/.streamlit/config.toml), and the light-canvas design system from [UI - DESIGN.md](file:///Users/akshaykumar/code/qgenerator/UI%20-%20DESIGN.md) clean, responsive, and warning-free (`width="stretch"`). Do not alter static Hostinger files (`index.html`, `assets/*`).
4. **Fixed single-file vendor registry:** Hardcode a realistic default roster of vendors (corporate, mid-tier distributor, old-school local wholesaler, print shop, interstate, international) in **one dedicated file**: `src/generator/vendor_registry.py`. Usual generation reuses these fixed vendors; brand-new vendors are generated **only** when the user explicitly toggles `"Generate New Vendors"` (or requests more vendors than exist in the registry).
5. **Pre-generation controls for vendor count & output types:** Explicitly ask for **vendor count** (`1..N`, no upper cap) and **output packet types** (selectable per-vendor or portfolio-wide, defaulting to `"Random / Auto-Mix"`).
6. **Optional RFx upload + AI question answering:** Users can optionally upload/paste an existing RFx (JSON, Markdown, CSV, `.xlsx`, `.pdf`, `.docx`, or plain text). Any embedded questions/questionnaire items are answered per vendor using **AI (`UnifiedProcurementLLM`)** styled to each vendor's archetype (corporate formal, terse/partial old-school wholesaler, international exporter) — with deterministic persona-aware fallback when no API key is active.
7. **True multi-file old-school vendor packets:** Instead of 1 file per vendor, each vendor delivers a realistic **packet** combining:
   - Good/clean email with full inline details (`.eml`/`.txt`)
   - Bad/casual old-school email (typos, shorthand, colloquial phrasing, forwarded headers, mixed units, incomplete answers) **with embedded/attached images**
   - Image quality modes: **`good`** (crisp flat scan), **`bad`** (skewed phone photo, uneven lighting/shadow, mild blur, JPEG grain, paper stamp/handwritten-style markup), or **`combo`** (e.g., clean page 1 + bad page 2)
   - Attachments: `.xlsx` (standard 4-tab or chaotic custom), `.pdf` (vector, multi-rule rate-card, scanned-image PDF, valid/expired certs), `.docx` (prose/letterhead/addendum), and **combo of everything**.
8. **Clean 4-step linear UI flow (no scattered controls):** Replace scattered expanders/tabs with a guided, step-by-step Streamlit workflow.

---

## 2. Clean 4-Step Product Flow (Streamlit UX)

```mermaid
flowchart LR
    S1["Step 1: RFx Setup\n(New RFx or Upload Existing\n+ Category + Office + Trade Count)"] --> S2["Step 2: Vendors & Outputs\n(Vendor Count + Fixed vs New\n+ Packet Mix / Random + Edge Cases)"]
    S2 --> S3["Step 3: Generate & Preview\n(Live Pipeline Steps + Folder Tree\n+ Email/Table/Image Thumbnails)"]
    S3 --> S4["Step 4: Download & Iterate\n(3 Safe ZIPs + File Downloads\n+ Feedback Re-Generate)"]
```

- **Step 1 — RFx Setup**
  - Mode selector: **`Generate New RFx`** | **`Use My RFx (Optional)`**
  - If *Generate New*: Category (`Corrugated Packaging` default, plus Industrial Consumables / MRO / Office & Print), Org Profile (`Sample Company Private Limited`, `INR`, `30` days), Delivery Office preset (Bangalore HQ, Mysore, Mumbai, Chennai, or Custom), Natural SKU Count picker (`10 / 12 / 15 / 20 / 25 / 30 / 50` — default set by category, never odd primes), Optional Seed, Optional Feedback Prompt (e.g., `"focus on heavy 5-ply export cartons"`).
  - If *Use My RFx*: Upload `.xlsx`/`.pdf`/`.docx`/`.csv`/`.json`/`.md`/`.txt` **or** paste raw text/table; shows instant parsed preview of detected **Line Items** and **Questions** (with warning banner if optional fields like nominal weight or historical prices are missing).
- **Step 2 — Vendors & Output Packet Mix**
  - **Vendor Count:** integer input (`min=1`, **no upper limit**; defaults to fixed count `5`).
  - **Vendor Source:** `Use Fixed Registry (Default)` vs `Generate New Vendors` (checkbox/toggle). Shows preview chips of selected vendors (origin city/state/country, route auto-tag: `same_state` / `interstate` / `international`, business archetype).
  - **Output Packet Types:** `Random / Auto-Mix (Default)` **or** `Customize`:
    - Multi-select or compact per-vendor matrix for packet style:
      - `standard_excel_template` (4-tab clean `.xlsx`)
      - `messy_excel_plus_email` (custom `.xlsx` + cover email)
      - `clean_pdf_bundle` (vector `.pdf` + certs)
      - `good_email_inline` (all details cleanly in email body)
      - `bad_email_with_images` (casual/messy email + image attachments; quality: `good` | `bad` | `combo` | `random`)
      - `rate_card_pdf_or_photo` (multi-rule rate card PDF/PNG; quality: `good` | `bad` | `combo` | `random`)
      - `word_prose_bundle` (`.docx` + addendum + email)
      - `combo_everything` (email + conflicting Excel + PDF cert + angled photo + Word note)
  - **Edge-Case Profile:** `balanced` | `hard_adversarial` | `clean_template_mix`
  - **Options:** Include Adversarial Folder (`revised_v2`, amendment email, SHA-256 duplicate, prompt-injection `.txt`), Include Ground Truth (`true` default, strictly separated), AI Enrichment & Q&A toggle (auto-enabled when user enters an ephemeral API key in sidebar or selects Ollama).
- **Step 3 — Generate & Inspect**
  - Single clear primary button: **`Generate Dataset Package`**.
  - Live `st.status` pipeline showing exact stage progress:
    1. Build/Parse RFx + `standard_template.xlsx`
    2. Select/Synthesize Vendors & Auto-Classify Routes
    3. Plan Packet Mix, Image Quality & 20 Edge Cases
    4. Answer RFx Questions (AI or Deterministic Persona Fallback)
    5. Render Heterogeneous Multi-File Packets + Images + PDFs
    6. Generate Adversarial Fixtures (`adversarial/`)
    7. Compute Exact-`Decimal` Ground Truth & Run Integrity Checks
  - Clean 4-tab **Inspection Preview** (read-only sanity check of generated files — NOT a full sourcing analytics app):
    - `RFx & Template` (line items, historical anchors, 10 questions)
    - `Vendor Packets` (pick a vendor → view archetype, email body preview, attached file list, **actual rendered good/bad/combo image previews**, certificate status)
    - `Adversarial` (preview `v2` delta, 1-line amendment, SHA-256 duplicate hash match, prompt-injection file)
    - `Ground Truth` (strictly separated toggle/warning: canonical statuses, flags, qualification pass/fail, exact Decimal totals & optimal scenarios — hidden if `include_ground_truth=False`)
- **Step 4 — Download & Iterate**
  - **3 Separate One-Click ZIP Bundles** (prevents accidentally uploading ground truth into a procurement evaluator!):
    1. **`RFx_and_Vendor_Packets.zip`** (`rfx/` + `vendors/vendor_<N>/` — evaluator-safe, zero buyer notes or ground truth)
    2. **`Ground_Truth_and_Notes.zip`** (`ground_truth/` + `vendors/vendors_master_and_notes.json`)
    3. **`Complete_Benchmark_Bundle.zip`** (everything + `adversarial/`)
  - Per-file download drawer for targeted testing.
  - **Feedback / Iterate Bar:** e.g., `"raise paper prices 12%"`, `"make 2 more vendors old-school with bad photos"`, `"switch delivery office to Mumbai"` → archives prior run cleanly to `vendor_dataset/archive/dataset_YYYYMMDD_HHMMSS_ffffff/` and regenerates!

---

## 3. Data & Output Folder Structure

```text
vendor_dataset/
├── rfx/
│   ├── org_profile_and_office.json
│   ├── rfx.json                      # Header, terms, FX rates, TCO knobs, route rules
│   ├── line_items.json               # Natural SKU count, multi-tag overlaps, null/stated weights
│   ├── historical_prices.json        # FY2025-26 anchors (3–5 new SKUs, 1–2 quoted vs awarded diffs)
│   ├── questionnaire.json            # 10 standard questions (or parsed from user RFx)
│   └── standard_template.xlsx        # 4 tabs: Instructions, Vendor Info & Terms, Line Items Quote, Questionnaire
├── vendors/
│   ├── vendors_master_and_notes.json # Vendor profiles + SEPARATE rough internal buyer notes
│   ├── vendor_1_<slug>/              # e.g., standard_template.xlsx, cover_email.eml, certs/
│   ├── vendor_2_<slug>/              # e.g., messy_quote.xlsx, cover_email.eml, terms_addendum.docx, certs/
│   ├── vendor_3_<slug>/              # e.g., casual_email.eml, photo_ratecard_p1.png (bad), photo_p2.png (good)
│   └── vendor_N_<slug>/              # Scales cleanly to any N >= 1 (no upper limit)
├── adversarial/                      # Excluded from baseline vendor set
│   ├── revised_v2_<slug>.xlsx        # Full revised file changing 3–5 lines
│   ├── amendment_<slug>.eml          # Short 1-line partial email amendment
│   ├── duplicate_replay_<slug>.xlsx  # Exact SHA-256 byte-for-byte duplicate
│   └── prompt_injection_untrusted.eml
└── ground_truth/                     # STRICTLY SEPARATE (never referenced inside vendor files!)
    ├── line_truth.json               # Exact Decimal base/freight/landed/TCO + status + flags
    ├── qualification_truth.json      # qualified | disqualified + exact fail/warn reasons
    ├── optimal_scenarios.json        # Cheapest qualified, max-2 qualified, single qualified, rebate check
    ├── edge_case_manifest.json       # Which of the 20 edge cases live where (+ deferred if small N)
    └── adversarial_manifest.json     # SHA-256 hashes, v2 deltas, injection markers
```

---

## 4. Detailed Architecture & Modules

### Single-Source-of-Truth Files
| Module | Responsibility |
| :--- | :--- |
| `src/generator/vendor_registry.py` | **ONE hardcoded file** holding the fixed default vendor roster (`FIXED_VENDORS`, 12+ richly profiled companies across same-state, interstate, and international origins, spanning `systematic_corporate`, `mid_tier_distributor`, `old_school_wholesaler`, `print_shop_ratecard`, and `international_exporter`), `DEFAULT_VENDOR_COUNT = 5`, plus separate `FIXED_BUYER_NOTES` dictionary. Overflow synthesis helper runs *only* when user asks for new vendors or `num_vendors > len(FIXED_VENDORS)`. |
| `src/generator/presets.py` | Natural B2B trade number constants (`TRADE_PACK_SIZES`, `TRADE_QUANTITIES`, `TRADE_SKU_COUNTS`, `snap_to_trade_number()`), category defaults (Corrugated Packaging = 25 SKUs, Industrial = 20, MRO = 30, Office & Print = 15), 4 delivery office presets + custom builder, default org profile, 10-question standard questionnaire, and multi-tag SKU seed banks (e.g., `["paper_products", "packing_tape"]` for kraft paper tape). |
| `src/models/rfx_benchmark_schemas.py` | Pydantic V2 contracts for `GenerationConfig`, `PacketType`, `ImageQuality`, `VendorArchetype`, `OrgProfile`, `DeliveryOffice`, `RfxHeader`, `RfxLineItem`, `HistoricalPriceRecord`, `QuestionnaireItem`, `VendorMasterProfile`, `BuyerInternalNote`, `VendorPacketSpec`, `EdgeCaseManifest`, `GroundTruthLine`, `TcoComponents`, `QualificationResult`, `OptimalScenarios`, `GeneratedPackageSummary`. |
| `src/generator/pricing_math.py` | Pure `decimal.Decimal` arithmetic (6 dp internal, 2 dp `ROUND_HALF_UP` display): dimensional weight derivation for `nominal_weight_kg=None`, unit conversion matrix (`per_piece`, `per_100_pieces`, `per_1000_pieces`, `per_kg`, `per_bundle`, `per_box`, `per_pack`), volatile FX conversion, TCO math (`toll_duty`, `credit_cost`, `delay_cost`), European/mixed locale formatting (`€1.234,56`, `42,50`, `€1,234`), and exact scenario solver. |
| `src/generator/rfx_builder.py` | Builds new RFx from presets/feedback (with 3–5 SKUs having no history and 1–2 with differing `last_quoted` vs `last_awarded`), parses uploaded/pasted existing RFx (JSON, Markdown, CSV, `.xlsx`, `.pdf`, `.docx`, plain text) preserving exact line items, quantities, specs, office, **and embedded questions**, and generates 4-tab `standard_template.xlsx`. |
| `src/generator/packet_planner.py` | Deterministic planner deciding each vendor's `PacketType`, `ImageQuality` (`good` | `bad` | `combo`), certificate validity (`valid` | `expired_mandatory` | `expired_optional` | `missing_proof`), and proportional assignment of all **20 messy edge cases** based on `(num_vendors, edge_case_profile, seed, user_overrides)`. |
| `src/generator/doc_renderers.py` | Renders multi-artifact packets: standard 4-tab `.xlsx`, chaotic custom `.xlsx` (`[HIDDEN_ROW]`, subtotal, dupes, mixed units, conflicts), vector `.pdf` quote, scanned-image `.pdf`, multi-rule rate-card `.pdf`/`.png` with `good` / `bad` / `combo` visual realism engine (skew, shadow gradient, mild blur, JPEG grain, rubber stamp, handwritten-style markup), valid/expired certificates (`ISO_9001`, `ECT_TEST`, `FSC`), Word `.docx` proposal/addendum, clean inline `.eml`, and authentic old-school casual `.eml` (typos, shorthand, forwarded quotes, Hinglish/wholesaler phrasing). |
| `src/generator/adversarial_builder.py` | Builds `adversarial/` fixtures: `revised_v2` Excel (3–5 modified lines), 1-line partial email amendment, exact SHA-256 duplicate replay, and isolated prompt-injection `.eml`/`.txt`. |
| `src/generator/benchmark_generator.py` | Top-level orchestrator (`generate_benchmark_dataset`) coordinating all 7 pipeline steps, progress callback for Streamlit `st.status`, auto-archiving (`vendor_dataset/archive/`), lazy disk caching, and the 3 separate ZIP packagers. |
| `src/tools/llm_client.py` | Keeps existing multi-provider ephemeral-key client (OpenAI default `gpt-6.2-sol`, Gemini, OpenRouter, Ollama; NO `.env`). Adds Pydantic-validated helpers: `answer_rfx_questions_as_vendor()` (persona-aware answers when user supplies an RFx), `generate_catalog_for_category()`, and `draft_old_school_email_flavor()`. **LLM never computes ground-truth prices, FX, TCO, or hashes.** |

### Streamlit UI Modules (Clean 4-Step Flow)
| Module | Responsibility |
| :--- | :--- |
| `app.py` | Slim orchestrator hosting the unified header bar (`? How to Use` modal), sidebar (`AI Backend`, ephemeral API key, FX defaults), and the clean 4-step stepper view. |
| `src/ui/styles.py` | Existing crisp light-canvas design tokens (`UI - DESIGN.md`) plus clean stepper indicator, packet card, and image thumbnail grid CSS. |
| `src/ui/sidebar.py` | Compact AI provider/model/ephemeral-key sidebar (unchanged security guarantee). |
| `src/ui/how_to_use.py` | Updated 4-step `@st.dialog` guide matching the new workflow. |
| `src/ui/steps.py` | Clean modular renderers for `render_step1_rfx()`, `render_step2_vendors()`, `render_step3_generate_and_preview()`, and `render_step4_download_and_iterate()`. |
| `generator.py` | Updated CLI supporting `--mode`, `--num-vendors`, `--new-vendors`, `--packet-mix`, `--image-quality`, `--category`, `--office`, `--sku-count`, `--edge-profile`, `--existing-rfx`, `--seed`, `--no-ground-truth`. |

---

## 5. Quality Barriers & Guardrails

| Barrier | What It Prevents | How It Is Enforced |
| :--- | :--- | :--- |
| **1. Natural Trade Number Barrier** | Unrealistic counts like `17` or `23` SKUs/packs/quantities | `snap_to_trade_number()` + unit tests asserting every pack size, MOQ, SKU default, and order qty comes from B2B trade sets. |
| **2. Zero Leakage Barrier** | Ground-truth flags, expected INR rates, or internal buyer notes slipping into vendor docs | Renderers accept only stripped `VendorRenderPayload`; automated test scans all files under `vendors/vendor_*/` and `adversarial/` for forbidden tokens/notes. |
| **3. Safe-ZIP Separation Barrier** | Users accidentally uploading `ground_truth/` into their evaluator | 3 distinct ZIP bundles (`RFx_and_Vendor_Packets.zip`, `Ground_Truth_and_Notes.zip`, `Complete_Benchmark_Bundle.zip`). |
| **4. Exact Decimal & Null-Never-Zero Barrier** | Rounding drift (`0.01`) or omitted lines appearing as `₹0` | `Decimal` everywhere (6 dp internal / 2 dp `ROUND_HALF_UP`); Pydantic validator rejects `0` when `status == "missing"`. |
| **5. Image Realism & Legibility Barrier** | `"bad"` images becoming unreadable black noise, or `"good"` images truncating text | Tuned degradation bounds (skew 2–6°, blur radius ≤ 1.1, JPEG Q=42–62, shadow alpha ≤ 0.25) + word-wrap checks + visual spot-check on generated thumbnails. |
| **6. PDF Glyph Safety Barrier** | Missing-glyph boxes (`■`) for `₹` / `€` | Safe ASCII (`INR`, `Rs.`, `EUR`) or embedded Unicode TrueType font; automated `PdfReader` test asserts `"■" not in text`. |
| **7. Prompt-Injection Isolation Barrier** | Untrusted adversarial text poisoning AI Q&A generation | Prompt-injection fixture generated *after* all LLM calls in `adversarial_builder.py` and never sent to any prompt. |
| **8. Input Sanitization & Path Safety Barrier** | Path traversal or malformed uploads crashing Streamlit | Strict filename slugging, upload size/extension checks, and structured validation errors surfaced cleanly in Step 1. |
| **9. Ephemeral Key & Memory Safety Barrier** | Secret persistence or Streamlit memory bloat from large image sets | Zero `.env`/env-var lookup; lazy disk reads for previews/downloads; archive rotation keeps workspace tidy. |
| **10. Small-N & Large-N Scaling Barrier** | Crashes or duplicate names when `num_vendors=1` or `num_vendors=20+` | Fixed registry handles default set; combinatorial overflow generator ensures unique names/GSTINs/emails at any `N`; deferred edge cases logged explicitly in `edge_case_manifest.json`. |

---

## 6. All 20 Edge Cases (Covered Proportionally Across Packets)

1. Low-clarity multi-rule rate card (`"3-Ply Printed Rs. 42/kg"`, `"+Rs. 3.50/kg die-cut"`, angled phone photo)
2. Partial line coverage (`"Not quoted"` or silently omitted — never `0`)
3. Currency & unit mismatches (`INR`/`USD`/`EUR`; `per_piece`, `per_100_pieces`, `per_1000_pieces`, `per_kg`, `per_bundle`, `per_box`, `per_pack`, with ≥1 missing pack size)
4. Buried commercial terms (footnotes / Word final paragraphs)
5. Relative & referential clauses (`"10% more than last year"` on both history & new SKUs, `"15% discount for plastics"`, `"5% increase for paper products and 10% increase in packing tape"` hitting multi-tagged kraft paper tape, `"same as last year"`, terse sibling shorthand `"€42/kg for 5-ply, 38 for 3-ply, freight extra"`)
6. Mixed/inconsistent units inside one quote
7. Conditional / tiered pricing (standalone volume rebate + quantity breaks at trade thresholds like `5,000`)
8. Missing/ambiguous validity & lead time (`""`, `"4–6 weeks subject to capacity"`)
9. Internal conflicts inside one packet (cover email 5% discount vs Excel 3%, conflicting duplicate rows)
10. Scope/spec deviation (`"5-ply equivalent stronger grade"` / altered GSM)
11. Freight / Incoterms / Tolls asymmetry (`included FOR plant`, `extra ₹X/pc`, `Ex-Works no rate`, interstate tolls, customs duty)
12. Volatile FX dates (older quote date vs RFx reference rate)
13. Free-text / partial / unanswered questionnaires + missing proof doc + expired mandatory cert + expired optional cert (≥1 disqualified + ≥1 qualified with warning when `num_vendors >= 3`)
14. Duplicate & near-duplicate lines (`[HIDDEN_ROW]`, subtotal row, exact repeat, rephrased duplicate)
15. Multi-document unstructured bundle (email + Excel + PDF cert + Word addendum + images)
16. Substitute product proposal
17. Extreme outlier (~10x higher/lower data-entry error)
18. Late/revised `v2` quote + 1-line partial amendment + exact SHA-256 duplicate replay (`adversarial/`)
19. Locale/number-format mixing (`"€1.234,56"`, `"42,50"`, ambiguous `"€1,234"`)
20. Prompt-injection adversarial fixture (`adversarial/`)

---

## 7. Phased Implementation Plan

### Phase 1 — Foundation, Fixed Vendor Registry & Exact Math
- Create `src/models/rfx_benchmark_schemas.py`
- Create `src/generator/presets.py` (trade-number engine, category defaults, delivery offices, questionnaire, multi-tag SKU banks)
- Create `src/generator/vendor_registry.py` (single hardcoded fixed vendor roster + separate buyer notes + overflow generator)
- Create `src/generator/pricing_math.py` (`Decimal` math, dimensional weight, unit/FX conversions, TCO, locale formatting, scenario solver)
- **Validation:** Unit tests covering trade-number enforcement, fixed vs new vendor uniqueness at `N=1, 5, 12, 25`, and exact Decimal math.

### Phase 2 — RFx Builder, Packet Planner, Renderers & AI Q&A Hooks
- Create `src/generator/rfx_builder.py` (new RFx + JSON/MD/CSV/XLSX/PDF/DOCX/text parser + 4-tab `standard_template.xlsx`)
- Create `src/generator/packet_planner.py` (packet types, `good`/`bad`/`combo` image quality, cert states, 20 edge-case allocation)
- Create `src/generator/doc_renderers.py` (clean & old-school emails, Excel/PDF/Word docs, `good`/`bad`/`combo` images & scanned PDFs, certs, questionnaires)
- Create `src/generator/adversarial_builder.py` (`revised_v2`, 1-line amendment, SHA-256 duplicate, prompt-injection fixture)
- Update `src/tools/llm_client.py` (add `answer_rfx_questions_as_vendor()`, `draft_old_school_email_flavor()`, category catalog hook — all ephemeral-key & Pydantic-validated)
- Create `src/generator/benchmark_generator.py` (orchestrator, progress callback, archiving, 3 separate ZIP bundles)
- **Validation:** End-to-end generation smoke runs for `new_rfx_and_quotes` and `quotes_for_existing_rfx` across `N=1, 3, 5, 8, 12`, fixed vs new vendors, random vs explicit packet mix, and `good`/`bad`/`combo` image quality.

### Phase 3 — Clean 4-Step Streamlit UI, CLI & Retiring Old Redundant Code
- Create `src/ui/steps.py` (4-step linear UI flow with inline email/image/file previews & 3 ZIP downloads)
- Update `app.py`, `src/ui/styles.py`, `src/ui/how_to_use.py`, `src/ui/sidebar.py`
- Update `generator.py` CLI flags
- Remove superseded hardcoded legacy generator/parser code paths that are no longer needed (`packaging_generator.py` kept only if shared helpers are extracted cleanly — zero dead code)
- **Validation:** Streamlit `AppTest` verifying all 4 steps, `? How to Use` dialog, existing RFx upload flow, and zero exceptions/warnings.

### Phase 4 — Comprehensive Test Suite & Documentation Sync
- Replace/update tests to cover the unified pipeline thoroughly (natural trade numbers, fixed vendor registry reuse vs new-vendor generation, RFx upload + AI Q&A mock + offline fallback, random vs explicit packet mix, `good`/`bad`/`combo` images, exact Decimal math, null-never-zero, 20 edge cases, zero-leakage scan, 3 ZIP separation, PDF glyph check, SHA-256 duplicate replay, determinism)
- Save pytest logs to `artifacts/logs/test_run.log`
- Update [README.md](file:///Users/akshaykumar/code/qgenerator/README.md), [architecture.md](file:///Users/akshaykumar/code/qgenerator/architecture.md), and [AI_context.md](file:///Users/akshaykumar/code/qgenerator/AI_context.md)

---

## 8. Quick Confirmation Before Coding
1. **Default Fixed Vendor Roster Size:** I'm assuming `FIXED_VENDORS` holds **10 realistic vendors** covering all archetypes (same-state, interstate, international, corporate, distributor, old-school local wholesaler, print shop) with `DEFAULT_VENDOR_COUNT = 5` — say the word if you want a different fixed count (e.g., 6, 8, 12, or specific company names).
2. **Default Image Quality Mix:** When `bad_email_with_images` or `rate_card_pdf_or_photo` is set to `Random`, I'm assuming an even realistic mix of `good` / `bad` / `combo`.
3. **Removing Old Analytics Tabs:** I'm assuming we replace the old `Comparison Matrix` / `Copilot & Split` dashboard tabs with the clean 4-step generator + packet/image/ground-truth preview flow so the app stays laser-focused as a data generator.
