"""Modular tab view renderers for the Autonomous RFx Normalization Engine."""
import html
import json
from typing import Any, Dict, List

import pandas as pd
import streamlit as st

from src.analytics.matrix_builder import ComparisonMatrixBuilder
from src.analytics.optimizer import SplitAwardOptimizer
from src.models.schemas import RFxComparisonRow, SplitAwardSummary, VendorBidResponse
from src.tools.llm_client import UnifiedProcurementLLM
from src.ui.components import render_line_level_proof_drawer, render_spend_charts


def render_matrix_tab(
    matrix_rows: List[RFxComparisonRow],
    vendor_responses: Dict[str, VendorBidResponse],
    active_skus: List[Dict[str, Any]],
) -> None:
    """Render the compact normalized multi-vendor comparison matrix view.

    Args:
        matrix_rows: Normalized SKU comparison rows.
        vendor_responses: Parsed vendor bids keyed by vendor ID.
        active_skus: Current SKU catalog definitions.
    """
    categories = ["All Categories"] + sorted({s["category"] for s in active_skus})
    c_cat, c_search, c_count, c_export = st.columns([1.4, 2.2, 1.0, 1.2])

    with c_cat:
        selected_cat = st.selectbox(
            "Category",
            categories,
            label_visibility="collapsed",
        )
    with c_search:
        search_query = st.text_input(
            "Search SKU",
            placeholder="Filter by SKU code or name (e.g. PKG-001, Box)",
            label_visibility="collapsed",
        )

    filtered = matrix_rows
    if selected_cat != "All Categories":
        filtered = [r for r in filtered if r.category == selected_cat]
    if search_query:
        q = search_query.lower()
        filtered = [
            r for r in filtered if q in r.sku_code.lower() or q in r.sku_name.lower()
        ]

    with c_count:
        st.markdown(
            f'<div class="sidebar-note" style="text-align:center;margin-top:2px;">'
            f'<b>{len(filtered)}</b> / {len(matrix_rows)} SKUs</div>',
            unsafe_allow_html=True,
        )
    with c_export:
        df_full = ComparisonMatrixBuilder.to_dataframe(matrix_rows, vendor_responses)
        st.download_button(
            "Export CSV",
            data=df_full.to_csv(index=False).encode("utf-8"),
            file_name="normalized_rfx_matrix.csv",
            mime="text/csv",
            width="stretch",
        )

    df_display = ComparisonMatrixBuilder.to_dataframe(filtered, vendor_responses)
    st.dataframe(df_display, width="stretch", height=470, hide_index=True)


def render_audit_tab(
    vendor_responses: Dict[str, VendorBidResponse],
    active_skus: List[Dict[str, Any]],
    dataset_dir: str,
) -> None:
    """Render the line-level ground truth visual proof audit tab.

    Args:
        vendor_responses: Parsed vendor bids keyed by vendor ID.
        active_skus: Current SKU catalog definitions.
        dataset_dir: Directory storing generated proposal files and images.
    """
    sku_options = [f"{s['code']} — {s['name']}" for s in active_skus]
    c_sel, c_tip = st.columns([2.3, 1.7])
    with c_sel:
        selected_sku_str = st.selectbox(
            "Select SKU",
            sku_options,
            label_visibility="collapsed",
        )
    with c_tip:
        st.markdown(
            '<div class="sidebar-note" style="margin-top:2px;">Verbatim snippets, coordinates &amp; 2-part photo checks per vendor.</div>',
            unsafe_allow_html=True,
        )

    selected_sku_code = selected_sku_str.split(" — ")[0]
    render_line_level_proof_drawer(
        selected_sku_code,
        vendor_responses,
        dataset_dir=dataset_dir,
        active_skus=active_skus,
    )


def render_commercial_tab(
    vendor_responses: Dict[str, VendorBidResponse],
    deal_totals: Dict[str, Any],
) -> None:
    """Render commercial terms, SLAs, freight rules, and buried footnote alerts.

    Args:
        vendor_responses: Parsed vendor bids keyed by vendor ID.
        deal_totals: Portfolio aggregate totals including Vendor 2 volume discount.
    """
    v2_resp = vendor_responses.get("vendor_2")
    v2_name = html.escape(v2_resp.vendor_name if v2_resp else "Vendor 2")
    total_units = deal_totals.get("total_units", 0)
    v2_disc_inr = deal_totals.get("vendor2_discount_inr", 0.0)
    status_word = "QUALIFIES" if total_units > 1500 else "does NOT yet qualify"

    st.markdown(
        f"""
        <div class="footnote-callout">
            <b>Buried Footnote Detected ({v2_name}):</b>
            <i>"5% Volume Discount applied to Total PO Value if total order quantity exceeds 1,500 units/kg/metres."</i>
            &nbsp;&middot;&nbsp; Current volume: <b>{total_units:,}</b> ({status_word}) &rarr; Savings: <b>INR {v2_disc_inr:,.2f}</b>
        </div>
        """,
        unsafe_allow_html=True,
    )

    terms_data = []
    for v_resp in vendor_responses.values():
        t = v_resp.commercial_terms
        terms_data.append(
            {
                "Vendor": v_resp.vendor_name,
                "Format": v_resp.source_format,
                "Quoted": f"{v_resp.total_items_quoted} / {v_resp.total_items_requested}",
                "Payment Terms": t.payment_terms,
                "Warranty & SLA": t.warranty,
                "Freight": t.freight_terms,
                "Volume Discount": t.volume_discount_clause or "None",
                "Disc %": f"{t.discount_percentage:.1f}%",
                "Extra / Tier Notes": "; ".join(v_resp.extra_items) if v_resp.extra_items else "None",
            }
        )

    st.dataframe(pd.DataFrame(terms_data), width="stretch", hide_index=True)


def render_copilot_tab(
    matrix_rows: List[RFxComparisonRow],
    vendor_responses: Dict[str, VendorBidResponse],
    split_summary: SplitAwardSummary,
    llm_client: UnifiedProcurementLLM,
    selected_provider: str,
    selected_model: str,
) -> None:
    """Render split-award scenario solver, spend charts, and AI interrogation copilot.

    Args:
        matrix_rows: Normalized SKU comparison rows.
        vendor_responses: Parsed vendor bids keyed by vendor ID.
        split_summary: Default pure-L1 split-award summary.
        llm_client: Active multi-provider LLM client.
        selected_provider: Active provider name for status display.
        selected_model: Active model ID for status display.
    """
    c_strat, c_summary = st.columns([1.6, 2.0])
    with c_strat:
        strategy = st.radio(
            "Allocation Strategy",
            ["Pure L1 Split (Lowest per SKU)", "2-Vendor Split (V1 & V3)"],
            horizontal=True,
            label_visibility="collapsed",
        )

    if "2-Vendor" in strategy:
        current_summary = SplitAwardOptimizer.optimize_2vendor_split(
            matrix_rows, vendor_responses, "vendor_1", "vendor_3"
        )
    else:
        current_summary = split_summary

    with c_summary:
        st.markdown(
            f"""
            <div class="scenario-strip">
                <span>Deal Cost: <b>INR {current_summary.total_deal_value_optimized:,.2f}</b></span>
                <span class="scenario-pill">Save INR {current_summary.total_savings_amount:,.2f} ({current_summary.total_savings_pct:.1f}%)</span>
            </div>
            """,
            unsafe_allow_html=True,
        )

    render_spend_charts(current_summary)

    # Compact natural-language interrogation strip
    chip_cols = st.columns(3)
    with chip_cols[0]:
        if st.button("Optimal split-award mix?", width="stretch", key="chip_split"):
            st.session_state.copilot_query = (
                "What is the optimal split-award allocation to minimize total cost across all 30 SKUs?"
            )
    with chip_cols[1]:
        if st.button("Vendor 2 5% discount impact?", width="stretch", key="chip_v2"):
            st.session_state.copilot_query = (
                "If Vendor 2 gives a 5% volume discount for total quantity > 1500 units, how does it compare to Vendor 1?"
            )
    with chip_cols[2]:
        if st.button("Vendor 5 OOS & FX risk?", width="stretch", key="chip_v5"):
            st.session_state.copilot_query = (
                "Analyze Vendor 5's USD currency quote and unquoted missing lines."
            )

    q_col, btn_col = st.columns([3.6, 1.2])
    with q_col:
        user_query = st.text_input(
            "Ask Copilot",
            value=st.session_state.get("copilot_query", ""),
            placeholder="Ask about category winners, footnotes, freight, or split savings...",
            label_visibility="collapsed",
        )
    with btn_col:
        submit = st.button("Ask Copilot", type="primary", width="stretch")

    if submit and user_query.strip():
        context_snippet = json.dumps(
            [
                {
                    "sku": r.sku_code,
                    "name": r.sku_name,
                    "category": r.category,
                    "uom": r.uom,
                    "annual_volume": r.annual_volume,
                    "baseline_rate": r.baseline_rate,
                    "best_vendor": r.best_vendor_name,
                    "lowest_rate": r.lowest_rate,
                    "rates": r.vendor_rates,
                }
                for r in matrix_rows
            ],
            indent=2,
        )

        with st.spinner(f"Analyzing via {selected_provider.upper()} ({selected_model})..."):
            resp = llm_client.interrogate_procurement_matrix(user_query, context_snippet)
            st.markdown(resp.answer_markdown)
            if resp.suggested_followups:
                st.caption(
                    "Follow-ups: " + " · ".join(f"*{f}*" for f in resp.suggested_followups)
                )
