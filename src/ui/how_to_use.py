"""Pop-up modal dialog explaining how to use the RFx Normalization & Interrogation Engine."""
import streamlit as st


@st.dialog("How to Use — Autonomous RFx Engine", width="large")
def show_how_to_use_modal() -> None:
    """Render an accessible, scannable guide modal covering the 4-step workflow."""
    st.markdown(
        """
        <p style="font-size:0.86rem;color:#555A6A;margin:0 0 0.5rem 0;">
            Normalize multi-format vendor bids against a Master RFI baseline, verify line-level proofs,
            and optimize split awards — all in one compact workspace.
        </p>

        <div class="guide-grid">
            <div class="guide-step yellow">
                <span class="guide-step-num">Step 1</span>
                <h4>Configure Backend (Optional)</h4>
                <p>Open the sidebar to choose <b>OpenAI, Gemini, OpenRouter, or local Ollama</b>. Paste a session-only API key for AI generation and copilot queries — or stay in <b>Local Mode</b> with zero setup.</p>
            </div>
            <div class="guide-step teal">
                <span class="guide-step-num">Step 2</span>
                <h4>Generate or Mutate Bids</h4>
                <p>Expand <b>Dataset Studio</b> above the KPIs to generate a fresh 6-file RFx package (Master RFI + 5 vendor formats) or enter a prompt like <i>"Increase carton prices by 15%"</i> to update existing bids.</p>
            </div>
            <div class="guide-step lavender">
                <span class="guide-step-num">Step 3</span>
                <h4>Compare &amp; Audit Proofs</h4>
                <p>Use <b>Comparison Matrix</b> to filter categories and spot <b>L1</b> winners. Open <b>Audit Proof</b> to inspect verbatim snippets, row coordinates, confidence scores, and 2-part angled rate-card photos.</p>
            </div>
            <div class="guide-step coral">
                <span class="guide-step-num">Step 4</span>
                <h4>Optimize &amp; Interrogate</h4>
                <p>Review buried volume discounts in <b>Commercial Terms</b>, compare pure L1 vs 2-vendor split awards in <b>Copilot &amp; Split</b>, ask natural-language questions, and export CSV or the full ZIP bundle.</p>
            </div>
        </div>

        <div class="guide-strip">
            <b>6-File Dataset Included:</b>
            Master RFI Excel &amp; Prompt &middot;
            Vendor 1 Custom Excel (MOQs &amp; tier dup) &middot;
            Vendor 2 Vector PDF (5% footnote discount) &middot;
            Vendor 3 Word DOCX (warranty, 3% freight, extra item) &middot;
            Vendor 4 2-Part Angled Photos &middot;
            Vendor 5 USD Email ($350 ocean freight, OOS lines).
            <br/><br/>
            <b>Privacy:</b> No <code>.env</code> file is read or stored. API keys stay strictly in memory for the current session and clear on every refresh.
        </div>
        """,
        unsafe_allow_html=True,
    )

    col_spacer, col_btn = st.columns([3, 1])
    with col_btn:
        if st.button("Got it", type="primary", width="stretch", key="close_how_to_use"):
            st.rerun()
