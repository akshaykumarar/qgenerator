"""Single hardcoded Fixed Vendor Registry (10 realistic B2B suppliers) + overflow synthesizer.

Per project design:
- Usual generation ALWAYS reuses vendors from FIXED_VENDORS (DEFAULT_VENDOR_COUNT = 5).
- Brand-new vendors are generated ONLY when the user explicitly toggles 'Generate New Vendors'
  or requests more vendors than exist in FIXED_VENDORS.
- Internal buyer feedback notes live strictly in FIXED_BUYER_NOTES and are NEVER passed
  into vendor-facing document renderers.
"""
from __future__ import annotations

import random
import re
from decimal import Decimal
from typing import Dict, List, Tuple

from src.models.rfx_benchmark_schemas import (
    BuyerInternalNote,
    CurrencyCode,
    DeliveryOffice,
    RouteType,
    VendorArchetype,
    VendorMasterProfile,
)

DEFAULT_VENDOR_COUNT: int = 5

# ---------------------------------------------------------------------------
# 10 HARDCODED FIXED VENDORS (Single Source of Truth)
# Mix: same-state (KA), interstate (MH/GJ/TN/TS/HR), international (SG/DE/AE)
# Mix: systematic corporate, distributor, old-school wholesaler, print shop, exporter
# ---------------------------------------------------------------------------
FIXED_VENDORS: List[VendorMasterProfile] = [
    VendorMasterProfile(
        vendor_code="VND-001",
        name="Kaveri Corrugators Pvt Ltd",
        archetype="systematic_corporate",
        origin_city="Bengaluru",
        origin_state="Karnataka",
        origin_country="IN",
        contact_name="Raghavendra Kulkarni",
        email="rfq@kavericorrugators.in",
        phone="+91-80-4112-8801",
        gstin="29AAACK4521H1Z3",
        default_currency="INR",
        shipping_responsibility="vendor_delivered",
        includes_shipping_usually=True,
        typical_lead_time_days=5,
        typical_credit_days=30,
        typical_tax_basis="ex_tax",
        requires_tolls_or_duties=False,
    ),
    VendorMasterProfile(
        vendor_code="VND-002",
        name="Sahyadri Pack Systems LLP",
        archetype="mid_tier_distributor",
        origin_city="Pune",
        origin_state="Maharashtra",
        origin_country="IN",
        contact_name="Sneha Deshmukh",
        email="sales@sahyadripack.in",
        phone="+91-20-6620-4412",
        gstin="27AABFS8832D1Z7",
        default_currency="INR",
        shipping_responsibility="buyer_ex_works",
        includes_shipping_usually=False,
        typical_lead_time_days=10,
        typical_credit_days=30,
        typical_tax_basis="ex_tax",
        requires_tolls_or_duties=True,
        typical_toll_duty_pct=Decimal("0.00"),
        typical_toll_duty_fixed_inr=Decimal("1800.00"),
    ),
    VendorMasterProfile(
        vendor_code="VND-003",
        name="Shree Ganesh Traders & Boxes",
        archetype="old_school_wholesaler",
        origin_city="Bengaluru",
        origin_state="Karnataka",
        origin_country="IN",
        contact_name="Ramesh Agarwal",
        email="ganeshtraders.blr@gmail.com",
        phone="+91-98451-33490",
        gstin="29ABCPG7710M1Z8",
        default_currency="INR",
        shipping_responsibility="buyer_ex_works",
        includes_shipping_usually=None,
        typical_lead_time_days=7,
        typical_credit_days=15,
        typical_tax_basis="ex_tax",
        requires_tolls_or_duties=False,
    ),
    VendorMasterProfile(
        vendor_code="VND-004",
        name="Deccan Print & Carton Works",
        archetype="print_shop_ratecard",
        origin_city="Hyderabad",
        origin_state="Telangana",
        origin_country="IN",
        contact_name="Venkat Reddy",
        email="orders@deccanprintcarton.co.in",
        phone="+91-40-2377-1190",
        gstin="36AAACD9012K1Z1",
        default_currency="INR",
        shipping_responsibility="shared",
        includes_shipping_usually=False,
        typical_lead_time_days=9,
        typical_credit_days=45,
        typical_tax_basis="ex_tax",
        requires_tolls_or_duties=True,
        typical_toll_duty_pct=Decimal("0.50"),
    ),
    VendorMasterProfile(
        vendor_code="VND-005",
        name="Straits Global Packaging Pte Ltd",
        archetype="international_exporter",
        origin_city="Singapore",
        origin_state="Singapore",
        origin_country="SG",
        contact_name="Marcus Tan",
        email="exports@straitsglobalpack.sg",
        phone="+65-6721-9044",
        gstin=None,
        default_currency="USD",
        shipping_responsibility="fob_port",
        includes_shipping_usually=False,
        typical_lead_time_days=28,
        typical_credit_days=0,
        typical_tax_basis="ex_tax",
        requires_tolls_or_duties=True,
        typical_toll_duty_pct=Decimal("7.50"),
    ),
    VendorMasterProfile(
        vendor_code="VND-006",
        name="Hanseatic Fiberpack GmbH",
        archetype="international_exporter",
        origin_city="Hamburg",
        origin_state="Hamburg",
        origin_country="DE",
        contact_name="Lukas Weber",
        email="rfq@hanseatic-fiberpack.de",
        phone="+49-40-3288-710",
        gstin=None,
        default_currency="EUR",
        shipping_responsibility="cif_port",
        includes_shipping_usually=True,
        typical_lead_time_days=35,
        typical_credit_days=45,
        typical_tax_basis="ex_tax",
        requires_tolls_or_duties=True,
        typical_toll_duty_pct=Decimal("8.00"),
    ),
    VendorMasterProfile(
        vendor_code="VND-007",
        name="Gujarat Paperboard Industries Ltd",
        archetype="systematic_corporate",
        origin_city="Ahmedabad",
        origin_state="Gujarat",
        origin_country="IN",
        contact_name="Neha Patel",
        email="tenders@gujaratpaperboard.com",
        phone="+91-79-2658-3300",
        gstin="24AAACG3108L1Z5",
        default_currency="INR",
        shipping_responsibility="vendor_delivered",
        includes_shipping_usually=True,
        typical_lead_time_days=8,
        typical_credit_days=60,
        typical_tax_basis="ex_tax",
        requires_tolls_or_duties=True,
        typical_toll_duty_pct=Decimal("0.40"),
    ),
    VendorMasterProfile(
        vendor_code="VND-008",
        name="Balaji Packing Depot",
        archetype="old_school_wholesaler",
        origin_city="Chennai",
        origin_state="Tamil Nadu",
        origin_country="IN",
        contact_name="Murugan S.",
        email="balajipackdepot@yahoo.in",
        phone="+91-94440-78215",
        gstin="33AHMPB4490Q1Z4",
        default_currency="INR",
        shipping_responsibility="buyer_ex_works",
        includes_shipping_usually=False,
        typical_lead_time_days=6,
        typical_credit_days=7,
        typical_tax_basis="inclusive",
        requires_tolls_or_duties=True,
        typical_toll_duty_fixed_inr=Decimal("1200.00"),
    ),
    VendorMasterProfile(
        vendor_code="VND-009",
        name="Apex Kraft & Flexo Pvt Ltd",
        archetype="mid_tier_distributor",
        origin_city="Gurugram",
        origin_state="Haryana",
        origin_country="IN",
        contact_name="Vikram Malhotra",
        email="bids@apexkraftflexo.in",
        phone="+91-124-482-7700",
        gstin="06AAACA6511R1Z2",
        default_currency="INR",
        shipping_responsibility="vendor_delivered",
        includes_shipping_usually=True,
        typical_lead_time_days=11,
        typical_credit_days=30,
        typical_tax_basis="ex_tax",
        requires_tolls_or_duties=True,
        typical_toll_duty_pct=Decimal("0.60"),
    ),
    VendorMasterProfile(
        vendor_code="VND-010",
        name="Al-Bayan Industrial Pack LLC",
        archetype="international_exporter",
        origin_city="Dubai",
        origin_state="Dubai",
        origin_country="AE",
        contact_name="Tariq Al-Mansoor",
        email="sales@albayanpack.ae",
        phone="+971-4-882-3391",
        gstin=None,
        default_currency="USD",
        shipping_responsibility="fob_port",
        includes_shipping_usually=False,
        typical_lead_time_days=21,
        typical_credit_days=30,
        typical_tax_basis="ex_tax",
        requires_tolls_or_duties=True,
        typical_toll_duty_pct=Decimal("6.50"),
    ),
]

# ---------------------------------------------------------------------------
# SEPARATE ROUGH INTERNAL BUYER NOTES (NEVER passed to vendor documents!)
# ---------------------------------------------------------------------------
FIXED_BUYER_NOTES: Dict[str, str] = {
    "VND-001": "reliable local Bangalore plant, fills org Excel cleanly, delivers FOR Peenya in 5 days, Net 30, rarely negotiates on die-cuts",
    "VND-002": "pune supplier, usually quotes ex-works and pushes freight on us, check interstate tolls/border charges, 10 day turnaround, sometimes puts rebates in email footnotes",
    "VND-003": "old school local wholesaler from SP road / peenya side, sends messy gmail/whatsapp style emails with tilted phone photos of handwritten rate slips, hates filling questionnaires, asks Net 15 or cash, double check units!",
    "VND-004": "hyderabad print shop, sends per-kg rate cards with separate die-cut add-ons, Net 45 good for working capital, sometimes skips nominal weights",
    "VND-005": "always quotes USD FOB Singapore, wants 50% advance or TT on BL, 4 weeks sea freight + customs duty at Chennai/Nhava Sheva, rebate only if annual spend crosses big threshold",
    "VND-006": "german supplier quotes EUR CIF, uses European comma decimals (watch out for 1.234,56!), very strong FSC certs, long lead time 5 wks, Net 45",
    "VND-007": "large ahmedabad mill, Net 60 credit is awesome, usually delivered free for full truck, check ECT cert expiry last quarter",
    "VND-008": "chennai trader, mixes GST-inclusive and extra quotes in same email, refuses responsibility once truck leaves godown, very informal replies",
    "VND-009": "NCR distributor, ok rates on plastics and tapes, sometimes substitutes 5-ply for 3-ply without highlighting clearly, Net 30",
    "VND-010": "dubai trader quoting USD, fast sea transit vs Europe, FOB Jebel Ali, check FX date because last quote had 2-month-old rate",
}

# Combinatorial pools used ONLY when user toggles 'Generate New Vendors' or N > 10
_PREFIXES = [
    "Bharat", "Southern", "Narmada", "Vindhya", "Malabar", "Konkan", "Indus",
    "Surya", "Trident", "Prime", "Atlas", "Meridian", "Crescent", "Evergreen",
    "Sterling", "National", "Vanguard", "Royal", "Pioneer", "Eastern",
]
_CORES = [
    "Corrugators", "Paperboard", "Box Works", "Packtech", "Kraft Mills",
    "Packaging Depot", "Carton Co", "Flexo & Pack", "Fiber Solutions", "Industrial Pack",
]
_SUFFIXES = ["Pvt Ltd", "LLP", "Industries", "Traders", "Ltd", "Co"]
_INTL_LOCATIONS = [
    ("Singapore", "Singapore", "SG", "USD", "fob_port"),
    ("Rotterdam", "South Holland", "NL", "EUR", "cif_port"),
    ("Ho Chi Minh City", "HCMC", "VN", "USD", "fob_port"),
    ("Kuala Lumpur", "Selangor", "MY", "USD", "fob_port"),
    ("Milan", "Lombardy", "IT", "EUR", "cif_port"),
]
_DOMESTIC_LOCATIONS = [
    ("Bengaluru", "Karnataka", "29"),
    ("Mysuru", "Karnataka", "29"),
    ("Hubballi", "Karnataka", "29"),
    ("Pune", "Maharashtra", "27"),
    ("Thane", "Maharashtra", "27"),
    ("Chennai", "Tamil Nadu", "33"),
    ("Coimbatore", "Tamil Nadu", "33"),
    ("Ahmedabad", "Gujarat", "24"),
    ("Surat", "Gujarat", "24"),
    ("Hyderabad", "Telangana", "36"),
    ("Noida", "Uttar Pradesh", "09"),
    ("Gurugram", "Haryana", "06"),
    ("Jaipur", "Rajasthan", "08"),
]
_CONTACTS = [
    "Anil Mehta", "Priya Nair", "Suresh Rao", "Kavita Sharma", "Deepak Joshi",
    "Meera Krishnan", "Arjun Verma", "Rohit Bansal", "Sunita Iyer", "Manoj Gupta",
    "Elena Fischer", "Daniel Lim", "Fatima Al-Zahra", "Thomas Meyer", "Grace Chen",
]


def classify_route(vendor: VendorMasterProfile, office: DeliveryOffice) -> RouteType:
    """Auto-determine same_state, interstate, or international route vs delivery office."""
    if vendor.origin_country.upper() != office.country.upper():
        return "international"
    if vendor.origin_state.strip().lower() == office.state.strip().lower():
        return "same_state"
    return "interstate"


def _slug_email(name: str, country: str, idx: int) -> str:
    slug = re.sub(r"[^a-z0-9]", "", name.lower())[:16] or f"vendor{idx}"
    tld = {"IN": "in", "SG": "sg", "DE": "de", "AE": "ae", "NL": "nl", "VN": "vn", "MY": "my", "IT": "it"}.get(country, "com")
    return f"sales@{slug}.{tld}"


def _make_gstin(state_code: str, idx: int) -> str:
    alpha = chr(65 + (idx % 26)) + chr(65 + ((idx * 3) % 26)) + chr(65 + ((idx * 7) % 26))
    return f"{state_code}AAB{alpha}{1000 + (idx * 37) % 8999}F1Z{(idx % 9) + 1}"


def synthesize_new_vendors(
    count: int,
    office: DeliveryOffice,
    rng: random.Random,
    start_index: int = 1,
    ensure_international: bool = True,
) -> Tuple[List[VendorMasterProfile], Dict[str, str]]:
    """Synthesize unique vendor profiles combinatorially (no upper limit on count)."""
    archetypes: List[VendorArchetype] = [
        "systematic_corporate",
        "mid_tier_distributor",
        "old_school_wholesaler",
        "print_shop_ratecard",
        "international_exporter",
    ]
    used_names: set[str] = set()
    vendors: List[VendorMasterProfile] = []
    notes: Dict[str, str] = {}

    for offset in range(count):
        idx = start_index + offset
        code = f"VND-{idx:03d}"

        make_intl = ensure_international and count >= 4 and (
            offset == count - 1 or (offset > 0 and offset % 5 == 4)
        )
        if make_intl:
            city, state, country, curr, ship = rng.choice(_INTL_LOCATIONS)
            arch: VendorArchetype = "international_exporter"
            gstin = None
            lead = rng.choice([21, 28, 30, 35, 42])
            credit = rng.choice([0, 30, 45])
            tolls = True
            toll_pct = Decimal(str(rng.choice(["6.50", "7.50", "8.00"])))
            toll_fixed = Decimal("0.00")
            inc_ship = ship == "cif_port"
        else:
            same_state_locs = [loc for loc in _DOMESTIC_LOCATIONS if loc[1].lower() == office.state.lower()]
            if offset == 0 and same_state_locs:
                city, state, scode = rng.choice(same_state_locs)
            else:
                city, state, scode = rng.choice(_DOMESTIC_LOCATIONS)
            country = "IN"
            curr = "INR"
            non_intl_arch = [a for a in archetypes if a != "international_exporter"]
            arch = non_intl_arch[offset % len(non_intl_arch)]
            gstin = _make_gstin(scode, idx + rng.randint(1, 50))
            ship = "vendor_delivered" if arch == "systematic_corporate" else rng.choice(
                ["vendor_delivered", "buyer_ex_works", "shared"]
            )
            inc_ship = True if ship == "vendor_delivered" else (None if arch == "old_school_wholesaler" else False)
            lead = rng.choice([5, 7, 10, 12, 14])
            credit = rng.choice([15, 30, 45, 60]) if arch != "old_school_wholesaler" else rng.choice([0, 7, 15, 30])
            tolls = state.lower() != office.state.lower()
            toll_pct = Decimal("0.50") if (tolls and rng.random() < 0.5) else Decimal("0.00")
            toll_fixed = Decimal("1500.00") if (tolls and toll_pct == 0) else Decimal("0.00")

        # Guarantee globally unique name
        attempt = 0
        while True:
            pref = rng.choice(_PREFIXES)
            core = rng.choice(_CORES)
            suf = rng.choice(["Pte Ltd", "GmbH", "LLC", "Global Ltd"]) if make_intl else rng.choice(_SUFFIXES)
            name = f"{pref} {core} {suf}" if attempt == 0 else f"{pref} {core} {idx} {suf}"
            if name not in used_names:
                used_names.add(name)
                break
            attempt += 1

        profile = VendorMasterProfile(
            vendor_code=code,
            name=name,
            archetype=arch,
            origin_city=city,
            origin_state=state,
            origin_country=country,
            contact_name=rng.choice(_CONTACTS),
            email=_slug_email(name, country, idx),
            phone=f"+91-98{rng.randint(100, 999)}-{rng.randint(10000, 99999)}" if country == "IN" else f"+65-6{rng.randint(100,999)}-{rng.randint(1000,9999)}",
            gstin=gstin,
            default_currency=curr,  # type: ignore[arg-type]
            shipping_responsibility=ship,  # type: ignore[arg-type]
            includes_shipping_usually=inc_ship,
            typical_lead_time_days=lead,
            typical_credit_days=credit,
            typical_tax_basis="inclusive" if (arch == "old_school_wholesaler" and rng.random() < 0.35) else "ex_tax",
            requires_tolls_or_duties=tolls,
            typical_toll_duty_pct=toll_pct,
            typical_toll_duty_fixed_inr=toll_fixed,
            is_fixed_registry=False,
        )
        profile.route_type = classify_route(profile, office)
        vendors.append(profile)

        ship_note = "delivers free" if inc_ship else ("freight extra / buyer pickup" if inc_ship is False else "unclear on freight")
        notes[code] = (
            f"{city} {arch.replace('_', ' ')}, usually quotes {curr}, {ship_note}, "
            f"~{lead} day turnaround, Net {credit}"
            + (", check tolls/customs" if tolls else "")
        )

    return vendors, notes


def get_vendors_for_run(
    num_vendors: int,
    office: DeliveryOffice,
    use_fixed_vendors: bool,
    rng: random.Random,
) -> Tuple[List[VendorMasterProfile], List[BuyerInternalNote]]:
    """Return requested number of vendors + strictly separate rough buyer notes.

    - If use_fixed_vendors=True: reuses FIXED_VENDORS first. Only synthesizes overflow
      vendors if num_vendors > len(FIXED_VENDORS).
    - If use_fixed_vendors=False: synthesizes brand-new unique vendors for all slots.
    """
    if num_vendors < 1:
        raise ValueError("num_vendors must be >= 1")

    selected: List[VendorMasterProfile] = []
    raw_notes: Dict[str, str] = {}

    if use_fixed_vendors:
        take_fixed = min(num_vendors, len(FIXED_VENDORS))
        for base_v in FIXED_VENDORS[:take_fixed]:
            v = base_v.model_copy(deep=True)
            v.route_type = classify_route(v, office)
            selected.append(v)
            raw_notes[v.vendor_code] = FIXED_BUYER_NOTES.get(
                v.vendor_code, f"{v.origin_city} vendor, quotes {v.default_currency}, Net {v.typical_credit_days}"
            )
        if num_vendors > len(FIXED_VENDORS):
            overflow_count = num_vendors - len(FIXED_VENDORS)
            extra_v, extra_notes = synthesize_new_vendors(
                count=overflow_count,
                office=office,
                rng=rng,
                start_index=len(FIXED_VENDORS) + 1,
                ensure_international=False,
            )
            selected.extend(extra_v)
            raw_notes.update(extra_notes)
    else:
        selected, raw_notes = synthesize_new_vendors(
            count=num_vendors,
            office=office,
            rng=rng,
            start_index=1,
            ensure_international=(num_vendors >= 4),
        )

    buyer_notes = [
        BuyerInternalNote(
            vendor_code=v.vendor_code,
            vendor_name=v.name,
            rough_note=raw_notes.get(v.vendor_code, ""),
        )
        for v in selected
    ]
    return selected, buyer_notes
