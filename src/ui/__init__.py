"""Modular UI exports for the Autonomous RFx Normalization Engine."""
from src.ui.styles import DESIGN_CSS, SLATE_CSS, get_header_html
from src.ui.sidebar import SidebarConfig, render_sidebar_config
from src.ui.how_to_use import show_how_to_use_modal
from src.ui.dataset_panel import render_dataset_studio
from src.ui.components import (
    render_file_badges,
    render_dataset_download_actions,
    render_kpi_cards,
    render_line_level_proof_drawer,
    render_spend_charts,
)
from src.ui.views import (
    render_matrix_tab,
    render_audit_tab,
    render_commercial_tab,
    render_copilot_tab,
)

__all__ = [
    "DESIGN_CSS",
    "SLATE_CSS",
    "SidebarConfig",
    "get_header_html",
    "render_sidebar_config",
    "show_how_to_use_modal",
    "render_dataset_studio",
    "render_file_badges",
    "render_dataset_download_actions",
    "render_kpi_cards",
    "render_line_level_proof_drawer",
    "render_spend_charts",
    "render_matrix_tab",
    "render_audit_tab",
    "render_commercial_tab",
    "render_copilot_tab",
]
