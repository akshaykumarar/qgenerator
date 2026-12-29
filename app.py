"""Autonomous RFx Normalization & Interrogation Engine — Modular Streamlit Entry Point."""
import os
import streamlit as st

from src.analytics.matrix_builder import ComparisonMatrixBuilder
from src.analytics.optimizer import SplitAwardOptimizer
from src.config.settings import get_settings
from src.extractor.multimodal_engine import MultimodalExtractionEngine
from src.generator.packaging_generator import (
    DEFAULT_PACKAGING_SKUS,
    generate_vendor_dataset,
    load_skus_from_rfi_excel,
)
from src.tools.llm_client import UnifiedProcurementLLM
from src.ui import (
    DESIGN_CSS,
    get_header_html,
    render_audit_tab,
    render_commercial_tab,
    render_copilot_tab,
    render_dataset_studio,
    render_kpi_cards,
    render_matrix_tab,
    render_sidebar_config,
    show_how_to_use_modal,
)

EXPECTED_DATASET_FILES = (
    "rfi_baseline_specification.xlsx",
    "vendor1_alpha_pack_custom_excel.xlsx",
    "vendor2_beta_box_clean_table.pdf",
    "vendor3_gamma_packaging_prose.docx",
    "vendor4_delta_angled_ratecard.png",
    "vendor5_epsilon_global_raw_email.txt",
)


def init_dataset_state(dataset_dir: str, usd_rate: float, api_key: str, model: str) -> None:
    """Load existing RFx dataset from disk or generate a fresh baseline once per session.

    Args:
        dataset_dir: Directory storing generated RFI and vendor files.
        usd_rate: Active USD to INR exchange rate.
        api_key: Session-only ephemeral API key (empty string in Local Mode).
        model: Selected model identifier.
    """
    if "vendor_data" in st.session_state and "dataset_generated" in st.session_state:
        return

    all_exist = all(os.path.exists(os.path.join(dataset_dir, f)) for f in EXPECTED_DATASET_FILES)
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

    extractor = MultimodalExtractionEngine(
        api_key=api_key,
        model=model,
        usd_inr_rate=usd_rate,
    )
    st.session_state.vendor_data = extractor.extract_all_vendors(
        dataset_dir=dataset_dir,
        active_skus=st.session_state.active_skus,
        active_vendors=st.session_state.active_vendors,
    )
    st.session_state.dataset_generated = True


def main() -> None:
    """Run the modular Autonomous RFx Normalization & Interrogation Engine."""
    st.set_page_config(
        page_title="Autonomous RFx Normalization & Interrogation Engine",
        page_icon="📦",
        layout="wide",
        initial_sidebar_state="collapsed",
    )
    st.markdown(DESIGN_CSS, unsafe_allow_html=True)

    settings = get_settings()
    config = render_sidebar_config(settings, on_open_guide=show_how_to_use_modal)

    llm_client = UnifiedProcurementLLM(
        provider=config.provider,
        model=config.model,
        api_key=config.api_key,
        base_url=config.base_url,
    )

    init_dataset_state(
        dataset_dir=settings.dataset_dir,
        usd_rate=config.usd_inr_rate,
        api_key=config.api_key,
        model=config.model,
    )

    # Unified top bar container keeping title, status pill, and Help button inside one card
    with st.container(border=True):
        h_col, guide_col = st.columns([4.4, 1.2], vertical_alignment="center")
        with h_col:
            st.markdown(
                get_header_html(f"{config.provider.upper()}: {config.model}", llm_client.is_available),
                unsafe_allow_html=True,
            )
        with guide_col:
            if st.button("? How to Use", key="header_how_to_use", width="stretch"):
                show_how_to_use_modal()

    # Collapsed-by-default Dataset Studio so KPIs + Matrix appear above the fold
    render_dataset_studio(
        dataset_dir=settings.dataset_dir,
        usd_rate=config.usd_inr_rate,
        llm_client=llm_client,
        selected_provider=config.provider,
        selected_model=config.model,
        custom_api_key=config.api_key,
    )

    # Compute analytics
    vendor_responses = st.session_state.vendor_data
    active_skus = st.session_state.get("active_skus", DEFAULT_PACKAGING_SKUS)
    matrix_rows = ComparisonMatrixBuilder.build_matrix(vendor_responses, active_skus)
    deal_totals = ComparisonMatrixBuilder.calculate_deal_totals(
        matrix_rows, vendor_responses, usd_inr_rate=config.usd_inr_rate
    )
    split_summary = SplitAwardOptimizer.optimize_l1_split(matrix_rows, vendor_responses)

    # Slim 4-card KPI strip
    render_kpi_cards(deal_totals, vendor_responses)

    # Modular pill tabs
    tab_matrix, tab_audit, tab_terms, tab_copilot = st.tabs([
        "Comparison Matrix",
        "Audit Proof",
        "Commercial & Footnotes",
        "Copilot & Split",
    ])

    with tab_matrix:
        render_matrix_tab(matrix_rows, vendor_responses, active_skus)

    with tab_audit:
        render_audit_tab(vendor_responses, active_skus, settings.dataset_dir)

    with tab_terms:
        render_commercial_tab(vendor_responses, deal_totals)

    with tab_copilot:
        render_copilot_tab(
            matrix_rows=matrix_rows,
            vendor_responses=vendor_responses,
            split_summary=split_summary,
            llm_client=llm_client,
            selected_provider=config.provider,
            selected_model=config.model,
        )


if __name__ == "__main__":
    main()
