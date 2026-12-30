"""Optional header-based authentication guards for the Agent API.

Behavior:
- Inbound server auth uses optional process env vars `API_KEY` and `SCORING_API_KEY`
  (distinct from ephemeral per-request LLM API keys passed via `X-LLM-API-Key`).
- When unset (default local development), requests are permitted without auth headers.
- When set, keys are verified using constant-time `hmac.compare_digest`.
"""
from __future__ import annotations

import hmac
import os
from typing import Optional

from fastapi import Depends, Header, HTTPException, status


def _extract_bearer(authorization: Optional[str]) -> str:
    """Extract token from an `Authorization: Bearer <token>` header if present."""
    if not authorization:
        return ""
    parts = authorization.strip().split(" ", 1)
    if len(parts) == 2 and parts[0].lower() == "bearer":
        return parts[1].strip()
    return ""


def verify_api_key(
    x_api_key: Optional[str] = Header(default=None, alias="X-API-Key"),
    authorization: Optional[str] = Header(default=None, alias="Authorization"),
) -> None:
    """Verify general API access when `API_KEY` env var is configured."""
    expected = os.environ.get("API_KEY", "").strip()
    if not expected:
        return
    supplied = (x_api_key or "").strip() or _extract_bearer(authorization)
    if not supplied or not hmac.compare_digest(supplied, expected):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing API key (provide X-API-Key or Authorization: Bearer token).",
        )


def verify_scoring_key(
    _: None = Depends(verify_api_key),
    x_scoring_key: Optional[str] = Header(default=None, alias="X-Scoring-Key"),
) -> None:
    """Verify access to scoring-only ground-truth and buyer-note endpoints.

    When `SCORING_API_KEY` env var is set, callers must present a matching
    `X-Scoring-Key` header in addition to passing `verify_api_key`.
    """
    expected = os.environ.get("SCORING_API_KEY", "").strip()
    if not expected:
        return
    supplied = (x_scoring_key or "").strip()
    if not supplied or not hmac.compare_digest(supplied, expected):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid or missing scoring key (provide X-Scoring-Key header for ground-truth access).",
        )
