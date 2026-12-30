"""RFx Quote Dataset Studio — Clean 4-Step Streamlit Application + Mounted Agent API.

Exposes:
- `/`                   -> 4-step Streamlit Studio UI
- `/api/health`         -> Liveness probe
- `/api/v1/...`         -> Agent-ready REST API (isolated runs, zero-leakage barrier)
- `/api/docs`           -> Interactive Swagger UI (proxy-safe relative `./openapi.json`)
- `/api/openapi.json`   -> OpenAPI 3.1 schema

On Streamlit Community Cloud, direct backend routes are served under `/~/+/api/...`
(bypassing Cloud's outer wrapper shell).
"""
import streamlit as st
from starlette.routing import Mount

from src.api.app import create_api_app
from src.config.settings import get_settings
from src.tools.llm_client import UnifiedProcurementLLM
from src.ui import (
    DESIGN_CSS,
    get_api_docs_button_html,
    get_header_html,
    get_stepper_html,
    render_sidebar_config,
    render_step1_rfx,
    render_step2_vendors,
    render_step3_generate_and_inspect,
    render_step4_download_and_iterate,
    show_how_to_use_modal,
)


def main() -> None:
    """Run the clean 4-step RFx Quote Dataset Studio."""
    st.set_page_config(
        page_title="RFx Quote Dataset Studio",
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

    if "studio_step" not in st.session_state:
        st.session_state.studio_step = 1

    # Unified top header card
    with st.container(border=True):
        h_col, guide_col, api_col = st.columns([4.4, 1.0, 0.34], vertical_alignment="center")
        with h_col:
            st.markdown(
                get_header_html(f"{config.provider.upper()}: {config.model}", llm_client.is_available),
                unsafe_allow_html=True,
            )
        with guide_col:
            if st.button("? How to Use", key="header_how_to_use", width="stretch"):
                show_how_to_use_modal()
        with api_col:
            st.markdown(get_api_docs_button_html(), unsafe_allow_html=True)

    # Clean 4-step progress stepper
    active_step = int(st.session_state.studio_step)
    has_generated = st.session_state.get("generated_result") is not None
    st.markdown(get_stepper_html(active_step, has_generated), unsafe_allow_html=True)

    # Active step quick-jump pills
    j1, j2, j3, j4 = st.columns(4)
    for col, num, title in (
        (j1, 1, "1. RFx Setup"),
        (j2, 2, "2. Vendors & Mix"),
        (j3, 3, "3. Generate & Inspect"),
        (j4, 4, "4. Download & Iterate"),
    ):
        with col:
            btn_type = "primary" if active_step == num else "secondary"
            if st.button(title, key=f"jump_step_{num}", type=btn_type, width="stretch"):
                st.session_state.studio_step = num
                st.rerun()

    st.write("")

    if active_step == 1:
        render_step1_rfx()
    elif active_step == 2:
        render_step2_vendors(llm_client)
    elif active_step == 3:
        render_step3_generate_and_inspect(settings.dataset_dir, llm_client)
    else:
        render_step4_download_and_iterate(settings.dataset_dir, llm_client)


api_app = create_api_app()
app = st.App(main, routes=[Mount("/api", app=api_app)])

if __name__ == "__main__":
    if st.runtime.exists():
        main()
    else:
        app.run()
