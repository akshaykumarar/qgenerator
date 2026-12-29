"""Design system tokens, compact layout CSS, and header renderer.

Follows the light-canvas design language defined in UI - DESIGN.md:
- White canvas (#FFFFFF) and soft surface (#F7F8FA)
- Primary black-pill CTAs (#1C1C1E)
- Restrained canary yellow (#FFD02F) brand mark and accent chips
- Action blue (#4262FF) links and focus states
- Pastel semantic accents (teal, coral, rose, yellow, lavender)
- Hairline borders (#E0E2E8 / #EEF0F3) with tight, uncluttered spacing
"""
import html

DESIGN_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&family=JetBrains+Mono:wght@400;500;600&display=swap');

:root {
    --primary: #1C1C1E;
    --on-primary: #FFFFFF;
    --brand-yellow: #FFD02F;
    --yellow-light: #FFF4C4;
    --yellow-dark: #746019;
    --brand-blue: #4262FF;
    --blue-pressed: #2A41B6;
    --coral-light: #FFC6C6;
    --coral-dark: #600000;
    --rose-light: #FDE0F0;
    --teal-light: #C3FAF5;
    --moss-dark: #187574;
    --orange-light: #FFE6CD;
    --lavender: #F5F3FF;
    --success: #00B473;
    --canvas: #FFFFFF;
    --surface: #F7F8FA;
    --surface-soft: #FAFBFC;
    --hairline: #E0E2E8;
    --hairline-soft: #EEF0F3;
    --hairline-strong: #C7CAD5;
    --ink: #1C1C1E;
    --ink-deep: #050038;
    --charcoal: #2C2C34;
    --slate: #555A6A;
    --steel: #6B6F7E;
    --stone: #8E91A0;
}

html, body, [class*="css"] {
    font-family: 'Inter', 'Noto Sans', -apple-system, BlinkMacSystemFont, sans-serif;
    color: var(--ink);
}

/* Tighten outer layout to maximize usable workspace */
.block-container {
    padding-top: 1.05rem !important;
    padding-bottom: 1.75rem !important;
    padding-left: 1.5rem !important;
    padding-right: 1.5rem !important;
    max-width: 100% !important;
}

/* Remove extra vertical gaps between Streamlit blocks */
[data-testid="stVerticalBlock"] {
    gap: 0.65rem !important;
}

/* Clean top chrome */
header[data-testid="stHeader"] {
    background: rgba(255, 255, 255, 0.92);
    backdrop-filter: blur(8px);
    height: 2.5rem;
}

.stDeployButton,
[data-testid="stToolbarActions"],
[data-testid="manage-app-button"],
#MainMenu {
    display: none !important;
    visibility: hidden !important;
}

/* Compact Sidebar */
section[data-testid="stSidebar"] {
    background-color: var(--surface) !important;
    border-right: 1px solid var(--hairline) !important;
}

section[data-testid="stSidebar"] .block-container {
    padding-top: 1rem !important;
    padding-left: 1rem !important;
    padding-right: 1rem !important;
}

/* Compact Brand Header */
.app-topbar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 1rem;
    padding: 0.7rem 1rem;
    background: var(--canvas);
    border: 1px solid var(--hairline);
    border-radius: 14px;
    min-height: 58px;
}

.brand-group {
    display: flex;
    align-items: center;
    gap: 0.75rem;
    min-width: 0;
}

.brand-mark {
    width: 36px;
    height: 36px;
    border-radius: 10px;
    background: var(--brand-yellow);
    color: var(--primary);
    font-weight: 600;
    font-size: 0.85rem;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    letter-spacing: -0.03em;
    flex-shrink: 0;
}

.brand-title {
    font-size: 1.08rem;
    font-weight: 600;
    color: var(--ink-deep);
    letter-spacing: -0.02em;
    line-height: 1.2;
    margin: 0;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}

.brand-subtitle {
    font-size: 0.76rem;
    color: var(--steel);
    margin: 0.1rem 0 0 0;
    line-height: 1.25;
}

.topbar-meta {
    display: flex;
    align-items: center;
    gap: 0.5rem;
    flex-shrink: 0;
}

/* Status Pill */
.status-pill {
    display: inline-flex;
    align-items: center;
    gap: 0.4rem;
    padding: 0.3rem 0.75rem;
    border-radius: 9999px;
    font-size: 0.75rem;
    font-weight: 600;
    border: 1px solid var(--hairline);
    white-space: nowrap;
}

.status-pill.active {
    background: var(--teal-light);
    color: var(--moss-dark);
    border-color: #96E9E1;
}

.status-pill.local {
    background: var(--yellow-light);
    color: var(--yellow-dark);
    border-color: #F2DE85;
}

.status-dot {
    width: 7px;
    height: 7px;
    border-radius: 50%;
    flex-shrink: 0;
}

.status-pill.active .status-dot { background: var(--success); }
.status-pill.local .status-dot { background: #C29600; }

/* Slim KPI Strip */
.kpi-card {
    background: var(--canvas);
    border: 1px solid var(--hairline);
    border-radius: 12px;
    padding: 0.7rem 0.9rem;
    display: flex;
    flex-direction: column;
    gap: 0.15rem;
    height: 100%;
    min-height: 82px;
    justify-content: space-between;
}

.kpi-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.5rem;
}

.kpi-label {
    font-size: 0.68rem;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    color: var(--steel);
}

.kpi-chip {
    font-size: 0.66rem;
    font-weight: 600;
    padding: 0.12rem 0.5rem;
    border-radius: 9999px;
    white-space: nowrap;
}

.kpi-chip.yellow { background: var(--yellow-light); color: var(--yellow-dark); }
.kpi-chip.teal { background: var(--teal-light); color: var(--moss-dark); }
.kpi-chip.lavender { background: var(--lavender); color: var(--brand-blue); }
.kpi-chip.coral { background: var(--coral-light); color: var(--coral-dark); }

.kpi-value {
    font-size: 1.32rem;
    font-weight: 600;
    color: var(--ink-deep);
    letter-spacing: -0.025em;
    line-height: 1.2;
}

.kpi-value.accent { color: var(--moss-dark); }

.kpi-sub {
    font-size: 0.73rem;
    color: var(--slate);
    line-height: 1.25;
}

/* Artifact Cards (Compact) */
.artifact-card {
    background: var(--surface-soft);
    border: 1px solid var(--hairline-soft);
    border-radius: 10px;
    padding: 0.6rem 0.75rem;
    margin-bottom: 0.35rem;
    min-height: 76px;
}

.artifact-top {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.35rem;
    margin-bottom: 0.2rem;
}

.artifact-title {
    font-size: 0.8rem;
    font-weight: 600;
    color: var(--ink);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}

.artifact-tag {
    font-size: 0.64rem;
    font-weight: 600;
    padding: 0.1rem 0.45rem;
    border-radius: 9999px;
    flex-shrink: 0;
}

.artifact-tag.excel { background: #E3F6EE; color: #0B6B46; }
.artifact-tag.pdf   { background: var(--coral-light); color: var(--coral-dark); }
.artifact-tag.word  { background: var(--lavender); color: var(--brand-blue); }
.artifact-tag.image { background: var(--rose-light); color: #7C1E59; }
.artifact-tag.email { background: var(--orange-light); color: #7D3E00; }

.artifact-meta {
    font-size: 0.7rem;
    color: var(--steel);
    line-height: 1.3;
}

/* Proof Header & Cards */
.proof-banner {
    background: var(--surface);
    border: 1px solid var(--hairline);
    border-radius: 12px;
    padding: 0.7rem 0.95rem;
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 0.5rem;
}

.proof-sku {
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.74rem;
    font-weight: 600;
    padding: 0.15rem 0.55rem;
    border-radius: 9999px;
    background: var(--yellow-light);
    color: var(--yellow-dark);
}

.proof-card {
    background: var(--canvas);
    border: 1px solid var(--hairline);
    border-radius: 12px;
    padding: 0.75rem 0.85rem;
    height: 100%;
    margin-bottom: 0.5rem;
}

.proof-card.oos {
    background: #FFF7F7;
    border-color: #F4C7C7;
}

.proof-head {
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    gap: 0.45rem;
    margin-bottom: 0.4rem;
}

.proof-vendor {
    font-size: 0.83rem;
    font-weight: 600;
    color: var(--ink-deep);
    line-height: 1.25;
}

.proof-rate {
    font-size: 1.05rem;
    font-weight: 600;
    color: var(--ink);
    letter-spacing: -0.02em;
}

.proof-meta {
    font-size: 0.72rem;
    color: var(--steel);
    margin: 0.15rem 0 0.35rem 0;
}

.proof-snippet {
    font-family: 'JetBrains Mono', ui-monospace, monospace;
    font-size: 0.71rem;
    line-height: 1.4;
    background: var(--surface);
    border: 1px solid var(--hairline-soft);
    border-radius: 8px;
    padding: 0.45rem 0.6rem;
    color: var(--charcoal);
    overflow-wrap: anywhere;
    margin-bottom: 0.35rem;
}

.proof-note {
    font-size: 0.71rem;
    color: var(--moss-dark);
    line-height: 1.3;
}

/* Footnote Callout */
.footnote-callout {
    background: var(--yellow-light);
    border: 1px solid #F0DC7B;
    border-radius: 12px;
    padding: 0.65rem 0.9rem;
    color: var(--yellow-dark);
    font-size: 0.82rem;
    line-height: 1.4;
}

/* How-to-Use Modal Cards */
.guide-grid {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 0.7rem;
    margin: 0.5rem 0 0.75rem 0;
}

@media (max-width: 640px) {
    .guide-grid { grid-template-columns: 1fr; }
}

.guide-step {
    border-radius: 16px;
    padding: 0.85rem 0.95rem;
    border: 1px solid transparent;
}

.guide-step.yellow   { background: var(--yellow-light); border-color: #F2DF86; }
.guide-step.teal     { background: var(--teal-light); border-color: #96E9E1; }
.guide-step.lavender { background: var(--lavender); border-color: #DCD6FE; }
.guide-step.coral    { background: #FFE8E8; border-color: #F7C7C7; }

.guide-step-num {
    display: inline-block;
    font-size: 0.68rem;
    font-weight: 600;
    letter-spacing: 0.04em;
    text-transform: uppercase;
    padding: 0.14rem 0.5rem;
    border-radius: 9999px;
    background: rgba(255, 255, 255, 0.72);
    color: var(--ink);
    margin-bottom: 0.35rem;
}

.guide-step h4 {
    margin: 0 0 0.25rem 0;
    font-size: 0.9rem;
    font-weight: 600;
    color: var(--ink-deep);
}

.guide-step p {
    margin: 0;
    font-size: 0.78rem;
    line-height: 1.4;
    color: var(--charcoal);
}

.guide-strip {
    background: var(--surface);
    border: 1px solid var(--hairline-soft);
    border-radius: 12px;
    padding: 0.65rem 0.85rem;
    font-size: 0.77rem;
    color: var(--slate);
    line-height: 1.45;
}

/* Pill Tabs matching UI - DESIGN.md */
.stTabs [data-baseweb="tab-list"] {
    gap: 0.45rem;
    border-bottom: 1px solid var(--hairline-soft);
    padding-bottom: 0.45rem;
    flex-wrap: wrap;
}

.stTabs [data-baseweb="tab"] {
    height: 36px;
    padding: 0 0.95rem;
    border-radius: 9999px !important;
    background: var(--canvas);
    border: 1px solid var(--hairline) !important;
    color: var(--slate);
    font-size: 0.82rem;
    font-weight: 500;
}

.stTabs [data-baseweb="tab"]:hover {
    border-color: var(--hairline-strong) !important;
    color: var(--ink);
}

.stTabs [aria-selected="true"] {
    background: var(--primary) !important;
    color: var(--on-primary) !important;
    border-color: var(--primary) !important;
}

.stTabs [data-baseweb="tab-highlight"] {
    display: none !important;
}

/* Pill Buttons */
.stButton > button,
.stDownloadButton > button {
    border-radius: 9999px !important;
    font-size: 0.8rem !important;
    font-weight: 500 !important;
    padding: 0.38rem 0.9rem !important;
    min-height: 36px !important;
    border: 1px solid var(--hairline-strong) !important;
    background: var(--canvas) !important;
    color: var(--ink) !important;
    transition: background-color 150ms ease, border-color 150ms ease;
}

.stButton > button:hover,
.stDownloadButton > button:hover {
    background: var(--surface) !important;
    border-color: var(--ink) !important;
}

.stButton > button[kind="primary"],
.stDownloadButton > button[kind="primary"] {
    background: var(--primary) !important;
    color: var(--on-primary) !important;
    border-color: var(--primary) !important;
}

.stButton > button[kind="primary"]:hover,
.stDownloadButton > button[kind="primary"]:hover {
    background: var(--charcoal) !important;
    border-color: var(--charcoal) !important;
}

/* Compact Expander */
[data-testid="stExpander"] {
    background: var(--surface-soft);
    border: 1px solid var(--hairline) !important;
    border-radius: 12px !important;
}

[data-testid="stExpander"] summary {
    padding: 0.55rem 0.85rem !important;
    font-size: 0.84rem !important;
    font-weight: 600 !important;
    color: var(--ink) !important;
}

/* Inputs */
div[data-baseweb="input"] > div,
div[data-baseweb="select"] > div {
    border-radius: 8px !important;
    border-color: var(--hairline-strong) !important;
}

div[data-baseweb="input"] > div:focus-within,
div[data-baseweb="select"] > div:focus-within {
    border-color: var(--brand-blue) !important;
    box-shadow: 0 0 0 1px var(--brand-blue) !important;
}

/* Dataframe Container */
[data-testid="stDataFrame"] {
    border: 1px solid var(--hairline);
    border-radius: 10px;
    overflow: hidden;
}

/* Sidebar section headings */
.sidebar-brand {
    display: flex;
    align-items: center;
    gap: 0.55rem;
    padding-bottom: 0.6rem;
    margin-bottom: 0.6rem;
    border-bottom: 1px solid var(--hairline);
}

.sidebar-brand-title {
    font-size: 0.88rem;
    font-weight: 600;
    color: var(--ink-deep);
    line-height: 1.2;
}

.sidebar-brand-sub {
    font-size: 0.7rem;
    color: var(--steel);
}

.sidebar-section-label {
    font-size: 0.68rem;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    color: var(--steel);
    margin: 0.4rem 0 0.25rem 0;
}

.sidebar-note {
    font-size: 0.71rem;
    color: var(--slate);
    background: var(--canvas);
    border: 1px solid var(--hairline-soft);
    border-radius: 8px;
    padding: 0.45rem 0.6rem;
    line-height: 1.35;
}

/* Compact Inline Meta Text */
.scenario-strip {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.65rem;
    background: var(--surface);
    border: 1px solid var(--hairline-soft);
    border-radius: 10px;
    padding: 0.55rem 0.8rem;
    font-size: 0.82rem;
    color: var(--charcoal);
}

.scenario-pill {
    font-size: 0.73rem;
    font-weight: 600;
    padding: 0.14rem 0.55rem;
    border-radius: 9999px;
    background: var(--teal-light);
    color: var(--moss-dark);
}
</style>
"""

# Backward-compatible alias for any existing imports
SLATE_CSS = DESIGN_CSS


def get_header_html(model_name: str, api_active: bool) -> str:
    """Return compact top bar HTML with brand mark and live pipeline status pill.

    Args:
        model_name: Active provider/model display label.
        api_active: True when an LLM backend is ready for live requests.

    Returns:
        Safe, HTML-escaped markup string for the top header bar.
    """
    safe_model = html.escape(model_name)
    status_class = "active" if api_active else "local"
    status_text = "AI Active" if api_active else "Local Mode"

    return f"""
    <div class="app-topbar">
        <div class="brand-group">
            <span class="brand-mark">RFx</span>
            <div style="min-width:0;">
                <h1 class="brand-title">RFx Normalization &amp; Interrogation</h1>
                <p class="brand-subtitle">30-SKU Packaging Portfolio (50–500 Units) &bull; 5 Multimodal Vendor Bids Normalized to INR</p>
            </div>
        </div>
        <div class="topbar-meta">
            <span class="status-pill {status_class}">
                <span class="status-dot"></span>
                <span>{status_text} &middot; {safe_model}</span>
            </span>
        </div>
    </div>
    """
