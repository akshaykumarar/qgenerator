"""Domain MCP Server for RFx Quote Dataset Studio (MCP SDK v2 `MCPServer`).

Lets any MCP-compatible agent (Antigravity, Claude Code, Claude Desktop, Cursor, etc.)
discover presets, generate isolated RFx benchmark datasets, inspect vendor packets,
and (optionally) fetch exact-Decimal ground truth — without fragile UI widget clicking.

Transports:
- `stdio` (default — recommended for Antigravity / Claude / Cursor):
    .venv/bin/python -m src.api.mcp_server
- `streamable-http` (remote HTTP MCP server):
    .venv/bin/python -m src.api.mcp_server --transport streamable-http --host 127.0.0.1 --port 8001

Evaluator-only safety mode:
    Set `MCP_ENABLE_SCORING_TOOLS=false` to omit `get_ground_truth_section` completely
    when attaching an agent that is being evaluated on the generated dataset.
"""
from __future__ import annotations

import argparse
import os
from typing import Any, Dict, List, Literal, Optional

from mcp.server.mcpserver import MCPServer

from src.api.schemas import GroundTruthSection
from src.api.service import BenchmarkRunService
from src.models.rfx_benchmark_schemas import (
    EdgeCaseProfile,
    GenerationConfig,
    GenerationMode,
    ImageQuality,
    PacketType,
)


def _scoring_tools_enabled(explicit: Optional[bool] = None) -> bool:
    if explicit is not None:
        return explicit
    raw = os.environ.get("MCP_ENABLE_SCORING_TOOLS", "true").strip().lower()
    return raw not in {"0", "false", "no", "off"}


def create_mcp_server(
    service: Optional[BenchmarkRunService] = None,
    enable_scoring_tools: Optional[bool] = None,
) -> MCPServer:
    """Build and configure the domain MCPServer instance."""
    run_service = service or BenchmarkRunService(api_prefix="/api/v1")
    allow_scoring = _scoring_tools_enabled(enable_scoring_tools)

    mcp = MCPServer(
        name="rfx-quote-dataset-studio",
        title="RFx Quote Dataset Studio",
        description=(
            "Generate realistic B2B procurement RFx packages, heterogeneous multi-artifact "
            "vendor quote packets, isolated adversarial fixtures, and exact-Decimal ground truth."
        ),
        instructions=(
            "Use `list_rfx_presets` first to discover valid offices, categories, packet types, "
            "and fixed vendors. Call `generate_rfx_benchmark` to create an isolated run, then "
            "inspect outputs via `list_evaluator_files` and `get_public_rfx`."
        ),
    )

    @mcp.tool()
    def list_rfx_presets() -> Dict[str, Any]:
        """List categories, natural trade SKU counts, delivery offices, packet types, 20 edge cases, and 10 fixed vendors (no buyer notes)."""
        return run_service.get_presets().model_dump()

    @mcp.tool()
    def generate_rfx_benchmark(
        num_vendors: int = 5,
        mode: GenerationMode = "new_rfx_and_quotes",
        category: str = "Corrugated Packaging",
        sku_count: Optional[int] = None,
        delivery_office_code: str = "BLR-HQ",
        use_fixed_vendors: bool = True,
        edge_case_profile: EdgeCaseProfile = "balanced",
        packet_mix_mode: Literal["random", "custom"] = "random",
        selected_packet_types: Optional[List[PacketType]] = None,
        image_quality_mode: ImageQuality = "random",
        include_adversarial: bool = True,
        include_ground_truth: bool = True,
        feedback_prompt: str = "",
        seed: Optional[int] = None,
        existing_rfx_raw: Optional[str] = None,
        existing_rfx_filename: Optional[str] = None,
        wait_for_completion: bool = True,
    ) -> Dict[str, Any]:
        """Generate an isolated RFx benchmark run in `vendor_dataset/api_runs/<run_id>/`.

        Returns metadata, vendor summaries, edge-case coverage, and API download paths
        (never dumps raw ZIP bytes into model context).
        """
        cfg = GenerationConfig(
            mode=mode,
            num_vendors=num_vendors,
            use_fixed_vendors=use_fixed_vendors,
            category=category,
            sku_count=sku_count,
            delivery_office_code=delivery_office_code,
            edge_case_profile=edge_case_profile,
            packet_mix_mode=packet_mix_mode,
            selected_packet_types=selected_packet_types or [],
            image_quality_mode=image_quality_mode,
            include_adversarial=include_adversarial,
            include_ground_truth=include_ground_truth,
            feedback_prompt=feedback_prompt,
            seed=seed,
            existing_rfx_raw=existing_rfx_raw,
            existing_rfx_filename=existing_rfx_filename,
        )
        record = run_service.create_run(config=cfg, wait=wait_for_completion)
        return record.model_dump()

    @mcp.tool()
    def get_run_status(run_id: str) -> Dict[str, Any]:
        """Get status, 7-stage progress, summary, and typed artifact URLs for a run."""
        return run_service.get_run(run_id).model_dump()

    @mcp.tool()
    def list_runs(limit: int = 20, offset: int = 0) -> Dict[str, Any]:
        """List recent isolated benchmark runs sorted newest-first."""
        return run_service.list_runs(limit=limit, offset=offset).model_dump()

    @mcp.tool()
    def get_public_rfx(run_id: str) -> Dict[str, Any]:
        """Return evaluator-safe RFx JSON (internal reference anchor prices stripped)."""
        return run_service.get_public_rfx(run_id).model_dump()

    @mcp.tool()
    def list_evaluator_files(run_id: str) -> Dict[str, Any]:
        """List strictly evaluator-safe downloadable files (`rfx/*` and `vendors/vendor_*/*`)."""
        return run_service.list_evaluator_files(run_id).model_dump()

    if allow_scoring:

        @mcp.tool()
        def get_ground_truth_section(run_id: str, section: GroundTruthSection = "line_truth") -> Dict[str, Any]:
            """Scoring-only tool: read exact-Decimal ground truth, qualification verdicts, scenarios, manifests, or buyer notes."""
            return run_service.get_ground_truth(run_id, section).model_dump()

    return mcp


def main() -> None:
    """CLI entry point for launching the RFx Quote Dataset Studio MCP server."""
    parser = argparse.ArgumentParser(description="Run the RFx Quote Dataset Studio MCP server.")
    parser.add_argument("--transport", choices=["stdio", "streamable-http"], default="stdio")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8001)
    parser.add_argument(
        "--evaluator-only",
        action="store_true",
        help="Disable scoring-only ground-truth tools for safe evaluator-agent mounting.",
    )
    args = parser.parse_args()

    server = create_mcp_server(enable_scoring_tools=False if args.evaluator_only else None)
    if args.transport == "streamable-http":
        server.run(transport="streamable-http", host=args.host, port=args.port)
    else:
        server.run(transport="stdio")


if __name__ == "__main__":
    main()
