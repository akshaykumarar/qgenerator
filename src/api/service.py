"""Isolated, thread-safe benchmark run service shared by FastAPI and MCP adapters.

Guarantees:
- Every run executes in its own UUID directory (`<api_runs_dir>/<run_id>/`), never touching
  Streamlit's `./vendor_dataset/` or colliding with concurrent agent runs.
- `run_manifest.json` is written atomically under a lock and never contains API keys or
  raw uploaded binary content.
- Strict zero-leakage barrier on evaluator-safe file listing and downloads.
- Path-traversal protection via UUID regex, scope allow-listing, and `realpath` containment.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import threading
import uuid
from concurrent.futures import Future, ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Literal, Optional, Tuple

from src.api.schemas import (
    ArtifactUrls,
    EvaluatorFileEntry,
    EvaluatorFilesResponse,
    GroundTruthResponse,
    GroundTruthSection,
    LLMRequestOptions,
    PresetsResponse,
    PruneRunsResponse,
    PublicRfxResponse,
    RunListResponse,
    RunRecord,
    RunSummary,
)
from src.config.settings import AppSettings, get_settings
from src.generator.benchmark_generator import generate_benchmark_dataset
from src.generator.packet_planner import ALL_PACKET_TYPES
from src.generator.presets import (
    ALL_20_EDGE_CASES,
    CATEGORY_DEFAULT_SKU_COUNTS,
    DELIVERY_OFFICES,
    TRADE_SKU_COUNTS,
)
from src.generator.vendor_registry import FIXED_VENDORS
from src.models.rfx_benchmark_schemas import GenerationConfig
from src.tools.llm_client import UnifiedProcurementLLM

RUN_ID_RE = re.compile(r"^[a-f0-9]{32}$")
MANIFEST_FILENAME = "run_manifest.json"
ALLOWED_UPLOAD_EXTENSIONS: Tuple[str, ...] = (".json", ".csv", ".md", ".txt", ".xlsx", ".docx", ".pdf")
BUNDLE_FILENAMES: Dict[str, str] = {
    "evaluator": "RFx_and_Vendor_Packets.zip",
    "ground_truth": "Ground_Truth_and_Notes.zip",
    "complete": "Complete_Benchmark_Bundle.zip",
}
GROUND_TRUTH_RELPATHS: Dict[GroundTruthSection, str] = {
    "line_truth": os.path.join("ground_truth", "line_truth.json"),
    "qualification_truth": os.path.join("ground_truth", "qualification_truth.json"),
    "optimal_scenarios": os.path.join("ground_truth", "optimal_scenarios.json"),
    "edge_case_manifest": os.path.join("ground_truth", "edge_case_manifest.json"),
    "adversarial_manifest": os.path.join("ground_truth", "adversarial_manifest.json"),
    "vendor_notes": os.path.join("vendors", "vendors_master_and_notes.json"),
}
FORBIDDEN_EVALUATOR_NAMES = {"vendors_master_and_notes.json", MANIFEST_FILENAME}


class RunConflictError(RuntimeError):
    """Raised when an operation conflicts with the current state of a run."""


class RunForbiddenError(PermissionError):
    """Raised when an evaluator-safe route attempts to access restricted or traversal paths."""


class UploadTooLargeError(ValueError):
    """Raised when an uploaded file exceeds configured maximum byte size."""


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _validate_run_id(run_id: str) -> str:
    rid = (run_id or "").strip().lower()
    if not RUN_ID_RE.match(rid):
        raise ValueError(f"Invalid run_id format: expected 32 lowercase hex characters.")
    return rid


def _validate_filename_token(name: str) -> str:
    if not name or "\x00" in name or "/" in name or "\\" in name or name in {".", ".."}:
        raise RunForbiddenError("Invalid path component.")
    return name


def _resolve_contained_path(base_dir: str, *parts: str) -> str:
    base_real = os.path.realpath(base_dir)
    target_real = os.path.realpath(os.path.join(base_real, *parts))
    if not target_real.startswith(base_real + os.sep):
        raise RunForbiddenError("Path escapes run directory boundary.")
    return target_real


def _atomic_write_json(path: str, payload: Dict[str, Any]) -> None:
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    tmp_path = f"{path}.tmp.{threading.get_ident()}"
    with open(tmp_path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2, default=str, ensure_ascii=False)
    os.replace(tmp_path, path)


def _read_json(path: str) -> Any:
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def _build_artifact_urls(run_id: str, api_prefix: str = "/api/v1") -> ArtifactUrls:
    base = f"{api_prefix}/runs/{run_id}"
    return ArtifactUrls(
        rfx_public=f"{base}/rfx",
        evaluator_files=f"{base}/files",
        evaluator_zip=f"{base}/bundles/evaluator",
        ground_truth_json=f"{base}/ground-truth",
        ground_truth_zip=f"{base}/bundles/ground-truth",
        complete_zip=f"{base}/bundles/complete",
    )


class BenchmarkRunService:
    """Thread-safe orchestrator for isolated RFx benchmark generation runs."""

    def __init__(self, settings: Optional[AppSettings] = None, api_prefix: str = "/api/v1") -> None:
        self.settings = settings or get_settings()
        self.api_prefix = api_prefix.rstrip("/")
        self.runs_dir = os.path.abspath(self.settings.api_runs_dir)
        os.makedirs(self.runs_dir, exist_ok=True)
        self._lock = threading.Lock()
        self._records: Dict[str, RunRecord] = {}
        self._futures: Dict[str, Future[None]] = {}
        self._executor = ThreadPoolExecutor(
            max_workers=self.settings.api_max_workers,
            thread_name_prefix="rfx-api-worker",
        )

    @property
    def active_jobs(self) -> int:
        """Count currently queued or running generation jobs."""
        with self._lock:
            return sum(1 for r in self._records.values() if r.status in ("queued", "running"))

    def get_presets(self) -> PresetsResponse:
        """Return public generator presets and fixed vendors (no buyer internal notes)."""
        providers = {
            p: self.settings.get_models_for_provider(p)
            for p in ("openai", "gemini", "openrouter", "ollama")
        }
        return PresetsResponse(
            categories=dict(CATEGORY_DEFAULT_SKU_COUNTS),
            trade_sku_counts=list(TRADE_SKU_COUNTS),
            delivery_offices=[o.model_copy(deep=True) for o in DELIVERY_OFFICES.values()],
            packet_types=list(ALL_PACKET_TYPES),
            image_quality_modes=["random", "good", "bad", "combo"],
            edge_case_profiles=["balanced", "hard_adversarial", "clean_template_mix"],
            all_20_edge_cases=dict(ALL_20_EDGE_CASES),
            fixed_vendors=[v.model_copy(deep=True) for v in FIXED_VENDORS],
            llm_providers=providers,
            allowed_upload_extensions=list(ALLOWED_UPLOAD_EXTENSIONS),
            max_vendors=self.settings.api_max_vendors,
            max_upload_bytes=self.settings.api_max_upload_bytes,
        )

    def _run_dir(self, run_id: str) -> str:
        rid = _validate_run_id(run_id)
        return _resolve_contained_path(self.runs_dir, rid)

    def _persist_record(self, record: RunRecord) -> None:
        run_dir = self._run_dir(record.run_id)
        _atomic_write_json(os.path.join(run_dir, MANIFEST_FILENAME), record.model_dump())

    def _update_record(self, run_id: str, **updates: Any) -> RunRecord:
        with self._lock:
            rec = self._records[run_id]
            data = rec.model_dump()
            data.update(updates)
            data["updated_at"] = _utc_now_iso()
            updated = RunRecord.model_validate(data)
            self._records[run_id] = updated
            self._persist_record(updated)
            return updated

    def _validate_upload(self, filename: Optional[str], raw_bytes: Optional[bytes]) -> None:
        if raw_bytes is None:
            return
        if len(raw_bytes) == 0:
            raise ValueError("Uploaded existing-RFx file is empty.")
        if len(raw_bytes) > self.settings.api_max_upload_bytes:
            raise UploadTooLargeError(
                f"Uploaded file exceeds max allowed size of {self.settings.api_max_upload_bytes} bytes."
            )
        ext = os.path.splitext((filename or "").lower())[1]
        if ext not in ALLOWED_UPLOAD_EXTENSIONS:
            raise ValueError(
                f"Unsupported file extension '{ext or '(none)'}'. Allowed: {', '.join(ALLOWED_UPLOAD_EXTENSIONS)}."
            )

    def create_run(
        self,
        config: GenerationConfig,
        *,
        existing_rfx_bytes: Optional[bytes] = None,
        llm_options: Optional[LLMRequestOptions] = None,
        llm_api_key: Optional[str] = None,
        wait: bool = False,
    ) -> RunRecord:
        """Create an isolated run directory and enqueue (or synchronously execute) generation."""
        self._validate_upload(config.existing_rfx_filename, existing_rfx_bytes)
        if config.num_vendors > self.settings.api_max_vendors:
            raise ValueError(
                f"num_vendors ({config.num_vendors}) exceeds API limit ({self.settings.api_max_vendors})."
            )

        run_id = uuid.uuid4().hex
        now = _utc_now_iso()
        run_dir = self._run_dir(run_id)
        os.makedirs(run_dir, exist_ok=True)

        # Sanitized config snapshot: exclude raw text/bytes and never store API keys.
        snapshot = config.model_dump(exclude={"existing_rfx_raw"})
        snapshot["has_existing_rfx_text"] = bool(config.existing_rfx_raw)
        snapshot["has_existing_rfx_upload"] = existing_rfx_bytes is not None
        if llm_options is not None:
            snapshot["llm"] = llm_options.model_dump()

        record = RunRecord(
            run_id=run_id,
            status="queued",
            stage_label="Queued",
            stage_current=0,
            stage_total=7,
            created_at=now,
            updated_at=now,
            config_snapshot=snapshot,
        )
        with self._lock:
            self._records[run_id] = record
            self._persist_record(record)

        # Capture ephemeral key in closure only; never serialize or log it.
        ephemeral_key = (llm_api_key or "").strip() or None
        cfg_copy = config.model_copy(deep=True)
        llm_opts_copy = llm_options.model_copy(deep=True) if llm_options else None

        future = self._executor.submit(
            self._execute_run,
            run_id,
            cfg_copy,
            run_dir,
            existing_rfx_bytes,
            llm_opts_copy,
            ephemeral_key,
        )
        with self._lock:
            self._futures[run_id] = future

        if wait:
            future.result()
            return self.get_run(run_id)
        return record

    def _execute_run(
        self,
        run_id: str,
        config: GenerationConfig,
        run_dir: str,
        existing_rfx_bytes: Optional[bytes],
        llm_options: Optional[LLMRequestOptions],
        ephemeral_api_key: Optional[str],
    ) -> None:
        """Worker executing the 7-stage generator pipeline inside an isolated run directory."""
        llm_client: Optional[UnifiedProcurementLLM] = None
        try:
            self._update_record(run_id, status="running", stage_label="Starting pipeline...", stage_current=0)

            if config.use_ai_enrichment:
                opts = llm_options or LLMRequestOptions()
                model = opts.model or self.settings.get_models_for_provider(opts.provider)[0]
                llm_client = UnifiedProcurementLLM(
                    provider=opts.provider,
                    model=model,
                    api_key=ephemeral_api_key,
                    base_url=opts.base_url,
                )

            def _progress(label: str, step: int, total: int) -> None:
                self._update_record(run_id, stage_label=label, stage_current=step, stage_total=total)

            result = generate_benchmark_dataset(
                config=config,
                target_dir=run_dir,
                existing_rfx_bytes=existing_rfx_bytes,
                llm_client=llm_client,
                progress_cb=_progress,
            )

            summary = RunSummary(
                rfx_id=result.rfx.header.rfx_id,
                title=result.rfx.header.title,
                category=result.rfx.header.category,
                line_item_count=len(result.rfx.line_items),
                questionnaire_count=len(result.rfx.questionnaire),
                vendor_count=len(result.vendor_summaries),
                vendor_summaries=result.vendor_summaries,
                edge_case_coverage=result.edge_case_coverage,
                deferred_edge_cases=result.deferred_edge_cases,
                adversarial_count=len(result.adversarial_records),
                include_ground_truth=result.include_ground_truth,
                artifact_urls=_build_artifact_urls(run_id, self.api_prefix),
            )
            self._update_record(
                run_id,
                status="completed",
                stage_label="Completed",
                stage_current=7,
                stage_total=7,
                completed_at=_utc_now_iso(),
                seed_used=result.seed_used,
                summary=summary.model_dump(),
            )
        except Exception as exc:
            # Never leak stack traces or ephemeral credentials in persisted error messages.
            safe_msg = f"{type(exc).__name__}: generation failed"
            if isinstance(exc, (ValueError, FileNotFoundError)):
                safe_msg = f"{type(exc).__name__}: {str(exc)[:240]}"
            self._update_record(
                run_id,
                status="failed",
                stage_label="Failed",
                completed_at=_utc_now_iso(),
                error_message=safe_msg,
            )
        finally:
            # Release client reference holding ephemeral key immediately.
            llm_client = None
            with self._lock:
                self._futures.pop(run_id, None)

    def get_run(self, run_id: str) -> RunRecord:
        """Fetch run metadata from memory or persisted `run_manifest.json`."""
        rid = _validate_run_id(run_id)
        with self._lock:
            cached = self._records.get(rid)
        if cached is not None:
            return cached
        manifest_path = _resolve_contained_path(self.runs_dir, rid, MANIFEST_FILENAME)
        if not os.path.isfile(manifest_path):
            raise FileNotFoundError(f"Run '{rid}' not found.")
        record = RunRecord.model_validate(_read_json(manifest_path))
        with self._lock:
            self._records[rid] = record
        return record

    def _require_completed_run(self, run_id: str) -> RunRecord:
        record = self.get_run(run_id)
        if record.status != "completed" or record.summary is None:
            raise RunConflictError(f"Run '{record.run_id}' is not completed (status={record.status}).")
        return record

    def list_runs(self, limit: int = 20, offset: int = 0) -> RunListResponse:
        """List known runs sorted newest-first."""
        limit = max(1, min(100, int(limit)))
        offset = max(0, int(offset))
        discovered: Dict[str, RunRecord] = {}
        with self._lock:
            discovered.update(self._records)
        if os.path.isdir(self.runs_dir):
            for entry in os.listdir(self.runs_dir):
                if not RUN_ID_RE.match(entry) or entry in discovered:
                    continue
                mp = os.path.join(self.runs_dir, entry, MANIFEST_FILENAME)
                if os.path.isfile(mp):
                    discovered[entry] = RunRecord.model_validate(_read_json(mp))
        ordered = sorted(discovered.values(), key=lambda r: r.created_at, reverse=True)
        return RunListResponse(runs=ordered[offset : offset + limit], total=len(ordered))

    def delete_run(self, run_id: str) -> bool:
        """Delete a completed or failed run directory from disk."""
        record = self.get_run(run_id)
        if record.status in ("queued", "running"):
            raise RunConflictError(f"Cannot delete active run '{record.run_id}' (status={record.status}).")
        run_dir = self._run_dir(record.run_id)
        if os.path.isdir(run_dir):
            shutil.rmtree(run_dir)
        with self._lock:
            self._records.pop(record.run_id, None)
        return True

    def get_public_rfx(self, run_id: str) -> PublicRfxResponse:
        """Return evaluator-safe RFx JSON (internal reference anchor prices already stripped)."""
        record = self._require_completed_run(run_id)
        run_dir = self._run_dir(record.run_id)
        org_office = _read_json(_resolve_contained_path(run_dir, "rfx", "org_profile_and_office.json"))
        return PublicRfxResponse(
            run_id=record.run_id,
            org_profile=org_office.get("org_profile", {}),
            delivery_office=org_office.get("delivery_office", {}),
            rfx=_read_json(_resolve_contained_path(run_dir, "rfx", "rfx.json")),
            line_items=_read_json(_resolve_contained_path(run_dir, "rfx", "line_items.json")),
            historical_prices=_read_json(_resolve_contained_path(run_dir, "rfx", "historical_prices.json")),
            questionnaire=_read_json(_resolve_contained_path(run_dir, "rfx", "questionnaire.json")),
        )

    def list_evaluator_files(self, run_id: str) -> EvaluatorFilesResponse:
        """List strictly evaluator-safe downloadable files (`rfx/*` + `vendors/vendor_*/*`)."""
        record = self._require_completed_run(run_id)
        run_dir = self._run_dir(record.run_id)
        entries: List[EvaluatorFileEntry] = []

        rfx_dir = _resolve_contained_path(run_dir, "rfx")
        if os.path.isdir(rfx_dir):
            for fn in sorted(os.listdir(rfx_dir)):
                fp = _resolve_contained_path(rfx_dir, fn)
                if os.path.isfile(fp):
                    entries.append(
                        EvaluatorFileEntry(
                            scope="rfx",
                            filename=fn,
                            size_bytes=os.path.getsize(fp),
                            download_url=f"{self.api_prefix}/runs/{record.run_id}/files/rfx/{fn}",
                        )
                    )

        for vs in record.summary.vendor_summaries:  # type: ignore[union-attr]
            v_dir = _resolve_contained_path(run_dir, "vendors", vs.folder_name)
            if not os.path.isdir(v_dir):
                continue
            for fn in sorted(vs.files):
                if fn in FORBIDDEN_EVALUATOR_NAMES:
                    continue
                fp = _resolve_contained_path(v_dir, fn)
                if os.path.isfile(fp):
                    entries.append(
                        EvaluatorFileEntry(
                            scope=vs.folder_name,
                            filename=fn,
                            size_bytes=os.path.getsize(fp),
                            download_url=f"{self.api_prefix}/runs/{record.run_id}/files/{vs.folder_name}/{fn}",
                        )
                    )
        return EvaluatorFilesResponse(run_id=record.run_id, files=entries)

    def resolve_evaluator_file(self, run_id: str, scope: str, filename: str) -> str:
        """Resolve one evaluator-safe file path, rejecting traversal and scoring artifacts."""
        record = self._require_completed_run(run_id)
        clean_scope = _validate_filename_token(scope)
        clean_name = _validate_filename_token(filename)
        if clean_name in FORBIDDEN_EVALUATOR_NAMES:
            raise RunForbiddenError("Requested file is restricted from evaluator-safe access.")

        run_dir = self._run_dir(record.run_id)
        allowed_vendor_folders = {vs.folder_name for vs in record.summary.vendor_summaries}  # type: ignore[union-attr]

        if clean_scope == "rfx":
            path = _resolve_contained_path(run_dir, "rfx", clean_name)
        elif clean_scope in allowed_vendor_folders:
            path = _resolve_contained_path(run_dir, "vendors", clean_scope, clean_name)
        else:
            raise RunForbiddenError(f"Scope '{clean_scope}' is not permitted on evaluator-safe routes.")

        if not os.path.isfile(path):
            raise FileNotFoundError(f"File '{clean_scope}/{clean_name}' not found.")
        return path

    def resolve_bundle_path(
        self,
        run_id: str,
        bundle_kind: Literal["evaluator", "ground_truth", "complete"],
    ) -> str:
        """Resolve path to one of the 3 separated ZIP bundles."""
        record = self._require_completed_run(run_id)
        zip_name = BUNDLE_FILENAMES[bundle_kind]
        path = _resolve_contained_path(self._run_dir(record.run_id), zip_name)
        if not os.path.isfile(path):
            raise FileNotFoundError(f"Bundle '{zip_name}' not available for run '{record.run_id}'.")
        return path

    def get_ground_truth(self, run_id: str, section: GroundTruthSection) -> GroundTruthResponse:
        """Load one scoring-only ground-truth or buyer-notes JSON section."""
        record = self._require_completed_run(run_id)
        rel = GROUND_TRUTH_RELPATHS[section]
        path = _resolve_contained_path(self._run_dir(record.run_id), rel)
        if not os.path.isfile(path):
            raise FileNotFoundError(f"Section '{section}' not available for run '{record.run_id}'.")
        return GroundTruthResponse(run_id=record.run_id, section=section, data=_read_json(path))

    def prune_expired_runs(self, max_age_hours: Optional[int] = None) -> PruneRunsResponse:
        """Remove completed or failed runs older than `max_age_hours`."""
        ttl_hours = self.settings.api_run_ttl_hours if max_age_hours is None else max(1, int(max_age_hours))
        cutoff = datetime.now(timezone.utc) - timedelta(hours=ttl_hours)
        pruned: List[str] = []
        listing = self.list_runs(limit=100, offset=0)
        for rec in listing.runs:
            if rec.status in ("queued", "running"):
                continue
            try:
                created = datetime.fromisoformat(rec.created_at)
                if created.tzinfo is None:
                    created = created.replace(tzinfo=timezone.utc)
            except ValueError:
                continue
            if created < cutoff:
                self.delete_run(rec.run_id)
                pruned.append(rec.run_id)
        return PruneRunsResponse(pruned_run_ids=pruned, pruned_count=len(pruned))

    def shutdown(self) -> None:
        """Gracefully shut down background worker pool."""
        self._executor.shutdown(wait=False)
