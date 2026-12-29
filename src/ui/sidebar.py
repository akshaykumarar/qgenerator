"""Compact sidebar configuration module returning a validated Pydantic config."""
from typing import Callable, Optional
from pydantic import BaseModel, Field
import streamlit as st

from src.config.settings import AppSettings


class SidebarConfig(BaseModel):
    """Runtime configuration captured from the compact Streamlit sidebar."""

    provider: str = Field(description="Selected LLM provider identifier")
    model: str = Field(description="Selected or custom model identifier")
    api_key: str = Field(default="", description="Session-only ephemeral API key (never persisted)")
    base_url: str = Field(default="", description="Optional endpoint override for selected provider")
    usd_inr_rate: float = Field(default=84.0, ge=1.0, le=200.0, description="USD to INR FX conversion rate")


def render_sidebar_config(
    settings: AppSettings,
    on_open_guide: Optional[Callable[[], None]] = None,
) -> SidebarConfig:
    """Render the compact, uncluttered engine configuration sidebar.

    Args:
        settings: Application defaults and model catalog settings.
        on_open_guide: Optional callback to open the How-to-Use modal dialog.

    Returns:
        Validated SidebarConfig instance with ephemeral runtime settings.
    """
    with st.sidebar:
        st.markdown(
            """
            <div class="sidebar-brand">
                <span class="brand-mark" style="width:30px;height:30px;font-size:0.75rem;border-radius:8px;">RFx</span>
                <div>
                    <div class="sidebar-brand-title">Sourcing Workspace</div>
                    <div class="sidebar-brand-sub">Engine v2.9 &middot; Compact UI</div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        if on_open_guide is not None:
            if st.button("? How to Use", key="sidebar_how_to_use", width="stretch"):
                on_open_guide()

        st.markdown('<div class="sidebar-section-label">AI Backend</div>', unsafe_allow_html=True)
        provider_options = ["openai", "gemini", "openrouter", "ollama"]
        default_idx = provider_options.index(settings.llm_provider) if settings.llm_provider in provider_options else 0

        selected_provider = st.selectbox(
            "Provider",
            options=provider_options,
            index=default_idx,
            help="Select LLM backend for AI dataset generation, feedback mutation, and copilot queries.",
        )

        configured_models = settings.get_models_for_provider(selected_provider)
        model_mode = st.radio(
            "Model input",
            ["Catalog", "Custom ID"],
            horizontal=True,
            label_visibility="collapsed",
        )

        if model_mode == "Catalog":
            selected_model = st.selectbox(
                "Model",
                options=configured_models,
                index=0,
                help="Built-in model catalog for the selected provider.",
            )
        else:
            selected_model = st.text_input(
                "Custom Model ID",
                value=settings.ai_model,
                help="Enter any model ID (e.g. gpt-6.2-sol, qwen2.5:14b).",
            )

        # Ephemeral session-only key: no .env file exists and no env vars are read.
        custom_api_key = ""
        custom_base_url = ""

        if selected_provider == "gemini":
            custom_api_key = st.text_input(
                "Gemini API Key",
                value="",
                type="password",
                placeholder="Session only (clears on refresh)",
            )
        elif selected_provider == "openai":
            custom_api_key = st.text_input(
                "OpenAI API Key",
                value="",
                type="password",
                placeholder="Session only (clears on refresh)",
            )
            with st.expander("Endpoint override", expanded=False):
                custom_base_url = st.text_input("OpenAI Base URL", value=settings.openai_base_url)
        elif selected_provider == "openrouter":
            custom_api_key = st.text_input(
                "OpenRouter API Key",
                value="",
                type="password",
                placeholder="Session only (clears on refresh)",
            )
            with st.expander("Endpoint override", expanded=False):
                custom_base_url = st.text_input("OpenRouter Base URL", value=settings.openrouter_base_url)
        elif selected_provider == "ollama":
            custom_base_url = st.text_input(
                "Ollama Endpoint",
                value=settings.ollama_base_url,
                help="Default: http://localhost:11434/v1",
            )
            st.markdown(
                '<div class="sidebar-note">Local Ollama mode needs no API key. Run <code>ollama serve</code> first.</div>',
                unsafe_allow_html=True,
            )

        if selected_provider != "ollama":
            st.markdown(
                '<div class="sidebar-note">🔒 Ephemeral key only — never saved to disk, env vars, or browser storage.</div>',
                unsafe_allow_html=True,
            )

        st.markdown('<div class="sidebar-section-label">Normalization</div>', unsafe_allow_html=True)
        usd_rate = st.number_input(
            "USD → INR Rate",
            value=settings.usd_inr_rate,
            min_value=1.0,
            max_value=200.0,
            step=0.5,
        )

    return SidebarConfig(
        provider=selected_provider,
        model=selected_model,
        api_key=custom_api_key,
        base_url=custom_base_url,
        usd_inr_rate=float(usd_rate),
    )
