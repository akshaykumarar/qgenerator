"""End-to-end tests verifying variable-count 'Use My Existing RFx' persistence across Steps 1–4."""
from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest
from streamlit.testing.v1 import AppTest

from src.config.settings import AppSettings
from src.generator.benchmark_generator import generate_benchmark_dataset
from src.generator.rfx_builder import parse_existing_rfx
from src.models.rfx_benchmark_schemas import GenerationConfig

APP_PATH = Path(__file__).resolve().parent.parent / "app.py"


def _make_markdown_rfx(sku_count: int) -> str:
    rows = [
        "| Item Code | Description | Qty | UOM |",
        "| --- | --- | --- | --- |",
    ]
    for i in range(1, sku_count + 1):
        rows.append(f"| CUST-{i:03d} | Custom 3-Ply Carton Size {i} | {100 * i} | Piece |")
    rows.append("")
    rows.append("Q1: Do you hold ISO 9001:2015?")
    rows.append("Q2: What is your delivery lead time from plant?")
    return "\n".join(rows)


def _click_button_by_key(at: AppTest, key: str) -> None:
    btn = next(b for b in at.button if b.key == key)
    btn.click()
    at.run(timeout=30)


@pytest.mark.parametrize("sku_count", [12, 30, 45])
def test_apptest_existing_rfx_variable_sku_counts_persist_across_steps(tmp_path, sku_count):
    """Pasting fewer (12), exact (30), or more (45) SKUs persists Steps 1 -> 2 -> 3 -> 1."""
    md = _make_markdown_rfx(sku_count)
    isolated_settings = AppSettings(dataset_dir=str(tmp_path / "ui_ds"))

    with patch("src.config.settings.get_settings", return_value=isolated_settings), patch(
        "app.get_settings", return_value=isolated_settings
    ):
        at = AppTest.from_file(APP_PATH)
        at.run(timeout=20)
        assert not at.exception

        # Step 1: Switch to Use My Existing RFx and paste variable SKU count
        mode_radio = next(r for r in at.radio if r.key == "cfg_mode_radio")
        mode_radio.set_value("quotes_for_existing_rfx")
        at.run(timeout=20)
        assert not at.exception

        ta = next(t for t in at.text_area if t.key == "cfg_existing_rfx_text_input")
        ta.set_value(md)
        at.run(timeout=20)
        assert not at.exception

        parsed = at.session_state["cfg_existing_rfx_parsed"]
        assert parsed is not None
        assert len(parsed.line_items) == sku_count
        assert len(parsed.questionnaire) == 2

        # Step 1 -> Step 2 (Step 1 unmounts; durable keys must survive)
        _click_button_by_key(at, "nav_next_1")
        assert not at.exception
        assert at.session_state["studio_step"] == 2
        assert at.session_state["cfg_existing_rfx_raw"] == md
        assert len(at.session_state["cfg_existing_rfx_parsed"].line_items) == sku_count

        # Step 2 -> Step 3
        _click_button_by_key(at, "nav_next_2")
        assert not at.exception
        assert at.session_state["studio_step"] == 3
        assert any(f"Existing RFx ({sku_count} SKUs, 2 Qs)" in m.value for m in at.markdown)

        # Generate on Step 3 and verify exact pasted SKUs (never 25 fresh CP-* SKUs)
        _click_button_by_key(at, "btn_run_gen")
        assert not at.exception
        res = at.session_state["generated_result"]
        assert res is not None
        assert res.rfx.source_mode == "quotes_for_existing_rfx"
        assert len(res.rfx.line_items) == sku_count
        assert [it.item_code for it in res.rfx.line_items] == [f"CUST-{i:03d}" for i in range(1, sku_count + 1)]

        # Step 3 -> Step 2 -> Step 1: text area re-hydrates pasted content cleanly
        _click_button_by_key(at, "nav_back_3")
        _click_button_by_key(at, "nav_back_2")
        assert not at.exception
        assert at.session_state["studio_step"] == 1
        ta_back = next(t for t in at.text_area if t.key == "cfg_existing_rfx_text_input")
        assert f"CUST-{sku_count:03d}" in ta_back.value


def test_apptest_editing_and_clearing_existing_rfx(tmp_path):
    """Editing text invalidates cache; Clear RFx disables Step 3 Generate without fallback."""
    isolated_settings = AppSettings(dataset_dir=str(tmp_path / "ui_clr"))
    with patch("src.config.settings.get_settings", return_value=isolated_settings), patch(
        "app.get_settings", return_value=isolated_settings
    ):
        at = AppTest.from_file(APP_PATH)
        at.run(timeout=20)
        next(r for r in at.radio if r.key == "cfg_mode_radio").set_value("quotes_for_existing_rfx")
        at.run(timeout=20)

        next(t for t in at.text_area if t.key == "cfg_existing_rfx_text_input").set_value(_make_markdown_rfx(30))
        at.run(timeout=20)
        assert len(at.session_state["cfg_existing_rfx_parsed"].line_items) == 30

        # Edit down to 8 SKUs -> signature changes & cache updates
        next(t for t in at.text_area if t.key == "cfg_existing_rfx_text_input").set_value(_make_markdown_rfx(8))
        at.run(timeout=20)
        assert len(at.session_state["cfg_existing_rfx_parsed"].line_items) == 8

        # Clear RFx removes all durable state
        _click_button_by_key(at, "btn_clear_existing_rfx")
        assert not at.exception
        assert at.session_state["cfg_existing_rfx_parsed"] is None
        assert at.session_state["cfg_existing_rfx_raw"] == ""

        # Jump to Step 3 -> Generate button disabled with warning (never silent 25-SKU fallback)
        _click_button_by_key(at, "jump_step_3")
        assert not at.exception
        gen_btn = next(b for b in at.button if b.key == "btn_run_gen")
        assert gen_btn.disabled is True
        assert any("No existing RFx detected" in w.value for w in at.warning)


def test_plain_text_existing_rfx_preserves_more_than_20_lines():
    """Plain-text fallback preserves >20 lines and gives each unquantified line a unique qty."""
    raw_lines = "\n".join(f"Custom Packaging Line Item #{i}" for i in range(1, 36))
    cfg = GenerationConfig(mode="quotes_for_existing_rfx", existing_rfx_raw=raw_lines, seed=42)
    parsed = parse_existing_rfx(cfg)
    assert len(parsed.line_items) == 35
    assert parsed.line_items[-1].item_code == "EXT-035"
    qtys = [it.annual_qty for it in parsed.line_items]
    assert len(qtys) == len(set(qtys)) == 35, "Plain-text fallback must not assign duplicate 100 to every line"


def test_plain_text_explicit_qty_pack_size_and_realistic_prices():
    """Inline user quantities stay exact, 'Pack of N' maps to pack_size, and prices are category-realistic."""
    raw = "\n".join([
        "3-Ply RSC Box (Pack of 25) - 500 pcs",
        "PET Heavy-Duty Strapping Roll - 1200 rolls",
        "7-Ply Palletized Bulk Gaylord Box",
        "LDPE Poly Liner Bag",
    ])
    parsed = parse_existing_rfx(GenerationConfig(mode="quotes_for_existing_rfx", existing_rfx_raw=raw, seed=7))
    items = parsed.line_items
    assert items[0].annual_qty == 500 and items[0].pack_size == 25 and items[0].uom == "Piece"
    assert items[1].annual_qty == 1200 and items[1].uom == "Roll"
    # Unquantified lines get distinct random trade quantities (not flat 100)
    assert items[2].annual_qty != items[3].annual_qty
    # Estimated prices reflect real product hierarchy (never flat Rs. 50.00)
    assert items[2].reference_base_inr_per_piece > items[3].reference_base_inr_per_piece * 20
    assert items[1].reference_base_inr_per_piece > 1000


def test_generator_existing_rfx_no_silent_fallback_and_parsed_copy(tmp_path):
    """Existing RFx mode raises ValueError when empty, and deep-copies pre-parsed RfxPackage."""
    with pytest.raises(ValueError, match="no parsed RFx"):
        generate_benchmark_dataset(
            GenerationConfig(mode="quotes_for_existing_rfx", num_vendors=2),
            target_dir=str(tmp_path / "empty_ext"),
        )

    parsed = parse_existing_rfx(
        GenerationConfig(mode="quotes_for_existing_rfx", existing_rfx_raw=_make_markdown_rfx(30))
    )
    res = generate_benchmark_dataset(
        GenerationConfig(mode="quotes_for_existing_rfx", num_vendors=2, seed=123),
        target_dir=str(tmp_path / "parsed_ext"),
        parsed_rfx=parsed,
    )
    assert len(res.rfx.line_items) == 30
    assert res.rfx is not parsed
    assert res.rfx.line_items is not parsed.line_items
