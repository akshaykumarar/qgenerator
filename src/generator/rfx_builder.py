"""RFx Builder, Multi-Format Existing-RFx Parser, and 4-Tab Standard Excel Template Generator.

Supports:
- mode='new_rfx_and_quotes': builds a rich RFx with natural B2B trade SKU counts & quantities,
  FY2025-26 historical price anchors (3-5 new SKUs with NO history, 1-2 with differing
  last_quoted vs last_awarded), and 10 standard compliance/commercial questions.
- mode='quotes_for_existing_rfx': parses user-provided RFx (JSON, Markdown table, CSV,
  Excel .xlsx, Word .docx, PDF, or plain text) preserving exact line items, quantities,
  specs, delivery office, and embedded questions.
- standard_template.xlsx: 4 tabs (Instructions, Vendor Info & Terms, Line Items Quote, Questionnaire).
"""
from __future__ import annotations

import csv
import io
import json
import os
import random
import re
from datetime import date, timedelta
from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from docx import Document
from pypdf import PdfReader

from src.generator.presets import (
    CORRUGATED_PACKAGING_SEED,
    DEFAULT_FX_RATES,
    DEFAULT_ORG_PROFILE,
    DELIVERY_OFFICES,
    STANDARD_QUESTIONNAIRE,
    TRADE_QUANTITIES,
    estimate_realistic_ref_price_inr,
    extract_pack_size_from_text,
    get_default_sku_count,
    pick_unique_trade_quantity,
)
from src.generator.pricing_math import D, q_display
from src.models.rfx_benchmark_schemas import (
    DeliveryOffice,
    FxRateRecord,
    GenerationConfig,
    HistoricalPriceRecord,
    QuestionnaireItem,
    RfxHeader,
    RfxLineItem,
    RfxPackage,
    TcoSettings,
)


def resolve_delivery_office(config: GenerationConfig) -> DeliveryOffice:
    """Resolve user-selected preset or custom delivery office."""
    if config.custom_delivery_office is not None:
        return config.custom_delivery_office
    return DELIVERY_OFFICES.get(config.delivery_office_code, DELIVERY_OFFICES["BLR-HQ"])


def _apply_feedback_to_lines(
    items: List[RfxLineItem],
    feedback_prompt: str,
    rng: Optional[random.Random] = None,
) -> List[RfxLineItem]:
    """Deterministically nudge baseline anchor prices/quantities from informal feedback."""
    fb = feedback_prompt.lower().strip()
    if not fb:
        return items

    pct_match = re.search(r"(\d+(?:\.\d+)?)\s*%", fb)
    pct = Decimal(pct_match.group(1)) / Decimal("100") if pct_match else Decimal("0.10")
    is_up = any(w in fb for w in ("increase", "raise", "hike", "higher", "inflation", "up", "surge"))
    is_down = any(w in fb for w in ("decrease", "drop", "discount", "lower", "cut", "reduce", "down"))
    is_qty = any(w in fb for w in ("qty", "quantity", "volume", "demand"))

    if not (is_up or is_down):
        return items

    factor = (Decimal("1") + pct) if is_up else max(Decimal("0.20"), Decimal("1") - pct)
    gen = rng or random.Random(42)

    tag_keywords = {
        "corrugated_3ply": ["3-ply", "3 ply", "3ply"],
        "corrugated_5ply": ["5-ply", "5 ply", "5ply"],
        "corrugated_7ply": ["7-ply", "7 ply", "7ply"],
        "packing_tape": ["tape"],
        "plastics": ["plastic", "bopp", "poly", "ldpe", "lldpe", "stretch", "bubble"],
        "paper_products": ["paper", "kraft", "carton", "box", "corrugated"],
        "die_cut": ["die-cut", "die cut", "diecut"],
    }
    matched_tags = {tag for tag, kws in tag_keywords.items() if any(kw in fb for kw in kws)}

    used_qtys: set[int] = set()
    updated: List[RfxLineItem] = []
    for item in items:
        copy = item.model_copy(deep=True)
        applies = (not matched_tags) or bool(matched_tags.intersection(set(copy.category_tags)))
        if applies:
            if is_qty and not any(w in fb for w in ("price", "rate", "cost")):
                scaled = float(D(copy.annual_qty) * factor)
                copy.annual_qty = pick_unique_trade_quantity(
                    scaled, used_qtys, gen, choices=TRADE_QUANTITIES, low_factor=0.8, high_factor=1.25
                )
            else:
                copy.reference_base_inr_per_piece = q_display(copy.reference_base_inr_per_piece * factor)
        else:
            if copy.annual_qty in used_qtys:
                copy.annual_qty = pick_unique_trade_quantity(float(copy.annual_qty), used_qtys, gen)
            else:
                used_qtys.add(copy.annual_qty)
        updated.append(copy)
    return updated


def _build_historical_prices(
    line_items: List[RfxLineItem],
    rng: random.Random,
    issue_date_str: str,
) -> List[HistoricalPriceRecord]:
    """Generate FY2025-26 historical price benchmarks.

    Deliberately leaves 3-5 SKUs with NO historical price (new SKUs) and gives
    1-2 SKUs differing last_quoted vs last_awarded anchors to test ambiguity detection.
    """
    n = len(line_items)
    if n == 0:
        return []

    no_hist_count = min(max(3, n // 6), 5, max(0, n - 2))
    # Ensure multi-tag kraft paper tape keeps history so collision rule fires meaningfully
    eligible_for_no_hist = [
        it for it in line_items
        if not ({"paper_products", "packing_tape"}.issubset(set(it.category_tags)))
    ]
    no_hist_items = set(it.item_code for it in rng.sample(eligible_for_no_hist, min(no_hist_count, len(eligible_for_no_hist))))

    with_hist = [it for it in line_items if it.item_code not in no_hist_items]
    ambig_count = min(2, max(1, len(with_hist) // 10)) if len(with_hist) >= 2 else 0
    ambig_codes = set(it.item_code for it in rng.sample(with_hist, ambig_count)) if ambig_count else set()

    issue_dt = date.fromisoformat(issue_date_str)
    records: List[HistoricalPriceRecord] = []

    for item in with_hist:
        base_prev = q_display(item.reference_base_inr_per_piece * D(str(round(rng.uniform(0.91, 1.03), 3))))
        eff_date = (issue_dt - timedelta(days=rng.choice([120, 180, 240, 300]))).isoformat()
        records.append(
            HistoricalPriceRecord(
                item_code=item.item_code,
                vendor_code=rng.choice(["VND-001", "VND-002", "VND-004", None]),
                anchor_type="last_awarded",
                unit_price=base_prev,
                currency="INR",
                unit_basis="per_piece",
                price_inr_per_piece=base_prev,
                effective_date=eff_date,
                period_label="FY2025-26",
            )
        )
        if item.item_code in ambig_codes:
            quoted_prev = q_display(base_prev * D(str(round(rng.uniform(1.06, 1.14), 3))))
            records.append(
                HistoricalPriceRecord(
                    item_code=item.item_code,
                    vendor_code="VND-002",
                    anchor_type="last_quoted",
                    unit_price=quoted_prev,
                    currency="INR",
                    unit_basis="per_piece",
                    price_inr_per_piece=quoted_prev,
                    effective_date=(issue_dt - timedelta(days=rng.choice([60, 90]))).isoformat(),
                    period_label="FY2025-26",
                )
            )
    return records


def build_new_rfx(
    config: GenerationConfig,
    rng: random.Random,
    ai_skus: Optional[List[Dict[str, Any]]] = None,
) -> RfxPackage:
    """Build a fresh canonical RFx package from category presets or AI-enriched SKU seed."""
    office = resolve_delivery_office(config)
    sku_count = config.sku_count or get_default_sku_count(config.category)
    issue_dt = date.today().isoformat()
    rfx_id = f"RFX-{date.today().strftime('%Y%m')}-{rng.randint(100, 999)}"

    header = RfxHeader(
        rfx_id=rfx_id,
        title=f"Annual Rate Contract — {config.category} ({office.city})",
        category=config.category,
        issue_date=issue_dt,
        delivery_office=office,
        incoterm_freight_basis="FOR Buyer Plant (Freight Included Preferred)",
        tax_treatment="GST 12% extra as applicable (HSN mandatory)",
        payment_terms=f"Net {config.org_profile.credit_benchmark_days} days from GRN",
        validity_days=90,
        contract_duration_months=12,
        reference_fx_rates=[r.model_copy(deep=True) for r in DEFAULT_FX_RATES],
        tco_settings=TcoSettings(credit_benchmark_days=config.org_profile.credit_benchmark_days),
    )

    line_items: List[RfxLineItem] = []
    used_qtys: set[int] = set()
    if ai_skus:
        for idx, raw in enumerate(ai_skus[:sku_count], start=1):
            desc = str(raw.get("description") or f"{config.category} Item {idx}")
            uom = str(raw.get("uom") or "Piece")
            pack_sz = raw.get("pack_size") or extract_pack_size_from_text(desc)
            raw_qty_val = raw.get("annual_qty")
            target_qty = float(raw_qty_val) if raw_qty_val else float(rng.choice([500, 1000, 2500, 5000, 10000]))
            qty = pick_unique_trade_quantity(target_qty, used_qtys, rng)
            wt_val = D(raw["nominal_weight_kg"]) if raw.get("nominal_weight_kg") else None
            raw_ref = raw.get("ref_inr")
            if raw_ref not in (None, "", 0, "0"):
                ref_price = q_display(D(raw_ref))
            else:
                ref_price = estimate_realistic_ref_price_inr(
                    description=desc,
                    ply=raw.get("ply"),
                    uom=uom,
                    length_mm=raw.get("length_mm"),
                    width_mm=raw.get("width_mm"),
                    height_mm=raw.get("height_mm"),
                    flute_type=raw.get("flute_type"),
                    gsm_label=raw.get("gsm_label"),
                    nominal_weight_kg=wt_val,
                    is_printed=bool(raw.get("is_printed", False)),
                    is_die_cut=bool(raw.get("is_die_cut", False)),
                    pack_size=int(pack_sz) if pack_sz else None,
                    rng=rng,
                )
            line_items.append(
                RfxLineItem(
                    line_number=idx,
                    item_code=str(raw.get("item_code") or f"ITM-{idx:03d}"),
                    description=desc,
                    ply=raw.get("ply"),
                    length_mm=raw.get("length_mm"),
                    width_mm=raw.get("width_mm"),
                    height_mm=raw.get("height_mm"),
                    flute_type=raw.get("flute_type"),
                    gsm_label=raw.get("gsm_label"),
                    gsm_breakdown=raw.get("gsm_breakdown"),
                    print_spec=raw.get("print_spec"),
                    is_printed=bool(raw.get("is_printed", False)),
                    is_die_cut=bool(raw.get("is_die_cut", False)),
                    nominal_weight_kg=wt_val,
                    pack_size=int(pack_sz) if pack_sz else None,
                    annual_qty=qty,
                    uom=uom,
                    category_tags=list(raw.get("category_tags") or ["paper_products"]),
                    hsn_code=str(raw.get("hsn_code") or "48191010"),
                    reference_base_inr_per_piece=ref_price,
                )
            )
    else:
        pool = list(CORRUGATED_PACKAGING_SEED)
        # Guarantee multi-tag kraft paper tape is included when generating >= 10 items
        chosen = pool[: min(sku_count, len(pool))]
        if sku_count > len(pool):
            for extra_i in range(len(pool) + 1, sku_count + 1):
                template = dict(pool[(extra_i - 1) % len(pool)])
                template["item_code"] = f"CP-{extra_i:03d}"
                template["description"] = f"{template['description']} — Series {extra_i}"
                chosen.append(template)

        for idx, s in enumerate(chosen, start=1):
            jitter = D(str(round(rng.uniform(0.95, 1.06), 3)))
            ref_price = q_display(s["ref_inr"] * jitter)
            qty = pick_unique_trade_quantity(float(s["annual_qty"]), used_qtys, rng)
            pack_sz = s.get("pack_size") or extract_pack_size_from_text(s["description"])
            line_items.append(
                RfxLineItem(
                    line_number=idx,
                    item_code=s["item_code"],
                    description=s["description"],
                    ply=s["ply"],
                    length_mm=s["length_mm"],
                    width_mm=s["width_mm"],
                    height_mm=s["height_mm"],
                    flute_type=s["flute_type"],
                    gsm_label=s["gsm_label"],
                    gsm_breakdown=s["gsm_breakdown"],
                    print_spec=s["print_spec"],
                    is_printed=s["is_printed"],
                    is_die_cut=s["is_die_cut"],
                    nominal_weight_kg=s["nominal_weight_kg"],
                    pack_size=pack_sz,
                    annual_qty=qty,
                    uom=s["uom"],
                    category_tags=list(s["category_tags"]),
                    hsn_code=s["hsn_code"],
                    reference_base_inr_per_piece=ref_price,
                )
            )

    if config.feedback_prompt:
        line_items = _apply_feedback_to_lines(line_items, config.feedback_prompt, rng=rng)

    historical = _build_historical_prices(line_items, rng, issue_dt)
    questionnaire = [q.model_copy(deep=True) for q in STANDARD_QUESTIONNAIRE]

    return RfxPackage(
        org_profile=config.org_profile.model_copy(deep=True),
        header=header,
        line_items=line_items,
        historical_prices=historical,
        questionnaire=questionnaire,
        source_mode="new_rfx_and_quotes",
    )


# ---------------------------------------------------------------------------
# EXISTING RFX PARSER (JSON / Markdown / CSV / XLSX / DOCX / PDF / Plain Text)
# ---------------------------------------------------------------------------
def _extract_questions_from_text(text: str) -> List[QuestionnaireItem]:
    """Detect numbered or '?' questions embedded inside pasted/uploaded RFx text."""
    found: List[QuestionnaireItem] = []
    seen: set[str] = set()
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        cleaned = re.sub(r"^(?:Q\s*\d+[:.)\-]|\d+[:.)\-]|[-*•])\s*", "", line, flags=re.IGNORECASE).strip()
        looks_like_q = "?" in cleaned or re.match(r"^Q\s*\d+[:.)\-]", line, flags=re.IGNORECASE)
        if looks_like_q and len(cleaned) >= 12 and cleaned.lower() not in seen:
            seen.add(cleaned.lower())
            num = len(found) + 1
            proof = None
            cl_low = cleaned.lower()
            if "iso" in cl_low:
                proof = "ISO_9001"
            elif "ect" in cl_low or "bct" in cl_low or "test report" in cl_low:
                proof = "ECT_TEST"
            elif "fsc" in cl_low or "sustainab" in cl_low:
                proof = "FSC"
            found.append(
                QuestionnaireItem(
                    question_id=f"Q{num:02d}",
                    number=num,
                    question_text=cleaned,
                    is_mandatory=("optional" not in cl_low),
                    proof_required=proof,
                    expected_answer_type="yes_no_with_proof" if proof else "text",
                )
            )
    return found


def _norm_key(k: str) -> str:
    return re.sub(r"[^a-z0-9]", "", k.lower())


_UOM_MAP = {
    "pc": "Piece", "pcs": "Piece", "piece": "Piece", "pieces": "Piece",
    "unit": "Piece", "units": "Piece", "box": "Piece", "boxes": "Piece",
    "roll": "Roll", "rolls": "Roll",
    "pack": "Pack", "packs": "Pack", "pkt": "Pack", "pkts": "Pack", "bundle": "Pack", "bundles": "Pack",
    "set": "Set", "sets": "Set",
    "kg": "Kg", "kgs": "Kg",
    "m": "Metre", "mtr": "Metre", "meter": "Metre", "metre": "Metre", "metres": "Metre", "meters": "Metre",
}


def _parse_plain_text_line(line: str, idx: int) -> Dict[str, Any]:
    """Parse an unstructured plain-text RFx line, separating 'Pack of N' from actual order qty."""
    desc = line.strip()[:160]
    pack_size = extract_pack_size_from_text(desc)

    # Remove pack/bundle phrases before scanning for order qty so 'Pack of 25' is never read as qty=25
    scrubbed = re.sub(
        r"\b(?:pack|pkt|packet|bundle|box|carton)\s+of\s+\d{1,5}\b",
        "",
        desc,
        flags=re.IGNORECASE,
    )
    scrubbed = re.sub(
        r"\b\d{1,5}\s*(?:pcs?|pieces?|bags?|labels?|units?)\s*/\s*(?:pack|pkt|bundle|roll|box)\b",
        "",
        scrubbed,
        flags=re.IGNORECASE,
    )

    qty_val: Optional[int] = None
    uom_val = "Piece"
    m_explicit = re.search(
        r"\b(?:qty|quantity|vol|volume)\s*[:=\-]?\s*(\d{1,3}(?:,\d{3})+|\d+)\s*([a-zA-Z]+)?\b",
        scrubbed,
        flags=re.IGNORECASE,
    )
    m_unit = re.search(
        r"(\d{1,3}(?:,\d{3})+|\d+)\s*(pcs?|pieces?|units?|boxes?|rolls?|packs?|pkts?|bundles?|sets?|kgs?|metres?|meters?|mtr)\b",
        scrubbed,
        flags=re.IGNORECASE,
    )
    match = m_explicit or m_unit
    if match:
        qty_raw = match.group(1).replace(",", "")
        if qty_raw.isdigit() and int(qty_raw) > 0:
            qty_val = int(qty_raw)
        unit_tok = (match.group(2) or "").lower()
        if unit_tok in _UOM_MAP:
            uom_val = _UOM_MAP[unit_tok]

    row: Dict[str, Any] = {
        "item_code": f"EXT-{idx:03d}",
        "description": desc,
        "uom": uom_val,
    }
    if qty_val is not None:
        row["annual_qty"] = qty_val
    if pack_size is not None:
        row["pack_size"] = pack_size
    return row


def _parse_rows_to_line_items(
    rows: List[Dict[str, Any]],
    warnings: List[str],
    rng: Optional[random.Random] = None,
) -> List[RfxLineItem]:
    """Normalize heterogeneous dict rows to RfxLineItem.

    Preserves explicit user-supplied quantities verbatim. Only synthesizes unique random
    natural trade quantities (and realistic category-based reference prices) when absent.
    """
    gen = rng or random.Random()
    # First reserve all valid explicit quantities so synthesized defaults never collide with them
    used_qtys: set[int] = set()
    explicit_qtys: Dict[int, int] = {}
    for idx, row in enumerate(rows, start=1):
        nmap = {_norm_key(str(k)): v for k, v in row.items() if k is not None}
        raw_qty = (
            nmap.get("annualqty") if nmap.get("annualqty") not in (None, "") else
            nmap.get("qty") if nmap.get("qty") not in (None, "") else
            nmap.get("quantity") if nmap.get("quantity") not in (None, "") else
            nmap.get("annualvolume") if nmap.get("annualvolume") not in (None, "") else
            nmap.get("boqqty")
        )
        if raw_qty not in (None, ""):
            try:
                q_int = int(float(str(raw_qty).replace(",", "").strip()))
                if q_int > 0:
                    explicit_qtys[idx] = q_int
                    used_qtys.add(q_int)
            except (ValueError, TypeError):
                pass

    synthesized_qty_count = 0
    estimated_price_count = 0
    items: List[RfxLineItem] = []

    for idx, row in enumerate(rows, start=1):
        nmap = {_norm_key(str(k)): v for k, v in row.items() if k is not None}
        code = str(
            nmap.get("itemcode") or nmap.get("skucode") or nmap.get("sku")
            or nmap.get("code") or f"EXT-{idx:03d}"
        ).strip()
        desc = str(
            nmap.get("description") or nmap.get("itemdescription") or nmap.get("name")
            or nmap.get("item") or nmap.get("spec") or code
        ).strip()

        if idx in explicit_qtys:
            qty = explicit_qtys[idx]
        else:
            target = float(gen.choice([250, 500, 1000, 2500, 5000, 10000]))
            qty = pick_unique_trade_quantity(target, used_qtys, gen, low_factor=0.3, high_factor=2.5)
            synthesized_qty_count += 1

        uom = str(nmap.get("uom") or nmap.get("unit") or "Piece").strip()
        raw_pack = nmap.get("packsize") or nmap.get("bundle") or nmap.get("bundlesize") or nmap.get("perpack")
        pack_size: Optional[int] = None
        if raw_pack not in (None, "", "null", "None"):
            try:
                ps_int = int(float(str(raw_pack).replace(",", "").strip()))
                if ps_int > 0:
                    pack_size = ps_int
            except (ValueError, TypeError):
                pack_size = None
        if pack_size is None:
            pack_size = extract_pack_size_from_text(desc)

        raw_w = nmap.get("nominalweightkg") or nmap.get("weightkg")
        weight = None
        if raw_w not in (None, "", "null", "None"):
            try:
                w = D(str(raw_w))
                weight = w if w > 0 else None
            except Exception:
                weight = None

        raw_tags = nmap.get("categorytags") or nmap.get("tags") or nmap.get("category")
        if isinstance(raw_tags, list):
            tags = [str(t).strip() for t in raw_tags if str(t).strip()]
        elif isinstance(raw_tags, str) and raw_tags.strip():
            tags = [t.strip() for t in re.split(r"[,;|]", raw_tags) if t.strip()]
        else:
            tags = ["paper_products"]
            if "tape" in desc.lower():
                tags.append("packing_tape")
            if any(w in desc.lower() for w in ("plastic", "bopp", "poly", "ldpe", "lldpe", "stretch")):
                tags.append("plastics")

        ply_val = None
        m_ply = re.search(r"([357])[\s\-]*ply", desc.lower())
        if nmap.get("ply") in (3, 5, 7, "3", "5", "7"):
            ply_val = int(nmap["ply"])
        elif m_ply:
            ply_val = int(m_ply.group(1))

        length_mm = int(nmap["lengthmm"]) if str(nmap.get("lengthmm", "")).isdigit() else None
        width_mm = int(nmap["widthmm"]) if str(nmap.get("widthmm", "")).isdigit() else None
        height_mm = int(nmap["heightmm"]) if str(nmap.get("heightmm", "")).isdigit() else None
        flute_type = str(nmap["flutetype"]) if nmap.get("flutetype") else None
        gsm_label = str(nmap["gsmlabel"]) if nmap.get("gsmlabel") else None
        is_printed = bool(nmap.get("isprinted", "print" in desc.lower()))
        is_die_cut = bool(nmap.get("isdiecut", "die" in desc.lower()))

        raw_base = (
            nmap.get("referencebaseinrperpiece") or nmap.get("baseline")
            or nmap.get("baserate") or nmap.get("targetprice") or nmap.get("estprice")
        )
        ref_inr: Optional[Decimal] = None
        if raw_base not in (None, ""):
            try:
                parsed_ref = q_display(D(str(raw_base).replace("₹", "").replace("INR", "").replace(",", "").strip()))
                if parsed_ref > 0:
                    ref_inr = parsed_ref
            except Exception:
                ref_inr = None
        if ref_inr is None:
            ref_inr = estimate_realistic_ref_price_inr(
                description=desc,
                ply=ply_val,
                uom=uom,
                length_mm=length_mm,
                width_mm=width_mm,
                height_mm=height_mm,
                flute_type=flute_type,
                gsm_label=gsm_label,
                nominal_weight_kg=weight,
                is_printed=is_printed,
                is_die_cut=is_die_cut,
                pack_size=pack_size,
                rng=gen,
            )
            estimated_price_count += 1

        items.append(
            RfxLineItem(
                line_number=int(nmap.get("linenumber") or idx),
                item_code=code,
                description=desc,
                ply=ply_val,
                length_mm=length_mm,
                width_mm=width_mm,
                height_mm=height_mm,
                flute_type=flute_type,
                gsm_label=gsm_label,
                is_printed=is_printed,
                is_die_cut=is_die_cut,
                nominal_weight_kg=weight,
                pack_size=pack_size,
                annual_qty=qty,
                uom=uom,
                category_tags=tags,
                hsn_code=str(nmap.get("hsncode") or "48191010"),
                reference_base_inr_per_piece=ref_inr,
            )
        )

    if synthesized_qty_count:
        warnings.append(
            f"Assigned unique random trade quantities to {synthesized_qty_count} line(s) missing explicit qty."
        )
    if estimated_price_count:
        warnings.append(
            f"Estimated realistic INR reference prices for {estimated_price_count} line(s) without baseline pricing."
        )
    return items


def _parse_markdown_or_pipe_table(text: str) -> List[Dict[str, Any]]:
    """Extract row dicts from a Markdown or pipe-separated table."""
    lines = [ln.strip() for ln in text.splitlines() if "|" in ln]
    if len(lines) < 2:
        return []
    headers = [h.strip() for h in lines[0].strip("|").split("|")]
    rows: List[Dict[str, Any]] = []
    for ln in lines[1:]:
        if re.match(r"^\|?[\s:\-|]+\|?$", ln):
            continue
        cols = [c.strip() for c in ln.strip("|").split("|")]
        if len(cols) >= 2:
            rows.append({headers[i]: cols[i] for i in range(min(len(headers), len(cols)))})
    return rows


def parse_existing_rfx(
    config: GenerationConfig,
    raw_bytes: Optional[bytes] = None,
    rng: Optional[random.Random] = None,
) -> RfxPackage:
    """Parse an existing RFx provided as JSON, Markdown, CSV, XLSX, DOCX, PDF, or plain text."""
    gen = rng or (random.Random(config.seed) if config.seed is not None else random.Random())
    office = resolve_delivery_office(config)
    warnings: List[str] = []
    fname = (config.existing_rfx_filename or "").lower()
    raw_text = (config.existing_rfx_raw or "").strip()

    parsed_rows: List[Dict[str, Any]] = []
    parsed_questions: List[QuestionnaireItem] = []
    parsed_hist: List[HistoricalPriceRecord] = []
    title = f"Existing RFx — {config.category}"

    # 1. Binary Office/PDF uploads
    if raw_bytes is not None and fname.endswith(".xlsx"):
        wb = openpyxl.load_workbook(io.BytesIO(raw_bytes), data_only=True)
        for sheet_name in wb.sheetnames:
            ws = wb[sheet_name]
            all_rows = list(ws.iter_rows(values_only=True))
            if not all_rows:
                continue
            if "question" in sheet_name.lower():
                for r in all_rows[1:]:
                    txt = " ".join(str(c).strip() for c in r if c is not None).strip()
                    if txt and len(txt) >= 10:
                        parsed_questions.extend(_extract_questions_from_text(txt if "?" in txt else f"Q{len(parsed_questions)+1}: {txt}"))
                continue
            # Find header row
            hdr_idx = None
            for i, r in enumerate(all_rows[:12]):
                joined = " ".join(str(c or "").lower() for c in r)
                if any(k in joined for k in ("item", "sku", "description", "qty", "quantity")):
                    hdr_idx = i
                    break
            if hdr_idx is not None:
                headers = [str(c or f"col_{j}").strip() for j, c in enumerate(all_rows[hdr_idx])]
                for r in all_rows[hdr_idx + 1 :]:
                    if not r or not any(c is not None and str(c).strip() for c in r):
                        continue
                    parsed_rows.append({headers[j]: r[j] for j in range(min(len(headers), len(r)))})
    elif raw_bytes is not None and fname.endswith(".docx"):
        doc = Document(io.BytesIO(raw_bytes))
        raw_text = "\n".join(p.text for p in doc.paragraphs if p.text.strip())
        for tbl in doc.tables:
            t_rows = [[c.text.strip() for c in row.cells] for row in tbl.rows]
            if len(t_rows) >= 2:
                headers = t_rows[0]
                for r in t_rows[1:]:
                    parsed_rows.append({headers[j]: r[j] for j in range(min(len(headers), len(r)))})
    elif raw_bytes is not None and fname.endswith(".pdf"):
        reader = PdfReader(io.BytesIO(raw_bytes))
        raw_text = "\n".join(p.extract_text() or "" for p in reader.pages)
    elif raw_bytes is not None and not raw_text:
        raw_text = raw_bytes.decode("utf-8", errors="replace")

    # 2. Text / JSON / CSV / Markdown parsing
    if not parsed_rows and raw_text:
        # Try JSON first
        if raw_text.lstrip().startswith(("{", "[")):
            try:
                data = json.loads(raw_text)
                if isinstance(data, list):
                    parsed_rows = [r for r in data if isinstance(r, dict)]
                elif isinstance(data, dict):
                    title = str(data.get("title") or title)
                    if isinstance(data.get("line_items"), list):
                        parsed_rows = data["line_items"]
                    elif isinstance(data.get("items"), list):
                        parsed_rows = data["items"]
                    if isinstance(data.get("questionnaire"), list):
                        for idx, q in enumerate(data["questionnaire"], start=1):
                            if isinstance(q, str):
                                parsed_questions.append(
                                    QuestionnaireItem(question_id=f"Q{idx:02d}", number=idx, question_text=q)
                                )
                            elif isinstance(q, dict):
                                parsed_questions.append(
                                    QuestionnaireItem(
                                        question_id=str(q.get("question_id") or f"Q{idx:02d}"),
                                        number=int(q.get("number") or idx),
                                        question_text=str(q.get("question_text") or q.get("question") or ""),
                                        is_mandatory=bool(q.get("is_mandatory", True)),
                                        proof_required=q.get("proof_required"),
                                    )
                                )
                    if isinstance(data.get("historical_prices"), list):
                        for h in data["historical_prices"]:
                            try:
                                parsed_hist.append(HistoricalPriceRecord.model_validate(h))
                            except Exception:
                                continue
                    if isinstance(data.get("delivery_office"), dict):
                        try:
                            office = DeliveryOffice.model_validate(data["delivery_office"])
                        except Exception:
                            warnings.append("Could not validate input delivery_office; using selected preset.")
            except json.JSONDecodeError as exc:
                warnings.append(f"Invalid JSON input ({exc.msg}); attempting tabular fallback.")

        # Markdown / pipe table
        if not parsed_rows and "|" in raw_text:
            parsed_rows = _parse_markdown_or_pipe_table(raw_text)

        # CSV
        if not parsed_rows and "," in raw_text:
            try:
                sample_lines = [ln for ln in raw_text.splitlines() if "," in ln]
                if len(sample_lines) >= 2:
                    reader_csv = csv.DictReader(sample_lines)
                    parsed_rows = [dict(r) for r in reader_csv if any(str(v or "").strip() for v in r.values())]
            except Exception:
                pass

    if raw_text and not parsed_questions:
        parsed_questions = _extract_questions_from_text(raw_text)

    if not parsed_rows:
        warnings.append("No structured table detected; parsed plain-text lines (keeping any inline qty/pack specs).")
        fallback_lines = [ln.strip() for ln in raw_text.splitlines() if ln.strip() and "?" not in ln]
        if fallback_lines:
            parsed_rows = [_parse_plain_text_line(ln, i + 1) for i, ln in enumerate(fallback_lines)]
        else:
            parsed_rows = [
                {
                    "item_code": s["item_code"],
                    "description": s["description"],
                    "annual_qty": s["annual_qty"],
                    "uom": s["uom"],
                    "pack_size": s.get("pack_size"),
                    "ref_inr": str(s["ref_inr"]),
                }
                for s in CORRUGATED_PACKAGING_SEED[:5]
            ]

    line_items = _parse_rows_to_line_items(parsed_rows, warnings, rng=gen)
    if not parsed_questions:
        warnings.append("No questions detected in uploaded RFx; attached the standard 10-question set.")
        parsed_questions = [q.model_copy(deep=True) for q in STANDARD_QUESTIONNAIRE]
    if not parsed_hist:
        warnings.append("No historical prices supplied in uploaded RFx; relative 'last year' rules will flag missing anchors.")

    header = RfxHeader(
        rfx_id=f"RFX-EXT-{date.today().strftime('%Y%m%d')}",
        title=title,
        category=config.category,
        issue_date=date.today().isoformat(),
        delivery_office=office,
        payment_terms=f"Net {config.org_profile.credit_benchmark_days} days from GRN",
        reference_fx_rates=[r.model_copy(deep=True) for r in DEFAULT_FX_RATES],
        tco_settings=TcoSettings(credit_benchmark_days=config.org_profile.credit_benchmark_days),
    )

    return RfxPackage(
        org_profile=config.org_profile.model_copy(deep=True),
        header=header,
        line_items=line_items,
        historical_prices=parsed_hist,
        questionnaire=parsed_questions,
        source_mode="quotes_for_existing_rfx",
        parsing_warnings=warnings,
    )


# ---------------------------------------------------------------------------
# STANDARD 4-TAB ORG EXCEL TEMPLATE (standard_template.xlsx)
# ---------------------------------------------------------------------------
def write_standard_template_xlsx(rfx: RfxPackage, out_path: str) -> bytes:
    """Create the official 4-tab standard RFx Excel template.

    Tabs: Instructions | Vendor Info & Terms | Line Items Quote | Questionnaire
    """
    wb = openpyxl.Workbook()
    hdr_fill = PatternFill(start_color="1C1C1E", end_color="1C1C1E", fill_type="solid")
    hdr_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    sub_fill = PatternFill(start_color="F3F4F6", end_color="F3F4F6", fill_type="solid")
    thin = Border(
        left=Side(style="thin", color="D1D5DB"),
        right=Side(style="thin", color="D1D5DB"),
        top=Side(style="thin", color="D1D5DB"),
        bottom=Side(style="thin", color="D1D5DB"),
    )

    # Tab 1: Instructions
    ws_inst = wb.active
    ws_inst.title = "Instructions"
    ws_inst.column_dimensions["A"].width = 88
    lines = [
        f"{rfx.org_profile.legal_name.upper()} — STANDARD RFX QUOTATION TEMPLATE",
        f"RFx ID: {rfx.header.rfx_id}  |  Title: {rfx.header.title}",
        f"Delivery Office: {rfx.header.delivery_office.office_name}, {rfx.header.delivery_office.city}, {rfx.header.delivery_office.state}",
        f"GSTIN (Buyer): {rfx.header.delivery_office.gstin}",
        "",
        "SUBMISSION INSTRUCTIONS:",
        "1. Complete ALL yellow/blank fields on 'Vendor Info & Terms', 'Line Items Quote', and 'Questionnaire'.",
        "2. Do NOT delete or reorder columns or alter Item Codes / Annual Quantities.",
        "3. Leave unquoted items blank or write 'Not quoted' — NEVER enter 0 for an unquoted item.",
        "4. Declare exact Currency (INR/USD/EUR), Unit Basis (per_piece, per_100_pieces, per_kg, per_pack), and Pack Size.",
        "5. Attach valid copies of mandatory certificates (ISO 9001:2015, ECT/BCT Lab Report).",
        f"6. Preferred Terms: {rfx.header.incoterm_freight_basis} | {rfx.header.payment_terms} | Validity {rfx.header.validity_days} days.",
    ]
    for i, txt in enumerate(lines, start=1):
        cell = ws_inst.cell(row=i, column=1, value=txt)
        if i == 1:
            cell.font = Font(name="Calibri", size=14, bold=True, color="1C1C1E")
        elif i == 6:
            cell.font = Font(name="Calibri", size=11, bold=True, color="1C1C1E")

    # Tab 2: Vendor Info & Terms
    ws_info = wb.create_sheet("Vendor Info & Terms")
    ws_info.append(["Field", "Vendor Entry"])
    for c in ws_info[1]:
        c.fill, c.font = hdr_fill, hdr_font
    fields = [
        "Vendor Legal Name", "Vendor Code (if registered)", "Contact Name", "Email", "Phone",
        "Dispatch City", "Dispatch State", "Dispatch Country", "GSTIN / Tax ID",
        "Quote Currency (INR/USD/EUR)", "Tax Basis (Ex-Tax / Inclusive)", "Tax Rate %",
        "Incoterms / Freight Basis", "Freight Charge (INR/pc or %)", "Interstate Tolls / Customs Notes",
        "Lead Time (Calendar Days)", "Payment / Credit Terms", "Quote Validity (Days)", "Quote Date",
    ]
    for f in fields:
        ws_info.append([f, ""])
        ws_info.cell(row=ws_info.max_row, column=1).fill = sub_fill
        ws_info.cell(row=ws_info.max_row, column=1).border = thin
        ws_info.cell(row=ws_info.max_row, column=2).border = thin
    ws_info.column_dimensions["A"].width = 34
    ws_info.column_dimensions["B"].width = 46

    # Tab 3: Line Items Quote
    ws_li = wb.create_sheet("Line Items Quote")
    headers = [
        "Line #", "Item Code", "Description", "Ply", "L x W x H (mm)", "Flute / GSM",
        "Nominal Wt (kg)", "Annual Qty", "UOM", "HSN",
        "Unit Price", "Currency", "Unit Basis", "Pack Size", "Freight/pc (INR)",
        "MOQ", "Lead Time (Days)", "Remarks",
    ]
    ws_li.append(headers)
    for c in ws_li[1]:
        c.fill, c.font, c.alignment = hdr_fill, hdr_font, Alignment(horizontal="center", vertical="center")
    for it in rfx.line_items:
        dims = f"{it.length_mm or '-'}x{it.width_mm or '-'}x{it.height_mm or '-'}"
        fg = f"{it.flute_type or '-'} / {it.gsm_label or '-'}"
        ws_li.append([
            it.line_number, it.item_code, it.description, it.ply or "", dims, fg,
            float(it.nominal_weight_kg) if it.nominal_weight_kg is not None else "",
            it.annual_qty, it.uom, it.hsn_code,
            "", "", "", it.pack_size or "", "", "", "", "",
        ])
    widths = [8, 12, 46, 6, 16, 22, 14, 12, 8, 12, 14, 10, 16, 10, 15, 10, 15, 24]
    for col_i, w in enumerate(widths, start=1):
        ws_li.column_dimensions[openpyxl.utils.get_column_letter(col_i)].width = w

    # Tab 4: Questionnaire
    ws_q = wb.create_sheet("Questionnaire")
    ws_q.append(["Q#", "Question", "Mandatory", "Proof Required", "Vendor Response", "Attached File"])
    for c in ws_q[1]:
        c.fill, c.font = hdr_fill, hdr_font
    for q in rfx.questionnaire:
        ws_q.append([
            q.question_id, q.question_text, "Yes" if q.is_mandatory else "Optional",
            q.proof_required or "", "", "",
        ])
    ws_q.column_dimensions["A"].width = 8
    ws_q.column_dimensions["B"].width = 58
    ws_q.column_dimensions["C"].width = 12
    ws_q.column_dimensions["D"].width = 16
    ws_q.column_dimensions["E"].width = 42
    ws_q.column_dimensions["F"].width = 28

    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    wb.save(out_path)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
