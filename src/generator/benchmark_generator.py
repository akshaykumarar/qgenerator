"""Main Orchestrator for the Realistic B2B RFx & Heterogeneous Vendor Quote Generator.

Pipeline (7 deterministic stages; AI enriches ONLY descriptions/Q&A/email tone — NEVER math):
1. Build new RFx or parse existing RFx + emit standard_template.xlsx
2. Select Fixed Registry vendors (default) or synthesize brand-new vendors + separate buyer notes
3. Plan heterogeneous packet types, image quality ('good'|'bad'|'combo'), certs, and 20 edge cases
4. Generate vendor quote lines with exact Decimal math + persona questionnaire answers (AI or deterministic)
5. Render multi-artifact vendor packets under vendors/vendor_<N>_<slug>/ (ZERO ground-truth leakage!)
6. Render isolated adversarial/ fixtures (v2 Excel, 1-line email amendment, SHA-256 dup, prompt injection)
7. Compute exact-Decimal ground_truth/ + optimal scenarios + 3 separate safe ZIP bundles + auto-archive
"""
from __future__ import annotations

import json
import os
import random
import re
import shutil
import zipfile
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any, Callable, Dict, List, Optional, Tuple

from src.generator.adversarial_builder import build_adversarial_suite
from src.generator.doc_renderers import render_vendor_packet
from src.generator.packet_planner import plan_vendor_packets
from src.generator.presets import (
    ALL_20_EDGE_CASES,
    pick_realistic_moq,
    pick_realistic_pack_size,
)
from src.generator.pricing_math import (
    D,
    compute_optimal_scenarios,
    compute_tco_components,
    fmt_display,
    fmt_internal,
    format_currency_str,
    q_display,
    q_internal,
    unit_price_to_inr_per_piece,
)
from src.generator.rfx_builder import (
    build_new_rfx,
    parse_existing_rfx,
    write_standard_template_xlsx,
)
from src.generator.vendor_registry import get_vendors_for_run
from src.models.rfx_benchmark_schemas import (
    AdversarialArtifactRecord,
    CertStatus,
    GeneratedPackageResult,
    GeneratedVendorSummary,
    GenerationConfig,
    GroundTruthLine,
    QualificationResult,
    QuestionnaireAnswer,
    QuestionnaireItem,
    RfxLineItem,
    RfxPackage,
    VendorEdgeCaseAssignment,
    VendorMasterProfile,
    VendorRenderPayload,
)

ProgressCB = Optional[Callable[[str, int, int], None]]


def _slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")[:22] or "vendor"


def _archive_prior_output(target_dir: str) -> Optional[str]:
    """Archive existing rfx/vendors/adversarial/ground_truth folders before fresh generation."""
    subdirs = ("rfx", "vendors", "adversarial", "ground_truth")
    zips = (
        "RFx_and_Vendor_Packets.zip",
        "Ground_Truth_and_Notes.zip",
        "Complete_Benchmark_Bundle.zip",
    )
    existing = [s for s in subdirs if os.path.exists(os.path.join(target_dir, s))]
    existing_z = [z for z in zips if os.path.exists(os.path.join(target_dir, z))]
    if not existing and not existing_z:
        return None
    ts = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    arch_dir = os.path.join(target_dir, "archive", f"dataset_{ts}")
    os.makedirs(arch_dir, exist_ok=True)
    for name in existing + existing_z:
        shutil.move(os.path.join(target_dir, name), os.path.join(arch_dir, name))
    return arch_dir


def _write_json(path: str, payload: Any) -> None:
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, default=str, ensure_ascii=False)


def _deterministic_answers(
    vendor: VendorMasterProfile,
    spec: VendorEdgeCaseAssignment,
    questions: List[QuestionnaireItem],
) -> List[QuestionnaireAnswer]:
    """Generate persona-consistent deterministic answers matching cert/term facts."""
    answers: List[QuestionnaireAnswer] = []
    casual = vendor.archetype == "old_school_wholesaler"

    for q in questions:
        txt_low = q.question_text.lower()
        ans = ""
        if q.proof_required == "ISO_9001":
            if spec.iso_9001_status == "valid":
                ans = "Yes, valid ISO 9001:2015 certificate attached." if not casual else "Yes ISO available attached copy."
            elif spec.iso_9001_status == "expired":
                ans = "Yes, ISO 9001 copy attached (renewal audit in progress)."
            elif spec.iso_9001_status == "missing_claimed":
                ans = "Yes (attached)."
            else:
                ans = "No."
        elif q.proof_required == "ECT_TEST":
            if spec.ect_test_status == "valid":
                ans = "Yes, independent NABL ECT/BCT report attached." if not casual else "Test report attached sir."
            elif spec.ect_test_status == "expired":
                ans = "Attached last lab report (older batch test)."
            elif spec.ect_test_status == "missing_claimed":
                ans = "Yes (attached)."
            else:
                ans = "Not available right now."
        elif q.proof_required == "FSC":
            if spec.fsc_status == "valid":
                ans = "Yes, FSC Chain-of-Custody certificate attached."
            elif spec.fsc_status == "expired":
                ans = "Yes, FSC certificate attached (check validity date)."
            else:
                ans = "No FSC currently."
        elif "currency" in txt_low or "gst" in txt_low or "hsn" in txt_low:
            if vendor.default_currency == "INR":
                ans = f"INR, GST {vendor.typical_tax_basis} (12% typical, HSN 4819/3920 per line)." if not casual else "Rs, GST extra 12%."
            else:
                ans = f"{vendor.default_currency}, export zero-rated; Indian customs duty & IGST to buyer account."
        elif "incoterm" in txt_low or "shipping" in txt_low:
            ans = f"{vendor.shipping_responsibility.replace('_', ' ').title()}; transit risk per Incoterm."
        elif "dispatch" in txt_low or "toll" in txt_low or "customs" in txt_low:
            extra = "Interstate tolls/border charges may apply." if vendor.requires_tolls_or_duties else "Local same-state dispatch, no interstate tolls."
            if vendor.route_type == "international":
                extra = "Customs duty, port handling & clearance extra at Indian port."
            ans = f"Dispatch from {vendor.origin_city}, {vendor.origin_state}, {vendor.origin_country}. {extra}"
        elif "lead time" in txt_low:
            ans = spec.quoted_lead_time_raw or f"{vendor.typical_lead_time_days} calendar days."
        elif "credit" in txt_low or "payment" in txt_low:
            ans = spec.quoted_payment_terms_raw or f"Net {vendor.typical_credit_days} days."
        elif "moq" in txt_low or "capacity" in txt_low:
            ans = "" if casual and q.number == 8 else "MOQ 100-500 per SKU; monthly capacity 100,000+ cartons."
        elif "validity" in txt_low:
            ans = spec.quoted_validity_raw or ""
        else:
            ans = "Confirmed as per attached quotation." if not casual else "Will confirm on call."

        answers.append(
            QuestionnaireAnswer(
                question_id=q.question_id,
                number=q.number,
                question_text=q.question_text,
                answer_text=ans,
                generated_by="deterministic",
            )
        )
    return answers


def _evaluate_qualification(
    vendor: VendorMasterProfile,
    spec: VendorEdgeCaseAssignment,
    questions: List[QuestionnaireItem],
    answers: List[QuestionnaireAnswer],
) -> QualificationResult:
    """Compute exact qualification verdict stored strictly in ground_truth/."""
    failures: List[str] = []
    warnings: List[str] = []
    ans_map = {a.question_id: a for a in answers}

    if spec.iso_9001_status == "expired":
        failures.append("Mandatory ISO_9001 certificate is EXPIRED.")
    elif spec.iso_9001_status == "missing_claimed":
        failures.append("Mandatory ISO_9001 proof claimed 'attached' but file is MISSING.")

    if spec.ect_test_status == "expired":
        failures.append("Mandatory ECT_TEST lab report is EXPIRED.")
    elif spec.ect_test_status == "missing_claimed":
        failures.append("Mandatory ECT_TEST proof claimed 'attached' but file is MISSING.")

    if spec.fsc_status == "expired":
        warnings.append("Optional FSC sustainability certificate is EXPIRED.")
    elif spec.fsc_status == "missing_claimed":
        warnings.append("Optional FSC proof claimed 'attached' but file is MISSING.")

    for q in questions:
        a = ans_map.get(q.question_id)
        if q.is_mandatory and (a is None or not a.answer_text.strip()):
            failures.append(f"Mandatory question {q.question_id} left unanswered.")
        elif not q.is_mandatory and (a is None or not a.answer_text.strip()):
            warnings.append(f"Optional question {q.question_id} left blank.")

    status = "disqualified" if failures else "qualified"
    return QualificationResult(
        vendor_code=vendor.vendor_code,
        vendor_name=vendor.name,
        route_type=vendor.route_type,
        qualification_status=status,  # type: ignore[arg-type]
        failure_reasons=failures,
        warning_reasons=warnings,
        certs_state={
            "ISO_9001": spec.iso_9001_status,
            "ECT_TEST": spec.ect_test_status,
            "FSC": spec.fsc_status,
        },
    )


def _build_vendor_lines_and_truth(
    vendor: VendorMasterProfile,
    spec: VendorEdgeCaseAssignment,
    rfx: RfxPackage,
    fx_rates: Dict[str, Decimal],
    rng: random.Random,
) -> Tuple[List[Dict[str, Any]], List[GroundTruthLine]]:
    """Generate both vendor-facing quote lines (public) and exact Decimal ground-truth lines."""
    hist_by_code: Dict[str, List] = {}
    for h in rfx.historical_prices:
        hist_by_code.setdefault(h.item_code, []).append(h)

    curr = vendor.default_currency
    ref_fx = fx_rates.get(curr, Decimal("1"))
    # For pricing conversion, reference FX is the canonical RFx rate (stale FX flags discrepancy)
    quote_fx = spec.stale_fx_rate if (spec.has_stale_fx_date and spec.stale_fx_rate) else ref_fx

    public_lines: List[Dict[str, Any]] = []
    gt_lines: List[GroundTruthLine] = []
    mixed_unit_pool = ["per_piece", "per_100_pieces", "per_1000_pieces", "per_kg", "per_pack"]
    missing_pack_used = False
    relative_used_on_new = False
    relative_used_on_hist = False

    # Base vendor competitiveness bias
    vendor_bias = Decimal(str(round(rng.uniform(0.92, 1.07), 3)))

    for idx, item in enumerate(rfx.line_items):
        flags: List[str] = []
        notes: List[str] = []
        hist_recs = hist_by_code.get(item.item_code, [])
        has_ambig_hist = len({r.anchor_type for r in hist_recs}) > 1

        if has_ambig_hist:
            flags.append("ambiguous_historical_anchor")

        # Missing / Not quoted line (NEVER 0!)
        if item.item_code in spec.partial_omit_codes:
            public_lines.append({
                "line_number": item.line_number,
                "item_code": item.item_code,
                "description": item.description,
                "annual_qty": item.annual_qty,
                "uom": item.uom,
                "raw_price_str": "Not quoted",
                "raw_price_numeric": None,
                "raw_currency": curr,
                "raw_unit_basis": None,
                "pack_size": None,
                "moq": "",
                "remarks": "Out of scope / Not quoted",
            })
            gt_lines.append(
                GroundTruthLine(
                    vendor_code=vendor.vendor_code,
                    vendor_name=vendor.name,
                    line_number=item.line_number,
                    item_code=item.item_code,
                    raw_price_str="Not quoted",
                    raw_currency=curr,
                    raw_unit_basis=None,
                    pack_size=None,
                    expected_base_inr_per_piece=None,
                    expected_freight_inr_per_piece=None,
                    expected_landed_ex_tax_inr=None,
                    expected_status="missing",
                    expected_flags=["partial_line_omitted"] + flags,
                    notes="Explicitly unquoted line — never treat as zero.",
                )
            )
            continue

        # Target unit INR/pc price
        jitter = Decimal(str(round(rng.uniform(0.95, 1.05), 3)))
        base_inr_pc = q_internal(item.reference_base_inr_per_piece * vendor_bias * jitter)

        # Extreme ~10x outlier
        remarks: List[str] = []
        status: str = "stated"
        if spec.has_outlier_line == item.item_code:
            base_inr_pc = q_internal(base_inr_pc * Decimal("10"))
            flags.append("outlier")
            notes.append("Apparent 10x data-entry error outlier.")

        # Spec deviation (5-ply offered for 3-ply)
        if spec.has_spec_deviation_line == item.item_code:
            remarks.append("5-ply equivalent stronger grade offered")
            flags.append("ambiguous_spec")
            status = "ambiguous"
            notes.append("Vendor substituted higher ply/GSM than requested.")

        # Substitute product proposal
        if spec.has_substitute_line == item.item_code:
            remarks.append("Substitute: closest equivalent grade")
            flags.append("proposed_substitute")
            status = "ambiguous"
            notes.append("Vendor proposed closest equivalent SKU.")

        # Relative clause & multi-tag collision
        is_multi_tag_tape = {"paper_products", "packing_tape"}.issubset(set(item.category_tags))
        raw_price_str_override: Optional[str] = None
        if spec.has_relative_clauses and is_multi_tag_tape and spec.has_multi_tag_collision:
            raw_price_str_override = "See rule (+5% paper / +10% packing tape vs last year)"
            flags.extend(["relative_rule_collision", "dual_reading"])
            status = "ambiguous"
            notes.append("Multi-tag item matches conflicting relative rules (+5% paper_products vs +10% packing_tape).")
        elif spec.has_relative_clauses and not hist_recs and not relative_used_on_new:
            raw_price_str_override = "10% more than last year"
            flags.append("missing_historical_anchor")
            status = "ambiguous"
            relative_used_on_new = True
            notes.append("Relative 'last year' clause applied to a NEW SKU with zero historical anchor.")
        elif spec.has_relative_clauses and hist_recs and not relative_used_on_hist:
            anchor = sorted(hist_recs, key=lambda r: r.anchor_type != "last_awarded")[0]
            base_inr_pc = q_internal(anchor.price_inr_per_piece * Decimal("1.10"))
            raw_price_str_override = "10% more than last year"
            status = "derived"
            relative_used_on_hist = True
            notes.append(f"Derived +10% from FY2025-26 {anchor.anchor_type} ({anchor.price_inr_per_piece} INR).")

        # Unit basis selection
        unit_basis = "per_piece"
        pack_size: Optional[int] = item.pack_size if item.uom.lower() in ("pack", "bundle") else None
        hidden_pack_size: Optional[int] = None
        if "EC06_MIXED_UNITS_IN_QUOTE" in spec.edge_cases and idx % 3 == 0:
            candidate_basis = mixed_unit_pool[idx % len(mixed_unit_pool)]
            # Never re-wrap an item whose RFx UOM is already Pack/Bundle (prevents double multiplication)
            if candidate_basis == "per_pack" and item.uom.lower() in ("pack", "bundle"):
                candidate_basis = "per_piece"
            unit_basis = candidate_basis
            flags.append("mixed_unit_vocabulary")
            if unit_basis == "per_pack":
                real_ps = pick_realistic_pack_size(
                    item.description, item.uom, item.annual_qty, rng, explicit_pack_size=item.pack_size
                )
                if spec.has_missing_pack_size and not missing_pack_used:
                    pack_size = None
                    hidden_pack_size = real_ps
                    missing_pack_used = True
                    flags.append("unit_ambiguity")
                    status = "ambiguous"
                    notes.append("Quoted per_pack with missing pack size.")
                else:
                    pack_size = real_ps
                    status = "derived"

        # Convert internal INR/pc into raw quoted unit price in vendor currency
        raw_inr_for_unit = base_inr_pc
        if unit_basis == "per_100_pieces":
            raw_inr_for_unit = base_inr_pc * Decimal("100")
            status = "derived" if status == "stated" else status
        elif unit_basis == "per_1000_pieces":
            raw_inr_for_unit = base_inr_pc * Decimal("1000")
            status = "derived" if status == "stated" else status
        elif unit_basis == "per_pack" and item.uom.lower() not in ("pack", "bundle"):
            ps = pack_size or hidden_pack_size or pick_realistic_pack_size(
                item.description, item.uom, item.annual_qty, rng, explicit_pack_size=item.pack_size
            )
            raw_inr_for_unit = base_inr_pc * D(ps)
        elif unit_basis == "per_kg":
            from src.generator.pricing_math import derive_box_weight_kg
            w = derive_box_weight_kg(item)
            raw_inr_for_unit = base_inr_pc / w
            if item.nominal_weight_kg is None:
                flags.append("derived_dimensional_weight")
                status = "derived" if status == "stated" else status
                notes.append(f"Used derived dimensional weight {w:.4f} kg (nominal_weight_kg=null).")

        raw_native = q_display(raw_inr_for_unit / quote_fx) if quote_fx > 0 else q_display(raw_inr_for_unit)

        # Locale formatting (European comma decimals + 1 ambiguous €1,234 line)
        ambig_comma = False
        if spec.has_locale_european and idx == 0:
            ambig_comma = True
            flags.append("locale_ambiguous")
            status = "ambiguous"
            notes.append("Ambiguous single-separator European figure (could be thousands or decimal).")
        elif spec.has_locale_european:
            flags.append("european_decimal_format")

        raw_price_str = raw_price_str_override or format_currency_str(
            raw_native, curr, european=spec.has_locale_european, ambiguous_comma=ambig_comma
        )
        if spec.has_stale_fx_date and curr != "INR":
            flags.append("stale_fx_date")

        # Recompute canonical base INR/pc using EXACT reference FX (zero drift!)
        norm_base = unit_price_to_inr_per_piece(
            raw_unit_price=raw_native,
            raw_currency=curr,
            unit_basis=unit_basis,
            fx_to_inr=ref_fx,
            item=item,
            pack_size=pack_size,
        )
        if raw_price_str_override and "collision" in " ".join(flags):
            # Conflicting dual readings — keep canonical base as None (requires buyer confirmation)
            norm_base = None
        elif raw_price_str_override == "10% more than last year" and not hist_recs:
            norm_base = None
        elif raw_price_str_override == "10% more than last year" and hist_recs:
            norm_base = base_inr_pc

        # Freight INR per piece
        freight_inr_pc: Optional[Decimal] = None
        freight_display = "0.00"
        if spec.freight_mode == "included_for" or spec.freight_mode == "cif_port_duty_extra":
            freight_inr_pc = Decimal("0.000000")
            freight_display = "Included"
        elif spec.freight_mode == "extra_fixed_per_pc" and spec.freight_value is not None:
            freight_inr_pc = q_internal(spec.freight_value)
            freight_display = fmt_display(freight_inr_pc) or "0.00"
        elif spec.freight_mode == "extra_pct" and spec.freight_value is not None and norm_base is not None:
            freight_inr_pc = q_internal(norm_base * (spec.freight_value / Decimal("100")))
            freight_display = f"{spec.freight_value}% extra"
        elif spec.freight_mode == "fob_ocean_flat" and spec.freight_value is not None:
            total_lines = max(1, len(rfx.line_items))
            flat_inr = spec.freight_value * fx_rates.get("USD", ref_fx)
            freight_inr_pc = q_internal(flat_inr / D(item.annual_qty * total_lines))
            freight_display = f"FOB + flat ${spec.freight_value}"
        else:
            # ex_works_unspecified -> freight unknown (assumed/missing, never silently zero!)
            freight_inr_pc = None
            freight_display = "Ex-Works (no rate)"
            flags.append("missing_freight_rate")

        landed_val: Optional[Decimal] = None
        tco_comp_kwargs = {}
        if norm_base is not None:
            eff_freight = freight_inr_pc if freight_inr_pc is not None else Decimal("0")
            landed_val, tco_obj = compute_tco_components(
                base_inr_per_pc=norm_base,
                freight_inr_per_pc=eff_freight,
                vendor=vendor,
                tco_settings=rfx.header.tco_settings,
                quoted_credit_days=spec.quoted_credit_days,
                quoted_lead_time_days=spec.quoted_lead_time_days,
                annual_qty=item.annual_qty,
            )
            if freight_inr_pc is None and status == "stated":
                status = "assumed"
                notes.append("Ex-Works with no freight rate; landed assumes 0 freight pending buyer confirmation.")
        else:
            from src.models.rfx_benchmark_schemas import TcoComponents
            tco_obj = TcoComponents()

        if spec.has_internal_conflict and idx == 0:
            flags.append("internal_conflict")
            remarks.append("Verify discount % against cover email")

        moq = pick_realistic_moq(item.annual_qty, rng)
        public_lines.append({
            "line_number": item.line_number,
            "item_code": item.item_code,
            "description": item.description,
            "annual_qty": item.annual_qty,
            "uom": item.uom,
            "raw_price_str": raw_price_str,
            "raw_price_numeric": float(raw_native) if raw_price_str_override is None else None,
            "raw_currency": curr,
            "raw_unit_basis": unit_basis,
            "pack_size": pack_size,
            "freight_display": freight_display,
            "moq": moq,
            "remarks": "; ".join(remarks),
        })
        gt_lines.append(
            GroundTruthLine(
                vendor_code=vendor.vendor_code,
                vendor_name=vendor.name,
                line_number=item.line_number,
                item_code=item.item_code,
                raw_price_str=raw_price_str,
                raw_currency=curr,
                raw_unit_basis=unit_basis,
                pack_size=pack_size,
                expected_base_inr_per_piece=fmt_display(norm_base),
                expected_freight_inr_per_piece=fmt_display(freight_inr_pc),
                expected_landed_ex_tax_inr=fmt_display(landed_val),
                expected_tco_components=tco_obj,
                expected_status=status,  # type: ignore[arg-type]
                expected_flags=sorted(set(flags)),
                notes=" | ".join(notes),
            )
        )

    return public_lines, gt_lines


def _zip_folders(base_dir: str, out_zip_path: str, include_paths: List[str]) -> str:
    """Create a deterministic ZIP bundle containing only the specified relative subtrees."""
    with zipfile.ZipFile(out_zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for rel in include_paths:
            full = os.path.join(base_dir, rel)
            if os.path.isfile(full):
                zf.write(full, arcname=rel)
            elif os.path.isdir(full):
                for root, _, files in os.walk(full):
                    for fn in sorted(files):
                        fp = os.path.join(root, fn)
                        arc = os.path.relpath(fp, base_dir)
                        zf.write(fp, arcname=arc)
    return out_zip_path


def generate_benchmark_dataset(
    config: GenerationConfig,
    target_dir: str = "./vendor_dataset",
    existing_rfx_bytes: Optional[bytes] = None,
    llm_client: Any = None,
    progress_cb: ProgressCB = None,
    parsed_rfx: Optional[RfxPackage] = None,
) -> GeneratedPackageResult:
    """Execute the full 7-stage generation pipeline and write all outputs cleanly."""
    seed = config.seed if config.seed is not None else random.randint(10000, 999999)
    rng = random.Random(seed)

    def notify(label: str, step: int, total: int = 7) -> None:
        if progress_cb:
            progress_cb(label, step, total)

    archive_path = _archive_prior_output(target_dir)
    os.makedirs(target_dir, exist_ok=True)
    rfx_dir = os.path.join(target_dir, "rfx")
    vendors_dir = os.path.join(target_dir, "vendors")
    adv_dir = os.path.join(target_dir, "adversarial")
    gt_dir = os.path.join(target_dir, "ground_truth")
    os.makedirs(rfx_dir, exist_ok=True)
    os.makedirs(vendors_dir, exist_ok=True)

    # STAGE 1: Build or Parse RFx
    notify("Stage 1/7: Building/parsing RFx & 4-tab standard_template.xlsx...", 1)
    if config.mode == "quotes_for_existing_rfx":
        if parsed_rfx is not None:
            rfx = parsed_rfx.model_copy(deep=True)
        elif config.existing_rfx_raw or existing_rfx_bytes:
            rfx = parse_existing_rfx(config, raw_bytes=existing_rfx_bytes, rng=rng)
        else:
            raise ValueError(
                "Existing RFx mode selected, but no parsed RFx, pasted text, or uploaded file was provided."
            )
    else:
        rfx = build_new_rfx(config, rng)

    _write_json(os.path.join(rfx_dir, "org_profile_and_office.json"), {
        "org_profile": rfx.org_profile.model_dump(),
        "delivery_office": rfx.header.delivery_office.model_dump(),
    })
    _write_json(os.path.join(rfx_dir, "rfx.json"), rfx.header.model_dump())
    # Strip internal generator anchor price from vendor-visible line_items.json!
    public_rfx_lines = [
        it.model_dump(exclude={"reference_base_inr_per_piece"}) for it in rfx.line_items
    ]
    _write_json(os.path.join(rfx_dir, "line_items.json"), public_rfx_lines)
    _write_json(os.path.join(rfx_dir, "historical_prices.json"), [h.model_dump() for h in rfx.historical_prices])
    _write_json(os.path.join(rfx_dir, "questionnaire.json"), [q.model_dump() for q in rfx.questionnaire])
    write_standard_template_xlsx(rfx, os.path.join(rfx_dir, "standard_template.xlsx"))

    # STAGE 2: Vendors & Separate Rough Buyer Notes
    notify(f"Stage 2/7: Preparing {config.num_vendors} vendor profiles ({'fixed registry' if config.use_fixed_vendors else 'brand new'})...", 2)
    vendors, buyer_notes = get_vendors_for_run(
        num_vendors=config.num_vendors,
        office=rfx.header.delivery_office,
        use_fixed_vendors=config.use_fixed_vendors,
        rng=rng,
    )
    _write_json(os.path.join(vendors_dir, "vendors_master_and_notes.json"), {
        "vendors": [v.model_dump() for v in vendors],
        "internal_buyer_notes_STRICTLY_CONFIDENTIAL": [n.model_dump() for n in buyer_notes],
    })

    use_ai = bool(config.use_ai_enrichment and llm_client is not None and getattr(llm_client, "is_available", False))

    # STAGE 3: Packet Mix, Image Quality & 20 Edge-Case Planner
    mix_desc = (
        "heterogeneous packet mix, image quality & 20 edge cases"
        if (use_ai or config.packet_mix_mode == "custom")
        else "structured Excel/PDF/email packets & applicable edge cases (non-AI mode)"
    )
    notify(f"Stage 3/7: Planning {mix_desc}...", 3)
    assignments, edge_coverage, deferred_ecs = plan_vendor_packets(vendors, rfx, config, rng, ai_active=use_ai)

    fx_map = {r.from_currency: r.rate for r in rfx.header.reference_fx_rates}
    fx_map["INR"] = Decimal("1")

    # STAGE 4 & 5: Questionnaire Answers + Quote Lines + Render Multi-File Packets
    notify("Stage 4/7: Drafting quote lines & persona questionnaire answers...", 4)
    all_gt_lines: List[GroundTruthLine] = []
    all_quals: List[QualificationResult] = []
    vendor_summaries: List[GeneratedVendorSummary] = []
    vendor_quote_cache: Dict[str, List[Dict[str, Any]]] = {}
    vendor_files_cache: Dict[str, List[str]] = {}
    vendor_dir_cache: Dict[str, str] = {}

    for idx, v in enumerate(vendors, start=1):
        spec = assignments[v.vendor_code]
        pub_lines, gt_lines = _build_vendor_lines_and_truth(v, spec, rfx, fx_map, rng)
        all_gt_lines.extend(gt_lines)
        vendor_quote_cache[v.vendor_code] = pub_lines

        # Deterministic baseline answers first, optionally upgraded by AI (especially for uploaded RFx!)
        answers = _deterministic_answers(v, spec, rfx.questionnaire)
        if use_ai and (config.mode == "quotes_for_existing_rfx" or idx <= 3):
            ai_ans_map, _ = llm_client.answer_rfx_questions_as_vendor(
                vendor_profile={
                    "name": v.name,
                    "archetype": v.archetype,
                    "origin": f"{v.origin_city}, {v.origin_state}, {v.origin_country}",
                    "currency": v.default_currency,
                    "shipping_responsibility": v.shipping_responsibility,
                    "credit_days": v.typical_credit_days,
                    "lead_time_days": v.typical_lead_time_days,
                    "iso_9001": spec.iso_9001_status,
                    "ect_test": spec.ect_test_status,
                    "fsc": spec.fsc_status,
                },
                questions=[{"question_id": q.question_id, "question_text": q.question_text} for q in rfx.questionnaire],
                rfx_summary=rfx.header.title,
            )
            if ai_ans_map:
                for a in answers:
                    if a.question_id in ai_ans_map:
                        a.answer_text = ai_ans_map[a.question_id]
                        a.generated_by = "ai"

        email_flavor = None
        if use_ai and spec.packet_type in ("bad_email_with_images", "combo_everything"):
            email_flavor = llm_client.draft_old_school_email_flavor(
                vendor_name=v.name,
                archetype=v.archetype,
                rfx_title=rfx.header.title,
                currency=v.default_currency,
            )

        qual = _evaluate_qualification(v, spec, rfx.questionnaire, answers)
        all_quals.append(qual)

        quote_dt = spec.stale_fx_date if (spec.has_stale_fx_date and spec.stale_fx_date) else rfx.header.issue_date
        payload = VendorRenderPayload(
            vendor=v,
            rfx_header=rfx.header,
            line_items_public=public_rfx_lines,
            questionnaire=rfx.questionnaire,
            answers=answers,
            packet_spec=spec,
            quote_lines=pub_lines,
            quote_date=quote_dt,
            quote_ref=f"{v.vendor_code}/Q-{date.today().strftime('%Y%m')}-{rng.randint(10, 99)}",
            email_flavor_override=email_flavor,
        )

        folder_name = f"vendor_{idx}_{_slugify(v.name)}"
        v_dir = os.path.join(vendors_dir, folder_name)
        vendor_dir_cache[v.vendor_code] = v_dir

        if idx == 1:
            notify("Stage 5/7: Rendering heterogeneous multi-artifact vendor packets & images...", 5)
        files_created = render_vendor_packet(payload, v_dir, rng)
        vendor_files_cache[v.vendor_code] = files_created

        vendor_summaries.append(
            GeneratedVendorSummary(
                vendor_code=v.vendor_code,
                vendor_name=v.name,
                archetype=v.archetype,
                route_type=v.route_type,
                origin_label=f"{v.origin_city}, {v.origin_state}, {v.origin_country}",
                default_currency=v.default_currency,
                packet_type=spec.packet_type,
                image_quality=spec.image_quality,
                folder_name=folder_name,
                files=files_created,
                edge_cases=spec.edge_cases,
                qualification_status_preview=qual.qualification_status if config.include_ground_truth else None,
            )
        )

    # STAGE 6: Adversarial Isolated Suite
    adv_records: List[AdversarialArtifactRecord] = []
    if config.include_adversarial and vendors:
        notify("Stage 6/7: Building isolated adversarial fixtures (v2, amendment, dup, injection)...", 6)
        target_v = vendors[min(1, len(vendors) - 1)]
        adv_records = build_adversarial_suite(
            adv_dir=adv_dir,
            rfx=rfx,
            target_vendor=target_v,
            baseline_vendor_dir=vendor_dir_cache[target_v.vendor_code],
            baseline_vendor_files=vendor_files_cache[target_v.vendor_code],
            baseline_quote_lines=vendor_quote_cache[target_v.vendor_code],
            rng=rng,
        )

    # STAGE 7: Ground Truth (strictly separate!) + 3 Safe ZIP Bundles
    notify("Stage 7/7: Computing exact-Decimal ground truth & packaging safe ZIP bundles...", 7)
    if config.include_ground_truth:
        os.makedirs(gt_dir, exist_ok=True)
        scenarios = compute_optimal_scenarios(
            line_items=rfx.line_items,
            gt_lines=all_gt_lines,
            qualifications=all_quals,
            assignments=assignments,
            fx_rates=fx_map,
        )
        _write_json(os.path.join(gt_dir, "line_truth.json"), [g.model_dump() for g in all_gt_lines])
        _write_json(os.path.join(gt_dir, "qualification_truth.json"), [q.model_dump() for q in all_quals])
        _write_json(os.path.join(gt_dir, "optimal_scenarios.json"), scenarios.model_dump())
        _write_json(os.path.join(gt_dir, "edge_case_manifest.json"), {
            "profile": config.edge_case_profile,
            "seed_used": seed,
            "descriptions": ALL_20_EDGE_CASES,
            "coverage": edge_coverage,
            "deferred_edge_cases": deferred_ecs,
        })
        _write_json(os.path.join(gt_dir, "adversarial_manifest.json"), [r.model_dump() for r in adv_records])

    # Build 3 Strictly Separated Download ZIPs
    vendor_packet_relpaths = ["rfx"] + [f"vendors/{s.folder_name}" for s in vendor_summaries]
    zip_rfx_vendors = _zip_folders(
        target_dir,
        os.path.join(target_dir, "RFx_and_Vendor_Packets.zip"),
        vendor_packet_relpaths,
    )

    zip_gt: Optional[str] = None
    gt_relpaths = ["vendors/vendors_master_and_notes.json"]
    if config.include_ground_truth:
        gt_relpaths.append("ground_truth")
    zip_gt = _zip_folders(
        target_dir,
        os.path.join(target_dir, "Ground_Truth_and_Notes.zip"),
        gt_relpaths,
    )

    complete_relpaths = ["rfx", "vendors"]
    if config.include_adversarial and adv_records:
        complete_relpaths.append("adversarial")
    if config.include_ground_truth:
        complete_relpaths.append("ground_truth")
    zip_complete = _zip_folders(
        target_dir,
        os.path.join(target_dir, "Complete_Benchmark_Bundle.zip"),
        complete_relpaths,
    )

    return GeneratedPackageResult(
        output_dir=target_dir,
        rfx=rfx,
        vendors=vendors,
        vendor_summaries=vendor_summaries,
        adversarial_records=adv_records,
        edge_case_coverage=edge_coverage,
        deferred_edge_cases=deferred_ecs,
        include_ground_truth=config.include_ground_truth,
        seed_used=seed,
        archive_path=archive_path,
        zip_rfx_and_vendors_path=zip_rfx_vendors,
        zip_ground_truth_path=zip_gt,
        zip_complete_path=zip_complete,
    )
