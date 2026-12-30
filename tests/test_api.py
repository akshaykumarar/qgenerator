"""Comprehensive tests for the Agent REST API, security barriers, ASGI mounts, and MCP server."""
from __future__ import annotations

import asyncio
import io
import json
import os
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient
from starlette.applications import Starlette
from starlette.routing import Mount

from src.api.app import create_api_app
from src.api.mcp_server import create_mcp_server
from src.api.service import BenchmarkRunService
from src.config.settings import AppSettings
from src.generator.vendor_registry import FIXED_BUYER_NOTES


def _build_test_client(tmp_path, **setting_overrides):
    defaults = dict(
        api_runs_dir=str(tmp_path / "api_runs"),
        api_max_vendors=8,
        api_max_upload_bytes=16 * 1024,
        api_max_workers=2,
    )
    defaults.update(setting_overrides)
    settings = AppSettings(**defaults)
    service = BenchmarkRunService(settings=settings, api_prefix="/api/v1")
    api_app = create_api_app(service=service, settings=settings)
    host = Starlette(routes=[Mount("/api", app=api_app)])
    return TestClient(host), service


def test_health_openapi_docs_and_presets_no_buyer_notes(tmp_path):
    """Mounted /api serves health, OpenAPI 3.1, Swagger UI, and presets without buyer notes."""
    client, svc = _build_test_client(tmp_path)
    try:
        r_health = client.get("/api/health")
        assert r_health.status_code == 200
        assert r_health.json()["status"] == "ok"

        r_spec = client.get("/api/openapi.json")
        assert r_spec.status_code == 200
        spec = r_spec.json()
        assert spec["servers"][0]["url"] == "."
        paths = spec["paths"]
        assert "/v1/presets" in paths
        assert "/v1/runs" in paths
        assert "/v1/runs/{run_id}/ground-truth" in paths

        r_docs = client.get("/api/docs")
        assert r_docs.status_code == 200
        # Proxy-safe relative schema URL so Swagger UI works behind Streamlit Cloud's `/~/+/`
        assert "./openapi.json" in r_docs.text

        r_redoc = client.get("/api/redoc")
        assert r_redoc.status_code == 200
        assert "./openapi.json" in r_redoc.text

        r_presets = client.get("/api/v1/presets")
        assert r_presets.status_code == 200
        body = r_presets.json()
        assert len(body["fixed_vendors"]) == 10
        assert len(body["all_20_edge_cases"]) == 20
        assert "BLR-HQ" in {o["office_code"] for o in body["delivery_offices"]}

        # Zero-leakage check: no rough internal buyer notes anywhere in presets
        raw_text = r_presets.text
        for note in FIXED_BUYER_NOTES.values():
            assert note[:30] not in raw_text
    finally:
        svc.shutdown()


def test_sync_run_zero_leakage_and_path_traversal_guards(tmp_path):
    """Sync generation produces valid evaluator/scoring outputs and blocks all restricted paths."""
    client, svc = _build_test_client(tmp_path)
    try:
        r = client.post(
            "/api/v1/runs?wait=true",
            json={
                "config": {
                    "num_vendors": 3,
                    "sku_count": 10,
                    "seed": 4242,
                    "include_adversarial": True,
                    "include_ground_truth": True,
                }
            },
        )
        assert r.status_code == 201
        rec = r.json()
        run_id = rec["run_id"]
        assert rec["status"] == "completed"
        assert rec["seed_used"] == 4242
        assert rec["summary"]["vendor_count"] == 3
        assert rec["summary"]["line_item_count"] == 10

        # Public RFx strips internal reference anchor price
        rfx_resp = client.get(f"/api/v1/runs/{run_id}/rfx")
        assert rfx_resp.status_code == 200
        for item in rfx_resp.json()["line_items"]:
            assert "reference_base_inr_per_piece" not in item

        # Evaluator file list excludes ground_truth, adversarial, and vendors_master_and_notes.json
        files_resp = client.get(f"/api/v1/runs/{run_id}/files")
        assert files_resp.status_code == 200
        entries = files_resp.json()["files"]
        assert len(entries) > 5
        for e in entries:
            assert e["filename"] != "vendors_master_and_notes.json"
            assert e["scope"] not in ("ground_truth", "adversarial", "vendors")

        # Download one valid evaluator file
        dl_ok = client.get(entries[0]["download_url"])
        assert dl_ok.status_code == 200 and len(dl_ok.content) > 0

        # Block restricted / traversal paths
        assert client.get(f"/api/v1/runs/{run_id}/files/vendors/vendors_master_and_notes.json").status_code == 403
        assert client.get(f"/api/v1/runs/{run_id}/files/ground_truth/line_truth.json").status_code == 403
        assert client.get(f"/api/v1/runs/{run_id}/files/adversarial/prompt_injection_untrusted.eml").status_code == 403
        assert client.get(f"/api/v1/runs/{run_id}/files/rfx/run_manifest.json").status_code == 403
        assert client.get(f"/api/v1/runs/{run_id}/files/rfx/..%2Fground_truth%2Fline_truth.json").status_code in (400, 403, 404)
        assert client.get("/api/v1/runs/not-a-valid-uuid").status_code == 400

        # Evaluator ZIP strictly excludes GT, adversarial, and buyer notes
        z_eval = client.get(f"/api/v1/runs/{run_id}/bundles/evaluator")
        assert z_eval.status_code == 200
        with zipfile.ZipFile(io.BytesIO(z_eval.content)) as zf:
            names = zf.namelist()
            assert any(n.startswith("rfx/") for n in names)
            assert not any(n.startswith("ground_truth/") for n in names)
            assert not any(n.startswith("adversarial/") for n in names)
            assert "vendors/vendors_master_and_notes.json" not in names

        # Scoring endpoints return exact ground truth
        gt_resp = client.get(f"/api/v1/runs/{run_id}/ground-truth?section=line_truth")
        assert gt_resp.status_code == 200
        assert len(gt_resp.json()["data"]) == 3 * 10

        z_gt = client.get(f"/api/v1/runs/{run_id}/bundles/ground-truth")
        assert z_gt.status_code == 200
        z_all = client.get(f"/api/v1/runs/{run_id}/bundles/complete")
        assert z_all.status_code == 200

        # Delete run removes files from disk
        del_resp = client.delete(f"/api/v1/runs/{run_id}")
        assert del_resp.status_code == 200 and del_resp.json()["deleted"] is True
        assert client.get(f"/api/v1/runs/{run_id}").status_code == 404
    finally:
        svc.shutdown()


def test_async_polling_and_concurrent_run_isolation(tmp_path):
    """Two concurrent async runs complete independently in isolated UUID directories."""
    client, svc = _build_test_client(tmp_path)
    try:
        r1 = client.post("/api/v1/runs", json={"config": {"num_vendors": 2, "sku_count": 10, "seed": 11}})
        r2 = client.post("/api/v1/runs", json={"config": {"num_vendors": 3, "sku_count": 10, "seed": 22}})
        assert r1.status_code == 202 and r2.status_code == 202
        id1, id2 = r1.json()["run_id"], r2.json()["run_id"]
        assert id1 != id2

        for _ in range(100):
            s1 = client.get(f"/api/v1/runs/{id1}").json()
            s2 = client.get(f"/api/v1/runs/{id2}").json()
            if s1["status"] == "completed" and s2["status"] == "completed":
                break
            time.sleep(0.1)

        assert s1["status"] == "completed" and s2["status"] == "completed"
        assert s1["summary"]["vendor_count"] == 2
        assert s2["summary"]["vendor_count"] == 3
        assert os.path.isdir(tmp_path / "api_runs" / id1)
        assert os.path.isdir(tmp_path / "api_runs" / id2)

        listing = client.get("/api/v1/runs").json()
        assert listing["total"] == 2
    finally:
        svc.shutdown()


def test_upload_validation_and_vendor_cap(tmp_path):
    """Multipart existing-RFx upload works; bad extensions, empty, oversized, and over-cap reject cleanly."""
    client, svc = _build_test_client(tmp_path, api_max_vendors=4, api_max_upload_bytes=2048)
    try:
        # Vendor cap
        r_cap = client.post("/api/v1/runs", json={"config": {"num_vendors": 5}})
        assert r_cap.status_code == 400

        # Unsupported extension
        r_ext = client.post(
            "/api/v1/runs/from-upload",
            files={"file": ("bad.exe", b"hello", "application/octet-stream")},
        )
        assert r_ext.status_code == 400

        # Empty upload
        r_empty = client.post(
            "/api/v1/runs/from-upload",
            files={"file": ("empty.md", b"", "text/markdown")},
        )
        assert r_empty.status_code == 400

        # Oversized upload
        r_big = client.post(
            "/api/v1/runs/from-upload",
            files={"file": ("huge.md", b"x" * 4096, "text/markdown")},
            data={"config_json": json.dumps({"num_vendors": 2})},
        )
        assert r_big.status_code == 413

        # Valid Markdown RFx upload
        md = (
            "| Item Code | Description | Qty | UOM |\n"
            "| --- | --- | --- | --- |\n"
            "| UP-01 | 3-Ply Carton Box | 500 | Piece |\n"
            "| UP-02 | Kraft Paper Tape | 200 | Roll |\n\n"
            "Q1: Do you hold ISO 9001?\n"
        ).encode("utf-8")
        r_ok = client.post(
            "/api/v1/runs/from-upload?wait=true",
            files={"file": ("rfx.md", md, "text/markdown")},
            data={"config_json": json.dumps({"num_vendors": 2, "seed": 77})},
        )
        assert r_ok.status_code == 201
        assert r_ok.json()["summary"]["line_item_count"] == 2
    finally:
        svc.shutdown()


def test_auth_gating_and_ephemeral_llm_key_not_persisted(tmp_path, monkeypatch):
    """Optional API_KEY / SCORING_API_KEY gate access; X-LLM-API-Key never touches disk."""
    monkeypatch.setenv("API_KEY", "general-secret-123")
    monkeypatch.setenv("SCORING_API_KEY", "scoring-secret-456")
    client, svc = _build_test_client(tmp_path)
    try:
        # Missing general API key
        assert client.get("/api/v1/presets").status_code == 401
        # Health stays public
        assert client.get("/api/health").status_code == 200

        headers = {"X-API-Key": "general-secret-123", "X-LLM-API-Key": "sk-ephemeral-never-persist"}
        assert client.get("/api/v1/presets", headers={"Authorization": "Bearer general-secret-123"}).status_code == 200

        r = client.post(
            "/api/v1/runs?wait=true",
            headers=headers,
            json={"config": {"num_vendors": 2, "sku_count": 10, "use_ai_enrichment": False, "seed": 99}},
        )
        assert r.status_code == 201
        run_id = r.json()["run_id"]

        # Scoring route rejects without X-Scoring-Key
        assert client.get(f"/api/v1/runs/{run_id}/ground-truth", headers={"X-API-Key": "general-secret-123"}).status_code == 403
        assert client.get(f"/api/v1/runs/{run_id}/bundles/ground-truth", headers={"X-API-Key": "general-secret-123"}).status_code == 403

        # Scoring route succeeds with both keys
        ok_gt = client.get(
            f"/api/v1/runs/{run_id}/ground-truth",
            headers={"X-API-Key": "general-secret-123", "X-Scoring-Key": "scoring-secret-456"},
        )
        assert ok_gt.status_code == 200

        # Ephemeral LLM key never persisted in run_manifest.json or API response
        manifest_text = (tmp_path / "api_runs" / run_id / "run_manifest.json").read_text(encoding="utf-8")
        assert "sk-ephemeral-never-persist" not in manifest_text
        assert "sk-ephemeral-never-persist" not in r.text
    finally:
        svc.shutdown()


def test_mcp_server_tools_and_evaluator_only_mode(tmp_path):
    """MCPServer exposes domain tools and omits ground-truth tool when evaluator-only."""
    settings = AppSettings(api_runs_dir=str(tmp_path / "mcp_runs"))
    svc = BenchmarkRunService(settings=settings, api_prefix="/api/v1")
    try:
        full_mcp = create_mcp_server(service=svc, enable_scoring_tools=True)
        eval_mcp = create_mcp_server(service=svc, enable_scoring_tools=False)

        async def _inspect():
            full_tools = {t.name for t in await full_mcp.list_tools()}
            eval_tools = {t.name for t in await eval_mcp.list_tools()}
            assert "list_rfx_presets" in full_tools
            assert "generate_rfx_benchmark" in full_tools
            assert "get_ground_truth_section" in full_tools
            assert "get_ground_truth_section" not in eval_tools

            res = await full_mcp.call_tool(
                "generate_rfx_benchmark",
                {"num_vendors": 2, "sku_count": 10, "seed": 555, "wait_for_completion": True},
            )
            return res

        result = asyncio.run(_inspect())
        assert result is not None
        listed = svc.list_runs()
        assert listed.total == 1
        assert listed.runs[0].status == "completed"
    finally:
        svc.shutdown()


def test_unified_server_and_standalone_entrypoints():
    """Confirm both `server.py` (st.App + /api) and `api_server.py` construct cleanly."""
    import api_server
    import server

    assert server.app is not None
    assert api_server.app is not None

    with TestClient(api_server.app) as client:
        assert client.get("/api/health").status_code == 200
        assert client.get("/api/openapi.json").status_code == 200
        assert client.get("/", follow_redirects=False).status_code in (302, 307)
