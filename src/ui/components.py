"""Reusable, compact UI components for the Autonomous RFx Normalization Engine."""
import html
import os
from typing import Any, Dict, List, Optional

import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from src.generator.packaging_generator import (
    DEFAULT_PACKAGING_SKUS,
    create_dataset_zip,
    get_cached_file,
)
from src.models.schemas import SplitAwardSummary, VendorBidResponse


def render_file_badges(dataset_dir: str = "./vendor_dataset") -> None:
    """Render compact 3x2 artifact cards with inline download actions for all 6 files.

    Args:
        dataset_dir: Directory containing generated RFI and vendor files.
    """
    files_meta = [
        {
            "name": "rfi_baseline_specification.xlsx",
            "title": "Master RFI Baseline",
            "tag": "XLSX",
            "type": "excel",
            "desc": "30 SKUs, 50–500 qty, standard UOMs",
            "mime": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        },
        {
            "name": "vendor1_alpha_pack_custom_excel.xlsx",
            "title": "Vendor 1: Alpha Pack",
            "tag": "XLSX",
            "type": "excel",
            "desc": "Custom headers, MOQs & tier dup",
            "mime": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        },
        {
            "name": "vendor2_beta_box_clean_table.pdf",
            "title": "Vendor 2: Beta Box",
            "tag": "PDF",
            "type": "pdf",
            "desc": "Vector table + 5% footnote discount",
            "mime": "application/pdf",
        },
        {
            "name": "vendor3_gamma_packaging_prose.docx",
            "title": "Vendor 3: Gamma Pack",
            "tag": "DOCX",
            "type": "word",
            "desc": "Prose SLA, 3% freight & extra item",
            "mime": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        },
        {
            "name": "vendor4_delta_angled_ratecard.png",
            "title": "Vendor 4: Delta Print",
            "tag": "PNG x2",
            "type": "image",
            "desc": "2-part skewed rate-card photos",
            "mime": "image/png",
        },
        {
            "name": "vendor5_epsilon_global_raw_email.txt",
            "title": "Vendor 5: Epsilon Global",
            "tag": "EMAIL",
            "type": "email",
            "desc": "USD quotes, $350 freight & OOS lines",
            "mime": "text/plain",
        },
    ]

    for row_start in range(0, len(files_meta), 3):
        cols = st.columns(3)
        for offset, meta in enumerate(files_meta[row_start : row_start + 3]):
            idx = row_start + offset
            file_bytes = get_cached_file(meta["name"], target_dir=dataset_dir)
            exists = file_bytes is not None and len(file_bytes) > 0
            size_kb = round(len(file_bytes) / 1024, 1) if exists else 0
            status_text = f"Ready · {size_kb} KB" if exists else "Missing"
            status_color = "#187574" if exists else "#600000"

            with cols[offset]:
                st.markdown(
                    f"""
                    <div class="artifact-card">
                        <div class="artifact-top">
                            <span class="artifact-title">{html.escape(meta['title'])}</span>
                            <span class="artifact-tag {meta['type']}">{meta['tag']}</span>
                        </div>
                        <div class="artifact-meta">
                            {html.escape(meta['desc'])} &middot;
                            <span style="color:{status_color};font-weight:600;">{status_text}</span>
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
                if exists:
                    st.download_button(
                        label=f"Download {meta['tag']}",
                        data=file_bytes,
                        file_name=meta["name"],
                        mime=meta["mime"],
                        key=f"dl_btn_{idx}_{meta['name']}",
                        width="stretch",
                    )


def render_dataset_download_actions(dataset_dir: str = "./vendor_dataset") -> None:
    """Render full 6-file ZIP bundle download action and archive count chip.

    Args:
        dataset_dir: Directory containing generated RFI and vendor files.
    """
    zip_bytes = create_dataset_zip(target_dir=dataset_dir)
    archive_dir = os.path.join(dataset_dir, "archive")
    archive_count = len(os.listdir(archive_dir)) if os.path.exists(archive_dir) else 0

    c1, c2 = st.columns([2.4, 1])
    with c1:
        if zip_bytes:
            st.download_button(
                label="Download Complete 6-File RFx Bundle (.zip)",
                data=zip_bytes,
                file_name="RFx_and_5_Vendor_Dataset.zip",
                mime="application/zip",
                type="primary",
                width="stretch",
                help="Downloads Master RFI + all 5 vendor proposals (including dual photos) in one ZIP.",
            )
    with c2:
        label = (
            f"Auto-archive: {archive_count} saved run(s)"
            if archive_count > 0
            else "Auto-archive active"
        )
        st.markdown(
            f'<div class="sidebar-note" style="text-align:center;margin-top:2px;">{html.escape(label)}</div>',
            unsafe_allow_html=True,
        )


def _format_currency(val: float) -> str:
    """Format INR currency compactly across Cr, Lakhs, or Thousands."""
    if val >= 1e7:
        return f"₹ {val / 1e7:.2f} Cr"
    if val >= 1e5:
        return f"₹ {val / 1e5:.2f} L"
    if val >= 1e3:
        return f"₹ {val / 1e3:.1f} K"
    return f"₹ {val:,.2f}"


def render_kpi_cards(deal_totals: Dict[str, Any], vendor_responses: Dict[str, VendorBidResponse]) -> None:
    """Render the slim 4-card executive KPI strip above the main tabs.

    Args:
        deal_totals: Portfolio aggregate totals calculated by ComparisonMatrixBuilder.
        vendor_responses: Parsed vendor bid responses keyed by vendor ID.
    """
    baseline_val = deal_totals.get("total_baseline_inr", 0.0)
    optimal_val = deal_totals.get("total_optimal_l1_inr", 0.0)
    savings_val = deal_totals.get("total_savings_inr", 0.0)
    savings_pct = deal_totals.get("total_savings_pct", 0.0)
    total_units = deal_totals.get("total_units", 0)
    v2_disc = deal_totals.get("vendor2_discount_inr", 0.0)

    total_vendors = len(vendor_responses) or 5
    full_coverage = sum(
        1 for v in vendor_responses.values() if v.total_items_quoted >= v.total_items_requested
    )
    v5 = vendor_responses.get("vendor_5")
    v5_text = (
        f"V5: {v5.total_items_quoted}/{v5.total_items_requested} lines (USD)"
        if v5
        else "All vendor lines checked"
    )

    col1, col2, col3, col4 = st.columns(4)

    with col1:
        st.markdown(
            f"""
            <div class="kpi-card">
                <div class="kpi-head">
                    <span class="kpi-label">Portfolio Baseline</span>
                    <span class="kpi-chip yellow">30 SKUs</span>
                </div>
                <div class="kpi-value">{_format_currency(baseline_val)}</div>
                <div class="kpi-sub">{total_units:,} total units/kg/m</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with col2:
        st.markdown(
            f"""
            <div class="kpi-card">
                <div class="kpi-head">
                    <span class="kpi-label">Optimal Split-Award</span>
                    <span class="kpi-chip teal">{savings_pct:.1f}% saved</span>
                </div>
                <div class="kpi-value accent">{_format_currency(optimal_val)}</div>
                <div class="kpi-sub">Net savings {_format_currency(savings_val)}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with col3:
        st.markdown(
            f"""
            <div class="kpi-card">
                <div class="kpi-head">
                    <span class="kpi-label">Bid Completeness</span>
                    <span class="kpi-chip lavender">100% check</span>
                </div>
                <div class="kpi-value">{full_coverage} / {total_vendors}</div>
                <div class="kpi-sub">{html.escape(v5_text)}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with col4:
        disc_label = _format_currency(v2_disc) if v2_disc > 0 else "N/A"
        st.markdown(
            f"""
            <div class="kpi-card">
                <div class="kpi-head">
                    <span class="kpi-label">Footnote Discount</span>
                    <span class="kpi-chip coral">V2 Clause</span>
                </div>
                <div class="kpi-value">5% off PO</div>
                <div class="kpi-sub">Saves {disc_label} (&gt;1,500 qty)</div>
            </div>
            """,
            unsafe_allow_html=True,
        )


def render_line_level_proof_drawer(
    selected_sku: str,
    vendor_responses: Dict[str, VendorBidResponse],
    dataset_dir: str = "./vendor_dataset",
    active_skus: Optional[List[Dict[str, Any]]] = None,
) -> None:
    """Render a clean 3-column responsive grid of line-level ground truth proofs.

    Args:
        selected_sku: SKU code selected for audit inspection.
        vendor_responses: Parsed vendor bid responses keyed by vendor ID.
        dataset_dir: Directory containing generated artifacts (used for Vendor 4 images).
        active_skus: Active catalog SKUs; falls back to DEFAULT_PACKAGING_SKUS.
    """
    catalog = active_skus if active_skus else DEFAULT_PACKAGING_SKUS
    sku_info = next((s for s in catalog if s["code"] == selected_sku), None)
    if not sku_info:
        st.warning("Select a valid SKU code to inspect visual proof.")
        return

    st.markdown(
        f"""
        <div class="proof-banner">
            <div style="display:flex;align-items:center;gap:0.55rem;flex-wrap:wrap;">
                <span class="proof-sku">{html.escape(selected_sku)}</span>
                <span style="font-size:0.9rem;font-weight:600;color:#050038;">{html.escape(sku_info['name'])}</span>
            </div>
            <div style="font-size:0.75rem;color:#555A6A;">
                <b>{html.escape(sku_info['category'])}</b> &middot;
                {html.escape(sku_info['uom'])} &middot;
                Baseline <b>₹ {sku_info['base_rate']:.2f}</b> &middot;
                Qty <b>{sku_info['annual_volume']:,}</b>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    items = list(vendor_responses.items())
    for row_start in range(0, len(items), 3):
        cols = st.columns(3)
        for offset, (v_id, v_resp) in enumerate(items[row_start : row_start + 3]):
            item = v_resp.line_items.get(selected_sku)
            with cols[offset]:
                if item and item.is_quoted:
                    conf_pct = int(item.proof.confidence_score * 100)
                    chip_cls = "teal" if conf_pct >= 95 else "yellow"
                    st.markdown(
                        f"""
                        <div class="proof-card">
                            <div class="proof-head">
                                <span class="proof-vendor">{html.escape(v_resp.vendor_name)}</span>
                                <span class="kpi-chip {chip_cls}">{conf_pct}%</span>
                            </div>
                            <div class="proof-rate">
                                ₹ {item.normalized_rate:.2f}
                                <span style="font-size:0.72rem;font-weight:400;color:#6B6F7E;">
                                    ({html.escape(item.raw_currency)} {item.raw_rate:.2f} / {html.escape(item.raw_uom)})
                                </span>
                            </div>
                            <div class="proof-meta">
                                {html.escape(item.proof.source_format)} &middot; {html.escape(item.proof.page_or_row)}
                            </div>
                            <div class="proof-snippet">{html.escape(item.proof.raw_snippet)}</div>
                            <div class="proof-note">{html.escape(item.proof.normalization_notes)}</div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )
                    if v_id == "vendor_4":
                        _render_vendor4_snapshot_expander(dataset_dir)
                else:
                    oos_snippet = (
                        item.proof.raw_snippet
                        if item and item.proof and item.proof.raw_snippet
                        else f"{selected_sku}: OUT OF STOCK / UNABLE TO QUOTE"
                    )
                    st.markdown(
                        f"""
                        <div class="proof-card oos">
                            <div class="proof-head">
                                <span class="proof-vendor" style="color:#600000;">{html.escape(v_resp.vendor_name)}</span>
                                <span class="kpi-chip coral">OOS</span>
                            </div>
                            <div class="proof-meta" style="color:#7A2323;">
                                Marked unquoted / out of stock in source bid.
                            </div>
                            <div class="proof-snippet" style="color:#600000;background:#FFFFFF;border-color:#F4C7C7;">
                                {html.escape(oos_snippet)}
                            </div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )


def _render_vendor4_snapshot_expander(dataset_dir: str) -> None:
    """Render expandable preview for Vendor 4 dual angled rate-card photos."""
    img_p1 = get_cached_file("vendor4_delta_angled_ratecard_p1.png", target_dir=dataset_dir)
    img_p2 = get_cached_file("vendor4_delta_angled_ratecard_p2.png", target_dir=dataset_dir)
    img_main = get_cached_file("vendor4_delta_angled_ratecard.png", target_dir=dataset_dir)
    with st.expander("View 2-Part Rate Card Photos"):
        if img_p1 and img_p2:
            c1, c2 = st.columns(2)
            with c1:
                st.image(img_p1, caption="Part 1", width="stretch")
            with c2:
                st.image(img_p2, caption="Part 2", width="stretch")
        elif img_main:
            st.image(img_main, caption="Vendor 4 Rate Card", width="stretch")


def render_spend_charts(split_summary: SplitAwardSummary) -> None:
    """Render compact light-canvas Plotly charts for split-award spend and line counts.

    Args:
        split_summary: Optimization summary returned by SplitAwardOptimizer.
    """
    palette = ["#1C1C1E", "#4262FF", "#00B473", "#FFD02F", "#FF9999"]
    c1, c2 = st.columns(2)

    with c1:
        labels = list(split_summary.vendor_spend_distribution.keys())
        values = list(split_summary.vendor_spend_distribution.values())
        short_labels = [lbl.split()[0] for lbl in labels]

        fig_spend = px.pie(
            names=short_labels,
            values=values,
            hole=0.52,
            color_discrete_sequence=palette,
        )
        fig_spend.update_traces(
            textinfo="percent",
            textposition="inside",
            textfont_size=11,
            hovertemplate="<b>%{label}</b><br>₹ %{value:,.2f}<br>%{percent}<extra></extra>",
        )
        fig_spend.update_layout(
            title=dict(text="Spend Share by Vendor (₹)", font=dict(size=13, color="#1C1C1E"), x=0.02),
            showlegend=True,
            legend=dict(orientation="h", yanchor="top", y=-0.06, xanchor="center", x=0.5, font=dict(size=11)),
            paper_bgcolor="#FFFFFF",
            plot_bgcolor="#FFFFFF",
            margin=dict(t=38, b=42, l=12, r=12),
            height=295,
        )
        st.plotly_chart(fig_spend, width="stretch")

    with c2:
        line_labels = [lbl.split()[0] for lbl in split_summary.vendor_line_distribution.keys()]
        line_vals = list(split_summary.vendor_line_distribution.values())

        fig_lines = go.Figure(
            data=[
                go.Bar(
                    x=line_labels,
                    y=line_vals,
                    text=line_vals,
                    textposition="outside",
                    cliponaxis=False,
                    marker_color=palette[: len(line_labels)],
                    marker_line_width=0,
                )
            ]
        )
        fig_lines.update_layout(
            title=dict(text="SKUs Awarded (L1 Count)", font=dict(size=13, color="#1C1C1E"), x=0.02),
            xaxis=dict(title="", showgrid=False, automargin=True, tickfont=dict(size=11, color="#555A6A")),
            yaxis=dict(title="", showgrid=True, gridcolor="#EEF0F3", automargin=True, tickfont=dict(size=11, color="#6B6F7E")),
            paper_bgcolor="#FFFFFF",
            plot_bgcolor="#FFFFFF",
            margin=dict(t=38, b=36, l=32, r=16),
            height=295,
        )
        st.plotly_chart(fig_lines, width="stretch")
