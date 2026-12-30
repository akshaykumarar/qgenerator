"""Pydantic V2 request/response contracts for the Agent API and MCP server.

All schemas carry clear descriptions for OpenAPI 3.1 and MCP tool discovery.
Zero-leakage rule: buyer internal notes and API keys are never exposed in public schemas
or persisted in run manifests.
"""
from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field

from src.models.rfx_benchmark_schemas import (
    DeliveryOffice,
    GeneratedVendorSummary,
    GenerationConfig,
    VendorMasterProfile,
)

RunStatus = Literal["queued", "running", "completed", "failed"]
GroundTruthSection = Literal[
    "line_truth",
    "qualification_truth",
    "optimal_scenarios",
    "edge_case_manifest",
    "adversarial_manifest",
    "vendor_notes",
]


class HealthResponse(BaseModel):
    """Liveness and runtime capacity summary."""

    status: Literal["ok"] = "ok"
    service: str = "rfx-quote-dataset-studio-api"
    version: str = "1.0.0"
    active_jobs: int = Field(ge=0, description="Number of currently queued or running generation jobs")
    max_workers: int = Field(ge=1, description="Configured worker thread pool size")
    runs_dir: str = Field(description="Isolated root directory for API/MCP runs")


class PresetsResponse(BaseModel):
    """Public generator presets, options, and fixed vendor registry (no buyer internal notes)."""

    categories: Dict[str, int] = Field(description="Category names mapped to natural default SKU counts")
    trade_sku_counts: List[int] = Field(description="Allowed natural B2B trade SKU counts")
    delivery_offices: List[DeliveryOffice] = Field(description="Built-in delivery plant/office presets")
    packet_types: List[str] = Field(description="Supported heterogeneous vendor packet types")
    image_quality_modes: List[str] = Field(description="Supported rate-card image quality modes")
    edge_case_profiles: List[str] = Field(description="Supported edge-case injection profiles")
    all_20_edge_cases: Dict[str, str] = Field(description="Canonical edge-case codes and descriptions")
    fixed_vendors: List[VendorMasterProfile] = Field(
        description="Public profiles for the 10 hardcoded fixed vendors (internal buyer notes excluded)"
    )
    llm_providers: Dict[str, List[str]] = Field(description="Supported LLM providers and default model catalogs")
    allowed_upload_extensions: List[str] = Field(description="Allowed extensions for existing-RFx upload")
    max_vendors: int = Field(description="Maximum vendors allowed per API request")
    max_upload_bytes: int = Field(description="Maximum upload size in bytes")


class LLMRequestOptions(BaseModel):
    """Non-secret per-request LLM routing options (API key passed via X-LLM-API-Key header only)."""

    provider: Literal["openai", "gemini", "openrouter", "ollama"] = Field(
        default="openai",
        description="LLM provider identifier when use_ai_enrichment=true",
    )
    model: Optional[str] = Field(
        default=None,
        description="Optional model override; defaults to provider catalog head",
    )
    base_url: Optional[str] = Field(
        default=None,
        description="Optional OpenAI-compatible endpoint override (e.g. local Ollama URL)",
    )


class CreateRunRequest(BaseModel):
    """Request payload to start a benchmark dataset generation run."""

    config: GenerationConfig = Field(
        default_factory=GenerationConfig,
        description="Benchmark generation parameters",
    )
    llm: Optional[LLMRequestOptions] = Field(
        default=None,
        description="Optional non-secret LLM provider/model config; pass key via X-LLM-API-Key header",
    )
    wait: bool = Field(
        default=False,
        description="If true, wait for generation completion before returning (useful for small runs)",
    )


class ArtifactUrls(BaseModel):
    """Typed relative API links separated into evaluator-safe and scoring-only routes."""

    rfx_public: str = Field(description="Evaluator-safe JSON RFx package (anchor prices stripped)")
    evaluator_files: str = Field(description="Evaluator-safe downloadable file listing")
    evaluator_zip: str = Field(description="Evaluator-safe RFx_and_Vendor_Packets.zip")
    ground_truth_json: str = Field(description="Scoring-only ground-truth JSON route (may require X-Scoring-Key)")
    ground_truth_zip: str = Field(description="Scoring-only Ground_Truth_and_Notes.zip")
    complete_zip: str = Field(description="Complete bundle ZIP including adversarial/ and ground_truth/")


class RunSummary(BaseModel):
    """Compact metadata summary returned once generation completes."""

    rfx_id: str
    title: str
    category: str
    line_item_count: int
    questionnaire_count: int
    vendor_count: int
    vendor_summaries: List[GeneratedVendorSummary]
    edge_case_coverage: Dict[str, List[str]]
    deferred_edge_cases: List[str]
    adversarial_count: int
    include_ground_truth: bool
    artifact_urls: ArtifactUrls


class RunRecord(BaseModel):
    """Persisted manifest for one isolated benchmark generation run (zero secrets)."""

    run_id: str = Field(description="32-character hex UUID identifying this isolated run")
    status: RunStatus
    stage_label: str = Field(default="Queued")
    stage_current: int = Field(default=0, ge=0)
    stage_total: int = Field(default=7, ge=1)
    created_at: str
    updated_at: str
    completed_at: Optional[str] = None
    seed_used: Optional[int] = None
    error_message: Optional[str] = None
    config_snapshot: Dict[str, Any] = Field(
        default_factory=dict,
        description="Sanitized generation configuration (no uploaded raw bytes, no API keys)",
    )
    summary: Optional[RunSummary] = None


class RunListResponse(BaseModel):
    """Paginated list of recent runs."""

    runs: List[RunRecord]
    total: int


class EvaluatorFileEntry(BaseModel):
    """One evaluator-safe downloadable artifact inside a run."""

    scope: str = Field(description="'rfx' or vendor folder name (e.g. 'vendor_1_kaveri_corrugators')")
    filename: str
    size_bytes: int
    download_url: str


class EvaluatorFilesResponse(BaseModel):
    """All evaluator-safe files for a completed run (excludes GT, buyer notes, adversarial)."""

    run_id: str
    files: List[EvaluatorFileEntry]


class PublicRfxResponse(BaseModel):
    """Evaluator-safe RFx JSON payload (internal reference anchor prices stripped)."""

    run_id: str
    org_profile: Dict[str, Any]
    delivery_office: Dict[str, Any]
    rfx: Dict[str, Any]
    line_items: List[Dict[str, Any]]
    historical_prices: List[Dict[str, Any]]
    questionnaire: List[Dict[str, Any]]


class GroundTruthResponse(BaseModel):
    """Scoring-only ground-truth section response."""

    run_id: str
    section: GroundTruthSection
    data: Any


class DeleteRunResponse(BaseModel):
    """Confirmation payload after deleting a run directory."""

    run_id: str
    deleted: bool


class PruneRunsResponse(BaseModel):
    """Summary of expired runs removed by retention cleanup."""

    pruned_run_ids: List[str]
    pruned_count: int
