"""Collapsible compact Dataset Studio panel for RFx generation, feedback, and downloads."""
import streamlit as st

from src.generator.packaging_generator import (
    DEFAULT_PACKAGING_SKUS,
    generate_vendor_dataset,
)
from src.extractor.multimodal_engine import MultimodalExtractionEngine
from src.tools.llm_client import UnifiedProcurementLLM
from src.ui.components import (
    render_file_badges,
    render_dataset_download_actions,
)


def render_dataset_studio(
    dataset_dir: str,
    usd_rate: float,
    llm_client: UnifiedProcurementLLM,
    selected_provider: str,
    selected_model: str,
    custom_api_key: str,
) -> None:
    """Render the collapsed-by-default Dataset Studio bar to save vertical space.

    Args:
        dataset_dir: Directory storing generated RFI and vendor proposal artifacts.
        usd_rate: Active USD to INR exchange rate for normalization and generation.
        llm_client: Initialized multi-provider LLM client.
        selected_provider: Active provider label.
        selected_model: Active model identifier.
        custom_api_key: Session-only ephemeral API key string.
    """
    is_api_active = llm_client.is_available
    mode_tag = (
        f"AI Active · {selected_provider.upper()} / {selected_model}"
        if is_api_active
        else "Deterministic Local Mode"
    )

    with st.expander(f"📦 Dataset Studio — Generate, Mutate & Download 6-File RFx Bundle  ({mode_tag})", expanded=False):
        prompt_col, fresh_col, fb_col = st.columns([3.2, 1.35, 1.25])

        with prompt_col:
            feedback_prompt = st.text_input(
                "Scenario or Feedback Prompt",
                placeholder="e.g., 'Increase carton prices 15%' or 'Generate eco cold-chain SKUs'",
                key="feedback_prompt_input",
                label_visibility="collapsed",
            )
        with fresh_col:
            trigger_fresh = st.button(
                "Generate Fresh",
                type="primary",
                width="stretch",
                help="Creates a new Master RFI + 5 multi-format vendor quotes (uses AI if key is active).",
            )
        with fb_col:
            trigger_feedback = st.button(
                "Apply Feedback",
                disabled=not bool(feedback_prompt.strip()),
                width="stretch",
                help="Mutates current SKUs based on your prompt and regenerates all 6 files.",
            )

        if trigger_fresh:
            _handle_fresh_generation(
                dataset_dir=dataset_dir,
                usd_rate=usd_rate,
                llm_client=llm_client,
                feedback_prompt=feedback_prompt,
                selected_model=selected_model,
                custom_api_key=custom_api_key,
            )
        elif trigger_feedback and feedback_prompt.strip():
            _handle_feedback_mutation(
                dataset_dir=dataset_dir,
                usd_rate=usd_rate,
                llm_client=llm_client,
                feedback_prompt=feedback_prompt,
                selected_model=selected_model,
                custom_api_key=custom_api_key,
            )

        render_file_badges(dataset_dir=dataset_dir)
        render_dataset_download_actions(dataset_dir=dataset_dir)


def _handle_fresh_generation(
    dataset_dir: str,
    usd_rate: float,
    llm_client: UnifiedProcurementLLM,
    feedback_prompt: str,
    selected_model: str,
    custom_api_key: str,
) -> None:
    """Generate a fresh 6-file RFx dataset and refresh extracted session state."""
    with st.spinner("Generating Master RFI and 5 multi-format vendor proposals..."):
        ai_skus = None
        ai_vendors = None
        ai_msg = ""
        if llm_client.is_available:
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

        extractor = MultimodalExtractionEngine(
            api_key=custom_api_key,
            model=selected_model,
            usd_inr_rate=usd_rate,
        )
        st.session_state.vendor_data = extractor.extract_all_vendors(
            dataset_dir=dataset_dir,
            active_skus=new_skus,
            active_vendors=new_vendors,
        )

        if ai_skus:
            st.success(f"AI-generated fresh 6-file dataset: {ai_msg}")
        else:
            if llm_client.is_available and ai_msg:
                st.warning(ai_msg)
            st.success(f"Generated fresh 6-file RFx dataset ({len(new_vendors)} vendors).")


def _handle_feedback_mutation(
    dataset_dir: str,
    usd_rate: float,
    llm_client: UnifiedProcurementLLM,
    feedback_prompt: str,
    selected_model: str,
    custom_api_key: str,
) -> None:
    """Apply natural-language feedback to existing SKUs and re-extract proposals."""
    with st.spinner("Applying feedback and regenerating 6-file RFx dataset..."):
        prior_skus = st.session_state.get("active_skus", DEFAULT_PACKAGING_SKUS)
        prior_vendors = st.session_state.get("active_vendors") or None
        ai_skus = None
        ai_msg = ""

        if llm_client.is_available:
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

        extractor = MultimodalExtractionEngine(
            api_key=custom_api_key,
            model=selected_model,
            usd_inr_rate=usd_rate,
        )
        st.session_state.vendor_data = extractor.extract_all_vendors(
            dataset_dir=dataset_dir,
            active_skus=new_skus,
            active_vendors=new_vendors,
        )

        if ai_skus:
            st.success(f"Applied AI feedback: {ai_msg}")
        else:
            if llm_client.is_available and ai_msg:
                st.warning(ai_msg)
            st.success(f"Applied deterministic feedback: '{feedback_prompt}'")
