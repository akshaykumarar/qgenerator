"""Pydantic V2 data models for the Realistic B2B RFx & Heterogeneous Vendor Quotation Generator.

Enforces exact Decimal precision internally, strict separation between vendor-facing render
payloads and ground-truth/buyer-note records, and null-never-zero semantics for missing prices.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field, field_validator, model_validator


GenerationMode = Literal["new_rfx_and_quotes", "quotes_for_existing_rfx"]
EdgeCaseProfile = Literal["balanced", "hard_adversarial", "clean_template_mix"]
RouteType = Literal["same_state", "interstate", "international"]
CurrencyCode = Literal["INR", "USD", "EUR"]
ShippingResp = Literal["vendor_delivered", "buyer_ex_works", "fob_port", "cif_port", "shared"]
TaxBasis = Literal["ex_tax", "inclusive"]
VendorArchetype = Literal[
    "systematic_corporate",
    "mid_tier_distributor",
    "old_school_wholesaler",
    "print_shop_ratecard",
    "international_exporter",
]
PacketType = Literal[
    "standard_excel_template",
    "messy_excel_plus_email",
    "clean_pdf_bundle",
    "good_email_inline",
    "bad_email_with_images",
    "rate_card_pdf_or_photo",
    "word_prose_bundle",
    "combo_everything",
]
ImageQuality = Literal["good", "bad", "combo", "random"]
CertStatus = Literal["valid", "expired", "missing_claimed", "not_applicable"]
CanonicalStatus = Literal[
    "stated",
    "derived",
    "assumed",
    "ambiguous",
    "missing",
    "buyer_confirmed",
]
AnchorType = Literal[
    "last_awarded",
    "last_quoted",
    "contract_active",
    "imported_benchmark",
]
QualificationState = Literal["qualified", "disqualified"]


class OrgProfile(BaseModel):
    """Buying organization profile."""

    legal_name: str = Field(default="Sample Company Private Limited", min_length=2)
    base_currency: CurrencyCode = Field(default="INR")
    credit_benchmark_days: int = Field(default=30, ge=0, le=180)
    buyer_email: str = Field(default="sourcing@samplecompany.in")
    contact_person: str = Field(default="Strategic Sourcing Team")


class DeliveryOffice(BaseModel):
    """Receiving plant or regional office determining tax/freight routing."""

    office_code: str = Field(min_length=2)
    office_name: str = Field(min_length=2)
    address_line: str = Field(min_length=2)
    city: str = Field(min_length=2)
    state: str = Field(min_length=2)
    country: str = Field(default="IN", min_length=2)
    postal_code: str = Field(min_length=3)
    gstin: str = Field(default="29AABCS1234F1Z5")


class FxRateRecord(BaseModel):
    """Reference foreign-exchange rate with date and source metadata."""

    from_currency: CurrencyCode
    to_currency: CurrencyCode = "INR"
    rate: Decimal = Field(gt=0)
    rate_date: str
    source: str = "RBI / FBIL Reference Rate"


class TcoSettings(BaseModel):
    """Optional Total Cost of Ownership calculation knobs."""

    cost_of_capital_pct_annual: Decimal = Field(default=Decimal("10.00"), ge=0)
    credit_benchmark_days: int = Field(default=30, ge=0, le=180)
    target_lead_time_days: int = Field(default=7, ge=1, le=180)
    delay_cost_pct_per_day: Decimal = Field(default=Decimal("0.15"), ge=0)


class RfxHeader(BaseModel):
    """Master RFx header and commercial baseline terms."""

    rfx_id: str
    title: str
    category: str
    issue_date: str
    delivery_office: DeliveryOffice
    incoterm_freight_basis: str = "FOR Buyer Plant (Freight Included Preferred)"
    tax_treatment: str = "GST 12% extra as applicable (HSN mandatory)"
    payment_terms: str = "Net 30 days from GRN"
    validity_days: int = Field(default=90, ge=7, le=365)
    contract_duration_months: int = Field(default=12, ge=1, le=60)
    reference_fx_rates: List[FxRateRecord] = Field(default_factory=list)
    tco_settings: TcoSettings = Field(default_factory=TcoSettings)


class RfxLineItem(BaseModel):
    """Single RFx SKU specification line item."""

    line_number: int = Field(ge=1)
    item_code: str = Field(min_length=2)
    description: str = Field(min_length=2)
    ply: Optional[int] = Field(default=None)
    length_mm: Optional[int] = Field(default=None, gt=0)
    width_mm: Optional[int] = Field(default=None, gt=0)
    height_mm: Optional[int] = Field(default=None, gt=0)
    flute_type: Optional[str] = Field(default=None)
    gsm_label: Optional[str] = Field(default=None)
    gsm_breakdown: Optional[str] = Field(default=None)
    print_spec: Optional[str] = Field(default=None)
    is_printed: bool = False
    is_die_cut: bool = False
    nominal_weight_kg: Optional[Decimal] = Field(default=None, gt=0)
    pack_size: Optional[int] = Field(
        default=None,
        gt=0,
        description="Units per pack/bundle when the SKU is packaged or specified as 'Pack of N'.",
    )
    annual_qty: int = Field(gt=0)
    uom: str = "Piece"
    category_tags: List[str] = Field(default_factory=list)
    hsn_code: str = "48191010"
    reference_base_inr_per_piece: Decimal = Field(
        default=Decimal("1.00"),
        gt=0,
        description="Internal generator anchor price (never written to vendor files).",
    )


class HistoricalPriceRecord(BaseModel):
    """FY2025-26 prior-year price benchmark entry."""

    item_code: str
    vendor_code: Optional[str] = None
    anchor_type: AnchorType
    unit_price: Decimal = Field(gt=0)
    currency: CurrencyCode = "INR"
    unit_basis: str = "per_piece"
    price_inr_per_piece: Decimal = Field(gt=0)
    effective_date: str
    period_label: str = "FY2025-26"


class QuestionnaireItem(BaseModel):
    """Standard or parsed RFx compliance/commercial question."""

    question_id: str
    number: int = Field(ge=1)
    question_text: str = Field(min_length=3)
    is_mandatory: bool = True
    proof_required: Optional[str] = None
    expected_answer_type: Literal["yes_no_with_proof", "text", "number_days", "structured"] = "text"


class RfxPackage(BaseModel):
    """Complete canonical RFx specification (built new or parsed from user input)."""

    org_profile: OrgProfile
    header: RfxHeader
    line_items: List[RfxLineItem]
    historical_prices: List[HistoricalPriceRecord] = Field(default_factory=list)
    questionnaire: List[QuestionnaireItem] = Field(default_factory=list)
    source_mode: GenerationMode = "new_rfx_and_quotes"
    parsing_warnings: List[str] = Field(default_factory=list)


class VendorMasterProfile(BaseModel):
    """Org-wide vendor profile (fixed registry or newly synthesized)."""

    vendor_code: str
    name: str
    archetype: VendorArchetype
    origin_city: str
    origin_state: str
    origin_country: str = "IN"
    route_type: RouteType = "interstate"
    contact_name: str
    email: str
    phone: str = "+91-98450-00000"
    gstin: Optional[str] = None
    default_currency: CurrencyCode = "INR"
    shipping_responsibility: ShippingResp = "vendor_delivered"
    includes_shipping_usually: Optional[bool] = True
    typical_lead_time_days: int = Field(default=7, ge=1)
    typical_credit_days: int = Field(default=30, ge=0)
    typical_tax_basis: TaxBasis = "ex_tax"
    requires_tolls_or_duties: bool = False
    typical_toll_duty_pct: Decimal = Field(default=Decimal("0.00"), ge=0)
    typical_toll_duty_fixed_inr: Decimal = Field(default=Decimal("0.00"), ge=0)
    is_fixed_registry: bool = True


class BuyerInternalNote(BaseModel):
    """Informal category-manager note — strictly excluded from vendor-facing files."""

    vendor_code: str
    vendor_name: str
    rough_note: str
    last_updated: str = Field(default_factory=lambda: date.today().isoformat())


class VendorEdgeCaseAssignment(BaseModel):
    """Planned heterogeneous format, cert state, and edge-case behaviors for one vendor."""

    vendor_code: str
    packet_type: PacketType
    image_quality: Optional[Literal["good", "bad", "combo"]] = None
    edge_cases: List[str] = Field(default_factory=list)
    iso_9001_status: CertStatus = "valid"
    ect_test_status: CertStatus = "valid"
    fsc_status: CertStatus = "valid"
    is_clean_template_user: bool = False
    partial_omit_codes: List[str] = Field(default_factory=list)
    has_volume_rebate: bool = False
    rebate_threshold_native: Optional[Decimal] = None
    rebate_pct: Optional[Decimal] = None
    has_qty_breaks: bool = False
    has_stale_fx_date: bool = False
    stale_fx_date: Optional[str] = None
    stale_fx_rate: Optional[Decimal] = None
    has_internal_conflict: bool = False
    has_relative_clauses: bool = False
    has_multi_tag_collision: bool = False
    has_locale_european: bool = False
    has_missing_pack_size: bool = False
    has_outlier_line: Optional[str] = None
    has_substitute_line: Optional[str] = None
    has_spec_deviation_line: Optional[str] = None
    has_duplicate_rows: bool = False
    freight_mode: Literal[
        "included_for",
        "extra_fixed_per_pc",
        "extra_pct",
        "ex_works_unspecified",
        "fob_ocean_flat",
        "cif_port_duty_extra",
    ] = "included_for"
    freight_value: Optional[Decimal] = None
    quoted_validity_raw: Optional[str] = "90 days"
    quoted_lead_time_raw: Optional[str] = None
    quoted_lead_time_days: Optional[int] = None
    quoted_credit_days: Optional[int] = None
    quoted_payment_terms_raw: Optional[str] = None


class QuestionnaireAnswer(BaseModel):
    """Vendor-supplied answer to one RFx questionnaire item."""

    question_id: str
    number: int
    question_text: str
    answer_text: str
    proof_filename: Optional[str] = None
    generated_by: Literal["ai", "deterministic"] = "deterministic"


class VendorRenderPayload(BaseModel):
    """Stripped vendor-facing data passed to document renderers.

    STRUCTURAL ZERO-LEAKAGE BARRIER: Contains NO ground-truth flags, NO expected
    normalized INR prices, NO buyer internal notes, and NO qualification verdicts.
    """

    vendor: VendorMasterProfile
    rfx_header: RfxHeader
    line_items_public: List[Dict[str, Any]]
    historical_public_hint: Dict[str, str] = Field(default_factory=dict)
    questionnaire: List[QuestionnaireItem]
    answers: List[QuestionnaireAnswer]
    packet_spec: VendorEdgeCaseAssignment
    quote_lines: List[Dict[str, Any]]
    quote_date: str
    quote_ref: str
    email_flavor_override: Optional[str] = None


class TcoComponents(BaseModel):
    """Exact Decimal TCO breakdown per piece (INR)."""

    toll_duty_inr_per_piece: Optional[str] = None
    credit_cost_inr_per_piece: Optional[str] = None
    delay_cost_inr_per_piece: Optional[str] = None
    total_tco_inr_per_piece: Optional[str] = None


class GroundTruthLine(BaseModel):
    """Strict ground-truth record for one (vendor, line_item) pair."""

    vendor_code: str
    vendor_name: str
    line_number: int
    item_code: str
    raw_price_str: Optional[str] = None
    raw_currency: Optional[str] = None
    raw_unit_basis: Optional[str] = None
    pack_size: Optional[int] = None
    expected_base_inr_per_piece: Optional[str] = None
    expected_freight_inr_per_piece: Optional[str] = None
    expected_landed_ex_tax_inr: Optional[str] = None
    expected_tco_components: TcoComponents = Field(default_factory=TcoComponents)
    expected_status: CanonicalStatus
    expected_flags: List[str] = Field(default_factory=list)
    notes: str = ""

    @model_validator(mode="after")
    def validate_missing_never_zero(self) -> "GroundTruthLine":
        """Enforce non-negotiable rule: missing prices are strictly None, never 0."""
        if self.expected_status == "missing":
            for fld in (
                self.expected_base_inr_per_piece,
                self.expected_landed_ex_tax_inr,
            ):
                if fld is not None:
                    raise ValueError(
                        f"Missing line {self.vendor_code}/{self.item_code} must have None price, got {fld}"
                    )
        return self


class QualificationResult(BaseModel):
    """Vendor compliance qualification verdict stored strictly in ground_truth/."""

    vendor_code: str
    vendor_name: str
    route_type: RouteType
    qualification_status: QualificationState
    failure_reasons: List[str] = Field(default_factory=list)
    warning_reasons: List[str] = Field(default_factory=list)
    certs_state: Dict[str, CertStatus] = Field(default_factory=dict)


class ScenarioAwardLine(BaseModel):
    """Awarded vendor line inside an optimal scenario."""

    item_code: str
    annual_qty: int
    awarded_vendor_code: Optional[str] = None
    awarded_vendor_name: Optional[str] = None
    unit_tco_inr: Optional[str] = None
    line_total_inr: Optional[str] = None
    status_note: str = ""


class ScenarioSummary(BaseModel):
    """Exact Decimal summary for one award scenario."""

    scenario_name: str
    feasible: bool
    total_annual_inr: Optional[str] = None
    rebate_applied_inr: str = "0.00"
    net_annual_inr: Optional[str] = None
    vendors_used: List[str] = Field(default_factory=list)
    unquoted_lines: List[str] = Field(default_factory=list)
    rationale: str = ""
    allocations: List[ScenarioAwardLine] = Field(default_factory=list)


class OptimalScenarios(BaseModel):
    """All 4 canonical benchmark award scenarios."""

    cheapest_qualified_split: ScenarioSummary
    max_2_qualified_split: ScenarioSummary
    single_qualified: ScenarioSummary
    single_all_vendors_rebate_check: ScenarioSummary


class AdversarialArtifactRecord(BaseModel):
    """Metadata describing one isolated adversarial fixture."""

    fixture_type: Literal["revised_v2", "partial_amendment", "sha256_duplicate", "prompt_injection"]
    filename: str
    target_vendor_code: Optional[str] = None
    sha256_hex: str
    description: str
    changed_item_codes: List[str] = Field(default_factory=list)
    expected_flags: List[str] = Field(default_factory=list)


class GenerationConfig(BaseModel):
    """User-facing dynamic configuration driving the entire generator pipeline."""

    mode: GenerationMode = "new_rfx_and_quotes"
    num_vendors: int = Field(default=5, ge=1, description="Integer >= 1 with no upper limit.")
    use_fixed_vendors: bool = Field(
        default=True,
        description="Reuse hardcoded vendor registry unless user explicitly requests new vendors.",
    )
    category: str = Field(default="Corrugated Packaging", min_length=2)
    sku_count: Optional[int] = Field(
        default=None,
        ge=5,
        le=100,
        description="If omitted, uses natural category default (e.g. 25, 20, 30, 15).",
    )
    org_profile: OrgProfile = Field(default_factory=OrgProfile)
    delivery_office_code: str = Field(default="BLR-HQ")
    custom_delivery_office: Optional[DeliveryOffice] = None
    edge_case_profile: EdgeCaseProfile = "balanced"
    packet_mix_mode: Literal["random", "custom"] = "random"
    selected_packet_types: List[PacketType] = Field(default_factory=list)
    image_quality_mode: ImageQuality = "random"
    include_adversarial: bool = True
    include_ground_truth: bool = True
    feedback_prompt: str = ""
    seed: Optional[int] = None
    existing_rfx_raw: Optional[str] = None
    existing_rfx_filename: Optional[str] = None
    use_ai_enrichment: bool = False

    @field_validator("feedback_prompt")
    @classmethod
    def sanitize_feedback(cls, v: str) -> str:
        """Trim excessive whitespace from feedback text."""
        return (v or "").strip()[:1500]


class GeneratedVendorSummary(BaseModel):
    """UI-safe summary of one generated vendor packet folder."""

    vendor_code: str
    vendor_name: str
    archetype: VendorArchetype
    route_type: RouteType
    origin_label: str
    default_currency: CurrencyCode
    packet_type: PacketType
    image_quality: Optional[str] = None
    folder_name: str
    files: List[str] = Field(default_factory=list)
    edge_cases: List[str] = Field(default_factory=list)
    qualification_status_preview: Optional[QualificationState] = None


class GeneratedPackageResult(BaseModel):
    """Return payload from generate_benchmark_dataset()."""

    output_dir: str
    rfx: RfxPackage
    vendors: List[VendorMasterProfile]
    vendor_summaries: List[GeneratedVendorSummary]
    adversarial_records: List[AdversarialArtifactRecord] = Field(default_factory=list)
    edge_case_coverage: Dict[str, List[str]] = Field(default_factory=dict)
    deferred_edge_cases: List[str] = Field(default_factory=list)
    include_ground_truth: bool = True
    seed_used: int
    archive_path: Optional[str] = None
    zip_rfx_and_vendors_path: Optional[str] = None
    zip_ground_truth_path: Optional[str] = None
    zip_complete_path: Optional[str] = None
