"""Design system tokens, responsive layout CSS, and header renderer.

Follows the light-canvas design language defined in UI - DESIGN.md:
- White canvas (#FFFFFF) and soft surface (#F7F8FA)
- Primary black-pill CTAs (#1C1C1E)
- Restrained canary yellow (#FFD02F) brand mark and accent chips
- Action blue (#4262FF) links and focus states
- Pastel semantic accents (teal, coral, rose, yellow, lavender)
- Hairline borders (#E0E2E8 / #EEF0F3) with responsive, non-overlapping layout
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

*, *::before, *::after {
    box-sizing: border-box;
}

html, body, [class*="css"] {
    font-family: 'Inter', 'Noto Sans', -apple-system, BlinkMacSystemFont, sans-serif;
    color: var(--ink);
}

/* Clear Streamlit's fixed top header cleanly without overlapping content */
header[data-testid="stHeader"] {
    background: rgba(255, 255, 255, 0.94);
    backdrop-filter: blur(8px);
    height: 2.75rem;
}

.stAppViewContainer .main .block-container,
.block-container {
    padding-top: 3.75rem !important;
    padding-bottom: 2rem !important;
    padding-left: clamp(0.75rem, 2vw, 1.5rem) !important;
    padding-right: clamp(0.75rem, 2vw, 1.5rem) !important;
    max-width: 100% !important;
    overflow-x: hidden;
}

/* Prevent horizontal overflow inside Streamlit column items */
[data-testid="stHorizontalBlock"] {
    gap: 0.65rem !important;
    align-items: stretch;
}

[data-testid="column"],
[data-testid="stColumn"] {
    min-width: 0 !important;
}

[data-testid="stElementContainer"] {
    min-width: 0 !important;
    max-width: 100% !important;
}

/* Hide deploy chrome only */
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
    padding-top: 1.25rem !important;
    padding-left: 1rem !important;
    padding-right: 1rem !important;
}

/* Brand Top Header Bar (lives cleanly inside bordered Streamlit container) */
.app-topbar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 0.5rem 0.9rem;
    padding: 0.1rem 0.1rem;
    background: transparent;
    border: none;
    width: 100%;
}

.brand-group {
    display: flex;
    align-items: center;
    gap: 0.65rem;
    min-width: 0;
    flex: 1 1 220px;
}

.brand-mark {
    width: 34px;
    height: 34px;
    border-radius: 10px;
    background: var(--brand-yellow);
    color: var(--primary);
    font-weight: 600;
    font-size: 0.82rem;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    letter-spacing: -0.03em;
    flex: 0 0 34px;
}

.brand-text {
    min-width: 0;
    flex: 1;
}

.brand-title {
    font-size: clamp(0.95rem, 1.3vw, 1.08rem) !important;
    font-weight: 600 !important;
    color: var(--ink-deep) !important;
    letter-spacing: -0.02em;
    line-height: 1.25 !important;
    margin: 0 !important;
    padding: 0 !important;
    white-space: normal;
    overflow-wrap: break-word;
}

.brand-subtitle {
    font-size: 0.74rem !important;
    color: var(--steel) !important;
    margin: 0.1rem 0 0 0 !important;
    padding: 0 !important;
    line-height: 1.3 !important;
    white-space: normal;
    overflow-wrap: break-word;
}

.topbar-meta {
    display: flex;
    align-items: center;
    gap: 0.45rem;
    flex-wrap: wrap;
    max-width: 100%;
}

/* Status Pill */
.status-pill {
    display: inline-flex;
    align-items: center;
    gap: 0.4rem;
    padding: 0.28rem 0.7rem;
    border-radius: 9999px;
    font-size: 0.73rem;
    font-weight: 600;
    border: 1px solid var(--hairline);
    max-width: 100%;
    overflow-wrap: anywhere;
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

/* Responsive KPI Cards */
.kpi-card {
    background: var(--canvas);
    border: 1px solid var(--hairline);
    border-radius: 12px;
    padding: 0.72rem 0.88rem;
    display: flex;
    flex-direction: column;
    gap: 0.2rem;
    min-height: 84px;
    width: 100%;
    overflow: hidden;
    margin-bottom: 0.35rem;
}

.kpi-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 0.25rem 0.45rem;
}

.kpi-label {
    font-size: 0.67rem;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    color: var(--steel);
}

.kpi-chip {
    font-size: 0.65rem;
    font-weight: 600;
    padding: 0.12rem 0.48rem;
    border-radius: 9999px;
    white-space: nowrap;
}

.kpi-chip.yellow { background: var(--yellow-light); color: var(--yellow-dark); }
.kpi-chip.teal { background: var(--teal-light); color: var(--moss-dark); }
.kpi-chip.lavender { background: var(--lavender); color: var(--brand-blue); }
.kpi-chip.coral { background: var(--coral-light); color: var(--coral-dark); }

.kpi-value {
    font-size: clamp(1.12rem, 1.5vw, 1.34rem);
    font-weight: 600;
    color: var(--ink-deep);
    letter-spacing: -0.025em;
    line-height: 1.25;
    overflow-wrap: anywhere;
}

.kpi-value.accent { color: var(--moss-dark); }

.kpi-sub {
    font-size: 0.73rem;
    color: var(--slate);
    line-height: 1.3;
    overflow-wrap: anywhere;
}

/* Artifact Cards */
.artifact-card {
    background: var(--surface-soft);
    border: 1px solid var(--hairline-soft);
    border-radius: 10px;
    padding: 0.7rem 0.8rem;
    margin-bottom: 0.55rem;
    width: 100%;
    overflow: hidden;
}

.artifact-top {
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 0.25rem 0.4rem;
    margin-bottom: 0.2rem;
}

.artifact-title {
    font-size: 0.8rem;
    font-weight: 600;
    color: var(--ink);
    min-width: 0;
    overflow-wrap: anywhere;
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
    font-size: 0.71rem;
    color: var(--steel);
    line-height: 1.35;
    overflow-wrap: anywhere;
}

/* Proof Header & Cards */
.proof-banner {
    background: var(--surface);
    border: 1px solid var(--hairline);
    border-radius: 12px;
    padding: 0.7rem 0.9rem;
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 0.45rem 0.75rem;
    margin-bottom: 0.45rem;
    width: 100%;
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
    margin-bottom: 0.55rem;
    width: 100%;
    overflow: hidden;
}

.proof-card.oos {
    background: #FFF7F7;
    border-color: #F4C7C7;
}

.proof-head {
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 0.3rem 0.5rem;
    margin-bottom: 0.35rem;
}

.proof-vendor {
    font-size: 0.83rem;
    font-weight: 600;
    color: var(--ink-deep);
    line-height: 1.25;
    min-width: 0;
    overflow-wrap: anywhere;
}

.proof-rate {
    font-size: 1.02rem;
    font-weight: 600;
    color: var(--ink);
    letter-spacing: -0.02em;
    line-height: 1.3;
    overflow-wrap: anywhere;
}

.proof-meta {
    font-size: 0.72rem;
    color: var(--steel);
    margin: 0.15rem 0 0.35rem 0;
    overflow-wrap: anywhere;
}

.proof-snippet {
    font-family: 'JetBrains Mono', ui-monospace, monospace;
    font-size: 0.71rem;
    line-height: 1.42;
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
    line-height: 1.35;
    overflow-wrap: anywhere;
}

/* Footnote Callout */
.footnote-callout {
    background: var(--yellow-light);
    border: 1px solid #F0DC7B;
    border-radius: 12px;
    padding: 0.68rem 0.9rem;
    color: var(--yellow-dark);
    font-size: 0.82rem;
    line-height: 1.45;
    margin-bottom: 0.5rem;
    overflow-wrap: anywhere;
}

/* How-to-Use Modal Cards */
.guide-grid {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 0.7rem;
    margin: 0.6rem 0 0.8rem 0;
}

.guide-step {
    border-radius: 16px;
    padding: 0.85rem 0.95rem;
    border: 1px solid transparent;
    min-width: 0;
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
    background: rgba(255, 255, 255, 0.75);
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
    line-height: 1.42;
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
    margin-bottom: 0.6rem;
}

/* Pill Tabs with safe wrapping and zero overflow arrow/highlight artifacts */
.stTabs {
    margin-top: 0.65rem !important;
}

.stTabs [data-baseweb="tab-list"] {
    gap: 0.5rem !important;
    row-gap: 0.5rem !important;
    border-bottom: 1px solid var(--hairline-soft) !important;
    padding-bottom: 0.55rem !important;
    margin-bottom: 0.45rem !important;
    flex-wrap: wrap !important;
    overflow: visible !important;
}

.stTabs [data-baseweb="tab"] {
    height: auto !important;
    min-height: 36px;
    padding: 0.42rem 1rem !important;
    margin: 0 !important;
    border-radius: 9999px !important;
    background: var(--canvas) !important;
    border: 1px solid var(--hairline) !important;
    color: var(--slate) !important;
    font-size: 0.82rem !important;
    font-weight: 500 !important;
    white-space: nowrap !important;
}

.stTabs [data-baseweb="tab"]:hover {
    border-color: var(--hairline-strong) !important;
    color: var(--ink) !important;
}

.stTabs [aria-selected="true"] {
    background: var(--primary) !important;
    color: var(--on-primary) !important;
    border-color: var(--primary) !important;
}

.stTabs [data-baseweb="tab-highlight"],
.stTabs [data-baseweb="tab-border"] {
    display: none !important;
    height: 0 !important;
    opacity: 0 !important;
}

/* Hide overflow scroll chevrons when tabs wrap cleanly */
.stTabs button[aria-label*="scroll" i],
.stTabs [data-testid="stTabBarScrollButton"] {
    display: none !important;
}

/* Pill Buttons */
.stButton > button,
.stDownloadButton > button {
    border-radius: 9999px !important;
    font-size: 0.8rem !important;
    font-weight: 500 !important;
    padding: 0.42rem 0.85rem !important;
    min-height: 36px !important;
    height: auto !important;
    line-height: 1.25 !important;
    border: 1px solid var(--hairline-strong) !important;
    background: var(--canvas) !important;
    color: var(--ink) !important;
    white-space: normal !important;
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
    overflow: hidden;
}

[data-testid="stExpander"] summary {
    padding: 0.55rem 0.85rem !important;
    font-size: 0.84rem !important;
    font-weight: 600 !important;
    color: var(--ink) !important;
    line-height: 1.35 !important;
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
    max-width: 100%;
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
    margin: 0.5rem 0 0.25rem 0;
}

.sidebar-note {
    font-size: 0.72rem;
    color: var(--slate);
    background: var(--canvas);
    border: 1px solid var(--hairline-soft);
    border-radius: 8px;
    padding: 0.45rem 0.6rem;
    line-height: 1.35;
    overflow-wrap: anywhere;
}

/* Compact Inline Meta Text */
.scenario-strip {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.45rem 0.65rem;
    background: var(--surface);
    border: 1px solid var(--hairline-soft);
    border-radius: 10px;
    padding: 0.52rem 0.8rem;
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

/* Responsive Breakpoints — eliminate horizontal squishing & overlap */
@media (max-width: 1024px) {
    [data-testid="stHorizontalBlock"] {
        flex-wrap: wrap !important;
    }
    [data-testid="stHorizontalBlock"] > [data-testid="column"],
    [data-testid="stHorizontalBlock"] > [data-testid="stColumn"] {
        flex: 1 1 calc(50% - 0.5rem) !important;
        min-width: 220px !important;
        width: auto !important;
    }
}

@media (max-width: 640px) {
    .block-container {
        padding-top: 3.5rem !important;
    }
    [data-testid="stHorizontalBlock"] > [data-testid="column"],
    [data-testid="stHorizontalBlock"] > [data-testid="stColumn"] {
        flex: 1 1 100% !important;
        min-width: 100% !important;
    }
    .guide-grid {
        grid-template-columns: 1fr;
    }
    .brand-group {
        align-items: flex-start;
        flex: 1 1 100%;
    }
    .topbar-meta {
        width: 100%;
    }
    .stTabs [data-baseweb="tab"] {
        padding: 0.36rem 0.78rem !important;
        font-size: 0.78rem !important;
    }
}

/* ------------------------------------------------------------------ */
/* 4-STEP STUDIO STEPPER & VENDOR / PACKET / DOWNLOAD CARDS           */
/* ------------------------------------------------------------------ */
.stepper-bar {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 0.55rem;
    margin: 0.65rem 0 0.85rem 0;
}

.step-node {
    background: var(--surface-soft);
    border: 1px solid var(--hairline);
    border-radius: 12px;
    padding: 0.58rem 0.78rem;
    display: flex;
    align-items: center;
    gap: 0.55rem;
    min-width: 0;
}

.step-node.active {
    background: var(--canvas);
    border: 1.5px solid var(--primary);
    box-shadow: 0 2px 8px rgba(28, 28, 30, 0.06);
}

.step-node.done {
    background: #F0FDF9;
    border-color: #96E9E1;
}

.step-num {
    width: 24px;
    height: 24px;
    border-radius: 9999px;
    background: var(--hairline-soft);
    color: var(--slate);
    font-size: 0.74rem;
    font-weight: 600;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
}

.step-node.active .step-num {
    background: var(--primary);
    color: var(--on-primary);
}

.step-node.done .step-num {
    background: var(--success);
    color: var(--on-primary);
}

.step-label {
    font-size: 0.8rem;
    font-weight: 600;
    color: var(--ink-deep);
    line-height: 1.2;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
}

.step-sub {
    font-size: 0.69rem;
    color: var(--steel);
    line-height: 1.2;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
}

.step-card {
    background: var(--canvas);
    border: 1px solid var(--hairline);
    border-radius: 14px;
    padding: 1rem 1.1rem;
    margin-bottom: 0.75rem;
}

.step-card-title {
    font-size: 0.94rem;
    font-weight: 600;
    color: var(--ink-deep);
    margin: 0 0 0.25rem 0;
}

.step-card-desc {
    font-size: 0.78rem;
    color: var(--steel);
    margin: 0 0 0.75rem 0;
    line-height: 1.4;
}

.vendor-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(230px, 1fr));
    gap: 0.55rem;
    margin-top: 0.4rem;
}

.vendor-chip-card {
    background: var(--surface-soft);
    border: 1px solid var(--hairline);
    border-radius: 10px;
    padding: 0.6rem 0.75rem;
}

.vendor-chip-name {
    font-size: 0.8rem;
    font-weight: 600;
    color: var(--ink-deep);
    margin-bottom: 0.22rem;
    overflow-wrap: anywhere;
}

.vendor-chip-meta {
    display: flex;
    flex-wrap: wrap;
    gap: 0.28rem;
    align-items: center;
    font-size: 0.68rem;
    color: var(--slate);
}

.badge-pill {
    font-size: 0.63rem;
    font-weight: 600;
    padding: 0.1rem 0.44rem;
    border-radius: 9999px;
    white-space: nowrap;
}

.badge-pill.same_state { background: var(--teal-light); color: var(--moss-dark); }
.badge-pill.interstate { background: var(--lavender); color: var(--brand-blue); }
.badge-pill.international { background: var(--yellow-light); color: var(--yellow-dark); }
.badge-pill.qual { background: #E3F6EE; color: #0B6B46; }
.badge-pill.dq { background: var(--coral-light); color: var(--coral-dark); }
.badge-pill.warn { background: var(--orange-light); color: #7D3E00; }

.email-preview {
    font-family: 'JetBrains Mono', ui-monospace, monospace;
    font-size: 0.73rem;
    line-height: 1.48;
    background: var(--surface);
    border: 1px solid var(--hairline);
    border-radius: 10px;
    padding: 0.8rem 0.95rem;
    white-space: pre-wrap;
    overflow-wrap: anywhere;
    max-height: 360px;
    overflow-y: auto;
    color: var(--charcoal);
}

.dl-card {
    border-radius: 14px;
    padding: 0.95rem 1.05rem;
    border: 1px solid var(--hairline);
    margin-bottom: 0.5rem;
    min-height: 112px;
}

.dl-card.safe { background: #F0FDF9; border-color: #96E9E1; }
.dl-card.gt { background: #FFFBEB; border-color: #F2DF86; }
.dl-card.all { background: var(--surface); border-color: var(--hairline-strong); }

.dl-card h4 {
    margin: 0 0 0.25rem 0;
    font-size: 0.9rem;
    font-weight: 600;
    color: var(--ink-deep);
}

.dl-card p {
    margin: 0;
    font-size: 0.76rem;
    line-height: 1.4;
    color: var(--slate);
}

.api-docs-btn {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 100%;
    min-width: 2.45rem;
    height: 2.45rem;
    padding: 0 0.5rem;
    border-radius: 0.5rem;
    border: 1px solid var(--hairline);
    background: var(--canvas);
    color: var(--ink) !important;
    text-decoration: none !important;
    transition: background-color 0.15s ease, border-color 0.15s ease, color 0.15s ease;
}

.api-docs-btn:hover {
    background: var(--surface);
    border-color: var(--hairline-strong);
    color: var(--brand-blue) !important;
}

@media (max-width: 820px) {
    .stepper-bar {
        grid-template-columns: repeat(2, minmax(0, 1fr));
    }
}

@media (max-width: 520px) {
    .stepper-bar {
        grid-template-columns: 1fr;
    }
}
</style>
"""

# Backward-compatible alias for any existing imports
SLATE_CSS = DESIGN_CSS


def get_header_html(model_name: str, api_active: bool) -> str:
    """Return compact top bar HTML with brand mark and live pipeline status pill."""
    safe_model = html.escape(model_name)
    status_class = "active" if api_active else "local"
    status_text = "AI Active" if api_active else "Local Mode"

    return f"""
    <div class="app-topbar">
        <div class="brand-group">
            <span class="brand-mark">RFx</span>
            <div class="brand-text">
                <div class="brand-title">RFx Quote Dataset Studio</div>
                <p class="brand-subtitle">Realistic B2B RFx &amp; Old-School Multi-File Vendor Quote Generator &bull; Zero-Leakage Ground Truth</p>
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


def get_api_docs_button_html(href: str = "./api/docs") -> str:
    """Return a clean code-icon (`</>`) button opening Swagger API docs in a new tab.

    Uses a relative `./api/docs` link so it works identically on localhost and behind
    Streamlit Community Cloud's `/~/+/` iframe proxy path.
    """
    safe_href = html.escape(href, quote=True)
    return (
        f'<a class="api-docs-btn" href="{safe_href}" target="_blank" '
        f'rel="noopener noreferrer" title="Open API Docs (Swagger UI)" '
        f'aria-label="Open API Docs (Swagger UI)">'
        f'<svg width="17" height="17" viewBox="0 0 24 24" fill="none" '
        f'stroke="currentColor" stroke-width="2" stroke-linecap="round" '
        f'stroke-linejoin="round" aria-hidden="true">'
        f'<polyline points="16 18 22 12 16 6"></polyline>'
        f'<polyline points="8 6 2 12 8 18"></polyline>'
        f'</svg></a>'
    )


def get_stepper_html(active_step: int, has_generated: bool) -> str:
    """Render the clean horizontal 4-step workflow progress bar."""
    steps = [
        (1, "RFx Setup", "New or Upload"),
        (2, "Vendors & Outputs", "Count & Formats"),
        (3, "Generate & Inspect", "Emails & Images"),
        (4, "Download & Iterate", "3 Safe ZIPs"),
    ]
    nodes = []
    for num, label, sub in steps:
        if num == active_step:
            cls = "active"
            badge = str(num)
        elif num < active_step or (has_generated and num <= 3 and active_step == 4):
            cls = "done"
            badge = "✓"
        else:
            cls = ""
            badge = str(num)
        nodes.append(
            f'<div class="step-node {cls}">'
            f'<span class="step-num">{badge}</span>'
            f'<div style="min-width:0;"><div class="step-label">{html.escape(label)}</div>'
            f'<div class="step-sub">{html.escape(sub)}</div></div>'
            f'</div>'
        )
    return f'<div class="stepper-bar">{"".join(nodes)}</div>'
