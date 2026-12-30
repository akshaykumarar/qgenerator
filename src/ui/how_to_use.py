"""Pop-up modal dialog explaining the 4-step RFx Quote Dataset Studio workflow."""
import streamlit as st


@st.dialog("How to Use — RFx Quote Dataset Studio", width="large")
def show_how_to_use_modal() -> None:
    """Render an accessible, scannable guide modal covering the 4-step generator flow."""
    st.markdown(
        """
        <p style="font-size:0.86rem;color:#555A6A;margin:0 0 0.5rem 0;">
            Generate realistic B2B RFx packages and heterogeneous vendor responses — from corporate Excel templates
            to casual old-school wholesaler emails with skewed phone photos — with strictly separated exact-Decimal ground truth.
        </p>

        <div class="guide-grid">
            <div class="guide-step yellow">
                <span class="guide-step-num">Step 1</span>
                <h4>RFx Setup</h4>
                <p>Generate a fresh RFx with <b>natural B2B trade counts</b> (10, 12, 15, 20, 25, 30, 50) or <b>upload/paste your own RFx</b> (JSON, CSV, Markdown, XLSX, DOCX, PDF). Embedded questions are answered per vendor.</p>
            </div>
            <div class="guide-step teal">
                <span class="guide-step-num">Step 2</span>
                <h4>Vendors &amp; Outputs</h4>
                <p>Choose <b>vendor count</b> (no upper cap). Reuse the <b>10 hardcoded vendors</b> by default or toggle new synthesis. Keep <b>Random Auto-Mix</b> or pick exact packet types &amp; image quality (<i>good / bad / combo</i>).</p>
            </div>
            <div class="guide-step lavender">
                <span class="guide-step-num">Step 3</span>
                <h4>Generate &amp; Inspect</h4>
                <p>Watch the 7-stage pipeline run, then preview <b>RFx &amp; template</b>, each vendor's <b>emails &amp; rendered images</b>, isolated <b>adversarial fixtures</b>, and separated <b>ground truth</b>.</p>
            </div>
            <div class="guide-step coral">
                <span class="guide-step-num">Step 4</span>
                <h4>Download &amp; Iterate</h4>
                <p>Download <b>3 separate safe ZIPs</b>: evaluator-safe vendor packets, scoring-only ground truth + buyer notes, or the complete bundle. Add feedback (e.g. <i>"bad photos, raise paper 12%"</i>) to iterate.</p>
            </div>
        </div>

        <div class="guide-strip">
            <b>Zero-Leakage Guarantee:</b> Vendor files never contain ground-truth flags, expected INR totals, or internal buyer notes.
            <b>Privacy:</b> No <code>.env</code> file is read or stored — sidebar API keys stay strictly in memory and clear on every refresh.
        </div>
        """,
        unsafe_allow_html=True,
    )

    _, col_btn = st.columns([3, 1])
    with col_btn:
        if st.button("Got it", type="primary", width="stretch", key="close_how_to_use"):
            st.rerun()
