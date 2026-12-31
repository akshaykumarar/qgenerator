"""Unit and integration test suite for Autonomous RFx Engine with RFI Specification, Vendor Noise & AI Generation."""
import os
import io
import json
import zipfile
from unittest.mock import patch
import openpyxl
from PIL import Image
from pypdf import PdfReader
import pytest

from src.config.settings import get_settings
from src.generator.packaging_generator import (
    DEFAULT_PACKAGING_SKUS,
    generate_vendor_dataset,
    apply_user_feedback,
    load_skus_from_rfi_excel,
    get_cached_file,
    create_dataset_zip,
)
from src.extractor.multimodal_engine import MultimodalExtractionEngine
from src.analytics.matrix_builder import ComparisonMatrixBuilder
from src.analytics.optimizer import SplitAwardOptimizer
from src.tools.llm_client import UnifiedProcurementLLM
from src.tools.gemini_client import GeminiProcurementClient


def test_settings_multi_provider_dynamic():
    """Verify settings default to OpenAI gpt-6.2-sol with zero API key fields or .env loading."""
    from src.config.settings import AppSettings

    settings = AppSettings()
    assert settings.llm_provider == "openai"
    assert settings.ai_model == "gpt-6.2-sol"
    assert settings.get_models_for_provider("openai")[0] == "gpt-6.2-sol"
    assert not hasattr(settings, "openai_api_key")
    assert not hasattr(settings, "gemini_api_key")
    assert not hasattr(settings, "openrouter_api_key")

    assert len(get_settings().get_models_for_provider("gemini")) > 0
    assert len(get_settings().get_models_for_provider("openai")) > 0
    assert len(get_settings().get_models_for_provider("openrouter")) > 0
    assert len(get_settings().get_models_for_provider("ollama")) > 0
    assert settings.usd_inr_rate == 84.0


def test_reasoning_model_omits_temperature():
    """Verify reasoning-tier OpenAI Sol models omit explicit temperature."""
    from src.tools.llm_client import _supports_temperature

    assert _supports_temperature("gpt-6.2-sol") is False
    assert _supports_temperature("gpt-6.1-sol") is False
    assert _supports_temperature("gpt-5.6-sol") is False
    assert _supports_temperature("gpt-6.3-astra") is False
    assert _supports_temperature("gpt-4o-mini") is True


def test_sku_catalog_order_volumes_and_uoms():
    """Verify catalog order volumes are unique integers in 50-500 and diverse UOMs exist."""
    from src.generator.packaging_generator import generate_random_base_skus

    vols = [sku["annual_volume"] for sku in DEFAULT_PACKAGING_SKUS]
    assert len(vols) == len(set(vols)), "Default legacy SKUs must have unique annual_volume values"
    for sku in DEFAULT_PACKAGING_SKUS:
        assert 50 <= sku["annual_volume"] <= 500, f"SKU {sku['code']} volume {sku['annual_volume']} outside 50-500 range"
        assert sku["uom"] in ["Piece", "Kg", "Metre", "Roll", "Pack", "Set"], f"Unexpected UOM {sku['uom']}"

    rand_skus = generate_random_base_skus()
    rand_vols = [sku["annual_volume"] for sku in rand_skus]
    assert len(rand_vols) == len(set(rand_vols))
    assert all(50 <= v <= 500 for v in rand_vols)

    uom_set = {s["uom"] for s in DEFAULT_PACKAGING_SKUS}
    assert {"Piece", "Kg", "Metre"}.issubset(uom_set)


def test_ephemeral_api_key_never_falls_back_to_env(monkeypatch):
    """Verify LLM clients ignore env vars completely and only accept explicitly supplied keys."""
    monkeypatch.setenv("GEMINI_API_KEY", "sk-should-not-be-used")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-should-not-be-used")
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-should-not-be-used")

    for provider in ["openai", "gemini", "openrouter"]:
        assert UnifiedProcurementLLM(provider=provider, model="test-model", api_key=None).is_available is False
        assert UnifiedProcurementLLM(provider=provider, model="test-model", api_key="").is_available is False

    assert GeminiProcurementClient(api_key=None, model="gemini-2.5-flash").is_available is False
    assert GeminiProcurementClient(api_key="", model="gemini-2.5-flash").is_available is False
    assert os.path.exists(".env") is False


def test_dataset_generation_caching_and_archiving(tmp_path):
    """Verify 6-file dataset generation creates RFI + 5 vendor proposals, caches bytes, and archives old sets."""
    target_dir = str(tmp_path / "vendor_dataset")

    files1, skus1, vendors1 = generate_vendor_dataset(target_dir=target_dir)
    assert len(files1) == 6
    assert len(vendors1) == 5
    for f in files1:
        assert os.path.exists(f)
        assert os.path.getsize(f) > 0

    # RFI Excel stores numeric baseline rates and round-trips accurately
    rfi_path = os.path.join(target_dir, "rfi_baseline_specification.xlsx")
    wb = openpyxl.load_workbook(rfi_path, data_only=True)
    ws = wb.active
    first_baseline_cell = ws.cell(row=6, column=7).value
    assert isinstance(first_baseline_cell, (int, float))
    loaded_skus = load_skus_from_rfi_excel(rfi_path)
    assert len(loaded_skus) == len(skus1)
    assert loaded_skus[0]["code"] == skus1[0]["code"]
    assert loaded_skus[0]["base_rate"] == skus1[0]["base_rate"]
    assert loaded_skus[0]["annual_volume"] == skus1[0]["annual_volume"]

    # Vendor 2 PDF has NO missing-glyph boxes and preserves full SKU descriptions
    pdf_path = os.path.join(target_dir, "vendor2_beta_box_clean_table.pdf")
    reader = PdfReader(pdf_path)
    pdf_text = "\n".join(page.extract_text() or "" for page in reader.pages)
    assert "■" not in pdf_text
    assert "INR" in pdf_text
    assert "5-Ply Heavy Duty Master Box" in pdf_text
    assert "18x14x12" in pdf_text

    # Vendor 4 composite image differs from Part 1 (contains both halves vertically)
    p1_path = os.path.join(target_dir, "vendor4_delta_angled_ratecard_p1.png")
    p2_path = os.path.join(target_dir, "vendor4_delta_angled_ratecard_p2.png")
    comp_path = os.path.join(target_dir, "vendor4_delta_angled_ratecard.png")
    with Image.open(p1_path) as im1, Image.open(p2_path) as im2, Image.open(comp_path) as imc:
        assert imc.height > im1.height
        assert imc.height > im2.height
        assert im1.width >= 1500

    # ZIP bundle contains all files
    zip_bytes = create_dataset_zip(target_dir=target_dir)
    assert zip_bytes and len(zip_bytes) > 0
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as z:
        names = z.namelist()
        assert "rfi_baseline_specification.xlsx" in names
        assert any(n.endswith(".pdf") for n in names)
        assert any(n.endswith(".docx") for n in names)
        assert any(n.endswith("_p1.png") for n in names)
        assert any(n.endswith("_p2.png") for n in names)
        assert any(n.endswith(".txt") for n in names)

    # Second run archives prior files
    files2, _, _ = generate_vendor_dataset(target_dir=target_dir)
    assert len(files2) == 6
    archive_dir = os.path.join(target_dir, "archive")
    assert os.path.exists(archive_dir)
    assert len(os.listdir(archive_dir)) >= 1


def test_category_scoped_feedback_no_double_boost():
    """Verify feedback targeting one category does not alter unrelated categories or double-multiply."""
    base = [dict(s) for s in DEFAULT_PACKAGING_SKUS]
    updated = apply_user_feedback(base, "15% price increase on cartons")

    carton_orig = next(s["base_rate"] for s in base if s["code"] == "PKG-001")
    carton_new = next(s["base_rate"] for s in updated if s["code"] == "PKG-001")
    tape_orig = next(s["base_rate"] for s in base if s["code"] == "PKG-004")
    tape_new = next(s["base_rate"] for s in updated if s["code"] == "PKG-004")

    assert carton_new == round(carton_orig * 1.15, 2)
    assert tape_new == tape_orig


def test_feedback_vs_random_generation(tmp_path):
    """Verify that feedback mutates existing data while preserving vendor names, and fresh runs randomize."""
    target_dir = str(tmp_path / "vendor_dataset")

    _, initial_skus, initial_vendors = generate_vendor_dataset(target_dir=target_dir)
    box_rate_orig = next(s["base_rate"] for s in initial_skus if s["code"] == "PKG-001")

    _, feedback_skus, feedback_vendors = generate_vendor_dataset(
        target_dir=target_dir,
        feedback_prompt="15% price increase on cartons",
        existing_skus=initial_skus,
        existing_vendors=initial_vendors,
    )
    box_rate_feedback = next(s["base_rate"] for s in feedback_skus if s["code"] == "PKG-001")

    assert box_rate_feedback == round(box_rate_orig * 1.15, 2)
    assert feedback_vendors == initial_vendors

    _, fresh_skus, fresh_vendors = generate_vendor_dataset(target_dir=target_dir)
    assert len(fresh_skus) == 30
    assert len(fresh_vendors) == 5


def test_extraction_and_normalization(tmp_path):
    """Verify parsing and normalization across Excel, PDF, Word, Angled Image, and Email."""
    target_dir = str(tmp_path / "vendor_dataset")
    _, skus, vendors = generate_vendor_dataset(target_dir=target_dir, usd_inr_rate=85.0)

    engine = MultimodalExtractionEngine(usd_inr_rate=85.0)
    results = engine.extract_all_vendors(dataset_dir=target_dir, active_skus=skus, active_vendors=vendors)

    assert set(results.keys()) == {"vendor_1", "vendor_2", "vendor_3", "vendor_4", "vendor_5"}

    # Vendor 1 (Excel): exact 30 requested SKUs + Tier-2 duplicate tracked in extra_items
    v1 = results["vendor_1"]
    assert v1.total_items_quoted == 30
    assert len(v1.extra_items) == 1
    assert "Freight" in v1.commercial_terms.freight_terms

    # Vendor 2 (PDF): full 30 SKUs extracted cleanly + 5% footnote discount
    v2 = results["vendor_2"]
    assert v2.total_items_quoted == 30
    assert v2.commercial_terms.discount_percentage == 5.0
    assert "5-Ply Heavy Duty Master Box" in v2.line_items["PKG-002"].description

    # Vendor 3 (Word): exact 30 SKUs + unrequested PKG-SUP-01 separated into extra_items
    v3 = results["vendor_3"]
    assert v3.total_items_quoted == 30
    assert len(v3.extra_items) == 1
    assert "PKG-SUP-01" in v3.extra_items[0]
    assert "100%" in v3.commercial_terms.warranty
    assert "3%" in v3.commercial_terms.freight_terms

    # Vendor 4 (Angled photo): matches exact generated vendor name and 30 SKUs
    v4 = results["vendor_4"]
    assert v4.total_items_quoted == 30
    assert v4.vendor_name == vendors["vendor_4"]
    assert v4.line_items["PKG-001"].proof.confidence_score >= 0.90

    # Vendor 5 (USD Email): dynamic FX rate (85.0), 27 quoted, real UOM on OOS rows
    v5 = results["vendor_5"]
    assert v5.total_items_quoted == 27
    assert "350" in v5.commercial_terms.freight_terms
    quoted_item = next(it for it in v5.line_items.values() if it.is_quoted)
    assert quoted_item.raw_currency == "USD"
    assert quoted_item.normalized_rate == round(quoted_item.raw_rate * 85.0, 2)
    oos_item = next(it for it in v5.line_items.values() if not it.is_quoted)
    expected_oos_sku = next(s for s in skus if s["code"] == oos_item.sku_code)
    assert oos_item.normalized_uom == expected_oos_sku["uom"]


def test_ai_generation_and_feedback_validation():
    """Verify AI catalog generation & feedback validate JSON via Pydantic cleanly."""
    mock_payload = {
        "skus": [
            {
                "code": f"PKG-{i:03d}",
                "name": f"Eco Packaging Item {i}",
                "uom": ["Piece", "Kg", "Metre", "Roll", "Pack"][i % 5],
                "base_rate": 10.0 + i,
                "category": "Cartons" if i <= 3 else "Tapes",
                "annual_volume": 100 + i * 5,
            }
            for i in range(1, 11)
        ],
        "vendor_names": {
            "vendor_1": "EcoBox Pvt Ltd",
            "vendor_2": "GreenWrap Co",
            "vendor_3": "BioPack Works",
            "vendor_4": "TerraLabel Print",
            "vendor_5": "AsiaGreen Export Pte Ltd",
        },
        "generation_summary": "Generated 10 eco-friendly packaging SKUs.",
    }

    client = UnifiedProcurementLLM(provider="openai", model="gpt-4o-mini", api_key="sk-fake-test-key")
    with patch.object(client, "_call_text", return_value=f"```json\n{json.dumps(mock_payload)}\n```"):
        skus, vendors, summary = client.generate_catalog_with_ai("Eco packaging", sku_count=10)
        assert skus is not None and len(skus) == 10
        assert vendors is not None and vendors["vendor_1"] == "EcoBox Pvt Ltd"
        assert "10 eco-friendly" in summary

        fb_skus, fb_summary = client.apply_feedback_with_ai(skus, "Raise cartons 10%")
        assert fb_skus is not None and len(fb_skus) == 10
        assert fb_summary


def test_comparison_matrix_and_optimization(tmp_path):
    """Verify comparison matrix builder and split-award optimization math."""
    target_dir = str(tmp_path / "vendor_dataset")
    _, skus, vendors = generate_vendor_dataset(target_dir=target_dir)

    engine = MultimodalExtractionEngine(usd_inr_rate=84.0)
    vendor_responses = engine.extract_all_vendors(dataset_dir=target_dir, active_skus=skus, active_vendors=vendors)

    matrix = ComparisonMatrixBuilder.build_matrix(vendor_responses, skus)
    assert len(matrix) == 30

    deal_totals = ComparisonMatrixBuilder.calculate_deal_totals(matrix, vendor_responses, usd_inr_rate=84.0)
    assert deal_totals["total_baseline_inr"] > 0
    assert deal_totals["total_optimal_l1_inr"] > 0
    assert deal_totals["total_savings_inr"] > 0
    assert deal_totals["vendor2_discount_inr"] > 0

    split_l1 = SplitAwardOptimizer.optimize_l1_split(matrix, vendor_responses)
    assert len(split_l1.allocations) == 30
    assert split_l1.total_deal_value_optimized < split_l1.total_deal_value_baseline
    assert split_l1.total_savings_amount > 0


def test_copilot_interrogation():
    """Verify offline fallback interrogation computes facts from matrix context without stale numbers."""
    sample_context = json.dumps([
        {"sku": "PKG-001", "name": "Box", "category": "Cartons", "annual_volume": 200, "baseline_rate": 20.0, "best_vendor": "Alpha", "lowest_rate": 18.0}
    ])
    client = UnifiedProcurementLLM(provider="gemini", model="gemini-2.5-flash", api_key="")
    resp = client.interrogate_procurement_matrix("What is the optimal split award?", matrix_context=sample_context)
    assert "4,000.00" in resp.answer_markdown
    assert "4.2 Crore" not in resp.answer_markdown
    assert len(resp.suggested_followups) > 0
