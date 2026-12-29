"""Autonomous RFx Normalization & Interrogation Engine.
B2B SaaS Web Application for Multi-Format Vendor Bid Normalization, AI Data Generation, and Auditability.
"""
import os
import json
import streamlit as st
import pandas as pd

from src.config.settings import get_settings
from src.generator.packaging_generator import (
    DEFAULT_PACKAGING_SKUS,
    generate_vendor_dataset,
    load_skus_from_rfi_excel,
)
from src.extractor.multimodal_engine import MultimodalExtractionEngine
from src.analytics.matrix_builder import ComparisonMatrixBuilder
from src.analytics.optimizer import SplitAwardOptimizer
from src.tools.llm_client import UnifiedProcurementLLM
from src.ui.styles import SLATE_CSS, get_header_html
from src.ui.components import (
    render_file_badges,
    render_dataset_download_actions,
    render_kpi_cards,
    render_line_level_proof_drawer,
    render_spend_charts,
)

# ---------------------------------------------------------------------------
# 1. PAGE CONFIGURATION & THEME
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="Autonomous RFx Normalization & Interrogation Engine",
    page_icon="📦",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(SLATE_CSS, unsafe_allow_html=True)
settings = get_settings()

# ---------------------------------------------------------------------------
# 2. SIDEBAR - MULTI-PROVIDER AI & EPHEMERAL KEY CONFIGURATION
# ---------------------------------------------------------------------------
with st.sidebar:
    st.image(
        "https://images.unsplash.com/photo-1586528116311-ad8dd3c8310d?w=300&auto=format&fit=crop&q=80",
        caption="Strategic Sourcing Portal",
        use_container_width=True,
    )
    st.markdown("### ⚙️ Engine Configuration")

    provider_options = ["openai", "gemini", "openrouter", "ollama"]
    selected_provider = st.selectbox(
        "AI Provider",
        options=provider_options,
        index=provider_options.index(settings.llm_provider) if settings.llm_provider in provider_options else 0,
        help="Select the active LLM backend for AI dataset generation, feedback mutation, and copilot interrogation.",
    )

    configured_models = settings.get_models_for_provider(selected_provider)
    model_mode = st.radio("Model Selection Mode", ["Configured List", "Custom Model String"], horizontal=True)

    if model_mode == "Configured List":
        selected_model = st.selectbox(
            "Active Model",
            options=configured_models,
            index=0,
            help="Configured model list from .env settings",
        )
    else:
        selected_model = st.text_input(
            "Custom Model ID",
            value=settings.ai_model,
            help="Enter any custom model identifier for this provider (e.g. gpt-4.5-preview, qwen2.5:14b)",
        )

    # STRICT SECURITY: API key is NEVER pre-loaded from .env, NEVER saved to disk/cache/URL,
    # and automatically cleared on every browser refresh.
    custom_api_key = ""
    custom_base_url = ""

    if selected_provider == "gemini":
        custom_api_key = st.text_input(
            "Gemini API Key (Session Only)",
            value="",
            type="password",
            placeholder="Paste key (cleared on refresh)",
            help="Used strictly in memory for this session and lost on page refresh.",
        )
    elif selected_provider == "openai":
        custom_api_key = st.text_input(
            "OpenAI API Key (Session Only)",
            value="",
            type="password",
            placeholder="Paste key (cleared on refresh)",
            help="Used strictly in memory for this session and lost on page refresh.",
        )
        custom_base_url = st.text_input("OpenAI Base URL", value=settings.openai_base_url)
    elif selected_provider == "openrouter":
        custom_api_key = st.text_input(
            "OpenRouter API Key (Session Only)",
            value="",
            type="password",
            placeholder="Paste key (cleared on refresh)",
            help="Used strictly in memory for this session and lost on page refresh.",
        )
        custom_base_url = st.text_input("OpenRouter Base URL", value=settings.openrouter_base_url)
    elif selected_provider == "ollama":
        custom_base_url = st.text_input(
            "Ollama Local Endpoint",
            value=settings.ollama_base_url,
            help="Default: http://localhost:11434/v1",
        )
        st.caption("ℹ️ Ensure Ollama is running locally (`ollama serve`). No API key required.")

    if selected_provider != "ollama":
        st.caption("🔒 API key is never saved anywhere (no `.env`, disk, cache, or browser storage) and resets on every refresh.")

    st.markdown("---")
    st.markdown("### 💱 Normalization Parameters")
    usd_rate = st.number_input("USD to INR Rate (INR)", value=settings.usd_inr_rate, min_value=1.0, max_value=200.0, step=0.5)

    st.markdown("---")
    st.caption("Autonomous Strategic Sourcing Engine v2.7.0")

# ---------------------------------------------------------------------------
# 3. INITIALIZE LLM CLIENT (EPHEMERAL KEY ONLY - NO ENV FALLBACK)
# ---------------------------------------------------------------------------
llm_client = UnifiedProcurementLLM(
    provider=selected_provider,
    model=selected_model,
    api_key=custom_api_key,
    base_url=custom_base_url,
    allow_env_fallback=False,
)
is_api_active = llm_client.is_available

# ---------------------------------------------------------------------------
# 4. INITIALIZE STATE & LOAD OR GENERATE DATASET
# ---------------------------------------------------------------------------
dataset_dir = settings.dataset_dir
if "vendor_data" not in st.session_state or "dataset_generated" not in st.session_state:
    expected_files = [
        "rfi_baseline_specification.xlsx",
        "vendor1_alpha_pack_custom_excel.xlsx",
        "vendor2_beta_box_clean_table.pdf",
        "vendor3_gamma_packaging_prose.docx",
        "vendor4_delta_angled_ratecard.png",
        "vendor5_epsilon_global_raw_email.txt",
    ]
    all_exist = all(os.path.exists(os.path.join(dataset_dir, f)) for f in expected_files)
    if not all_exist:
        _, initial_skus, initial_vendors = generate_vendor_dataset(
            target_dir=dataset_dir,
            usd_inr_rate=usd_rate,
        )
        st.session_state.active_skus = initial_skus
        st.session_state.active_vendors = initial_vendors
    else:
        rfi_path = os.path.join(dataset_dir, "rfi_baseline_specification.xlsx")
        st.session_state.active_skus = load_skus_from_rfi_excel(rfi_path)
        st.session_state.active_vendors = {}

    extractor = MultimodalExtractionEngine(api_key=custom_api_key, model=selected_model, usd_inr_rate=usd_rate)
    st.session_state.vendor_data = extractor.extract_all_vendors(
        dataset_dir=dataset_dir,
        active_skus=st.session_state.active_skus,
        active_vendors=st.session_state.active_vendors,
    )
    st.session_state.dataset_generated = True

# ---------------------------------------------------------------------------
# 5. TOP HEADER BANNER
# ---------------------------------------------------------------------------
st.markdown(get_header_html(f"{selected_provider.upper()}: {selected_model}", is_api_active), unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# 6. DATASET GENERATION CONTROL PANEL (AI + DETERMINISTIC)
# ---------------------------------------------------------------------------
with st.expander("📦 6-File RFx Baseline Specification & 5-Vendor Multi-Format Dataset Generator", expanded=True):
    st.markdown(
        "Generate synchronous RFx documents: **Master RFI Baseline Specification** (Excel/Prompt) plus "
        "**5 Multi-Format Vendor Proposals** (Excel, PDF, Word, 2-Part Angled Images, USD Email) with realistic "
        "market noise (MOQs, BOQ variances, freight, duplicate tier row, extra accessory, OOS lines, USD quotes) "
        "for the **30-SKU Packaging Consumables Catalog** (order volumes: 50–500 units, UOMs: Kg, Metre, Piece, Roll, Pack)."
    )

    mode_label = (
        f"🟢 **AI Generation Active** ({selected_provider.upper()} / `{selected_model}`)"
        if is_api_active
        else "⚪ **Deterministic Local Mode** — paste an API key in the sidebar (or select Ollama) to generate/mutate data with AI."
    )
    st.caption(mode_label)

    feedback_prompt = st.text_input(
        "AI Scenario Prompt / Feedback (Optional)",
        placeholder="e.g., 'Increase carton prices by 15%', 'Drop tape rates 10%', or 'Generate eco-friendly cold-chain packaging SKUs'",
        key="feedback_prompt_input",
    )

    col_btn_fresh, col_btn_fb = st.columns(2)
    with col_btn_fresh:
        trigger_fresh = st.button(
            "🚀 Generate Fresh 6-File RFx Dataset (AI if Active)",
            type="primary",
            use_container_width=True,
        )
    with col_btn_fb:
        trigger_feedback = st.button(
            "⚡ Apply Feedback to Existing Data",
            disabled=not bool(feedback_prompt.strip()),
            use_container_width=True,
        )

    if trigger_fresh:
        with st.spinner("Generating master RFI and 5 multi-format vendor proposals..."):
            ai_skus = None
            ai_vendors = None
            ai_msg = ""
            if is_api_active:
                ai_skus, ai_vendors, ai_msg = llm_client.generate_catalog_with_ai(
                    scenario_prompt=feedback_prompt,
                    sku_count=30,
                )

            _, new_skus, new_vendors = generate_vendor_dataset(
                target_dir=dataset_dir,
                usd_inr_rate=usd_rate,
                pre_generated_skus=ai_skus,
                pre_generated_vendors=ai_vendors,
            )
            st.session_state.active_skus = new_skus
            st.session_state.active_vendors = new_vendors

            extractor = MultimodalExtractionEngine(api_key=custom_api_key, model=selected_model, usd_inr_rate=usd_rate)
            st.session_state.vendor_data = extractor.extract_all_vendors(
                dataset_dir=dataset_dir,
                active_skus=new_skus,
                active_vendors=new_vendors,
            )

            if ai_skus:
                st.success(f"✓ AI-generated fresh 6-file dataset: {ai_msg}")
            else:
                if is_api_active and ai_msg:
                    st.warning(ai_msg)
                st.success(
                    f"✓ Generated fresh 6-file RFx dataset: {', '.join(list(new_vendors.values())[:3])}..."
                )

    elif trigger_feedback and feedback_prompt.strip():
        with st.spinner("Applying feedback to existing catalog and regenerating 6-file RFx dataset..."):
            prior_skus = st.session_state.get("active_skus", DEFAULT_PACKAGING_SKUS)
            prior_vendors = st.session_state.get("active_vendors") or None
            ai_skus = None
            ai_msg = ""

            if is_api_active:
                ai_skus, ai_msg = llm_client.apply_feedback_with_ai(prior_skus, feedback_prompt)

            _, new_skus, new_vendors = generate_vendor_dataset(
                target_dir=dataset_dir,
                feedback_prompt=feedback_prompt,
                existing_skus=prior_skus,
                existing_vendors=prior_vendors,
                usd_inr_rate=usd_rate,
                pre_generated_skus=ai_skus,
                pre_generated_vendors=prior_vendors,
            )
            st.session_state.active_skus = new_skus
            st.session_state.active_vendors = new_vendors

            extractor = MultimodalExtractionEngine(api_key=custom_api_key, model=selected_model, usd_inr_rate=usd_rate)
            st.session_state.vendor_data = extractor.extract_all_vendors(
                dataset_dir=dataset_dir,
                active_skus=new_skus,
                active_vendors=new_vendors,
            )

            if ai_skus:
                st.success(f"✓ Applied AI feedback: {ai_msg}")
            else:
                if is_api_active and ai_msg:
                    st.warning(ai_msg)
                st.success(f"✓ Applied deterministic feedback: '{feedback_prompt}'")

    render_file_badges(dataset_dir=dataset_dir)
    st.markdown("<div style='margin-top:1rem;'></div>", unsafe_allow_html=True)
    render_dataset_download_actions(dataset_dir=dataset_dir)

# ---------------------------------------------------------------------------
# 7. ANALYTICS & EXECUTIVE DEAL OVERVIEW
# ---------------------------------------------------------------------------
vendor_responses = st.session_state.vendor_data
active_skus = st.session_state.get("active_skus", DEFAULT_PACKAGING_SKUS)
matrix_rows = ComparisonMatrixBuilder.build_matrix(vendor_responses, active_skus)
deal_totals = ComparisonMatrixBuilder.calculate_deal_totals(matrix_rows, vendor_responses, usd_inr_rate=usd_rate)
split_summary = SplitAwardOptimizer.optimize_l1_split(matrix_rows, vendor_responses)

st.markdown("<div style='margin-top: 1rem;'></div>", unsafe_allow_html=True)
render_kpi_cards(deal_totals, vendor_responses)

# ---------------------------------------------------------------------------
# 8. MAIN INTERACTION TABS
# ---------------------------------------------------------------------------
st.markdown("<div style='margin-top: 1.5rem;'></div>", unsafe_allow_html=True)
tab1, tab2, tab3, tab4 = st.tabs([
    "📊 Normalized Comparison Matrix",
    "🔍 Line-Level Visual Proof & Deal Audit",
    "📑 Commercial Footnotes & Risk Matrix",
    "🤖 Strategic Interrogation Copilot",
])

with tab1:
    st.markdown("### 📊 Multi-Vendor Packaging SKU Normalization Matrix")
    st.caption("All unit rates converted to INR and normalized to standard catalog UOMs. Lowest rate per SKU is marked with 🏆.")

    filter_col1, filter_col2, filter_col3 = st.columns([1.5, 2, 1])
    categories = ["All Categories"] + sorted(list({s["category"] for s in active_skus}))
    with filter_col1:
        selected_cat = st.selectbox("Filter by Category", categories)
    with filter_col2:
        search_query = st.text_input("Search SKU Name or Code", placeholder="e.g. PKG-001 or Corrugated Box")
    with filter_col3:
        st.markdown("<div style='height:28px;'></div>", unsafe_allow_html=True)
        df_matrix = ComparisonMatrixBuilder.to_dataframe(matrix_rows, vendor_responses)
        csv_data = df_matrix.to_csv(index=False).encode("utf-8")
        st.download_button(
            "📥 Export Matrix CSV",
            data=csv_data,
            file_name="normalized_rfx_matrix.csv",
            mime="text/csv",
            use_container_width=True,
        )

    filtered_matrix = matrix_rows
    if selected_cat != "All Categories":
        filtered_matrix = [r for r in filtered_matrix if r.category == selected_cat]
    if search_query:
        q = search_query.lower()
        filtered_matrix = [r for r in filtered_matrix if q in r.sku_code.lower() or q in r.sku_name.lower()]

    df_display = ComparisonMatrixBuilder.to_dataframe(filtered_matrix, vendor_responses)
    st.dataframe(df_display, use_container_width=True, height=450)
    st.info("💡 **Audit Tip**: Open the **'Line-Level Visual Proof & Deal Audit'** tab to inspect verbatim extracts, PDF rows, and 2-part photo rate cards.")

with tab2:
    st.markdown("### 🔍 Line-Level Ground Truth Auditability & Document Inspector")
    st.caption("Audit trail backing every normalized line item. Select any SKU to inspect verbatim extracts, coordinates, and confidence scores.")

    sku_options = [f"{s['code']} - {s['name']}" for s in active_skus]
    selected_sku_str = st.selectbox("Select SKU to Inspect Ground Truth Proof:", sku_options)
    selected_sku_code = selected_sku_str.split(" - ")[0]

    render_line_level_proof_drawer(selected_sku_code, vendor_responses, dataset_dir=dataset_dir, active_skus=active_skus)

with tab3:
    st.markdown("### 📑 Commercial Terms, SLAs & Footnote Intelligence")
    st.caption("Extracted non-rate commercial clauses, extra items, and alternate tier rows that impact total landed cost.")

    v2_resp = vendor_responses.get("vendor_2")
    v2_name = v2_resp.vendor_name if v2_resp else "Vendor 2"
    total_units = deal_totals.get("total_units", 0)
    v2_disc_inr = deal_totals.get("vendor2_discount_inr", 0.0)
    qualifies_text = "QUALIFIES" if total_units > 1500 else "does NOT yet qualify"
    st.markdown(f"""
    <div class="footnote-alert">
        <b>🚨 CRITICAL CLAUSE DETECTED in {v2_name}:</b><br>
        <i>"A 5% Volume Discount is applied to the Total PO Value if total order quantity exceeds 1,500 units/kg/metres across items."</i><br>
        Current portfolio volume is <b>{total_units:,} units/kg/metres</b> ({qualifies_text}), saving <b>INR {v2_disc_inr:,.2f}</b> on {v2_name}'s single-vendor total.
    </div>
    """, unsafe_allow_html=True)

    terms_data = []
    for v_id, v_resp in vendor_responses.items():
        t = v_resp.commercial_terms
        terms_data.append({
            "Vendor": v_resp.vendor_name,
            "Format": v_resp.source_format,
            "Quoted / Req": f"{v_resp.total_items_quoted} / {v_resp.total_items_requested}",
            "Payment Terms": t.payment_terms,
            "Warranty & SLA": t.warranty,
            "Freight Terms": t.freight_terms,
            "Volume Discount Clause": t.volume_discount_clause or "None Specified",
            "Effective Discount %": f"{t.discount_percentage:.1f}%",
            "Extra / Tier Notes": "; ".join(v_resp.extra_items) if v_resp.extra_items else "None",
        })

    st.dataframe(pd.DataFrame(terms_data), use_container_width=True)

with tab4:
    st.markdown("### 🤖 Strategic Split-Award Interrogation Copilot")
    st.caption("Simulate split-award scenarios, ask natural language negotiation questions, and optimize deal spend allocation.")

    render_spend_charts(split_summary)

    st.markdown("#### 🎯 Split-Award Optimization Scenario Solver")
    strategy = st.radio(
        "Allocation Strategy",
        ["Pure L1 Optimization (Lowest Unit Rate per SKU)", "2-Vendor Risk-Mitigated Split (Vendor 1 & Vendor 3)"],
        horizontal=True,
    )

    if "2-Vendor" in strategy:
        current_summary = SplitAwardOptimizer.optimize_2vendor_split(matrix_rows, vendor_responses, "vendor_1", "vendor_3")
    else:
        current_summary = split_summary

    st.markdown(
        f"**Scenario Result**: Total Deal Cost: **INR {current_summary.total_deal_value_optimized:,.2f}** | "
        f"Savings vs Baseline: **INR {current_summary.total_savings_amount:,.2f} ({current_summary.total_savings_pct:.1f}%)**"
    )

    st.markdown("---")
    st.markdown("#### 💬 Natural Language Deal Interrogation")

    chip_cols = st.columns(3)
    with chip_cols[0]:
        if st.button("💡 Optimal split-award recommendation?"):
            st.session_state.copilot_query = "What is the optimal split-award allocation to minimize total cost across all 30 SKUs?"
    with chip_cols[1]:
        if st.button("🔍 Impact of Vendor 2's 5% volume discount?"):
            st.session_state.copilot_query = "If Vendor 2 gives a 5% volume discount for total quantity > 1500 units, how does it compare to Vendor 1?"
    with chip_cols[2]:
        if st.button("⚠️ Vendor 5 missing items & currency risk?"):
            st.session_state.copilot_query = "Analyze Vendor 5's USD currency quote and unquoted missing lines."

    user_query = st.text_input(
        "Ask Copilot a negotiation or award question:",
        value=st.session_state.get("copilot_query", ""),
        placeholder="e.g. 'Which vendor offers the best rates on Cartons vs Films?'",
    )

    if st.button("Submit Query", type="primary"):
        if user_query:
            context_snippet = json.dumps([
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
            ], indent=2)

            with st.spinner(f"Interrogating RFx matrix via {selected_provider.upper()} ({selected_model})..."):
                resp = llm_client.interrogate_procurement_matrix(user_query, context_snippet)
                st.markdown(resp.answer_markdown)

                if resp.suggested_followups:
                    st.markdown("**Suggested Follow-up Questions:**")
                    for f_up in resp.suggested_followups:
                        st.markdown(f"- *{f_up}*")
