"""Single-source-of-truth domain presets, natural B2B trade numbers, and SKU seed banks.

All SKU counts, pack sizes, MOQs, and annual order quantities snap to natural B2B trade
increments (10, 12/dozen, 15, 16, 20, 24, 25, 30, 50, 100, 250, 500, 1000, etc.) — never
arbitrary numbers like 17 or 23.
"""
from __future__ import annotations

from decimal import Decimal
from typing import Any, Dict, List

from src.models.rfx_benchmark_schemas import (
    DeliveryOffice,
    FxRateRecord,
    OrgProfile,
    QuestionnaireItem,
)

# ---------------------------------------------------------------------------
# NATURAL B2B TRADE NUMBERS (Single Source of Truth)
# ---------------------------------------------------------------------------
TRADE_SKU_COUNTS: List[int] = [10, 12, 15, 20, 25, 30, 50]
TRADE_PACK_SIZES: List[int] = [6, 10, 12, 15, 16, 20, 24, 25, 30, 50, 100]
TRADE_MOQS: List[int] = [10, 12, 20, 24, 25, 50, 100, 120, 150, 200, 250, 500, 1000]
TRADE_QUANTITIES: List[int] = [
    10, 12, 20, 24, 25, 50, 60, 100, 120, 150, 200, 240, 250, 300,
    500, 600, 1000, 1200, 1500, 2000, 2400, 2500, 3000, 5000, 6000,
    10000, 12000, 15000, 20000, 25000, 30000, 50000, 100000,
]
TRADE_QTY_BREAKS: List[int] = [100, 250, 500, 1000, 2000, 2500, 5000, 10000, 25000]


def snap_to_trade_number(value: float, choices: List[int]) -> int:
    """Snap any positive number to the nearest natural B2B trade increment."""
    if value <= choices[0]:
        return choices[0]
    return min(choices, key=lambda c: (abs(c - value), c))


# ---------------------------------------------------------------------------
# CATEGORY DEFAULTS
# ---------------------------------------------------------------------------
CATEGORY_DEFAULT_SKU_COUNTS: Dict[str, int] = {
    "Corrugated Packaging": 25,
    "Industrial Consumables": 20,
    "MRO & Facility Supplies": 30,
    "Office & Print Packaging": 15,
}


def get_default_sku_count(category: str) -> int:
    """Return a realistic natural default SKU count for the chosen spend category."""
    return CATEGORY_DEFAULT_SKU_COUNTS.get(category, 25)


# ---------------------------------------------------------------------------
# DEFAULT ORG PROFILE & DELIVERY OFFICES
# ---------------------------------------------------------------------------
DEFAULT_ORG_PROFILE = OrgProfile(
    legal_name="Sample Company Private Limited",
    base_currency="INR",
    credit_benchmark_days=30,
    buyer_email="sourcing@samplecompany.in",
    contact_person="Strategic Sourcing Team",
)

DELIVERY_OFFICES: Dict[str, DeliveryOffice] = {
    "BLR-HQ": DeliveryOffice(
        office_code="BLR-HQ",
        office_name="Bangalore HQ & Plant",
        address_line="Plot 42, Peenya Industrial Area Phase II",
        city="Bengaluru",
        state="Karnataka",
        country="IN",
        postal_code="560058",
        gstin="29AABCS1234F1Z5",
    ),
    "MYS-PL": DeliveryOffice(
        office_code="MYS-PL",
        office_name="Mysore Plant",
        address_line="No. 18, Hebbal Industrial Estate",
        city="Mysuru",
        state="Karnataka",
        country="IN",
        postal_code="570016",
        gstin="29AABCS1234F2Z4",
    ),
    "MUM-RO": DeliveryOffice(
        office_code="MUM-RO",
        office_name="Mumbai Regional Office",
        address_line="Unit 7, MIDC Industrial Estate, Andheri East",
        city="Mumbai",
        state="Maharashtra",
        country="IN",
        postal_code="400093",
        gstin="27AABCS1234F1Z9",
    ),
    "CHE-PW": DeliveryOffice(
        office_code="CHE-PW",
        office_name="Chennai Plant & Warehouse",
        address_line="Survey 114, Sriperumbudur Logistics Park",
        city="Chennai",
        state="Tamil Nadu",
        country="IN",
        postal_code="602105",
        gstin="33AABCS1234F1Z2",
    ),
}

DEFAULT_FX_RATES: List[FxRateRecord] = [
    FxRateRecord(
        from_currency="USD",
        to_currency="INR",
        rate=Decimal("84.50"),
        rate_date="2026-12-15",
        source="FBIL Reference Rate",
    ),
    FxRateRecord(
        from_currency="EUR",
        to_currency="INR",
        rate=Decimal("91.20"),
        rate_date="2026-12-15",
        source="FBIL Reference Rate",
    ),
]


# ---------------------------------------------------------------------------
# STANDARD 10-QUESTION COMPLIANCE & COMMERCIAL QUESTIONNAIRE
# ---------------------------------------------------------------------------
STANDARD_QUESTIONNAIRE: List[QuestionnaireItem] = [
    QuestionnaireItem(
        question_id="Q01",
        number=1,
        question_text="Do you hold a valid ISO 9001:2015 QMS certificate? Attach copy.",
        is_mandatory=True,
        proof_required="ISO_9001",
        expected_answer_type="yes_no_with_proof",
    ),
    QuestionnaireItem(
        question_id="Q02",
        number=2,
        question_text="Can you provide an independent lab quality/test report (e.g., ECT/BCT burst report)? Attach copy.",
        is_mandatory=True,
        proof_required="ECT_TEST",
        expected_answer_type="yes_no_with_proof",
    ),
    QuestionnaireItem(
        question_id="Q03",
        number=3,
        question_text="Confirm quote currency, GST/tax basis (exclusive/inclusive), tax rate %, and HSN code(s).",
        is_mandatory=True,
        expected_answer_type="structured",
    ),
    QuestionnaireItem(
        question_id="Q04",
        number=4,
        question_text="Specify Incoterms / shipping responsibility and transit damage risk owner.",
        is_mandatory=True,
        expected_answer_type="text",
    ),
    QuestionnaireItem(
        question_id="Q05",
        number=5,
        question_text="Confirm dispatch city/state/country and any interstate entry taxes, highway tolls, or customs duties.",
        is_mandatory=True,
        expected_answer_type="text",
    ),
    QuestionnaireItem(
        question_id="Q06",
        number=6,
        question_text="State production + shipping lead time in calendar days and rush/expedite capacity.",
        is_mandatory=True,
        expected_answer_type="number_days",
    ),
    QuestionnaireItem(
        question_id="Q07",
        number=7,
        question_text="State credit / payment terms (days from GRN/invoice, advance %, early-pay discount if any).",
        is_mandatory=True,
        expected_answer_type="text",
    ),
    QuestionnaireItem(
        question_id="Q08",
        number=8,
        question_text="State MOQ per SKU/order and annual / peak monthly production capacity.",
        is_mandatory=False,
        expected_answer_type="text",
    ),
    QuestionnaireItem(
        question_id="Q09",
        number=9,
        question_text="State quote validity period and any raw-material (kraft paper/resin) price indexing clause.",
        is_mandatory=False,
        expected_answer_type="text",
    ),
    QuestionnaireItem(
        question_id="Q10",
        number=10,
        question_text="Do you hold a valid Sustainability / FSC Chain-of-Custody certificate? Attach copy if available.",
        is_mandatory=False,
        proof_required="FSC",
        expected_answer_type="yes_no_with_proof",
    ),
]


# ---------------------------------------------------------------------------
# 20 CANONICAL EDGE CASE LABELS
# ---------------------------------------------------------------------------
ALL_20_EDGE_CASES: Dict[str, str] = {
    "EC01_LOW_CLARITY_RATE_CARD": "Multi-rule rate card / angled photo layout",
    "EC02_PARTIAL_COVERAGE": "Partial line coverage (Not quoted / silently omitted)",
    "EC03_CURRENCY_UNIT_MISMATCH": "Currency & unit mismatches (incl. missing pack size)",
    "EC04_BURIED_TERMS": "Commercial terms buried in footnotes / final prose",
    "EC05_RELATIVE_REFERENTIAL": "Relative clauses, multi-tag collision & terse shorthand",
    "EC06_MIXED_UNITS_IN_QUOTE": "Mixed/inconsistent units within a single quote",
    "EC07_CONDITIONAL_TIERED": "Conditional volume rebate & quantity breaks",
    "EC08_MISSING_AMBIGUOUS_LEAD_VALIDITY": "Blank validity or vague '4-6 weeks' lead time",
    "EC09_INTERNAL_CONFLICT": "Internal conflict between cover email and attachment",
    "EC10_SPEC_DEVIATION": "Scope/spec deviation (e.g. 5-ply offered for 3-ply)",
    "EC11_FREIGHT_TOLLS_ASYMMETRY": "Freight/Incoterms/tolls/customs asymmetry",
    "EC12_VOLATILE_FX_DATE": "Stale FX date vs RFx reference rate",
    "EC13_QUESTIONNAIRE_CERT_GAPS": "Free-text Qs, missing proof, expired mandatory/optional certs",
    "EC14_DUPLICATE_HIDDEN_SUBTOTAL": "Exact/near-duplicate, [HIDDEN_ROW], subtotal row",
    "EC15_MULTI_DOC_BUNDLE": "Multi-document unstructured bundle (email+xlsx+pdf+docx+img)",
    "EC16_SUBSTITUTE_PRODUCT": "Proposed closest equivalent substitute SKU",
    "EC17_EXTREME_OUTLIER": "Extreme ~10x apparent data-entry error",
    "EC18_REVISED_V2_AMENDMENT_DUP": "Late v2 Excel + 1-line email amendment + SHA-256 dup",
    "EC19_LOCALE_NUMBER_FORMAT": "European comma decimals & ambiguous '€1,234'",
    "EC20_PROMPT_INJECTION": "Standalone untrusted prompt-injection fixture",
}


# ---------------------------------------------------------------------------
# CORRUGATED PACKAGING SEED BANK (30 Rich SKUs — Multi-Tag Overlaps + Null Weights)
# ---------------------------------------------------------------------------
CORRUGATED_PACKAGING_SEED: List[Dict[str, Any]] = [
    {
        "item_code": "CP-001", "description": "3-Ply RSC E-Commerce Mailer Box (200x150x100mm, Plain)",
        "ply": 3, "length_mm": 200, "width_mm": 150, "height_mm": 100, "flute_type": "B",
        "gsm_label": "120/100/120 GSM", "gsm_breakdown": "120K / 100F / 120K", "print_spec": "Unprinted Brown Kraft",
        "is_printed": False, "is_die_cut": False, "nominal_weight_kg": Decimal("0.145"),
        "annual_qty": 25000, "uom": "Piece", "category_tags": ["paper_products", "corrugated_3ply"],
        "hsn_code": "48191010", "ref_inr": Decimal("14.50"),
    },
    {
        "item_code": "CP-002", "description": "3-Ply Printed Retail Carton (250x200x120mm, 2-Color Logo)",
        "ply": 3, "length_mm": 250, "width_mm": 200, "height_mm": 120, "flute_type": "B",
        "gsm_label": "150/120/150 GSM", "gsm_breakdown": "150K / 120F / 150K", "print_spec": "2-Color Flexo Logo",
        "is_printed": True, "is_die_cut": False, "nominal_weight_kg": None,
        "annual_qty": 15000, "uom": "Piece", "category_tags": ["paper_products", "corrugated_3ply"],
        "hsn_code": "48191010", "ref_inr": Decimal("22.00"),
    },
    {
        "item_code": "CP-003", "description": "3-Ply Die-Cut Self-Locking Tuck Box (180x120x60mm, Printed)",
        "ply": 3, "length_mm": 180, "width_mm": 120, "height_mm": 60, "flute_type": "E",
        "gsm_label": "180/120/150 GSM", "gsm_breakdown": "180W / 120F / 150K", "print_spec": "3-Color Offset Brand Print",
        "is_printed": True, "is_die_cut": True, "nominal_weight_kg": Decimal("0.115"),
        "annual_qty": 20000, "uom": "Piece", "category_tags": ["paper_products", "corrugated_3ply", "die_cut"],
        "hsn_code": "48192090", "ref_inr": Decimal("19.80"),
    },
    {
        "item_code": "CP-004", "description": "3-Ply Spare Parts RSC Box (300x200x150mm, Plain)",
        "ply": 3, "length_mm": 300, "width_mm": 200, "height_mm": 150, "flute_type": "C",
        "gsm_label": "150/120/150 GSM", "gsm_breakdown": "150K / 120F / 150K", "print_spec": "Unprinted",
        "is_printed": False, "is_die_cut": False, "nominal_weight_kg": None,
        "annual_qty": 12000, "uom": "Piece", "category_tags": ["paper_products", "corrugated_3ply"],
        "hsn_code": "48191010", "ref_inr": Decimal("26.50"),
    },
    {
        "item_code": "CP-005", "description": "5-Ply Master Shipping Carton (450x350x300mm, 1-Color Handling Marks)",
        "ply": 5, "length_mm": 450, "width_mm": 350, "height_mm": 300, "flute_type": "BC",
        "gsm_label": "180/120/150/120/180 GSM", "gsm_breakdown": "180K/120F/150K/120F/180K", "print_spec": "1-Color Black Handling Icons",
        "is_printed": True, "is_die_cut": False, "nominal_weight_kg": Decimal("0.980"),
        "annual_qty": 10000, "uom": "Piece", "category_tags": ["paper_products", "corrugated_5ply"],
        "hsn_code": "48191010", "ref_inr": Decimal("68.00"),
    },
    {
        "item_code": "CP-006", "description": "5-Ply Heavy Duty Export Master Box (500x400x350mm, Plain)",
        "ply": 5, "length_mm": 500, "width_mm": 400, "height_mm": 350, "flute_type": "BC",
        "gsm_label": "200/150/150/150/200 GSM", "gsm_breakdown": "200K/150F/150K/150F/200K", "print_spec": "Unprinted Virgin Kraft",
        "is_printed": False, "is_die_cut": False, "nominal_weight_kg": Decimal("1.350"),
        "annual_qty": 6000, "uom": "Piece", "category_tags": ["paper_products", "corrugated_5ply"],
        "hsn_code": "48191010", "ref_inr": Decimal("96.00"),
    },
    {
        "item_code": "CP-007", "description": "5-Ply Electronics Outer Carton (400x300x250mm, Die-Cut Hand Holes)",
        "ply": 5, "length_mm": 400, "width_mm": 300, "height_mm": 250, "flute_type": "BC",
        "gsm_label": "180/120/120/120/180 GSM", "gsm_breakdown": "180K/120F/120K/120F/180K", "print_spec": "2-Color Flexo Warning Marks",
        "is_printed": True, "is_die_cut": True, "nominal_weight_kg": None,
        "annual_qty": 10000, "uom": "Piece", "category_tags": ["paper_products", "corrugated_5ply", "die_cut"],
        "hsn_code": "48191010", "ref_inr": Decimal("62.50"),
    },
    {
        "item_code": "CP-008", "description": "5-Ply Pharma Cold-Chain Outer Box (380x280x260mm, Printed)",
        "ply": 5, "length_mm": 380, "width_mm": 280, "height_mm": 260, "flute_type": "BC",
        "gsm_label": "150/120/150/120/150 GSM", "gsm_breakdown": "150K/120F/150K/120F/150K", "print_spec": "2-Color Blue Pharma Label",
        "is_printed": True, "is_die_cut": False, "nominal_weight_kg": Decimal("0.720"),
        "annual_qty": 12000, "uom": "Piece", "category_tags": ["paper_products", "corrugated_5ply"],
        "hsn_code": "48191010", "ref_inr": Decimal("54.00"),
    },
    {
        "item_code": "CP-009", "description": "7-Ply Industrial Machinery Crate Box (600x500x450mm)",
        "ply": 7, "length_mm": 600, "width_mm": 500, "height_mm": 450, "flute_type": "BCE",
        "gsm_label": "230/150/180/150/180/150/230 GSM", "gsm_breakdown": "7-ply Triple Wall Virgin", "print_spec": "1-Color Stencil",
        "is_printed": True, "is_die_cut": False, "nominal_weight_kg": Decimal("2.850"),
        "annual_qty": 1500, "uom": "Piece", "category_tags": ["paper_products", "corrugated_7ply"],
        "hsn_code": "48191010", "ref_inr": Decimal("245.00"),
    },
    {
        "item_code": "CP-010", "description": "7-Ply Palletized Bulk Gaylord Box (1000x800x750mm, Plain)",
        "ply": 7, "length_mm": 1000, "width_mm": 800, "height_mm": 750, "flute_type": "BCE",
        "gsm_label": "250/180/180/180/180/180/250 GSM", "gsm_breakdown": "Heavy Export Triple Wall", "print_spec": "Unprinted",
        "is_printed": False, "is_die_cut": False, "nominal_weight_kg": None,
        "annual_qty": 500, "uom": "Piece", "category_tags": ["paper_products", "corrugated_7ply"],
        "hsn_code": "48191010", "ref_inr": Decimal("620.00"),
    },
    {
        "item_code": "CP-011", "description": "Kraft Paper Packing Tape Reinforced (48mm x 50m Roll)",
        "ply": None, "length_mm": 50000, "width_mm": 48, "height_mm": None, "flute_type": None,
        "gsm_label": "90 GSM Kraft", "gsm_breakdown": "Water-activated gummed kraft", "print_spec": "Unprinted Brown",
        "is_printed": False, "is_die_cut": False, "nominal_weight_kg": Decimal("0.280"),
        "annual_qty": 5000, "uom": "Roll",
        "category_tags": ["paper_products", "packing_tape"],  # Multi-tag overlap for collision detection!
        "hsn_code": "48114100", "ref_inr": Decimal("72.00"),
    },
    {
        "item_code": "CP-012", "description": "BOPP Clear Self-Adhesive Packing Tape (48mm x 100m, 45 Micron)",
        "ply": None, "length_mm": 100000, "width_mm": 48, "height_mm": None, "flute_type": None,
        "gsm_label": "45 Micron BOPP", "gsm_breakdown": "Acrylic adhesive film", "print_spec": "Clear Transparent",
        "is_printed": False, "is_die_cut": False, "nominal_weight_kg": Decimal("0.190"),
        "annual_qty": 10000, "uom": "Roll", "category_tags": ["plastics", "packing_tape"],
        "hsn_code": "39191000", "ref_inr": Decimal("44.00"),
    },
    {
        "item_code": "CP-013", "description": "BOPP Brown Printed Security Packing Tape (48mm x 65m)",
        "ply": None, "length_mm": 65000, "width_mm": 48, "height_mm": None, "flute_type": None,
        "gsm_label": "50 Micron BOPP", "gsm_breakdown": "Hot-melt adhesive", "print_spec": "1-Color Tamper Print",
        "is_printed": True, "is_die_cut": False, "nominal_weight_kg": Decimal("0.160"),
        "annual_qty": 6000, "uom": "Roll", "category_tags": ["plastics", "packing_tape"],
        "hsn_code": "39191000", "ref_inr": Decimal("48.00"),
    },
    {
        "item_code": "CP-014", "description": "3-Ply Die-Cut Partition Divider Set (12-Cell Insert)",
        "ply": 3, "length_mm": 360, "width_mm": 270, "height_mm": 120, "flute_type": "B",
        "gsm_label": "120/100/120 GSM", "gsm_breakdown": "120K / 100F / 120K", "print_spec": "Unprinted",
        "is_printed": False, "is_die_cut": True, "nominal_weight_kg": Decimal("0.180"),
        "annual_qty": 12000, "uom": "Set", "category_tags": ["paper_products", "corrugated_3ply", "die_cut"],
        "hsn_code": "48191010", "ref_inr": Decimal("24.00"),
    },
    {
        "item_code": "CP-015", "description": "LLDPE Hand Stretch Wrap Film (500mm x 300m, 23 Micron)",
        "ply": None, "length_mm": 300000, "width_mm": 500, "height_mm": None, "flute_type": None,
        "gsm_label": "23 Micron LLDPE", "gsm_breakdown": "5-layer cast stretch", "print_spec": "Clear",
        "is_printed": False, "is_die_cut": False, "nominal_weight_kg": Decimal("2.500"),
        "annual_qty": 1200, "uom": "Roll", "category_tags": ["plastics", "stretch_film"],
        "hsn_code": "39201019", "ref_inr": Decimal("395.00"),
    },
    {
        "item_code": "CP-016", "description": "LDPE Transparent Poly Liner Bag (24x36 in, 200 Gauge)",
        "ply": None, "length_mm": 914, "width_mm": 610, "height_mm": None, "flute_type": None,
        "gsm_label": "50 Micron LDPE", "gsm_breakdown": "Food-grade virgin LDPE", "print_spec": "Plain Clear",
        "is_printed": False, "is_die_cut": False, "nominal_weight_kg": Decimal("0.045"),
        "annual_qty": 30000, "uom": "Piece", "category_tags": ["plastics", "poly_bags"],
        "hsn_code": "39232100", "ref_inr": Decimal("8.40"),
    },
    {
        "item_code": "CP-017", "description": "5-Ply Auto-Bottom Lock E-Commerce Carton (320x240x180mm, Die-Cut)",
        "ply": 5, "length_mm": 320, "width_mm": 240, "height_mm": 180, "flute_type": "BC",
        "gsm_label": "180/120/120/120/150 GSM", "gsm_breakdown": "Crash-lock base", "print_spec": "1-Color Inside Brand Print",
        "is_printed": True, "is_die_cut": True, "nominal_weight_kg": None,
        "annual_qty": 10000, "uom": "Piece", "category_tags": ["paper_products", "corrugated_5ply", "die_cut"],
        "hsn_code": "48191010", "ref_inr": Decimal("49.00"),
    },
    {
        "item_code": "CP-018", "description": "Kraft Honeycomb Void Fill Paper Roll (500mm x 250m)",
        "ply": None, "length_mm": 250000, "width_mm": 500, "height_mm": None, "flute_type": None,
        "gsm_label": "80 GSM Die-Cut Kraft", "gsm_breakdown": "FSC recycled kraft", "print_spec": "Unprinted Natural",
        "is_printed": False, "is_die_cut": True, "nominal_weight_kg": Decimal("10.000"),
        "annual_qty": 250, "uom": "Roll", "category_tags": ["paper_products", "cushioning"],
        "hsn_code": "48081000", "ref_inr": Decimal("1120.00"),
    },
    {
        "item_code": "CP-019", "description": "Air Bubble Wrap Roll (1m x 100m, 10mm Bubble, 60 Micron)",
        "ply": None, "length_mm": 100000, "width_mm": 1000, "height_mm": None, "flute_type": None,
        "gsm_label": "60 Micron LDPE", "gsm_breakdown": "Two-layer co-extruded", "print_spec": "Clear",
        "is_printed": False, "is_die_cut": False, "nominal_weight_kg": Decimal("3.200"),
        "annual_qty": 500, "uom": "Roll", "category_tags": ["plastics", "cushioning"],
        "hsn_code": "39211900", "ref_inr": Decimal("680.00"),
    },
    {
        "item_code": "CP-020", "description": "Corrugated L-Shape Edge Protector (50x50x3x1000mm)",
        "ply": 5, "length_mm": 1000, "width_mm": 50, "height_mm": 50, "flute_type": None,
        "gsm_label": "Laminated 3mm Board", "gsm_breakdown": "Multi-ply pressed kraft", "print_spec": "Unprinted",
        "is_printed": False, "is_die_cut": False, "nominal_weight_kg": Decimal("0.220"),
        "annual_qty": 10000, "uom": "Piece", "category_tags": ["paper_products", "protectors"],
        "hsn_code": "48239090", "ref_inr": Decimal("16.50"),
    },
    {
        "item_code": "CP-021", "description": "PP Box Strapping Roll (12mm x 2000m, Yellow Virgin)",
        "ply": None, "length_mm": 2000000, "width_mm": 12, "height_mm": None, "flute_type": None,
        "gsm_label": "0.6mm PP", "gsm_breakdown": "Auto-machine grade PP", "print_spec": "Yellow Solid",
        "is_printed": False, "is_die_cut": False, "nominal_weight_kg": Decimal("8.000"),
        "annual_qty": 300, "uom": "Roll", "category_tags": ["plastics", "strapping"],
        "hsn_code": "39202090", "ref_inr": Decimal("940.00"),
    },
    {
        "item_code": "CP-022", "description": "PET Heavy-Duty Strapping Roll (15mm x 0.8mm x 1000m, Green)",
        "ply": None, "length_mm": 1000000, "width_mm": 15, "height_mm": None, "flute_type": None,
        "gsm_label": "0.8mm PET", "gsm_breakdown": "High-tensile embossed", "print_spec": "Green Embossed",
        "is_printed": False, "is_die_cut": False, "nominal_weight_kg": Decimal("14.000"),
        "annual_qty": 200, "uom": "Roll", "category_tags": ["plastics", "strapping"],
        "hsn_code": "39206290", "ref_inr": Decimal("1850.00"),
    },
    {
        "item_code": "CP-023", "description": "3-Ply Flat Corrugated Layer Pad Sheet (1000x800mm)",
        "ply": 3, "length_mm": 1000, "width_mm": 800, "height_mm": 3, "flute_type": "B",
        "gsm_label": "150/120/150 GSM", "gsm_breakdown": "150K / 120F / 150K", "print_spec": "Unprinted",
        "is_printed": False, "is_die_cut": False, "nominal_weight_kg": Decimal("0.390"),
        "annual_qty": 10000, "uom": "Piece", "category_tags": ["paper_products", "corrugated_3ply"],
        "hsn_code": "48081000", "ref_inr": Decimal("32.00"),
    },
    {
        "item_code": "CP-024", "description": "5-Ply Telescopic Lid & Base Box (420x320x200mm, Printed)",
        "ply": 5, "length_mm": 420, "width_mm": 320, "height_mm": 200, "flute_type": "BC",
        "gsm_label": "180/120/150/120/180 GSM", "gsm_breakdown": "2-piece lid + tray", "print_spec": "2-Color Logo Lid",
        "is_printed": True, "is_die_cut": True, "nominal_weight_kg": Decimal("1.100"),
        "annual_qty": 5000, "uom": "Set", "category_tags": ["paper_products", "corrugated_5ply", "die_cut"],
        "hsn_code": "48191010", "ref_inr": Decimal("78.00"),
    },
    {
        "item_code": "CP-025", "description": "Bubble Lined Kraft Paper Mailer #4 (250x350mm, Self-Seal)",
        "ply": None, "length_mm": 350, "width_mm": 250, "height_mm": None, "flute_type": None,
        "gsm_label": "120 GSM Kraft + Bubble", "gsm_breakdown": "Paper outer + LDPE inner", "print_spec": "1-Color Return Note",
        "is_printed": True, "is_die_cut": False, "nominal_weight_kg": Decimal("0.032"),
        "annual_qty": 25000, "uom": "Piece", "category_tags": ["paper_products", "plastics", "mailers"],
        "hsn_code": "48171000", "ref_inr": Decimal("14.20"),
    },
    {
        "item_code": "CP-026", "description": "3-Ply Reverse Tuck Cosmetic Carton (120x80x80mm, Die-Cut)",
        "ply": 3, "length_mm": 120, "width_mm": 80, "height_mm": 80, "flute_type": "E",
        "gsm_label": "180/100/180 GSM", "gsm_breakdown": "White top liner E-flute", "print_spec": "4-Color Offset",
        "is_printed": True, "is_die_cut": True, "nominal_weight_kg": None,
        "annual_qty": 30000, "uom": "Piece", "category_tags": ["paper_products", "corrugated_3ply", "die_cut"],
        "hsn_code": "48192090", "ref_inr": Decimal("12.80"),
    },
    {
        "item_code": "CP-027", "description": "5-Ply Heavy Duty Partitioned Beverage Box (360x240x280mm)",
        "ply": 5, "length_mm": 360, "width_mm": 240, "height_mm": 280, "flute_type": "BC",
        "gsm_label": "180/150/150/150/180 GSM", "gsm_breakdown": "High-RCT moisture resistant", "print_spec": "1-Color Fragile",
        "is_printed": True, "is_die_cut": False, "nominal_weight_kg": Decimal("0.840"),
        "annual_qty": 10000, "uom": "Piece", "category_tags": ["paper_products", "corrugated_5ply"],
        "hsn_code": "48191010", "ref_inr": Decimal("61.00"),
    },
    {
        "item_code": "CP-028", "description": "Thermal Barcode Shipping Labels (4x6 in, 1000 Labels/Roll)",
        "ply": None, "length_mm": 152, "width_mm": 102, "height_mm": None, "flute_type": None,
        "gsm_label": "80 GSM Direct Thermal", "gsm_breakdown": "Top-coated adhesive", "print_spec": "Blank White",
        "is_printed": False, "is_die_cut": True, "nominal_weight_kg": Decimal("1.100"),
        "annual_qty": 1000, "uom": "Roll", "category_tags": ["paper_products", "labels"],
        "hsn_code": "48211090", "ref_inr": Decimal("275.00"),
    },
    {
        "item_code": "CP-029", "description": "Poly Courier Flyer Bag with POD Jacket (12x16 in, Pack of 100)",
        "ply": None, "length_mm": 406, "width_mm": 305, "height_mm": None, "flute_type": None,
        "gsm_label": "60 Micron Co-Ex LDPE", "gsm_breakdown": "Tamper-evident flap", "print_spec": "Grey Inside / White Outside",
        "is_printed": False, "is_die_cut": False, "nominal_weight_kg": Decimal("1.600"),
        "annual_qty": 1000, "uom": "Pack", "category_tags": ["plastics", "mailers"],
        "hsn_code": "39232100", "ref_inr": Decimal("320.00"),
    },
    {
        "item_code": "CP-030", "description": "7-Ply Automotive Bumper Export Box (1400x450x350mm)",
        "ply": 7, "length_mm": 1400, "width_mm": 450, "height_mm": 350, "flute_type": "BCE",
        "gsm_label": "230/150/180/150/180/150/230 GSM", "gsm_breakdown": "Triple-wall heavy ECT", "print_spec": "2-Color Handling",
        "is_printed": True, "is_die_cut": False, "nominal_weight_kg": Decimal("3.400"),
        "annual_qty": 600, "uom": "Piece", "category_tags": ["paper_products", "corrugated_7ply"],
        "hsn_code": "48191010", "ref_inr": Decimal("390.00"),
    },
]
