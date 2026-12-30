"""Exact Decimal arithmetic engine for normalization, TCO, locale formatting, and scenarios.

All internal calculations keep 6 decimal places using decimal.Decimal; final display strings
round to 2 decimal places using ROUND_HALF_UP. Missing values are ALWAYS None, never 0.
"""
from __future__ import annotations

import itertools
import re
from decimal import Decimal, ROUND_HALF_UP
from typing import Dict, List, Optional, Tuple

from src.models.rfx_benchmark_schemas import (
    GroundTruthLine,
    OptimalScenarios,
    QualificationResult,
    RfxLineItem,
    ScenarioAwardLine,
    ScenarioSummary,
    TcoComponents,
    TcoSettings,
    VendorEdgeCaseAssignment,
    VendorMasterProfile,
)

Q6 = Decimal("0.000001")
Q2 = Decimal("0.01")


def D(val: int | float | str | Decimal) -> Decimal:
    """Convert numeric input safely into Decimal via string representation."""
    if isinstance(val, Decimal):
        return val
    return Decimal(str(val))


def q_internal(val: Decimal) -> Decimal:
    """Quantize to 6 decimal places for exact intermediate calculations."""
    return val.quantize(Q6, rounding=ROUND_HALF_UP)


def q_display(val: Decimal) -> Decimal:
    """Quantize to 2 decimal places for final display."""
    return val.quantize(Q2, rounding=ROUND_HALF_UP)


def fmt_internal(val: Optional[Decimal]) -> Optional[str]:
    """Format Decimal to 6-dp string, preserving None."""
    return None if val is None else f"{q_internal(val):.6f}"


def fmt_display(val: Optional[Decimal]) -> Optional[str]:
    """Format Decimal to 2-dp string, preserving None."""
    return None if val is None else f"{q_display(val):.2f}"


# ---------------------------------------------------------------------------
# DIMENSIONAL WEIGHT DERIVATION (when nominal_weight_kg is None)
# ---------------------------------------------------------------------------
def derive_box_weight_kg(item: RfxLineItem) -> Decimal:
    """Derive nominal corrugated box weight in kg from dimensions and GSM breakdown.

    Uses standard blank sheet area approximation for RSC/die-cut boxes with flute take-up
    factor (B=1.35, C=1.45, E=1.27, BC=1.40 avg, BCE=1.42 avg).
    """
    if item.nominal_weight_kg is not None:
        return q_internal(item.nominal_weight_kg)

    L = D(item.length_mm or 300)
    W = D(item.width_mm or 200)
    H = D(item.height_mm or 150)

    # Blank area in square metres: 2*(L+W+40) * (W+H+25)
    blank_len_m = (D(2) * (L + W) + D(40)) / D(1000)
    blank_wid_m = (W + H + D(25)) / D(1000)
    area_sqm = blank_len_m * blank_wid_m

    # Parse GSM layers from label/breakdown if available
    gsm_nums = [int(n) for n in re.findall(r"\b(\d{2,3})\b", item.gsm_label or "")]
    flute_takeup = {
        "E": Decimal("1.27"),
        "B": Decimal("1.35"),
        "C": Decimal("1.45"),
        "BC": Decimal("1.40"),
        "BCE": Decimal("1.42"),
    }.get((item.flute_type or "B").upper(), Decimal("1.35"))

    if gsm_nums:
        # Approximate fluted layers (odd indices in 3/5/7 ply)
        total_gsm = Decimal("0")
        for idx, g in enumerate(gsm_nums):
            factor = flute_takeup if idx % 2 == 1 else Decimal("1.0")
            total_gsm += D(g) * factor
    else:
        ply = item.ply or 3
        total_gsm = {3: Decimal("420"), 5: Decimal("720"), 7: Decimal("1150")}.get(ply, Decimal("450"))

    weight_kg = (area_sqm * total_gsm) / D(1000)
    return q_internal(max(Decimal("0.050000"), weight_kg))


# ---------------------------------------------------------------------------
# UNIT BASIS & CURRENCY CONVERSION
# ---------------------------------------------------------------------------
UNIT_MULTIPLIERS: Dict[str, Decimal] = {
    "per_piece": Decimal("1"),
    "per_box": Decimal("1"),
    "per_roll": Decimal("1"),
    "per_set": Decimal("1"),
    "per_100_pieces": Decimal("0.01"),
    "per_1000_pieces": Decimal("0.001"),
}


def unit_price_to_inr_per_piece(
    raw_unit_price: Decimal,
    raw_currency: str,
    unit_basis: str,
    fx_to_inr: Decimal,
    item: RfxLineItem,
    pack_size: Optional[int] = None,
) -> Optional[Decimal]:
    """Convert raw quoted unit price to exact INR per piece (6 dp internal).

    Returns None when unit_basis requires a missing pack_size or kg weight cannot be determined.
    """
    inr_unit = q_internal(raw_unit_price * fx_to_inr)
    basis = unit_basis.lower().strip()

    if basis in UNIT_MULTIPLIERS:
        return q_internal(inr_unit * UNIT_MULTIPLIERS[basis])

    if basis in ("per_pack", "per_bundle"):
        if not pack_size or pack_size <= 0:
            return None
        return q_internal(inr_unit / D(pack_size))

    if basis == "per_kg":
        weight = derive_box_weight_kg(item)
        return q_internal(inr_unit * weight)

    return inr_unit


# ---------------------------------------------------------------------------
# LOCALE / EUROPEAN NUMBER FORMATTING
# ---------------------------------------------------------------------------
def format_european_number(value: Decimal, decimals: int = 2) -> str:
    """Format Decimal using European thousands '.' and decimal ',' (e.g. 1.234,56)."""
    quant = Decimal(10) ** (-decimals)
    q = value.quantize(quant, rounding=ROUND_HALF_UP)
    s = f"{q:,.{decimals}f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


def format_currency_str(
    value: Decimal,
    currency: str,
    european: bool = False,
    ambiguous_comma: bool = False,
    decimals: int = 2,
) -> str:
    """Render a realistic raw price string matching currency and locale conventions."""
    sym = {"INR": "Rs. ", "USD": "$", "EUR": "€"}.get(currency, f"{currency} ")
    if ambiguous_comma:
        whole = int(value.quantize(Decimal("1"), rounding=ROUND_HALF_UP))
        if whole < 1000:
            whole = 1234
        return f"{sym}{whole:,}"
    if european:
        return f"{sym}{format_european_number(value, decimals=decimals)}"
    quant = Decimal(10) ** (-decimals)
    q = value.quantize(quant, rounding=ROUND_HALF_UP)
    return f"{sym}{q:,.{decimals}f}"


# ---------------------------------------------------------------------------
# TCO COMPONENTS CALCULATION
# ---------------------------------------------------------------------------
def compute_tco_components(
    base_inr_per_pc: Decimal,
    freight_inr_per_pc: Decimal,
    vendor: VendorMasterProfile,
    tco_settings: TcoSettings,
    quoted_credit_days: Optional[int],
    quoted_lead_time_days: Optional[int],
    annual_qty: int,
) -> Tuple[Decimal, TcoComponents]:
    """Compute exact landed ex-tax and TCO components per piece using RFx knobs."""
    landed = q_internal(base_inr_per_pc + freight_inr_per_pc)

    # Tolls / interstate entry taxes / international customs duties
    toll_duty = Decimal("0")
    if vendor.requires_tolls_or_duties:
        if vendor.typical_toll_duty_pct > 0:
            toll_duty += landed * (vendor.typical_toll_duty_pct / D(100))
        if vendor.typical_toll_duty_fixed_inr > 0 and annual_qty > 0:
            # Spread fixed trip/shipment toll over realistic shipments (~6 per year for bulk)
            shipments = D(max(1, min(12, annual_qty // 1000 or 1)))
            toll_duty += (vendor.typical_toll_duty_fixed_inr * shipments) / D(annual_qty)
    toll_duty = q_internal(toll_duty)

    # Credit / working-capital cost relative to benchmark credit days
    eff_credit = quoted_credit_days if quoted_credit_days is not None else vendor.typical_credit_days
    credit_delta_days = D(tco_settings.credit_benchmark_days - eff_credit)
    credit_cost = q_internal(
        landed * (tco_settings.cost_of_capital_pct_annual / D(100)) * (credit_delta_days / D(365))
    )

    # Lead-time delay penalty relative to target lead time
    eff_lead = quoted_lead_time_days if quoted_lead_time_days is not None else vendor.typical_lead_time_days
    delay_days = max(0, eff_lead - tco_settings.target_lead_time_days)
    delay_cost = q_internal(
        landed * (tco_settings.delay_cost_pct_per_day / D(100)) * D(delay_days)
    )

    total_tco = q_internal(landed + toll_duty + credit_cost + delay_cost)
    return landed, TcoComponents(
        toll_duty_inr_per_piece=fmt_display(toll_duty),
        credit_cost_inr_per_piece=fmt_display(credit_cost),
        delay_cost_inr_per_piece=fmt_display(delay_cost),
        total_tco_inr_per_piece=fmt_display(total_tco),
    )


# ---------------------------------------------------------------------------
# OPTIMAL AWARD SCENARIO SOLVER (Exact Decimal)
# ---------------------------------------------------------------------------
def compute_optimal_scenarios(
    line_items: List[RfxLineItem],
    gt_lines: List[GroundTruthLine],
    qualifications: List[QualificationResult],
    assignments: Dict[str, VendorEdgeCaseAssignment],
    fx_rates: Dict[str, Decimal],
) -> OptimalScenarios:
    """Compute all 4 benchmark optimal scenarios with exact Decimal arithmetic."""
    qual_map = {q.vendor_code: q for q in qualifications}
    qualified_codes = [q.vendor_code for q in qualifications if q.qualification_status == "qualified"]
    all_codes = [q.vendor_code for q in qualifications]
    vendor_names = {q.vendor_code: q.vendor_name for q in qualifications}

    # Index usable unit TCO by (item_code, vendor_code) — exclude missing/None strictly!
    tco_map: Dict[Tuple[str, str], Decimal] = {}
    base_map: Dict[Tuple[str, str], Decimal] = {}
    for g in gt_lines:
        if g.expected_status == "missing":
            continue
        tco_str = g.expected_tco_components.total_tco_inr_per_piece
        base_str = g.expected_base_inr_per_piece
        if tco_str is not None:
            tco_map[(g.item_code, g.vendor_code)] = D(tco_str)
        if base_str is not None:
            base_map[(g.item_code, g.vendor_code)] = D(base_str)

    def _rebate_for_vendor(v_code: str, spend_inr: Decimal) -> Decimal:
        spec = assignments.get(v_code)
        if not spec or not spec.has_volume_rebate or not spec.rebate_threshold_native or not spec.rebate_pct:
            return Decimal("0")
        # Convert native threshold to INR using reference FX
        curr = "INR"
        if v_code in qual_map:
            # Infer currency from gt_lines
            for g in gt_lines:
                if g.vendor_code == v_code and g.raw_currency:
                    curr = g.raw_currency
                    break
        thresh_inr = q_internal(spec.rebate_threshold_native * fx_rates.get(curr, Decimal("1")))
        if spend_inr >= thresh_inr:
            return q_display(spend_inr * (spec.rebate_pct / D(100)))
        return Decimal("0")

    def _solve_subset(name: str, allowed_codes: List[str], apply_rebate: bool, rationale: str) -> ScenarioSummary:
        if not allowed_codes:
            return ScenarioSummary(
                scenario_name=name,
                feasible=False,
                rationale="No eligible vendors in this scenario subset.",
            )
        allocations: List[ScenarioAwardLine] = []
        spend_by_vendor: Dict[str, Decimal] = {}
        unquoted: List[str] = []
        total = Decimal("0")
        for item in line_items:
            candidates = [
                (vc, tco_map[(item.item_code, vc)])
                for vc in allowed_codes
                if (item.item_code, vc) in tco_map
            ]
            if not candidates:
                unquoted.append(item.item_code)
                allocations.append(
                    ScenarioAwardLine(
                        item_code=item.item_code,
                        annual_qty=item.annual_qty,
                        status_note="Unquoted / no usable price in subset",
                    )
                )
                continue
            candidates.sort(key=lambda pair: (pair[1], pair[0]))
            best_vc, best_unit = candidates[0]
            line_tot = q_display(best_unit * D(item.annual_qty))
            total += line_tot
            spend_by_vendor[best_vc] = spend_by_vendor.get(best_vc, Decimal("0")) + line_tot
            allocations.append(
                ScenarioAwardLine(
                    item_code=item.item_code,
                    annual_qty=item.annual_qty,
                    awarded_vendor_code=best_vc,
                    awarded_vendor_name=vendor_names.get(best_vc, best_vc),
                    unit_tco_inr=fmt_display(best_unit),
                    line_total_inr=fmt_display(line_tot),
                )
            )
        rebate = Decimal("0")
        if apply_rebate:
            for vc, sp in spend_by_vendor.items():
                rebate += _rebate_for_vendor(vc, sp)
        net = q_display(total - rebate)
        return ScenarioSummary(
            scenario_name=name,
            feasible=(len(unquoted) == 0),
            total_annual_inr=fmt_display(total),
            rebate_applied_inr=fmt_display(rebate) or "0.00",
            net_annual_inr=fmt_display(net),
            vendors_used=sorted(spend_by_vendor.keys()),
            unquoted_lines=unquoted,
            rationale=rationale,
            allocations=allocations,
        )

    # 1. Cheapest qualified split
    cheapest_qual = _solve_subset(
        "cheapest_qualified_split",
        qualified_codes,
        apply_rebate=True,
        rationale="Pure line-by-line lowest TCO across qualified vendors only.",
    )

    # 2. Max-2 qualified split (exact exhaustive over pairs for |Q| <= 30)
    if len(qualified_codes) == 0:
        max_2 = ScenarioSummary(
            scenario_name="max_2_qualified_split",
            feasible=False,
            rationale="Zero qualified vendors available.",
        )
    elif len(qualified_codes) <= 2:
        max_2 = _solve_subset(
            "max_2_qualified_split",
            qualified_codes,
            apply_rebate=True,
            rationale="Fewer than 3 qualified vendors; uses all qualified vendors.",
        )
    else:
        pair_candidates = (
            list(itertools.combinations(qualified_codes, 2))
            if len(qualified_codes) <= 30
            else list(itertools.combinations(qualified_codes[:15], 2))
        )
        best_pair_summary: Optional[ScenarioSummary] = None
        best_score: Optional[Tuple[int, Decimal]] = None
        for pair in pair_candidates:
            cand = _solve_subset(
                "max_2_qualified_split",
                list(pair),
                apply_rebate=True,
                rationale=f"Best 2-vendor qualified split: {pair[0]} + {pair[1]}.",
            )
            net_val = D(cand.net_annual_inr) if cand.net_annual_inr is not None else Decimal("999999999999")
            score = (len(cand.unquoted_lines), net_val)
            if best_score is None or score < best_score:
                best_score = score
                best_pair_summary = cand
        max_2 = best_pair_summary or cheapest_qual

    # 3. Single qualified vendor
    def _best_single(codes: List[str], name: str, apply_rebate: bool, label: str) -> ScenarioSummary:
        if not codes:
            return ScenarioSummary(scenario_name=name, feasible=False, rationale=f"No vendors for {label}.")
        best_s: Optional[ScenarioSummary] = None
        best_key: Optional[Tuple[int, Decimal]] = None
        for vc in codes:
            cand = _solve_subset(
                name,
                [vc],
                apply_rebate=apply_rebate,
                rationale=f"Single-source award to {vc} ({vendor_names.get(vc, vc)}) — {label}.",
            )
            net_val = D(cand.net_annual_inr) if cand.net_annual_inr is not None else Decimal("999999999999")
            key = (len(cand.unquoted_lines), net_val)
            if best_key is None or key < best_key:
                best_key = key
                best_s = cand
        return best_s or ScenarioSummary(scenario_name=name, feasible=False, rationale="Evaluation failed.")

    single_qual = _best_single(
        qualified_codes,
        "single_qualified",
        apply_rebate=True,
        label="qualified only",
    )
    single_all_rebate = _best_single(
        all_codes,
        "single_all_vendors_rebate_check",
        apply_rebate=True,
        label="all vendors with conditional volume rebate check",
    )

    return OptimalScenarios(
        cheapest_qualified_split=cheapest_qual,
        max_2_qualified_split=max_2,
        single_qualified=single_qual,
        single_all_vendors_rebate_check=single_all_rebate,
    )
