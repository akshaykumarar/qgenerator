"""Clean 4-Step Streamlit Workflow for the RFx Quote Dataset Studio.

Step 1: RFx Setup (Generate New RFx or Upload/Paste Existing RFx)
Step 2: Vendors & Output Mix (Vendor count, Fixed 10 vs New, Packet types, Image quality, Edge cases)
Step 3: Generate & Inspect (7-stage live pipeline + email, attachment, image, adversarial & GT previews)
Step 4: Download & Iterate (3 strictly separated ZIP bundles + individual files + feedback loop)
"""
from __future__ import annotations

import hashlib
import html
import json
import os
import random
from typing import Any, Dict, List, Optional

import pandas as pd
import streamlit as st

from src.generator.benchmark_generator import generate_benchmark_dataset
from src.generator.packet_planner import ALL_PACKET_TYPES
from src.generator.presets import (
    ALL_20_EDGE_CASES,
    CATEGORY_DEFAULT_SKU_COUNTS,
    DEFAULT_ORG_PROFILE,
    DELIVERY_OFFICES,
    TRADE_SKU_COUNTS,
    get_default_sku_count,
)
from src.generator.rfx_builder import parse_existing_rfx
from src.generator.vendor_registry import (
    DEFAULT_VENDOR_COUNT,
    FIXED_VENDORS,
    get_vendors_for_run,
)
from src.models.rfx_benchmark_schemas import (
    DeliveryOffice,
    GeneratedPackageResult,
    GenerationConfig,
    OrgProfile,
    PacketType,
    RfxPackage,
)
from src.tools.llm_client import UnifiedProcurementLLM

PACKET_LABELS: Dict[str, str] = {
    "standard_excel_template": "Standard 4-Tab Excel",
    "messy_excel_plus_email": "Messy Excel + Email",
    "clean_pdf_bundle": "Clean PDF + Certs",
    "good_email_inline": "Clean Inline Email",
    "bad_email_with_images": "Old-School Bad Email + Images",
    "rate_card_pdf_or_photo": "Rate Card PDF + Photo",
    "word_prose_bundle": "Word Prose + Addendum",
    "combo_everything": "Combo (Email+XLSX+PDF+DOCX+Img)",
}


def _compute_existing_rfx_sig(
    *,
    raw_name: Optional[str],
    raw_bytes: Optional[bytes],
    raw_text: str,
    category: str,
    office_code: str,
    org_name: str,
    org_currency: str,
    credit_days: int,
) -> str:
    """Compute a deterministic cache key for existing-RFx parsing on Step 1."""
    h = hashlib.sha256()
    for part in (raw_name or "", category, office_code, org_name, org_currency, str(credit_days), raw_text):
        h.update(part.encode("utf-8", errors="replace"))
        h.update(b"\x00")
    if raw_bytes:
        h.update(raw_bytes)
    return h.hexdigest()


def _clear_existing_rfx_state() -> None:
    """Clear all durable existing-RFx session keys and rotate the uploader key."""
    for key in (
        "cfg_existing_rfx_raw",
        "cfg_existing_rfx_bytes",
        "cfg_existing_rfx_name",
        "cfg_existing_rfx_parsed",
        "cfg_existing_rfx_sig",
        "cfg_existing_rfx_text_input",
    ):
        st.session_state.pop(key, None)
    st.session_state.cfg_rfx_upload_nonce = int(st.session_state.get("cfg_rfx_upload_nonce", 0)) + 1


def _has_existing_rfx_input() -> bool:
    """Return True if a parsed RFx, pasted text, or uploaded bytes exist in durable state."""
    return bool(
        st.session_state.get("cfg_existing_rfx_parsed") is not None
        or (st.session_state.get("cfg_existing_rfx_raw") or "").strip()
        or st.session_state.get("cfg_existing_rfx_bytes")
    )


def _read_bytes(path: Optional[str]) -> Optional[bytes]:
    if not path or not os.path.exists(path):
        return None
    with open(path, "rb") as f:
        return f.read()


def _read_json(path: str) -> Any:
    if not os.path.exists(path):
        return None
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def render_step_nav_buttons(current_step: int, total_steps: int = 4) -> None:
    """Clean bottom navigation row to move smoothly between workflow steps."""
    c_prev, c_mid, c_next = st.columns([1.2, 2.6, 1.2])
    with c_prev:
        if current_step > 1:
            if st.button("← Back", key=f"nav_back_{current_step}", width="stretch"):
                st.session_state.studio_step = current_step - 1
                st.rerun()
    with c_mid:
        st.markdown(
            f'<div class="sidebar-note" style="text-align:center;">Step {current_step} of {total_steps}</div>',
            unsafe_allow_html=True,
        )
    with c_next:
        if current_step < total_steps:
            label = "Next: Vendors →" if current_step == 1 else ("Next: Generate →" if current_step == 2 else "Next: Download →")
            if st.button(label, type="primary", key=f"nav_next_{current_step}", width="stretch"):
                st.session_state.studio_step = current_step + 1
                st.rerun()


# ---------------------------------------------------------------------------
# STEP 1 — RFX SETUP (NEW OR EXISTING UPLOAD)
# ---------------------------------------------------------------------------
def render_step1_rfx() -> None:
    """Render Step 1: Choose RFx mode, category, delivery office, natural SKU count, or upload."""
    st.markdown(
        '<div class="step-card">'
        '<div class="step-card-title">Step 1 · RFx Setup</div>'
        '<div class="step-card-desc">Start from a realistic new RFx with natural B2B trade quantities — or optionally upload/paste your own RFx and we will generate vendor quotes &amp; answer its questions.</div>',
        unsafe_allow_html=True,
    )

    mode_choice = st.radio(
        "RFx Source Mode",
        options=["new_rfx_and_quotes", "quotes_for_existing_rfx"],
        format_func=lambda m: "Generate Brand-New RFx" if m == "new_rfx_and_quotes" else "Use My Existing RFx (Optional)",
        horizontal=True,
        index=0 if st.session_state.get("cfg_mode", "new_rfx_and_quotes") == "new_rfx_and_quotes" else 1,
        key="cfg_mode_radio",
    )
    st.session_state.cfg_mode = mode_choice

    c1, c2 = st.columns([1.3, 1.3])
    categories = list(CATEGORY_DEFAULT_SKU_COUNTS.keys())
    with c1:
        category = st.selectbox(
            "Spend Category",
            options=categories,
            index=categories.index(st.session_state.get("cfg_category", categories[0]))
            if st.session_state.get("cfg_category") in categories else 0,
            key="cfg_category",
        )
    with c2:
        office_keys = list(DELIVERY_OFFICES.keys())
        office_code = st.selectbox(
            "Delivery Office / Plant",
            options=office_keys,
            format_func=lambda k: f"{DELIVERY_OFFICES[k].office_name} ({DELIVERY_OFFICES[k].city}, {DELIVERY_OFFICES[k].state})",
            index=office_keys.index(st.session_state.get("cfg_office_code", "BLR-HQ"))
            if st.session_state.get("cfg_office_code") in office_keys else 0,
            key="cfg_office_code",
        )
        office = DELIVERY_OFFICES[office_code]
        st.caption(f"GSTIN: `{office.gstin}` · {office.address_line}, {office.postal_code}")

    if mode_choice == "new_rfx_and_quotes":
        default_count = get_default_sku_count(category)
        c3, c4 = st.columns([1.1, 1.9])
        with c3:
            sku_count = st.selectbox(
                "SKU Count (Natural B2B Trade Counts)",
                options=TRADE_SKU_COUNTS,
                index=TRADE_SKU_COUNTS.index(st.session_state.get("cfg_sku_count", default_count))
                if st.session_state.get("cfg_sku_count") in TRADE_SKU_COUNTS else TRADE_SKU_COUNTS.index(default_count),
                help="Standard B2B portfolio counts (10, 12, 15, 20, 25, 30, 50) — never awkward odd primes.",
                key="cfg_sku_count",
            )
            st.caption(f"Default for {category}: **{default_count} SKUs**")
        with c4:
            feedback = st.text_input(
                "Optional Feedback / Scenario Focus",
                value=st.session_state.get("cfg_feedback", ""),
                placeholder="e.g., 'raise 5-ply carton rates 12%' or 'focus on export boxes, bad photos'",
                key="cfg_feedback",
            )
            _ = feedback
    else:
        upload_nonce = int(st.session_state.get("cfg_rfx_upload_nonce", 0))
        uploaded = st.file_uploader(
            "Upload Existing RFx (JSON, CSV, XLSX, DOCX, PDF, MD, TXT)",
            type=["json", "csv", "xlsx", "docx", "pdf", "md", "txt"],
            key=f"cfg_rfx_upload_{upload_nonce}",
        )
        if uploaded is not None:
            st.session_state.cfg_existing_rfx_bytes = uploaded.getvalue()
            st.session_state.cfg_existing_rfx_name = uploaded.name

        # Durable non-widget key `cfg_existing_rfx_raw` survives navigation across Steps 1–4.
        pasted = st.text_area(
            "Or Paste RFx Table / Markdown / Questions Directly",
            value=st.session_state.get("cfg_existing_rfx_raw", ""),
            height=130,
            placeholder="Item Code | Description | Qty | UOM\nCP-001 | 3-Ply Carton 200x150x100 | 5000 | Piece\n\nQ1: Do you have ISO 9001:2015?",
            key="cfg_existing_rfx_text_input",
        )
        st.session_state.cfg_existing_rfx_raw = pasted

        raw_bytes = st.session_state.get("cfg_existing_rfx_bytes")
        raw_name = st.session_state.get("cfg_existing_rfx_name")
        org_name = st.session_state.get("cfg_org_name", DEFAULT_ORG_PROFILE.legal_name)
        org_currency = st.session_state.get("cfg_org_currency", "INR")
        credit_days = int(st.session_state.get("cfg_credit_days", 30))

        if raw_bytes or pasted.strip():
            sig = _compute_existing_rfx_sig(
                raw_name=raw_name,
                raw_bytes=raw_bytes,
                raw_text=pasted,
                category=category,
                office_code=office_code,
                org_name=org_name,
                org_currency=org_currency,
                credit_days=credit_days,
            )
            cached_parsed: Optional[RfxPackage] = st.session_state.get("cfg_existing_rfx_parsed")
            if st.session_state.get("cfg_existing_rfx_sig") != sig or cached_parsed is None:
                preview_cfg = GenerationConfig(
                    mode="quotes_for_existing_rfx",
                    category=category,
                    delivery_office_code=office_code,
                    org_profile=OrgProfile(
                        legal_name=org_name,
                        base_currency=org_currency,
                        credit_benchmark_days=credit_days,
                    ),
                    existing_rfx_raw=pasted,
                    existing_rfx_filename=raw_name,
                )
                seed_raw = int(st.session_state.get("cfg_seed", 0))
                preview_rng = random.Random(seed_raw if seed_raw > 0 else int(sig[:12], 16))
                cached_parsed = parse_existing_rfx(preview_cfg, raw_bytes=raw_bytes, rng=preview_rng)
                st.session_state.cfg_existing_rfx_parsed = cached_parsed
                st.session_state.cfg_existing_rfx_sig = sig

            s_col, clr_col = st.columns([4.0, 1.0], vertical_alignment="center")
            with s_col:
                src_label = f" from `{raw_name}`" if raw_name else " from pasted text."
                st.success(
                    f"Detected **{len(cached_parsed.line_items)} line item(s)** and "
                    f"**{len(cached_parsed.questionnaire)} question(s)**{src_label}"
                )
            with clr_col:
                if st.button("Clear RFx", key="btn_clear_existing_rfx", width="stretch"):
                    _clear_existing_rfx_state()
                    st.rerun()
            if cached_parsed.parsing_warnings:
                st.caption("Notes: " + " · ".join(cached_parsed.parsing_warnings))
        else:
            st.session_state.cfg_existing_rfx_parsed = None
            st.session_state.cfg_existing_rfx_sig = None

    with st.expander("Organization Profile & Seed (Optional)", expanded=False):
        o1, o2, o3, o4 = st.columns([1.8, 0.9, 0.9, 0.9])
        with o1:
            st.text_input("Legal Name", value=st.session_state.get("cfg_org_name", DEFAULT_ORG_PROFILE.legal_name), key="cfg_org_name")
        with o2:
            st.selectbox("Base Currency", ["INR", "USD", "EUR"], index=0, key="cfg_org_currency")
        with o3:
            st.number_input("Credit Benchmark (Days)", min_value=0, max_value=180, value=30, step=5, key="cfg_credit_days")
        with o4:
            st.number_input("Seed (0 = Random)", min_value=0, max_value=999999, value=int(st.session_state.get("cfg_seed", 0)), step=1, key="cfg_seed")

    st.markdown("</div>", unsafe_allow_html=True)
    render_step_nav_buttons(1)


# ---------------------------------------------------------------------------
# STEP 2 — VENDORS & OUTPUT MIX
# ---------------------------------------------------------------------------
def render_step2_vendors(llm_client: UnifiedProcurementLLM) -> None:
    """Render Step 2: Vendor count, Fixed-10 vs New, Packet types, Image quality & Edge cases."""
    st.markdown(
        '<div class="step-card">'
        '<div class="step-card-title">Step 2 · Vendors &amp; Output Mix</div>'
        '<div class="step-card-desc">Choose how many vendors to generate responses for, reuse the 10 hardcoded vendors (or synthesize brand-new ones), and keep Random Auto-Mix or pick exact messy output formats.</div>',
        unsafe_allow_html=True,
    )

    c1, c2, c3 = st.columns([1.0, 1.4, 1.2])
    with c1:
        num_vendors = st.number_input(
            "Number of Vendors",
            min_value=1,
            value=int(st.session_state.get("cfg_num_vendors", DEFAULT_VENDOR_COUNT)),
            step=1,
            help="No upper limit. Defaults to 5 from the 10 hardcoded vendors.",
            key="cfg_num_vendors",
        )
    with c2:
        vendor_src = st.radio(
            "Vendor Source",
            options=["fixed", "new"],
            format_func=lambda x: f"Fixed Registry ({len(FIXED_VENDORS)} saved)" if x == "fixed" else "Generate Brand-New Vendors",
            horizontal=True,
            index=0 if st.session_state.get("cfg_use_fixed", True) else 1,
            key="cfg_vendor_src_radio",
        )
        st.session_state.cfg_use_fixed = (vendor_src == "fixed")
        if vendor_src == "fixed" and num_vendors > len(FIXED_VENDORS):
            st.caption(f"Reusing all {len(FIXED_VENDORS)} fixed vendors + synthesizing {num_vendors - len(FIXED_VENDORS)} overflow vendor(s).")
    with c3:
        edge_profile = st.selectbox(
            "Edge-Case Profile",
            options=["balanced", "hard_adversarial", "clean_template_mix"],
            format_func=lambda p: {
                "balanced": "Balanced (Recommended)",
                "hard_adversarial": "Hard Adversarial",
                "clean_template_mix": "Clean Template Mix",
            }[p],
            index=["balanced", "hard_adversarial", "clean_template_mix"].index(
                st.session_state.get("cfg_edge_profile", "balanced")
            ),
            key="cfg_edge_profile",
        )
        _ = edge_profile

    # Live preview of selected vendor roster (fixed mode)
    office = DELIVERY_OFFICES.get(st.session_state.get("cfg_office_code", "BLR-HQ"), DELIVERY_OFFICES["BLR-HQ"])
    if st.session_state.cfg_use_fixed:
        preview_vendors, _ = get_vendors_for_run(
            num_vendors=min(int(num_vendors), 12),
            office=office,
            use_fixed_vendors=True,
            rng=random.Random(42),
        )
        cards_html = []
        for v in preview_vendors:
            arch_lbl = v.archetype.replace("_", " ").title()
            cards_html.append(
                f'<div class="vendor-chip-card">'
                f'<div class="vendor-chip-name">{html.escape(v.name)}</div>'
                f'<div class="vendor-chip-meta">'
                f'<span class="badge-pill {v.route_type}">{v.route_type.replace("_", " ")}</span>'
                f'<span>{html.escape(v.origin_city)} &middot; {v.default_currency}</span>'
                f'<span>{html.escape(arch_lbl)}</span>'
                f'</div></div>'
            )
        extra_note = f"<p style='font-size:0.74rem;color:#6B6F7E;margin-top:0.35rem;'>+ {int(num_vendors) - 12} more vendor(s) generated on run.</p>" if int(num_vendors) > 12 else ""
        st.markdown(f'<div class="vendor-grid">{"".join(cards_html)}</div>{extra_note}', unsafe_allow_html=True)

    st.divider()

    # Output Packet Types & Image Quality
    o1, o2 = st.columns([1.4, 1.0])
    with o1:
        mix_mode = st.radio(
            "Vendor Output Packet Types",
            options=["random", "custom"],
            format_func=lambda x: "Random / Auto-Mix (Realistic Heterogeneity)" if x == "random" else "Specify Output Types",
            horizontal=True,
            index=0 if st.session_state.get("cfg_packet_mix_mode", "random") == "random" else 1,
            key="cfg_packet_mix_mode",
        )
        if mix_mode == "random" and not llm_client.is_available:
            st.caption(
                "Without an active AI key, Auto-Mix generates structured Excel, PDF, and inline email packets only "
                "(choose **Specify Output Types** to include images or Word docs)."
            )
        if mix_mode == "custom":
            st.multiselect(
                "Select Output Formats to Distribute Across Vendors",
                options=ALL_PACKET_TYPES,
                default=st.session_state.get("cfg_selected_packets", ["standard_excel_template", "bad_email_with_images", "combo_everything"]),
                format_func=lambda k: PACKET_LABELS.get(k, k),
                key="cfg_selected_packets",
            )
    with o2:
        st.selectbox(
            "Image Quality (for photo/image packets)",
            options=["random", "good", "bad", "combo"],
            format_func=lambda q: {
                "random": "Random (Recommended)",
                "good": "Good (Crisp Flat Scan)",
                "bad": "Bad (Skewed Phone Photo)",
                "combo": "Combo (Clean + Bad Pages)",
            }[q],
            index=["random", "good", "bad", "combo"].index(st.session_state.get("cfg_image_quality", "random")),
            key="cfg_image_quality",
        )

    t1, t2, t3 = st.columns(3)
    with t1:
        st.checkbox("Include Adversarial Suite (v2, Amendment, Dup, Injection)", value=st.session_state.get("cfg_include_adv", True), key="cfg_include_adv")
    with t2:
        st.checkbox("Include Ground Truth (Strictly Separated)", value=st.session_state.get("cfg_include_gt", True), key="cfg_include_gt")
    with t3:
        ai_label = "Use AI for Q&A & Email Tone" + (" (Active)" if llm_client.is_available else " (Add Key in Sidebar)")
        st.checkbox(ai_label, value=llm_client.is_available, disabled=not llm_client.is_available, key="cfg_use_ai")

    st.markdown("</div>", unsafe_allow_html=True)
    render_step_nav_buttons(2)


# ---------------------------------------------------------------------------
# CONFIG BUILDER FROM SESSION STATE
# ---------------------------------------------------------------------------
def _build_config_from_state() -> GenerationConfig:
    seed_raw = int(st.session_state.get("cfg_seed", 0))
    return GenerationConfig(
        mode=st.session_state.get("cfg_mode", "new_rfx_and_quotes"),
        num_vendors=max(1, int(st.session_state.get("cfg_num_vendors", DEFAULT_VENDOR_COUNT))),
        use_fixed_vendors=bool(st.session_state.get("cfg_use_fixed", True)),
        category=st.session_state.get("cfg_category", "Corrugated Packaging"),
        sku_count=int(st.session_state.get("cfg_sku_count", 25)) if st.session_state.get("cfg_mode") == "new_rfx_and_quotes" else None,
        org_profile=OrgProfile(
            legal_name=st.session_state.get("cfg_org_name", DEFAULT_ORG_PROFILE.legal_name),
            base_currency=st.session_state.get("cfg_org_currency", "INR"),
            credit_benchmark_days=int(st.session_state.get("cfg_credit_days", 30)),
        ),
        delivery_office_code=st.session_state.get("cfg_office_code", "BLR-HQ"),
        edge_case_profile=st.session_state.get("cfg_edge_profile", "balanced"),
        packet_mix_mode=st.session_state.get("cfg_packet_mix_mode", "random"),
        selected_packet_types=list(st.session_state.get("cfg_selected_packets", [])),
        image_quality_mode=st.session_state.get("cfg_image_quality", "random"),
        include_adversarial=bool(st.session_state.get("cfg_include_adv", True)),
        include_ground_truth=bool(st.session_state.get("cfg_include_gt", True)),
        feedback_prompt=st.session_state.get("cfg_feedback", ""),
        seed=seed_raw if seed_raw > 0 else None,
        existing_rfx_raw=st.session_state.get("cfg_existing_rfx_raw", "") or None,
        existing_rfx_filename=st.session_state.get("cfg_existing_rfx_name"),
        use_ai_enrichment=bool(st.session_state.get("cfg_use_ai", False)),
    )


def _run_generation(target_dir: str, llm_client: UnifiedProcurementLLM) -> None:
    cfg = _build_config_from_state()
    parsed_rfx: Optional[RfxPackage] = (
        st.session_state.get("cfg_existing_rfx_parsed")
        if cfg.mode == "quotes_for_existing_rfx"
        else None
    )
    with st.status("Generating realistic RFx & heterogeneous vendor packets...", expanded=True) as status:
        def on_progress(label: str, step: int, total: int) -> None:
            status.write(f"• {label}")

        res = generate_benchmark_dataset(
            config=cfg,
            target_dir=target_dir,
            existing_rfx_bytes=st.session_state.get("cfg_existing_rfx_bytes"),
            llm_client=llm_client,
            progress_cb=on_progress,
            parsed_rfx=parsed_rfx,
        )
        status.update(
            label=f"Generated {len(res.vendor_summaries)} vendor packets · Seed {res.seed_used}",
            state="complete",
            expanded=False,
        )
    st.session_state.generated_result = res


# ---------------------------------------------------------------------------
# STEP 3 — GENERATE & INSPECT
# ---------------------------------------------------------------------------
def render_step3_generate_and_inspect(target_dir: str, llm_client: UnifiedProcurementLLM) -> None:
    """Render Step 3: Trigger 7-stage generation and inspect RFx, emails, images, adversarial & GT."""
    cfg = _build_config_from_state()
    missing_existing_rfx = cfg.mode == "quotes_for_existing_rfx" and not _has_existing_rfx_input()
    parsed_preview: Optional[RfxPackage] = st.session_state.get("cfg_existing_rfx_parsed")

    c_sum, c_btn = st.columns([3.2, 1.5], vertical_alignment="center")
    with c_sum:
        if cfg.mode == "quotes_for_existing_rfx":
            if parsed_preview is not None:
                mode_lbl = f"Existing RFx ({len(parsed_preview.line_items)} SKUs, {len(parsed_preview.questionnaire)} Qs)"
            else:
                mode_lbl = "Existing RFx (missing input)"
        else:
            mode_lbl = "New RFx"
        v_src = "Fixed Registry" if cfg.use_fixed_vendors else "Brand-New"
        mix_lbl = "Auto-Mix" if cfg.packet_mix_mode == "random" else f"{len(cfg.selected_packet_types)} Custom Type(s)"
        st.markdown(
            f'<div class="scenario-strip">'
            f'<span><b>{mode_lbl}</b> · {html.escape(cfg.category)}</span>'
            f'<span><b>{cfg.num_vendors}</b> Vendors ({v_src})</span>'
            f'<span>{mix_lbl} · Img: <b>{cfg.image_quality_mode}</b></span>'
            f'<span class="scenario-pill">{cfg.edge_case_profile}</span>'
            f'</div>',
            unsafe_allow_html=True,
        )
    with c_btn:
        if st.button(
            "Generate Dataset Package",
            type="primary",
            width="stretch",
            disabled=missing_existing_rfx,
            key="btn_run_gen",
        ):
            _run_generation(target_dir, llm_client)

    if missing_existing_rfx:
        st.warning(
            "No existing RFx detected. Go back to **Step 1 · RFx Setup** to upload or paste your RFx "
            "(or switch to **Generate Brand-New RFx**)."
        )

    res: Optional[GeneratedPackageResult] = st.session_state.get("generated_result")
    if res is None:
        st.info("Click **Generate Dataset Package** to build your RFx, multi-artifact vendor packets, adversarial fixtures, and separated ground truth.")
        render_step_nav_buttons(3)
        return

    # Slim 4-card KPI Strip
    covered_count = sum(1 for targets in res.edge_case_coverage.values() if targets)
    total_files = sum(len(s.files) for s in res.vendor_summaries)
    k1, k2, k3, k4 = st.columns(4)
    with k1:
        st.markdown(
            f'<div class="kpi-card"><div class="kpi-head"><span class="kpi-label">RFx Line Items</span>'
            f'<span class="kpi-chip yellow">{html.escape(res.rfx.header.rfx_id)}</span></div>'
            f'<div class="kpi-value">{len(res.rfx.line_items)}</div>'
            f'<div class="kpi-sub">{len(res.rfx.historical_prices)} historical anchors · {len(res.rfx.questionnaire)} Qs</div></div>',
            unsafe_allow_html=True,
        )
    with k2:
        st.markdown(
            f'<div class="kpi-card"><div class="kpi-head"><span class="kpi-label">Vendor Packets</span>'
            f'<span class="kpi-chip teal">{total_files} files</span></div>'
            f'<div class="kpi-value">{len(res.vendor_summaries)}</div>'
            f'<div class="kpi-sub">Multi-artifact folders · Seed {res.seed_used}</div></div>',
            unsafe_allow_html=True,
        )
    with k3:
        st.markdown(
            f'<div class="kpi-card"><div class="kpi-head"><span class="kpi-label">Edge Cases</span>'
            f'<span class="kpi-chip lavender">20 catalog</span></div>'
            f'<div class="kpi-value">{covered_count} / 20</div>'
            f'<div class="kpi-sub">{len(res.deferred_edge_cases)} deferred for N/profile</div></div>',
            unsafe_allow_html=True,
        )
    with k4:
        gt_lbl = "Separated" if res.include_ground_truth else "Disabled"
        st.markdown(
            f'<div class="kpi-card"><div class="kpi-head"><span class="kpi-label">Ground Truth</span>'
            f'<span class="kpi-chip coral">{len(res.adversarial_records)} adv</span></div>'
            f'<div class="kpi-value">{gt_lbl}</div>'
            f'<div class="kpi-sub">Zero leakage into vendor files</div></div>',
            unsafe_allow_html=True,
        )

    tab_rfx, tab_vendors, tab_adv, tab_gt = st.tabs([
        "RFx & Template",
        "Vendor Packets & Images",
        "Adversarial Suite",
        "Ground Truth (Separate)",
    ])

    with tab_rfx:
        has_pack_sizes = any(it.pack_size is not None for it in res.rfx.line_items)
        rfx_rows = []
        for it in res.rfx.line_items:
            row_dict = {
                "Line": it.line_number,
                "Code": it.item_code,
                "Description": it.description,
                "Ply": str(it.ply) if it.ply else "-",
                "Flute / GSM": f"{it.flute_type or '-'} / {it.gsm_label or '-'}",
                "Wt (kg)": str(it.nominal_weight_kg) if it.nominal_weight_kg is not None else "NULL (derive)",
                "Qty": f"{it.annual_qty:,}",
                "UOM": it.uom,
            }
            if has_pack_sizes:
                row_dict["Pack"] = str(it.pack_size) if it.pack_size is not None else "-"
            row_dict["Tags"] = ", ".join(it.category_tags)
            rfx_rows.append(row_dict)
        st.dataframe(pd.DataFrame(rfx_rows), width="stretch", hide_index=True, height=340)
        with st.expander(f"Standard Questionnaire ({len(res.rfx.questionnaire)} questions)"):
            st.dataframe(
                pd.DataFrame([
                    {"ID": q.question_id, "Mandatory": "Yes" if q.is_mandatory else "Optional", "Proof": q.proof_required or "-", "Question": q.question_text}
                    for q in res.rfx.questionnaire
                ]),
                width="stretch", hide_index=True,
            )

    with tab_vendors:
        v_map = {f"{s.vendor_code} — {s.vendor_name} ({PACKET_LABELS.get(s.packet_type, s.packet_type)})": s for s in res.vendor_summaries}
        sel_label = st.selectbox("Inspect Vendor Packet", list(v_map.keys()), label_visibility="collapsed")
        sv = v_map[sel_label]
        v_dir = os.path.join(res.output_dir, "vendors", sv.folder_name)

        img_tag = f" · Image: <b>{sv.image_quality}</b>" if sv.image_quality else ""
        q_badge = ""
        if sv.qualification_status_preview:
            cls = "qual" if sv.qualification_status_preview == "qualified" else "dq"
            q_badge = f'<span class="badge-pill {cls}">{sv.qualification_status_preview.upper()}</span>'

        st.markdown(
            f'<div class="proof-banner">'
            f'<div><span class="proof-sku">{html.escape(sv.vendor_code)}</span> '
            f'<b>{html.escape(sv.vendor_name)}</b> {q_badge}</div>'
            f'<div style="font-size:0.75rem;color:#555A6A;">'
            f'{html.escape(sv.origin_label)} · <b>{sv.default_currency}</b> · '
            f'{html.escape(PACKET_LABELS.get(sv.packet_type, sv.packet_type))}{img_tag}'
            f'</div></div>',
            unsafe_allow_html=True,
        )

        st.caption(f"Folder: `vendors/{sv.folder_name}/` — **{len(sv.files)} files**: " + ", ".join(f"`{f}`" for f in sv.files))

        # Show rendered images inline so user can verify good/bad/combo quality immediately
        img_files = [f for f in sv.files if f.lower().endswith((".png", ".jpg", ".jpeg"))]
        if img_files:
            st.markdown("**Rendered Rate-Card / Photo Attachments**")
            icols = st.columns(min(2, len(img_files)))
            for i, imf in enumerate(img_files):
                with icols[i % len(icols)]:
                    img_bytes = _read_bytes(os.path.join(v_dir, imf))
                    if img_bytes:
                        st.image(img_bytes, caption=imf, width="stretch")

        # Show email preview inline
        eml_files = [f for f in sv.files if f.lower().endswith((".eml", ".txt"))]
        if eml_files:
            chosen_txt = st.selectbox("Preview Email / Text File", eml_files, key=f"prev_eml_{sv.vendor_code}")
            raw_b = _read_bytes(os.path.join(v_dir, chosen_txt))
            if raw_b:
                st.markdown(
                    f'<div class="email-preview">{html.escape(raw_b.decode("utf-8", errors="replace"))}</div>',
                    unsafe_allow_html=True,
                )

    with tab_adv:
        if not res.adversarial_records:
            st.info("Adversarial suite was disabled for this run.")
        else:
            st.warning("Isolated under `adversarial/` — excluded from the evaluator-safe baseline vendor ZIP.")
            adv_rows = [
                {
                    "Type": r.fixture_type,
                    "File": r.filename,
                    "Target Vendor": r.target_vendor_code or "Untrusted / External",
                    "SHA-256 (prefix)": r.sha256_hex[:16] + "...",
                    "Changed Lines": ", ".join(r.changed_item_codes) or "-",
                    "Description": r.description,
                }
                for r in res.adversarial_records
            ]
            st.dataframe(pd.DataFrame(adv_rows), width="stretch", hide_index=True)
            inj_path = os.path.join(res.output_dir, "adversarial", "prompt_injection_untrusted.eml")
            inj_b = _read_bytes(inj_path)
            if inj_b:
                with st.expander("Preview Prompt-Injection Fixture (Untrusted Data)"):
                    st.markdown(
                        f'<div class="email-preview">{html.escape(inj_b.decode("utf-8", errors="replace"))}</div>',
                        unsafe_allow_html=True,
                    )

    with tab_gt:
        if not res.include_ground_truth:
            st.info("Ground truth generation was disabled for this run.")
        else:
            st.markdown(
                '<div class="footnote-callout"><b>STRICTLY SEPARATED:</b> Never upload <code>ground_truth/</code> or '
                '<code>vendors_master_and_notes.json</code> into your procurement evaluator. Use the Evaluator-Safe ZIP in Step 4.</div>',
                unsafe_allow_html=True,
            )
            gt_dir = os.path.join(res.output_dir, "ground_truth")
            quals = _read_json(os.path.join(gt_dir, "qualification_truth.json")) or []
            if quals:
                st.markdown("**Qualification Verdicts**")
                st.dataframe(
                    pd.DataFrame([
                        {
                            "Vendor": f"{q['vendor_code']} — {q['vendor_name']}",
                            "Route": q["route_type"],
                            "Status": q["qualification_status"].upper(),
                            "Failures": "; ".join(q["failure_reasons"]) or "-",
                            "Warnings": "; ".join(q["warning_reasons"]) or "-",
                        }
                        for q in quals
                    ]),
                    width="stretch", hide_index=True,
                )
            scenarios = _read_json(os.path.join(gt_dir, "optimal_scenarios.json")) or {}
            if scenarios:
                st.markdown("**Exact-Decimal Optimal Award Scenarios**")
                st.dataframe(
                    pd.DataFrame([
                        {
                            "Scenario": k,
                            "Feasible": "Yes" if v["feasible"] else "No",
                            "Total (INR)": v.get("total_annual_inr") or "N/A",
                            "Rebate (INR)": v.get("rebate_applied_inr", "0.00"),
                            "Net (INR)": v.get("net_annual_inr") or "N/A",
                            "Vendors": ", ".join(v.get("vendors_used", [])) or "-",
                            "Rationale": v.get("rationale", ""),
                        }
                        for k, v in scenarios.items()
                    ]),
                    width="stretch", hide_index=True,
                )
            line_truth = _read_json(os.path.join(gt_dir, "line_truth.json")) or []
            if line_truth:
                with st.expander(f"Sample Ground-Truth Lines ({len(line_truth)} total rows)"):
                    st.dataframe(pd.DataFrame(line_truth[:80]), width="stretch", hide_index=True, height=300)

    render_step_nav_buttons(3)


# ---------------------------------------------------------------------------
# STEP 4 — DOWNLOAD & ITERATE
# ---------------------------------------------------------------------------
def render_step4_download_and_iterate(target_dir: str, llm_client: UnifiedProcurementLLM) -> None:
    """Render Step 4: 3 strictly separated ZIP bundles, individual file downloads & feedback loop."""
    res: Optional[GeneratedPackageResult] = st.session_state.get("generated_result")
    if res is None:
        st.info("No dataset generated yet. Complete Step 3 first.")
        render_step_nav_buttons(4)
        return

    st.markdown(
        '<div class="step-card">'
        '<div class="step-card-title">Step 4 · Download &amp; Iterate</div>'
        '<div class="step-card-desc">Downloads are strictly split into 3 ZIP bundles so you never accidentally leak ground truth or internal buyer notes into your procurement evaluator.</div>',
        unsafe_allow_html=True,
    )

    c1, c2, c3 = st.columns(3)
    with c1:
        st.markdown(
            '<div class="dl-card safe"><h4>1. Evaluator-Safe Bundle</h4>'
            '<p><code>rfx/</code> + <code>vendors/vendor_*/</code> only. Zero ground truth, zero buyer notes, zero adversarial traps.</p></div>',
            unsafe_allow_html=True,
        )
        b1 = _read_bytes(res.zip_rfx_and_vendors_path)
        if b1:
            st.download_button(
                "Download RFx + Vendors (.zip)",
                data=b1,
                file_name="RFx_and_Vendor_Packets.zip",
                mime="application/zip",
                type="primary",
                width="stretch",
            )
    with c2:
        st.markdown(
            '<div class="dl-card gt"><h4>2. Ground Truth &amp; Notes</h4>'
            '<p><code>ground_truth/</code> + <code>vendors_master_and_notes.json</code> strictly for automated scoring &amp; audit.</p></div>',
            unsafe_allow_html=True,
        )
        b2 = _read_bytes(res.zip_ground_truth_path)
        if b2:
            st.download_button(
                "Download Ground Truth (.zip)",
                data=b2,
                file_name="Ground_Truth_and_Notes.zip",
                mime="application/zip",
                width="stretch",
            )
    with c3:
        st.markdown(
            '<div class="dl-card all"><h4>3. Complete Bundle</h4>'
            '<p>Everything combined: <code>rfx/</code>, <code>vendors/</code>, <code>adversarial/</code>, and <code>ground_truth/</code>.</p></div>',
            unsafe_allow_html=True,
        )
        b3 = _read_bytes(res.zip_complete_path)
        if b3:
            st.download_button(
                "Download Complete (.zip)",
                data=b3,
                file_name="Complete_Benchmark_Bundle.zip",
                mime="application/zip",
                width="stretch",
            )

    # Individual file downloader
    with st.expander("Download Any Individual File", expanded=False):
        rel_files: List[str] = []
        for root, _, files in os.walk(res.output_dir):
            if "archive" in root.split(os.sep):
                continue
            for fn in sorted(files):
                if fn.endswith(".zip"):
                    continue
                rel_files.append(os.path.relpath(os.path.join(root, fn), res.output_dir))
        if rel_files:
            pick = st.selectbox("Select File", sorted(rel_files), key="dl_single_pick")
            fb = _read_bytes(os.path.join(res.output_dir, pick))
            if fb:
                st.download_button(
                    f"Download {os.path.basename(pick)}",
                    data=fb,
                    file_name=os.path.basename(pick),
                    width="stretch",
                    key="dl_single_btn",
                )

    st.divider()
    st.markdown("**Iterate with Feedback (Auto-Archives Prior Run)**")
    fc1, fc2 = st.columns([3.3, 1.3])
    with fc1:
        new_fb = st.text_input(
            "Feedback Prompt",
            value=st.session_state.get("cfg_feedback", ""),
            placeholder="e.g., 'raise paper products 12%, bad photos only' or '15% discount for plastics'",
            label_visibility="collapsed",
            key="iter_feedback_input",
        )
    with fc2:
        if st.button("Regenerate with Feedback", type="primary", width="stretch", key="btn_iter_regen"):
            st.session_state.cfg_feedback = new_fb
            _run_generation(target_dir, llm_client)
            st.session_state.studio_step = 3
            st.rerun()

    arch_dir = os.path.join(target_dir, "archive")
    arch_count = len(os.listdir(arch_dir)) if os.path.exists(arch_dir) else 0
    if arch_count > 0:
        st.caption(f"Auto-archive active: **{arch_count}** previous run(s) preserved under `vendor_dataset/archive/`.")

    st.markdown("</div>", unsafe_allow_html=True)
    render_step_nav_buttons(4)
