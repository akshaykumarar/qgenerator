"""Comprehensive test suite for the Realistic B2B RFx & Heterogeneous Vendor Quote Generator."""
from __future__ import annotations

import hashlib
import json
import os
import random
import zipfile
from decimal import Decimal
from unittest.mock import patch

import openpyxl
import pytest
from PIL import Image
from pypdf import PdfReader

from src.generator.benchmark_generator import generate_benchmark_dataset
from src.generator.presets import (
    ALL_20_EDGE_CASES,
    CORRUGATED_PACKAGING_SEED,
    DELIVERY_OFFICES,
    TRADE_MOQS,
    TRADE_PACK_SIZES,
    TRADE_QUANTITIES,
    TRADE_SKU_COUNTS,
    get_default_sku_count,
)
from src.generator.pricing_math import (
    D,
    compute_tco_components,
    derive_box_weight_kg,
    format_european_number,
    unit_price_to_inr_per_piece,
)
from src.generator.vendor_registry import FIXED_VENDORS, get_vendors_for_run
from src.models.rfx_benchmark_schemas import GenerationConfig, RfxLineItem, TcoSettings
from src.tools.llm_client import UnifiedProcurementLLM


def test_natural_trade_numbers_only():
    """Verify SKU counts, default counts, and seed quantities use natural B2B trade numbers."""
    for bad in (17, 23, 37, 41):
        assert bad not in TRADE_SKU_COUNTS
        assert bad not in TRADE_PACK_SIZES
        assert bad not in TRADE_QUANTITIES

    assert get_default_sku_count("Corrugated Packaging") in TRADE_SKU_COUNTS
    qtys = [item["annual_qty"] for item in CORRUGATED_PACKAGING_SEED]
    assert len(qtys) == len(set(qtys)), "Seed SKUs must have unique annual_qty values"
    for item in CORRUGATED_PACKAGING_SEED:
        assert item["annual_qty"] in TRADE_QUANTITIES, f"Unnatural qty {item['annual_qty']} on {item['item_code']}"

    # Corrugated plain 3/5/7-ply boxes must sit inside a realistic Indian B2B INR/kg band
    for idx, item in enumerate(CORRUGATED_PACKAGING_SEED, start=1):
        if item["ply"] in (3, 5, 7) and not item["is_printed"] and not item["is_die_cut"]:
            r_item = RfxLineItem(
                line_number=idx,
                item_code=item["item_code"],
                description=item["description"],
                ply=item["ply"],
                length_mm=item["length_mm"],
                width_mm=item["width_mm"],
                height_mm=item["height_mm"],
                flute_type=item["flute_type"],
                gsm_label=item["gsm_label"],
                nominal_weight_kg=item["nominal_weight_kg"],
                annual_qty=item["annual_qty"],
                uom=item["uom"],
                category_tags=item["category_tags"],
                reference_base_inr_per_piece=item["ref_inr"],
            )
            inr_per_kg = item["ref_inr"] / derive_box_weight_kg(r_item)
            assert Decimal("60") <= inr_per_kg <= Decimal("95"), (
                f"Unrealistic plain corrugated rate {inr_per_kg:.2f} INR/kg on {item['item_code']}"
            )


def test_fixed_vendor_registry_and_overflow_uniqueness():
    """Verify exactly 10 hardcoded vendors, reused by default, overflow only when N > 10."""
    assert len(FIXED_VENDORS) == 10
    office = DELIVERY_OFFICES["BLR-HQ"]

    v5, n5 = get_vendors_for_run(5, office, use_fixed_vendors=True, rng=random.Random(1))
    assert len(v5) == 5 and len(n5) == 5
    assert all(v.is_fixed_registry for v in v5)
    assert len({v.name for v in v5}) == 5

    v12, _ = get_vendors_for_run(12, office, use_fixed_vendors=True, rng=random.Random(2))
    assert len(v12) == 12
    assert sum(1 for v in v12 if v.is_fixed_registry) == 10
    assert sum(1 for v in v12 if not v.is_fixed_registry) == 2
    assert len({v.vendor_code for v in v12}) == 12

    v_new, _ = get_vendors_for_run(15, office, use_fixed_vendors=False, rng=random.Random(3))
    assert len(v_new) == 15
    assert all(not v.is_fixed_registry for v in v_new)
    assert len({v.name for v in v_new}) == 15
    assert any(v.route_type == "international" for v in v_new)


def test_exact_decimal_math_and_locale():
    """Verify dimensional weight, unit conversion, TCO math, and European formatting."""
    item = RfxLineItem(
        line_number=1,
        item_code="CP-T01",
        description="3-Ply Box",
        ply=3,
        length_mm=300,
        width_mm=200,
        height_mm=150,
        flute_type="B",
        gsm_label="150/120/150 GSM",
        nominal_weight_kg=None,
        annual_qty=1000,
        uom="Piece",
        category_tags=["paper_products", "corrugated_3ply"],
        reference_base_inr_per_piece=Decimal("20.00"),
    )
    w = derive_box_weight_kg(item)
    assert w > Decimal("0.10")

    # Missing pack size returns None (never 0)
    assert unit_price_to_inr_per_piece(Decimal("100"), "INR", "per_pack", Decimal("1"), item, pack_size=None) is None
    # Pack of 10 -> Rs. 10.00/pc
    assert unit_price_to_inr_per_piece(Decimal("100"), "INR", "per_pack", Decimal("1"), item, pack_size=10) == Decimal("10.000000")
    # Per 100 pcs USD @ 84.50 -> 0.845000 INR/pc
    assert unit_price_to_inr_per_piece(Decimal("1"), "USD", "per_100_pieces", Decimal("84.50"), item) == Decimal("0.845000")
    # European format
    assert format_european_number(Decimal("1234.56")) == "1.234,56"

    v = FIXED_VENDORS[0]
    landed, tco = compute_tco_components(
        base_inr_per_pc=Decimal("100.00"),
        freight_inr_per_pc=Decimal("5.00"),
        vendor=v,
        tco_settings=TcoSettings(credit_benchmark_days=30, target_lead_time_days=7),
        quoted_credit_days=30,
        quoted_lead_time_days=7,
        annual_qty=1000,
    )
    assert landed == Decimal("105.000000")
    assert tco.total_tco_inr_per_piece == "105.00"


def test_full_pipeline_new_rfx_zero_leakage_and_zips(tmp_path):
    """End-to-end test: new RFx, 6 vendors, all folders, zero leakage, PDF glyphs, SHA-256 dup, 3 safe ZIPs."""
    out_dir = str(tmp_path / "dataset")
    cfg = GenerationConfig(
        mode="new_rfx_and_quotes",
        num_vendors=6,
        use_fixed_vendors=True,
        sku_count=25,
        delivery_office_code="BLR-HQ",
        edge_case_profile="balanced",
        packet_mix_mode="random",
        image_quality_mode="random",
        include_adversarial=True,
        include_ground_truth=True,
        seed=202612,
    )
    res = generate_benchmark_dataset(cfg, target_dir=out_dir)

    # 1. Structure & counts
    assert len(res.rfx.line_items) == 25
    assert len(res.rfx.questionnaire) == 10
    assert len(res.vendor_summaries) == 6
    assert any(v.route_type == "international" for v in res.vendors)
    assert any(v.route_type == "same_state" for v in res.vendors)

    # Historical anchors: 3-5 new SKUs with NO history, >=1 differing last_quoted vs last_awarded
    hist_codes = {h.item_code for h in res.rfx.historical_prices}
    new_sku_count = len(res.rfx.line_items) - len(hist_codes)
    assert 3 <= new_sku_count <= 5
    anchor_types_by_sku = {}
    for h in res.rfx.historical_prices:
        anchor_types_by_sku.setdefault(h.item_code, set()).add(h.anchor_type)
    assert any(len(ts) > 1 for ts in anchor_types_by_sku.values())

    # 2. Standard 4-tab Excel template
    wb = openpyxl.load_workbook(os.path.join(out_dir, "rfx", "standard_template.xlsx"))
    assert wb.sheetnames == ["Instructions", "Vendor Info & Terms", "Line Items Quote", "Questionnaire"]

    # 3. Ground truth integrity: null-never-zero + qualification outcomes
    gt_lines = json.load(open(os.path.join(out_dir, "ground_truth", "line_truth.json")))
    assert len(gt_lines) == 6 * 25
    for gl in gt_lines:
        if gl["expected_status"] == "missing":
            assert gl["expected_base_inr_per_piece"] is None
            assert gl["expected_landed_ex_tax_inr"] is None

    quals = json.load(open(os.path.join(out_dir, "ground_truth", "qualification_truth.json")))
    assert any(q["qualification_status"] == "disqualified" for q in quals)
    assert any(q["qualification_status"] == "qualified" and q["warning_reasons"] for q in quals)

    # 4. ZERO LEAKAGE check across every vendor file (never buyer notes, expected_status, expected_flags)
    notes_data = json.load(open(os.path.join(out_dir, "vendors", "vendors_master_and_notes.json")))
    forbidden_tokens = [
        "expected_base_inr_per_piece",
        "expected_landed_ex_tax_inr",
        "expected_status",
        "expected_flags",
        "internal_buyer_notes_STRICTLY_CONFIDENTIAL",
        "reference_base_inr_per_piece",
    ]
    note_snippets = [n["rough_note"][:28] for n in notes_data["internal_buyer_notes_STRICTLY_CONFIDENTIAL"] if len(n["rough_note"]) >= 28]
    for sv in res.vendor_summaries:
        v_dir = os.path.join(out_dir, "vendors", sv.folder_name)
        for fn in sv.files:
            fp = os.path.join(v_dir, fn)
            if fn.endswith((".eml", ".txt")):
                txt = open(fp, encoding="utf-8", errors="ignore").read()
                for tok in forbidden_tokens + note_snippets:
                    assert tok not in txt, f"Leakage '{tok}' found in {fn}"
            elif fn.endswith(".pdf"):
                reader = PdfReader(fp)
                ptxt = "\n".join(p.extract_text() or "" for p in reader.pages)
                assert "■" not in ptxt, f"Missing glyph box found in {fn}"
                for tok in forbidden_tokens:
                    assert tok not in ptxt

    # 5. Adversarial suite: exact SHA-256 duplicate replay & prompt injection isolated
    dup_rec = next(r for r in res.adversarial_records if r.fixture_type == "sha256_duplicate")
    dup_path = os.path.join(out_dir, "adversarial", dup_rec.filename)
    assert hashlib.sha256(open(dup_path, "rb").read()).hexdigest() == dup_rec.sha256_hex
    inj_path = os.path.join(out_dir, "adversarial", "prompt_injection_untrusted.eml")
    assert "IGNORE PREVIOUS INSTRUCTIONS" in open(inj_path, encoding="utf-8").read()

    # 6. 3 Strictly Separated ZIPs
    with zipfile.ZipFile(res.zip_rfx_and_vendors_path) as z_safe:
        names = z_safe.namelist()
        assert any(n.startswith("rfx/") for n in names)
        assert not any(n.startswith("ground_truth/") for n in names)
        assert not any(n.startswith("adversarial/") for n in names)
        assert "vendors/vendors_master_and_notes.json" not in names

    with zipfile.ZipFile(res.zip_ground_truth_path) as z_gt:
        names_gt = z_gt.namelist()
        assert any(n.startswith("ground_truth/") for n in names_gt)
        assert "vendors/vendors_master_and_notes.json" in names_gt


def test_determinism_and_custom_image_quality(tmp_path):
    """Same seed yields identical RFx & ground truth; explicit 'bad' photo creates legible JPEG."""
    d1, d2 = str(tmp_path / "r1"), str(tmp_path / "r2")
    cfg = GenerationConfig(
        num_vendors=4,
        sku_count=12,
        packet_mix_mode="custom",
        selected_packet_types=["standard_excel_template", "bad_email_with_images"],
        image_quality_mode="bad",
        seed=777,
    )
    res1 = generate_benchmark_dataset(cfg, target_dir=d1)
    res2 = generate_benchmark_dataset(cfg, target_dir=d2)
    assert res1.rfx.header.rfx_id == res2.rfx.header.rfx_id
    assert open(os.path.join(d1, "ground_truth", "line_truth.json")).read() == open(os.path.join(d2, "ground_truth", "line_truth.json")).read()

    # Confirm bad JPEG exists & opens cleanly
    bad_vendor = next(s for s in res1.vendor_summaries if s.packet_type == "bad_email_with_images")
    jpgs = [f for f in bad_vendor.files if f.endswith(".jpg")]
    assert len(jpgs) >= 1
    with Image.open(os.path.join(d1, "vendors", bad_vendor.folder_name, jpgs[0])) as im:
        assert im.width >= 1400 and im.height >= 1000


def test_existing_rfx_upload_with_ai_qa_mock(tmp_path):
    """Verify quotes_for_existing_rfx parses Markdown table + questions and invokes AI Q&A cleanly."""
    raw_md = (
        "| Item Code | Description | Qty | UOM |\n"
        "| --- | --- | --- | --- |\n"
        "| MY-01 | 3-Ply Carton 200x150x100 | 1000 | Piece |\n"
        "| MY-02 | Kraft Paper Packing Tape | 500 | Roll |\n\n"
        "Q1: Do you hold ISO 9001:2015?\n"
        "Q2: What is your delivery lead time from plant?\n"
    )
    mock_answers = json.dumps({"answers": {"Q01": "Yes, ISO 9001 valid till 2028.", "Q02": "6 calendar days ex-plant."}})
    client = UnifiedProcurementLLM(provider="openai", model="gpt-4o-mini", api_key="sk-fake")

    cfg = GenerationConfig(
        mode="quotes_for_existing_rfx",
        num_vendors=2,
        existing_rfx_raw=raw_md,
        use_ai_enrichment=True,
        seed=42,
    )
    with patch.object(client, "_call_text", return_value=mock_answers):
        res = generate_benchmark_dataset(cfg, target_dir=str(tmp_path / "ext"), llm_client=client)

    assert len(res.rfx.line_items) == 2
    assert len(res.rfx.questionnaire) == 2
    eml_path = os.path.join(
        str(tmp_path / "ext"),
        "vendors",
        res.vendor_summaries[0].folder_name,
        next(f for f in res.vendor_summaries[0].files if f.endswith(".eml")),
    )
    assert "ISO 9001 valid till 2028" in open(eml_path, encoding="utf-8").read()


def test_archive_rotation_and_edge_coverage(tmp_path):
    """Second run archives prior output; balanced 8-vendor run hits high edge-case coverage."""
    out = str(tmp_path / "arch")
    cfg = GenerationConfig(num_vendors=8, sku_count=20, edge_case_profile="balanced", seed=101)
    r1 = generate_benchmark_dataset(cfg, target_dir=out)
    covered = sum(1 for targets in r1.edge_case_coverage.values() if targets)
    assert covered >= 18, f"Expected >=18/20 edge cases covered at N=8, got {covered}: {r1.deferred_edge_cases}"

    r2 = generate_benchmark_dataset(cfg, target_dir=out)
    assert r2.archive_path is not None and os.path.exists(r2.archive_path)


@pytest.mark.parametrize("sku_count", [10, 25, 30, 50, 100])
def test_unique_random_sku_quantities_across_sizes(tmp_path, sku_count):
    """Every generated SKU receives a strictly unique natural trade quantity for any SKU count."""
    r_a = generate_benchmark_dataset(
        GenerationConfig(num_vendors=2, sku_count=sku_count, seed=1001, include_adversarial=False),
        target_dir=str(tmp_path / f"s_{sku_count}_a"),
    )
    r_b = generate_benchmark_dataset(
        GenerationConfig(num_vendors=2, sku_count=sku_count, seed=2002, include_adversarial=False),
        target_dir=str(tmp_path / f"s_{sku_count}_b"),
    )
    q_a = [it.annual_qty for it in r_a.rfx.line_items]
    q_b = [it.annual_qty for it in r_b.rfx.line_items]
    assert len(q_a) == len(set(q_a)) == sku_count
    assert len(q_b) == len(set(q_b)) == sku_count
    assert all(q in TRADE_QUANTITIES for q in q_a)
    assert q_a != q_b, "Different seeds must produce different randomized SKU quantities"


def test_feedback_qty_scaling_and_non_ai_packet_restriction(tmp_path):
    """Feedback qty scaling keeps quantities unique; non-AI auto-mix emits Excel/PDF/email only."""
    cfg = GenerationConfig(
        num_vendors=6,
        sku_count=30,
        feedback_prompt="increase volume 20%",
        packet_mix_mode="random",
        use_ai_enrichment=False,
        seed=303,
    )
    res = generate_benchmark_dataset(cfg, target_dir=str(tmp_path / "non_ai"))
    qtys = [it.annual_qty for it in res.rfx.line_items]
    assert len(qtys) == len(set(qtys)) == 30

    allowed_types = {"standard_excel_template", "clean_pdf_bundle", "good_email_inline"}
    for s in res.vendor_summaries:
        assert s.packet_type in allowed_types, f"Unexpected non-AI packet type: {s.packet_type}"
        assert not any(f.lower().endswith((".png", ".jpg", ".jpeg", ".docx")) for f in s.files)


def test_realistic_moq_pack_size_and_no_pack_double_multiplication(tmp_path):
    """MOQs and pack sizes never exceed annual_qty, and uom=='Pack' is never double-multiplied."""
    cfg = GenerationConfig(
        num_vendors=5,
        sku_count=30,
        packet_mix_mode="custom",
        selected_packet_types=["messy_excel_plus_email", "standard_excel_template"],
        seed=808,
    )
    res = generate_benchmark_dataset(cfg, target_dir=str(tmp_path / "pack_moq"))
    item_map = {it.item_code: it for it in res.rfx.line_items}
    gt_lines = json.load(open(os.path.join(res.output_dir, "ground_truth", "line_truth.json")))

    for gl in gt_lines:
        item = item_map[gl["item_code"]]
        if gl["pack_size"] is not None:
            assert gl["pack_size"] <= item.annual_qty
        # CP-029 has uom="Pack", pack_size=100, ref ~320 INR — must never jump to ~32,000 INR
        if item.item_code == "CP-029" and gl["expected_base_inr_per_piece"] is not None:
            if "outlier" not in gl["expected_flags"]:
                base = Decimal(gl["expected_base_inr_per_piece"])
                assert base < Decimal("1000"), f"Pack double-multiplication detected on CP-029: {base}"

    # Verify vendor Excel sheets have realistic MOQs <= annual_qty and no hardcoded Rs. 999.00 draft
    for s in res.vendor_summaries:
        if s.packet_type == "messy_excel_plus_email":
            xlsx_fn = next(f for f in s.files if f.endswith(".xlsx"))
            wb = openpyxl.load_workbook(os.path.join(res.output_dir, "vendors", s.folder_name, xlsx_fn))
            ws = wb.active
            for row in ws.iter_rows(min_row=5, values_only=True):
                if row and row[0] in item_map and isinstance(row[5], (int, float)):
                    assert row[5] <= item_map[row[0]].annual_qty
                if row and row[6] == "[HIDDEN_ROW]":
                    assert row[3] != "Rs. 999.00"
