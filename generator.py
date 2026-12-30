"""CLI Entry Point for the Realistic B2B RFx & Heterogeneous Vendor Quote Generator."""
from __future__ import annotations

import argparse
import os
from typing import List

from src.generator.benchmark_generator import generate_benchmark_dataset
from src.generator.packet_planner import ALL_PACKET_TYPES
from src.models.rfx_benchmark_schemas import GenerationConfig, PacketType


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Generate realistic B2B RFx packages, heterogeneous vendor quote packets, adversarial fixtures & separated ground truth."
    )
    parser.add_argument("--mode", choices=["new_rfx_and_quotes", "quotes_for_existing_rfx"], default="new_rfx_and_quotes")
    parser.add_argument("--num-vendors", type=int, default=5, help="Number of vendors (>= 1, no upper limit).")
    parser.add_argument("--new-vendors", action="store_true", help="Synthesize brand-new vendors instead of reusing the 10 hardcoded vendors.")
    parser.add_argument("--category", default="Corrugated Packaging")
    parser.add_argument("--office", default="BLR-HQ", help="Delivery office preset: BLR-HQ, MYS-PL, MUM-RO, CHE-PW.")
    parser.add_argument("--sku-count", type=int, default=None, help="Natural trade SKU count (default depends on category, e.g., 25).")
    parser.add_argument("--edge-profile", choices=["balanced", "hard_adversarial", "clean_template_mix"], default="balanced")
    parser.add_argument("--packet-mix", default="random", help="'random' or comma-separated packet types.")
    parser.add_argument("--image-quality", choices=["random", "good", "bad", "combo"], default="random")
    parser.add_argument("--existing-rfx", default=None, help="Path to existing RFx file (JSON/CSV/MD/XLSX/DOCX/PDF/TXT).")
    parser.add_argument("--feedback", default="", help="Optional informal feedback prompt.")
    parser.add_argument("--seed", type=int, default=None)
    parser.add_argument("--output-dir", default="./vendor_dataset")
    parser.add_argument("--no-adversarial", action="store_true")
    parser.add_argument("--no-ground-truth", action="store_true")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    existing_bytes = None
    existing_name = None
    if args.existing_rfx and os.path.exists(args.existing_rfx):
        with open(args.existing_rfx, "rb") as f:
            existing_bytes = f.read()
        existing_name = os.path.basename(args.existing_rfx)

    selected_types: List[PacketType] = []
    mix_mode = "random"
    if args.packet_mix.lower().strip() != "random":
        mix_mode = "custom"
        for tok in args.packet_mix.split(","):
            t = tok.strip()
            if t in ALL_PACKET_TYPES:
                selected_types.append(t)  # type: ignore[arg-type]

    cfg = GenerationConfig(
        mode=args.mode,
        num_vendors=args.num_vendors,
        use_fixed_vendors=not args.new_vendors,
        category=args.category,
        sku_count=args.sku_count,
        delivery_office_code=args.office,
        edge_case_profile=args.edge_profile,
        packet_mix_mode=mix_mode,  # type: ignore[arg-type]
        selected_packet_types=selected_types,
        image_quality_mode=args.image_quality,
        include_adversarial=not args.no_adversarial,
        include_ground_truth=not args.no_ground_truth,
        feedback_prompt=args.feedback,
        seed=args.seed,
        existing_rfx_filename=existing_name,
    )
    res = generate_benchmark_dataset(cfg, target_dir=args.output_dir, existing_rfx_bytes=existing_bytes)
    print(f"Generated RFx '{res.rfx.header.rfx_id}' ({len(res.rfx.line_items)} lines) + {len(res.vendor_summaries)} vendor packets in {res.output_dir} (seed={res.seed_used}):")
    for s in res.vendor_summaries:
        iq = f" [img={s.image_quality}]" if s.image_quality else ""
        print(f" - {s.vendor_code} {s.vendor_name} ({s.route_type}) -> {s.packet_type}{iq} ({len(s.files)} files)")
    print(f"ZIP (Evaluator-safe): {res.zip_rfx_and_vendors_path}")
    print(f"ZIP (Ground truth):   {res.zip_ground_truth_path}")
    print(f"ZIP (Complete):       {res.zip_complete_path}")


if __name__ == "__main__":
    main()
