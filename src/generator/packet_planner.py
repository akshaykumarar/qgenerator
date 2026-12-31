"""Deterministic Packet, Image Quality & 20-Edge-Case Planner.

Assigns each vendor:
- heterogeneous packet type (standard Excel, messy Excel + email, clean PDF, good email,
  bad email + images, rate card PDF/photo, Word prose bundle, combo of everything)
- image quality ('good' | 'bad' | 'combo') when images are included
- certificate validity guaranteeing >= 1 disqualified vendor and >= 1 qualified vendor
  with optional warning when num_vendors >= 3 (outside clean_template_mix)
- proportional assignment of all 20 edge cases across the vendor set + adversarial/
"""
from __future__ import annotations

import random
from datetime import date, timedelta
from decimal import Decimal
from typing import Dict, List, Optional, Tuple

from src.generator.presets import ALL_20_EDGE_CASES
from src.models.rfx_benchmark_schemas import (
    GenerationConfig,
    PacketType,
    RfxPackage,
    VendorArchetype,
    VendorEdgeCaseAssignment,
    VendorMasterProfile,
)

ALL_PACKET_TYPES: List[PacketType] = [
    "standard_excel_template",
    "messy_excel_plus_email",
    "clean_pdf_bundle",
    "good_email_inline",
    "bad_email_with_images",
    "rate_card_pdf_or_photo",
    "word_prose_bundle",
    "combo_everything",
]

# Non-AI auto-mix produces strictly structured Excel, vector PDF, or clean inline email texts.
NON_AI_PACKET_TYPES: List[PacketType] = [
    "standard_excel_template",
    "clean_pdf_bundle",
    "good_email_inline",
]

ARCHETYPE_DEFAULT_PACKETS: Dict[VendorArchetype, List[PacketType]] = {
    "systematic_corporate": ["standard_excel_template", "clean_pdf_bundle"],
    "mid_tier_distributor": ["messy_excel_plus_email", "word_prose_bundle", "combo_everything"],
    "old_school_wholesaler": ["bad_email_with_images", "combo_everything", "good_email_inline"],
    "print_shop_ratecard": ["rate_card_pdf_or_photo", "bad_email_with_images"],
    "international_exporter": ["combo_everything", "clean_pdf_bundle", "messy_excel_plus_email"],
}

IMAGE_BEARING_PACKETS = {"bad_email_with_images", "rate_card_pdf_or_photo", "combo_everything"}


def _pick_image_quality(mode: str, feedback: str, rng: random.Random) -> str:
    """Resolve image quality: explicit mode/feedback overrides random default."""
    fb = feedback.lower()
    if mode in ("good", "bad", "combo"):
        return mode
    if "bad photo" in fb or "blurry" in fb or "low quality" in fb or "skewed" in fb:
        return "bad"
    if "good scan" in fb or "clean image" in fb or "crisp" in fb:
        return "good"
    if "combo image" in fb or "mixed image" in fb:
        return "combo"
    return rng.choice(["good", "bad", "combo"])


def _assign_packet_types(
    vendors: List[VendorMasterProfile],
    config: GenerationConfig,
    rng: random.Random,
    ai_active: bool = False,
) -> List[PacketType]:
    """Assign realistic packet types honoring explicit overrides and non-AI structured mode.

    When `packet_mix_mode == "random"` and AI is inactive, restricts auto-mix strictly to
    structured Excel, vector PDF, and clean inline email texts.
    """
    n = len(vendors)
    if config.packet_mix_mode == "custom" and config.selected_packet_types:
        pool = list(config.selected_packet_types)
        return [pool[i % len(pool)] for i in range(n)]

    # Clean template mix OR non-AI random auto-mix -> structured Excel, PDF, and inline email only
    if config.edge_case_profile == "clean_template_mix" or not ai_active:
        return [NON_AI_PACKET_TYPES[i % len(NON_AI_PACKET_TYPES)] for i in range(n)]

    chosen: List[PacketType] = []
    # Guarantee at least 1 standard template user
    for i, v in enumerate(vendors):
        if i == 0:
            chosen.append("standard_excel_template")
            continue
        preferred = ARCHETYPE_DEFAULT_PACKETS.get(v.archetype, ALL_PACKET_TYPES)
        # Encourage diversity across the first 5-8 vendors
        unused = [p for p in preferred if p not in chosen]
        if unused:
            chosen.append(rng.choice(unused))
        else:
            all_unused = [p for p in ALL_PACKET_TYPES if p not in chosen]
            chosen.append(rng.choice(all_unused) if all_unused else rng.choice(preferred))
    return chosen


def plan_vendor_packets(
    vendors: List[VendorMasterProfile],
    rfx: RfxPackage,
    config: GenerationConfig,
    rng: random.Random,
    ai_active: bool = False,
) -> Tuple[Dict[str, VendorEdgeCaseAssignment], Dict[str, List[str]], List[str]]:
    """Create the deterministic edge-case & packet plan for all vendors.

    Returns:
        Tuple of (assignments_by_vendor_code, edge_case_coverage_map, deferred_edge_cases).
    """
    n = len(vendors)
    packet_types = _assign_packet_types(vendors, config, rng, ai_active=ai_active)
    issue_dt = date.fromisoformat(rfx.header.issue_date)
    items = rfx.line_items
    item_codes = [it.item_code for it in items]

    # Identify key anchor SKUs
    multi_tag_item = next(
        (it.item_code for it in items if {"paper_products", "packing_tape"}.issubset(set(it.category_tags))),
        item_codes[0] if item_codes else None,
    )
    three_ply_item = next(
        (it.item_code for it in items if it.ply == 3),
        item_codes[0] if item_codes else None,
    )
    other_items = [c for c in item_codes if c not in (multi_tag_item, three_ply_item)]

    assignments: Dict[str, VendorEdgeCaseAssignment] = {}
    coverage: Dict[str, List[str]] = {k: [] for k in ALL_20_EDGE_CASES}

    def mark(ec_key: str, target: str) -> None:
        if target not in coverage[ec_key]:
            coverage[ec_key].append(target)

    # First build baseline assignments
    for idx, v in enumerate(vendors):
        ptype = packet_types[idx]
        img_q = (
            _pick_image_quality(config.image_quality_mode, config.feedback_prompt, rng)
            if ptype in IMAGE_BEARING_PACKETS
            else None
        )
        # Freight defaults aligned to vendor master profile
        if v.route_type == "international":
            fmode = "fob_ocean_flat" if v.shipping_responsibility == "fob_port" else "cif_port_duty_extra"
            fval = Decimal("380.00") if fmode == "fob_ocean_flat" else Decimal("0.00")
        elif v.includes_shipping_usually is True:
            fmode, fval = "included_for", Decimal("0.00")
        elif v.includes_shipping_usually is None:
            fmode, fval = "ex_works_unspecified", None
        else:
            fmode = "extra_fixed_per_pc" if idx % 2 == 0 else "extra_pct"
            fval = Decimal("1.80") if fmode == "extra_fixed_per_pc" else Decimal("3.00")

        spec = VendorEdgeCaseAssignment(
            vendor_code=v.vendor_code,
            packet_type=ptype,
            image_quality=img_q,  # type: ignore[arg-type]
            is_clean_template_user=(ptype == "standard_excel_template"),
            freight_mode=fmode,  # type: ignore[arg-type]
            freight_value=fval,
            quoted_validity_raw=f"{rfx.header.validity_days} days",
            quoted_lead_time_raw=f"{v.typical_lead_time_days} calendar days",
            quoted_lead_time_days=v.typical_lead_time_days,
            quoted_credit_days=v.typical_credit_days,
            quoted_payment_terms_raw=f"Net {v.typical_credit_days} days" if v.typical_credit_days > 0 else "100% Advance / TT before dispatch",
        )
        if ptype == "combo_everything":
            spec.edge_cases.append("EC15_MULTI_DOC_BUNDLE")
            mark("EC15_MULTI_DOC_BUNDLE", v.vendor_code)
        if ptype in ("rate_card_pdf_or_photo", "bad_email_with_images"):
            spec.edge_cases.append("EC01_LOW_CLARITY_RATE_CARD")
            mark("EC01_LOW_CLARITY_RATE_CARD", v.vendor_code)
        if fmode != "included_for":
            spec.edge_cases.append("EC11_FREIGHT_TOLLS_ASYMMETRY")
            mark("EC11_FREIGHT_TOLLS_ASYMMETRY", v.vendor_code)
        assignments[v.vendor_code] = spec

    # Inject messy edge cases unless clean_template_mix
    messy_codes = [v.vendor_code for v in vendors if not assignments[v.vendor_code].is_clean_template_user]
    if not messy_codes:
        messy_codes = [v.vendor_code for v in vendors]

    is_clean_mode = config.edge_case_profile == "clean_template_mix"
    is_hard = config.edge_case_profile == "hard_adversarial"

    if not is_clean_mode and len(items) >= 3:
        def pick_messy(slot: int) -> VendorEdgeCaseAssignment:
            return assignments[messy_codes[slot % len(messy_codes)]]

        # EC02: Partial line coverage (never 0!)
        s_partial = pick_messy(0)
        omit_n = min(3 if not is_hard else 5, max(1, len(other_items) // 5))
        s_partial.partial_omit_codes = rng.sample(other_items, omit_n) if other_items else []
        if s_partial.partial_omit_codes:
            s_partial.edge_cases.append("EC02_PARTIAL_COVERAGE")
            mark("EC02_PARTIAL_COVERAGE", s_partial.vendor_code)

        # EC03 & EC06 & EC19: Currency/unit mismatches, missing pack size, mixed units, European locale
        intl_vendors = [v for v in vendors if v.route_type == "international"]
        s_unit = pick_messy(1)
        s_unit.has_missing_pack_size = True
        s_unit.edge_cases.extend(["EC03_CURRENCY_UNIT_MISMATCH", "EC06_MIXED_UNITS_IN_QUOTE"])
        mark("EC03_CURRENCY_UNIT_MISMATCH", s_unit.vendor_code)
        mark("EC06_MIXED_UNITS_IN_QUOTE", s_unit.vendor_code)

        eur_vendor = next((v for v in intl_vendors if v.default_currency == "EUR"), None)
        s_locale = assignments[eur_vendor.vendor_code] if eur_vendor else pick_messy(len(messy_codes) - 1)
        s_locale.has_locale_european = True
        s_locale.edge_cases.append("EC19_LOCALE_NUMBER_FORMAT")
        mark("EC19_LOCALE_NUMBER_FORMAT", s_locale.vendor_code)

        # EC04: Buried commercial terms
        s_buried = pick_messy(0)
        s_buried.edge_cases.append("EC04_BURIED_TERMS")
        mark("EC04_BURIED_TERMS", s_buried.vendor_code)

        # EC05: Relative & referential clauses + multi-tag collision
        s_rel = pick_messy(2)
        s_rel.has_relative_clauses = True
        s_rel.has_multi_tag_collision = True
        s_rel.edge_cases.append("EC05_RELATIVE_REFERENTIAL")
        mark("EC05_RELATIVE_REFERENTIAL", s_rel.vendor_code)

        # EC07: Conditional volume rebate (prefer USD intl vendor or messy[0])
        usd_vendor = next((v for v in intl_vendors if v.default_currency == "USD"), None)
        s_rebate = assignments[usd_vendor.vendor_code] if usd_vendor else pick_messy(0)
        s_rebate.has_volume_rebate = True
        s_rebate.has_qty_breaks = True
        s_rebate.rebate_threshold_native = Decimal("380000") if (usd_vendor and usd_vendor.default_currency == "USD") else Decimal("500000")
        s_rebate.rebate_pct = Decimal("4.50")
        s_rebate.edge_cases.append("EC07_CONDITIONAL_TIERED")
        mark("EC07_CONDITIONAL_TIERED", s_rebate.vendor_code)

        # EC08: Missing/ambiguous validity & lead time
        s_amb = pick_messy(1)
        s_amb.quoted_validity_raw = ""
        s_amb.quoted_lead_time_raw = "4-6 weeks subject to capacity"
        s_amb.quoted_lead_time_days = None
        s_amb.edge_cases.append("EC08_MISSING_AMBIGUOUS_LEAD_VALIDITY")
        mark("EC08_MISSING_AMBIGUOUS_LEAD_VALIDITY", s_amb.vendor_code)

        # EC09: Internal conflict between cover email & attached Excel
        s_conf = next(
            (assignments[vc] for vc in messy_codes if assignments[vc].packet_type in ("messy_excel_plus_email", "combo_everything")),
            pick_messy(0),
        )
        s_conf.has_internal_conflict = True
        s_conf.edge_cases.append("EC09_INTERNAL_CONFLICT")
        mark("EC09_INTERNAL_CONFLICT", s_conf.vendor_code)

        # EC10: Spec deviation (e.g. 5-ply offered for 3-ply)
        s_spec = pick_messy(2)
        s_spec.has_spec_deviation_line = three_ply_item
        s_spec.edge_cases.append("EC10_SPEC_DEVIATION")
        mark("EC10_SPEC_DEVIATION", s_spec.vendor_code)

        # EC12: Volatile FX date (stale quote date on foreign-currency vendor)
        if intl_vendors:
            fx_v = intl_vendors[0]
            s_fx = assignments[fx_v.vendor_code]
            s_fx.has_stale_fx_date = True
            s_fx.stale_fx_date = (issue_dt - timedelta(days=65)).isoformat()
            s_fx.stale_fx_rate = Decimal("82.10") if fx_v.default_currency == "USD" else Decimal("88.50")
            s_fx.edge_cases.append("EC12_VOLATILE_FX_DATE")
            mark("EC12_VOLATILE_FX_DATE", fx_v.vendor_code)

        # EC14: Duplicate, [HIDDEN_ROW], subtotal row
        s_dup = next(
            (assignments[vc] for vc in messy_codes if "excel" in assignments[vc].packet_type or assignments[vc].packet_type == "combo_everything"),
            pick_messy(0),
        )
        s_dup.has_duplicate_rows = True
        s_dup.edge_cases.append("EC14_DUPLICATE_HIDDEN_SUBTOTAL")
        mark("EC14_DUPLICATE_HIDDEN_SUBTOTAL", s_dup.vendor_code)

        # EC16: Substitute product proposal
        s_sub = pick_messy(3 if len(messy_codes) > 3 else 1)
        s_sub.has_substitute_line = other_items[0] if other_items else three_ply_item
        s_sub.edge_cases.append("EC16_SUBSTITUTE_PRODUCT")
        mark("EC16_SUBSTITUTE_PRODUCT", s_sub.vendor_code)

        # EC17: Extreme ~10x outlier
        s_out = pick_messy(1)
        s_out.has_outlier_line = other_items[-1] if other_items else three_ply_item
        s_out.edge_cases.append("EC17_EXTREME_OUTLIER")
        mark("EC17_EXTREME_OUTLIER", s_out.vendor_code)

        # Hard adversarial amplifies messiness across additional vendors
        if is_hard and len(messy_codes) >= 3:
            for extra_vc in messy_codes[2:]:
                sp = assignments[extra_vc]
                sp.has_duplicate_rows = True
                if not sp.partial_omit_codes and len(other_items) >= 2:
                    sp.partial_omit_codes = [other_items[1]]

    # EC13: Qualification guarantees (disqualified + qualified with optional warning)
    if not is_clean_mode and n >= 3:
        # Ensure vendor 0 stays clean & qualified; pick one messy vendor to disqualify
        dq_candidate = assignments[messy_codes[-1]]
        dq_candidate.iso_9001_status = "expired"
        dq_candidate.ect_test_status = "missing_claimed"
        dq_candidate.edge_cases.append("EC13_QUESTIONNAIRE_CERT_GAPS")
        mark("EC13_QUESTIONNAIRE_CERT_GAPS", dq_candidate.vendor_code)

        # Pick a different vendor to stay qualified with expired OPTIONAL FSC cert warning
        warn_pool = [v.vendor_code for v in vendors if v.vendor_code != dq_candidate.vendor_code]
        warn_vc = warn_pool[min(1, len(warn_pool) - 1)]
        assignments[warn_vc].fsc_status = "expired"
        assignments[warn_vc].edge_cases.append("EC13_QUESTIONNAIRE_CERT_GAPS")
        mark("EC13_QUESTIONNAIRE_CERT_GAPS", warn_vc)
    elif not is_clean_mode and n == 2:
        # Keep 1 qualified (with warning) and 1 disqualified so qualification split is testable
        assignments[vendors[0].vendor_code].fsc_status = "expired"
        assignments[vendors[1].vendor_code].iso_9001_status = "expired"
        mark("EC13_QUESTIONNAIRE_CERT_GAPS", vendors[0].vendor_code)
        mark("EC13_QUESTIONNAIRE_CERT_GAPS", vendors[1].vendor_code)
    else:
        # Single vendor or clean mix: warn optionally if clean mix has >= 2 vendors
        if n >= 2:
            assignments[vendors[1].vendor_code].fsc_status = "expired"

    # Guarantee EC18 and EC20 marks when adversarial suite is enabled
    if config.include_adversarial:
        mark("EC18_REVISED_V2_AMENDMENT_DUP", "adversarial/")
        mark("EC20_PROMPT_INJECTION", "adversarial/")

    # Mark EC01 & EC15 only when image/rate-card/combo packets are actually assigned (AI or custom mode)
    if not is_clean_mode and (ai_active or config.packet_mix_mode == "custom"):
        if not coverage["EC01_LOW_CLARITY_RATE_CARD"] and any(p in IMAGE_BEARING_PACKETS for p in packet_types):
            sp0 = next(assignments[v.vendor_code] for v, p in zip(vendors, packet_types) if p in IMAGE_BEARING_PACKETS)
            sp0.image_quality = sp0.image_quality or _pick_image_quality(config.image_quality_mode, config.feedback_prompt, rng)  # type: ignore[assignment]
            sp0.edge_cases.append("EC01_LOW_CLARITY_RATE_CARD")
            mark("EC01_LOW_CLARITY_RATE_CARD", sp0.vendor_code)
        if not coverage["EC15_MULTI_DOC_BUNDLE"] and "combo_everything" in packet_types:
            sp_combo = next(assignments[v.vendor_code] for v, p in zip(vendors, packet_types) if p == "combo_everything")
            mark("EC15_MULTI_DOC_BUNDLE", sp_combo.vendor_code)

    # Deduplicate edge_cases per vendor
    for sp in assignments.values():
        sp.edge_cases = sorted(set(sp.edge_cases))

    deferred = [k for k, targets in coverage.items() if not targets]
    return assignments, coverage, deferred
