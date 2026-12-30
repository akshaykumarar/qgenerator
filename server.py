"""Unified single-port server: Streamlit UI at `/` + Agent FastAPI at `/api` (port 8501).

Launch with any of:
    .venv/bin/python server.py
    .venv/bin/streamlit run server.py
    .venv/bin/uvicorn server:app --host 127.0.0.1 --port 8501

Endpoints:
    /                  -> Existing 4-step Streamlit UI (`app.py`, unchanged)
    /api/health        -> Liveness probe & active worker count
    /api/v1/presets    -> Categories, trade SKUs, offices, packet types, edge cases, fixed vendors
    /api/v1/runs       -> Create / poll / list / delete isolated benchmark generation runs
    /api/docs          -> Interactive Swagger UI
    /api/openapi.json  -> OpenAPI 3.1 schema for tool-calling agents
"""
from __future__ import annotations

from pathlib import Path

import streamlit as st
from starlette.routing import Mount

from src.api.app import create_api_app

api_app = create_api_app()

app = st.App(
    Path(__file__).with_name("app.py"),
    routes=[Mount("/api", app=api_app)],
)

if __name__ == "__main__":
    app.run()
