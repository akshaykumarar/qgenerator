"""Headless standalone Agent API server (no Streamlit UI overhead).

Mounts the exact same FastAPI app at `/api` so canonical URLs match `server.py`:
    /                  -> Redirects to /api/docs
    /api/health        -> Liveness probe
    /api/v1/...        -> REST endpoints
    /api/docs          -> Interactive Swagger UI
    /api/openapi.json  -> OpenAPI 3.1 schema

Run:
    .venv/bin/python api_server.py --host 127.0.0.1 --port 8000
"""
from __future__ import annotations

import argparse

import uvicorn
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import RedirectResponse
from starlette.routing import Mount, Route

from src.api.app import create_api_app
from src.config.settings import get_settings


def _redirect_to_docs(_request: Request) -> RedirectResponse:
    return RedirectResponse(url="/api/docs")


def create_standalone_app() -> Starlette:
    """Create Starlette host mounting the FastAPI app at `/api`."""
    return Starlette(
        routes=[
            Route("/", endpoint=_redirect_to_docs, include_in_schema=False),
            Mount("/api", app=create_api_app()),
        ]
    )


app = create_standalone_app()


def main() -> None:
    """CLI launcher for the headless standalone Agent API server."""
    settings = get_settings()
    parser = argparse.ArgumentParser(description="Run headless RFx Quote Dataset Studio REST API.")
    parser.add_argument("--host", default=settings.api_host)
    parser.add_argument("--port", type=int, default=settings.api_port)
    args = parser.parse_args()
    uvicorn.run(app, host=args.host, port=args.port)


if __name__ == "__main__":
    main()
