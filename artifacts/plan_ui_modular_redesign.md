# Plan: Modular UI Redesign & How-to-Use Modal

**Task ID:** `ui_modular_redesign`  
**Date:** 2026-12-29  
**Design Reference:** [UI - DESIGN.md](file:///Users/akshaykumar/code/qgenerator/UI%20-%20DESIGN.md)

## Goals
1. **Uncluttered, Space-Efficient UI**: Apply the clean light-canvas design system from `UI - DESIGN.md` (white `#FFFFFF` canvas, soft `#F7F8FA` surfaces, `#1C1C1E` black-pill primary CTAs, restrained `#FFD02F` canary-yellow brand mark & accent chips, `#4262FF` action blue links/focus rings, pastel step/badge tints, `#E0E2E8`/`#EEF0F3` hairlines, compact spacing).
2. **Modular Architecture**:
   - Split monolithic Streamlit UI (`app.py`, 457 lines) into focused, single-responsibility modules under `src/ui/`:
     - `src/ui/styles.py` — Design tokens, compact CSS, header HTML generator (keeping `SLATE_CSS` alias for compatibility).
     - `src/ui/sidebar.py` — Compact configuration sidebar returning a Pydantic `SidebarConfig` model (no stock photo).
     - `src/ui/how_to_use.py` — Native `@st.dialog` popup modal ("How to Use").
     - `src/ui/dataset_panel.py` — Collapsible compact Dataset Studio toolbar/expander (default collapsed so KPIs + Matrix sit above the fold).
     - `src/ui/components.py` — Slim KPI strip, compact artifact badges & ZIP download bar, responsive proof card grid (3-up), light-themed Plotly charts.
     - `src/ui/views.py` — Dedicated tab view renderers (`render_matrix_tab`, `render_audit_tab`, `render_commercial_tab`, `render_copilot_tab`).
   - Modularize Hostinger static SPA (`index.html`, 1,246 lines) into:
     - `index.html` — Semantic, clean layout shell with How-to-Use modal and Line-Level Audit modal.
     - `assets/styles.css` — Light-canvas design-system stylesheet implementing `UI - DESIGN.md` tokens.
     - `assets/data.js` — Master 30-SKU catalog, vendor registry, and dataset generator.
     - `assets/app.js` — Modular rendering, filtering, optimization, modal controllers (with `escapeHtml()` XSS hardening), and copilot logic.
3. **How-to-Use Popup Modal**: Available in both Streamlit (`@st.dialog`) and static SPA (accessible overlay modal with keyboard `Esc` + backdrop click dismissal) triggered from the top header bar.
4. **Zero Regressions**: Preserve all existing functionality, ephemeral Web-UI-only API key behavior (no `.env`, no browser storage), and all existing tests.

## Phased Execution
- **Phase 1**: Update `.streamlit/config.toml` to light theme matching `UI - DESIGN.md`; implement `src/ui/styles.py`, `src/ui/sidebar.py`, `src/ui/how_to_use.py`, `src/ui/dataset_panel.py`, `src/ui/components.py`, `src/ui/views.py`, and `src/ui/__init__.py`.
- **Phase 2**: Refactor `app.py` into a slim orchestrator connecting config, dataset init, compact header + How-to-Use trigger, collapsed Dataset Studio, KPI strip, and modular tabs.
- **Phase 3**: Modularize `index.html` + `assets/styles.css`, `assets/data.js`, `assets/app.js` with the same clean light-canvas tokens, compact layout, and How-to-Use modal.
- **Phase 4**: Run `.venv/bin/pytest -v` (saving output to `artifacts/logs/test_run.log`), verify Python imports/syntax and JS syntax, and visually inspect the live UI in the browser (if local server can be started/checked).
- **Phase 5**: Update `README.md`, `architecture.md`, and `AI_context.md`.

## Security & Quality Checklist
- Strict HTML escaping (`html.escape` in Python HTML templates, `escapeHtml` in JS DOM builders).
- Zero API key persistence (`localStorage`/`sessionStorage`/`.env`/env vars unused).
- Pydantic `BaseModel` for `SidebarConfig` and UI configuration state.
- Type hints and docstrings on all Python functions and classes.
- Single responsibility per module/function.
