"""FastAPI REST & OpenAPI 3.1 application for RFx Quote Dataset Studio.

Designed to be mounted at `/api` inside:
- `server.py` (Streamlit `st.App` single-port UI + API on :8501), AND
- `api_server.py` (headless standalone API server on :8000).

All routes are defined relative to the mount point (`/health`, `/v1/...`) so canonical
URLs are identical everywhere: `/api/health`, `/api/v1/presets`, `/api/v1/runs`,
`/api/docs`, and `/api/openapi.json`.
"""
from __future__ import annotations

import json
from typing import Optional

from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, Query, Request, Response, UploadFile, status
from fastapi.openapi.docs import get_redoc_html, get_swagger_ui_html
from fastapi.responses import FileResponse, HTMLResponse

from src.api.schemas import (
    CreateRunRequest,
    DeleteRunResponse,
    EvaluatorFilesResponse,
    GroundTruthResponse,
    GroundTruthSection,
    HealthResponse,
    LLMRequestOptions,
    PresetsResponse,
    PruneRunsResponse,
    PublicRfxResponse,
    RunListResponse,
    RunRecord,
)
from src.api.security import verify_api_key, verify_scoring_key
from src.api.service import (
    BenchmarkRunService,
    RunConflictError,
    RunForbiddenError,
    UploadTooLargeError,
)
from src.config.settings import AppSettings, get_settings
from src.models.rfx_benchmark_schemas import GenerationConfig


def create_api_app(
    service: Optional[BenchmarkRunService] = None,
    settings: Optional[AppSettings] = None,
) -> FastAPI:
    """Create and configure the FastAPI sub-application."""
    app_settings = settings or get_settings()
    run_service = service or BenchmarkRunService(settings=app_settings, api_prefix="/api/v1")

    api = FastAPI(
        title="RFx Quote Dataset Studio API",
        version="1.0.0",
        docs_url=None,
        redoc_url=None,
        root_path_in_servers=False,
        servers=[{"url": ".", "description": "Current API mount (works locally and behind Streamlit Cloud /~/+/)"}],
        description=(
            "Agent-ready REST API for generating realistic B2B procurement RFx packages, "
            "heterogeneous multi-artifact vendor quote packets, isolated adversarial fixtures, "
            "and strictly separated exact-Decimal ground truth.\n\n"
            "**Zero-Leakage Barrier:** Evaluator-safe routes (`/rfx`, `/files`, `/bundles/evaluator`) "
            "never expose ground truth, adversarial fixtures, or confidential buyer notes. "
            "Scoring-only routes (`/ground-truth`, `/bundles/ground-truth`, `/bundles/complete`) "
            "may be gated separately with `SCORING_API_KEY` (`X-Scoring-Key`)."
        ),
        openapi_tags=[
            {"name": "System", "description": "Health and capability discovery"},
            {"name": "Runs", "description": "Create, poll, list, prune, and delete isolated generation runs"},
            {"name": "Evaluator (Safe)", "description": "Zero-leakage RFx and vendor packet artifacts"},
            {"name": "Scoring (Restricted)", "description": "Ground-truth, buyer notes, and complete bundles"},
        ],
    )
    api.state.run_service = run_service

    @api.get("/docs", include_in_schema=False)
    def custom_swagger_ui(request: Request) -> HTMLResponse:
        """Serve Swagger UI with a proxy-safe relative OpenAPI schema URL (works behind `/~/+/`)."""
        openapi_rel = "../openapi.json" if request.url.path.endswith("/") else "./openapi.json"
        return get_swagger_ui_html(openapi_url=openapi_rel, title=f"{api.title} — Docs")

    @api.get("/redoc", include_in_schema=False)
    def custom_redoc(request: Request) -> HTMLResponse:
        """Serve ReDoc with a proxy-safe relative OpenAPI schema URL (works behind `/~/+/`)."""
        openapi_rel = "../openapi.json" if request.url.path.endswith("/") else "./openapi.json"
        return get_redoc_html(openapi_url=openapi_rel, title=f"{api.title} — ReDoc")

    @api.get("/health", response_model=HealthResponse, tags=["System"])
    def health() -> HealthResponse:
        """Liveness probe and active worker count."""
        return HealthResponse(
            active_jobs=run_service.active_jobs,
            max_workers=app_settings.api_max_workers,
            runs_dir=run_service.runs_dir,
        )

    @api.get(
        "/v1/presets",
        response_model=PresetsResponse,
        tags=["System"],
        dependencies=[Depends(verify_api_key)],
    )
    def get_presets() -> PresetsResponse:
        """Discover categories, natural trade SKU counts, offices, packet types, edge cases, and fixed vendors."""
        return run_service.get_presets()

    @api.post(
        "/v1/runs",
        response_model=RunRecord,
        status_code=status.HTTP_202_ACCEPTED,
        tags=["Runs"],
        dependencies=[Depends(verify_api_key)],
    )
    def create_run(
        payload: CreateRunRequest,
        response: Response,
        wait: Optional[bool] = Query(
            default=None,
            description="Override payload.wait: true waits for completion and returns 201.",
        ),
        x_llm_api_key: Optional[str] = Header(
            default=None,
            alias="X-LLM-API-Key",
            description="Optional ephemeral LLM API key (never stored or logged). Used only when use_ai_enrichment=true.",
        ),
    ) -> RunRecord:
        """Start an isolated benchmark dataset generation run from JSON config."""
        should_wait = payload.wait if wait is None else wait
        try:
            record = run_service.create_run(
                config=payload.config,
                llm_options=payload.llm,
                llm_api_key=x_llm_api_key,
                wait=should_wait,
            )
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
        if should_wait:
            response.status_code = status.HTTP_201_CREATED
        return record

    @api.post(
        "/v1/runs/from-upload",
        response_model=RunRecord,
        status_code=status.HTTP_202_ACCEPTED,
        tags=["Runs"],
        dependencies=[Depends(verify_api_key)],
    )
    async def create_run_from_upload(
        response: Response,
        file: UploadFile = File(..., description="Existing RFx file (.json, .csv, .md, .txt, .xlsx, .docx, .pdf)"),
        config_json: str = Form(
            default="{}",
            description="Optional JSON string matching GenerationConfig fields (mode forced to quotes_for_existing_rfx).",
        ),
        llm_json: Optional[str] = Form(
            default=None,
            description="Optional JSON string matching LLMRequestOptions (never include API key here).",
        ),
        wait: bool = Query(default=False, description="If true, wait for completion and return 201."),
        x_llm_api_key: Optional[str] = Header(
            default=None,
            alias="X-LLM-API-Key",
            description="Optional ephemeral LLM API key (never stored or logged).",
        ),
    ) -> RunRecord:
        """Upload an existing RFx document and generate heterogeneous vendor quotes against it."""
        try:
            raw_cfg = json.loads(config_json) if config_json.strip() else {}
            if not isinstance(raw_cfg, dict):
                raise ValueError("config_json must be a JSON object.")
            raw_cfg["mode"] = "quotes_for_existing_rfx"
            raw_cfg["existing_rfx_filename"] = file.filename or "uploaded_rfx.txt"
            config = GenerationConfig.model_validate(raw_cfg)
        except Exception as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Invalid config_json: {exc}") from exc

        llm_options: Optional[LLMRequestOptions] = None
        if llm_json and llm_json.strip():
            try:
                llm_options = LLMRequestOptions.model_validate(json.loads(llm_json))
            except Exception as exc:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Invalid llm_json: {exc}") from exc

        # Read at most max_upload_bytes + 1 to fail fast on oversized uploads.
        raw_bytes = await file.read(app_settings.api_max_upload_bytes + 1)
        try:
            record = run_service.create_run(
                config=config,
                existing_rfx_bytes=raw_bytes,
                llm_options=llm_options,
                llm_api_key=x_llm_api_key,
                wait=wait,
            )
        except UploadTooLargeError as exc:
            raise HTTPException(status_code=status.HTTP_413_CONTENT_TOO_LARGE, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
        if wait:
            response.status_code = status.HTTP_201_CREATED
        return record

    @api.get(
        "/v1/runs",
        response_model=RunListResponse,
        tags=["Runs"],
        dependencies=[Depends(verify_api_key)],
    )
    def list_runs(
        limit: int = Query(default=20, ge=1, le=100),
        offset: int = Query(default=0, ge=0),
    ) -> RunListResponse:
        """List recent benchmark runs sorted newest-first."""
        return run_service.list_runs(limit=limit, offset=offset)

    @api.post(
        "/v1/runs/prune",
        response_model=PruneRunsResponse,
        tags=["Runs"],
        dependencies=[Depends(verify_api_key)],
    )
    def prune_runs(
        max_age_hours: Optional[int] = Query(default=None, ge=1, description="Override default TTL hours"),
    ) -> PruneRunsResponse:
        """Delete completed/failed runs older than the retention window."""
        return run_service.prune_expired_runs(max_age_hours=max_age_hours)

    @api.get(
        "/v1/runs/{run_id}",
        response_model=RunRecord,
        tags=["Runs"],
        dependencies=[Depends(verify_api_key)],
    )
    def get_run(run_id: str) -> RunRecord:
        """Poll run status, 7-stage progress, summary, and typed artifact URLs."""
        try:
            return run_service.get_run(run_id)
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
        except FileNotFoundError as exc:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    @api.delete(
        "/v1/runs/{run_id}",
        response_model=DeleteRunResponse,
        tags=["Runs"],
        dependencies=[Depends(verify_api_key)],
    )
    def delete_run(run_id: str) -> DeleteRunResponse:
        """Remove a completed or failed run directory from disk."""
        try:
            deleted = run_service.delete_run(run_id)
            return DeleteRunResponse(run_id=run_id, deleted=deleted)
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
        except FileNotFoundError as exc:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
        except RunConflictError as exc:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc

    @api.get(
        "/v1/runs/{run_id}/rfx",
        response_model=PublicRfxResponse,
        tags=["Evaluator (Safe)"],
        dependencies=[Depends(verify_api_key)],
    )
    def get_public_rfx(run_id: str) -> PublicRfxResponse:
        """Return evaluator-safe RFx JSON (internal anchor prices stripped)."""
        try:
            return run_service.get_public_rfx(run_id)
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
        except FileNotFoundError as exc:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
        except RunConflictError as exc:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc

    @api.get(
        "/v1/runs/{run_id}/files",
        response_model=EvaluatorFilesResponse,
        tags=["Evaluator (Safe)"],
        dependencies=[Depends(verify_api_key)],
    )
    def list_evaluator_files(run_id: str) -> EvaluatorFilesResponse:
        """List strictly evaluator-safe downloadable files (`rfx/*` and `vendors/vendor_*/*`)."""
        try:
            return run_service.list_evaluator_files(run_id)
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
        except FileNotFoundError as exc:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
        except RunConflictError as exc:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc

    @api.get(
        "/v1/runs/{run_id}/files/{scope}/{filename}",
        tags=["Evaluator (Safe)"],
        dependencies=[Depends(verify_api_key)],
    )
    def download_evaluator_file(run_id: str, scope: str, filename: str) -> FileResponse:
        """Download one evaluator-safe file; rejects traversal, ground truth, and buyer notes."""
        try:
            path = run_service.resolve_evaluator_file(run_id, scope, filename)
            return FileResponse(path=path, filename=filename)
        except RunForbiddenError as exc:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
        except FileNotFoundError as exc:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
        except RunConflictError as exc:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc

    @api.get(
        "/v1/runs/{run_id}/bundles/evaluator",
        tags=["Evaluator (Safe)"],
        dependencies=[Depends(verify_api_key)],
    )
    def download_evaluator_bundle(run_id: str) -> FileResponse:
        """Stream the evaluator-safe `RFx_and_Vendor_Packets.zip` bundle."""
        try:
            path = run_service.resolve_bundle_path(run_id, "evaluator")
            return FileResponse(path=path, filename="RFx_and_Vendor_Packets.zip", media_type="application/zip")
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
        except FileNotFoundError as exc:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
        except RunConflictError as exc:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc

    @api.get(
        "/v1/runs/{run_id}/bundles/ground-truth",
        tags=["Scoring (Restricted)"],
        dependencies=[Depends(verify_scoring_key)],
    )
    def download_ground_truth_bundle(run_id: str) -> FileResponse:
        """Stream the scoring-only `Ground_Truth_and_Notes.zip` bundle."""
        try:
            path = run_service.resolve_bundle_path(run_id, "ground_truth")
            return FileResponse(path=path, filename="Ground_Truth_and_Notes.zip", media_type="application/zip")
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
        except FileNotFoundError as exc:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
        except RunConflictError as exc:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc

    @api.get(
        "/v1/runs/{run_id}/bundles/complete",
        tags=["Scoring (Restricted)"],
        dependencies=[Depends(verify_scoring_key)],
    )
    def download_complete_bundle(run_id: str) -> FileResponse:
        """Stream the complete benchmark ZIP including `adversarial/` and `ground_truth/`."""
        try:
            path = run_service.resolve_bundle_path(run_id, "complete")
            return FileResponse(path=path, filename="Complete_Benchmark_Bundle.zip", media_type="application/zip")
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
        except FileNotFoundError as exc:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
        except RunConflictError as exc:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc

    @api.get(
        "/v1/runs/{run_id}/ground-truth",
        response_model=GroundTruthResponse,
        tags=["Scoring (Restricted)"],
        dependencies=[Depends(verify_scoring_key)],
    )
    def get_ground_truth(
        run_id: str,
        section: GroundTruthSection = Query(
            default="line_truth",
            description="Ground-truth JSON section to fetch",
        ),
    ) -> GroundTruthResponse:
        """Fetch exact-Decimal ground truth, qualification verdicts, scenarios, manifests, or buyer notes."""
        try:
            return run_service.get_ground_truth(run_id, section)
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
        except FileNotFoundError as exc:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
        except RunConflictError as exc:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc

    return api
