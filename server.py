"""Unified single-port server alias re-exporting `app` and `api_app` from `app.py`.

Launch with any of:
    .venv/bin/python app.py
    .venv/bin/streamlit run app.py
    .venv/bin/uvicorn app:app --host 127.0.0.1 --port 8501
    .venv/bin/uvicorn server:app --host 127.0.0.1 --port 8501
"""
from __future__ import annotations

from app import api_app, app

__all__ = ["api_app", "app"]

if __name__ == "__main__":
    app.run()
