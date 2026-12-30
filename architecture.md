# Architecture & Technical Design: RFx Quote Dataset Studio

## 1. 7-Stage Deterministic Generation Pipeline

```mermaid
flowchart LR
    S1["1. RFx Builder / Parser\n(New or Uploaded JSON/MD/CSV/XLSX/DOCX/PDF\n+ 4-tab standard_template.xlsx)"] --> S2["2. Fixed Vendor Registry\n(10 hardcoded vendors + overflow/new synth\n+ auto route classification + separate notes)"]
    S2 --> S3["3. Packet & Edge-Case Planner\n(8 PacketTypes + good/bad/combo images\n+ 20 edge cases + cert qualification rules)"]
    S3 --> S4["4. Quote Lines & Persona Q&A\n(Exact Decimal math + optional AI Q&A\nvia ephemeral Web-UI key)"]
    S4 --> S5["5. Heterogeneous Renderers\n(VendorRenderPayload barrier:\nzero GT / buyer-note leakage)"]
    S5 --> S6["6. Adversarial Suite\n(v2 xlsx, 1-line amendment,\nSHA-256 dup, isolated prompt injection)"]
    S6 --> S7["7. Exact-Decimal Ground Truth\n(TCO, status/flags, 4 optimal scenarios\n+ 3 strictly separated ZIP bundles)"]
```

## 2. Core Design Decisions & Barriers
- **Single Fixed Vendor Registry ([vendor_registry.py](file:///Users/akshaykumar/code/qgenerator/src/generator/vendor_registry.py)):** 10 richly profiled suppliers across same-state, interstate, and international origins (`DEFAULT_VENDOR_COUNT = 5`). Overflow synthesis activates only when `num_vendors > 10` or user explicitly requests brand-new vendors.
- **Natural B2B Trade Numbers ([presets.py](file:///Users/akshaykumar/code/qgenerator/src/generator/presets.py)):** Enforces realistic trade counts/packs/MOQs/quantities (`6, 10, 12, 15, 16, 20, 24, 25, 30, 50, 100, 250, 500, 1000, 5000...`).
- **Exact `Decimal` Arithmetic ([pricing_math.py](file:///Users/akshaykumar/code/qgenerator/src/generator/pricing_math.py)):** 6 dp internal precision, 2 dp `ROUND_HALF_UP` display. Dimensional weight derivation for `nominal_weight_kg=None`, unit basis conversions, volatile FX handling, TCO components (`toll_duty`, `credit_cost`, `delay_cost`), European comma-decimal formatting, and optimal scenario solver (cheapest qualified split, max-2 qualified split, single qualified, single all-vendors rebate check).
- **Null-Never-Zero Invariant:** Pydantic `@model_validator` in [rfx_benchmark_schemas.py](file:///Users/akshaykumar/code/qgenerator/src/models/rfx_benchmark_schemas.py) rejects non-`None` prices whenever `expected_status == "missing"`.
- **Zero-Leakage Barrier:** Document renderers receive only stripped `VendorRenderPayload` (never ground truth, internal reference prices, or buyer internal notes). Certificate PDFs use neutral filenames (`cert_ISO_9001_<vendor>.pdf`) so evaluators must inspect validity dates inside the document.
- **Image Realism Engine ([doc_renderers.py](file:///Users/akshaykumar/code/qgenerator/src/generator/doc_renderers.py)):** Bounded degradation for `bad` phone photos (perspective tilt, uneven warm lighting shadow, mild Gaussian blur, sensor grain, JPEG compression, rubber stamp, blue handwritten warning note); word-wrapped `Description` and `Rate` columns prevent any horizontal text overlap.
- **PDF Glyph Safety:** `_pdf_safe()` converts `₹`/`€`/em-dashes to clean ASCII tags for standard ReportLab Helvetica, eliminating missing-glyph boxes (`■`).
- **Prompt-Injection Isolation ([adversarial_builder.py](file:///Users/akshaykumar/code/qgenerator/src/generator/adversarial_builder.py)):** Untrusted adversarial fixture is generated post-LLM and never passed into any prompt.
- **3 Safe ZIP Bundles:** `RFx_and_Vendor_Packets.zip` excludes `vendors_master_and_notes.json`, `ground_truth/`, and `adversarial/`.

## 3. UI Architecture (Streamlit 4-Step Studio)
- [app.py](file:///Users/akshaykumar/code/qgenerator/app.py) — slim orchestrator with unified top header, `? How to Use` dialog ([how_to_use.py](file:///Users/akshaykumar/code/qgenerator/src/ui/how_to_use.py)), horizontal 4-step progress stepper, and quick-jump pills.
- [src/ui/steps.py](file:///Users/akshaykumar/code/qgenerator/src/ui/steps.py) — single-responsibility renderers for Steps 1–4 (RFx setup/upload, Vendor count & output mix, Live 7-stage generation & inline email/image/GT previews, 3 safe ZIP downloads & feedback iterate bar).
- [src/ui/styles.py](file:///Users/akshaykumar/code/qgenerator/src/ui/styles.py) — crisp light-canvas design system aligned to [UI - DESIGN.md](file:///Users/akshaykumar/code/qgenerator/UI%20-%20DESIGN.md).
- [src/ui/sidebar.py](file:///Users/akshaykumar/code/qgenerator/src/ui/sidebar.py) — ephemeral session-only API key config (no `.env`).
- Static Hostinger SPA (`index.html`, `assets/*`) remains untouched.

## 4. AI Integration ([llm_client.py](file:///Users/akshaykumar/code/qgenerator/src/tools/llm_client.py))
- All external LLM calls live strictly inside `src/tools/llm_client.py` (OpenAI default `gpt-6.2-sol`, Gemini, OpenRouter, Ollama).
- Added `answer_rfx_questions_as_vendor()` and `draft_old_school_email_flavor()` for natural heterogeneity & uploaded-RFx Q&A. AI never computes ground-truth prices, FX totals, TCO, or scenario math.
