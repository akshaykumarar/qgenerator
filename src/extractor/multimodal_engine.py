"""Unified Multimodal Extraction and Normalization Engine."""
import os
import time
from typing import Dict, List, Optional, Any
from src.config.settings import get_settings
from src.models.schemas import VendorBidResponse
from src.extractor.local_parsers import (
    parse_vendor1_excel,
    parse_vendor2_pdf,
    parse_vendor3_docx,
    parse_vendor4_photo,
    parse_vendor5_email,
)


class MultimodalExtractionEngine:
    """Orchestrates extraction across Excel, PDF, DOCX, Images, and Emails."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        usd_inr_rate: Optional[float] = None,
    ):
        """Initialize extraction engine without silently persisting or reading env API keys."""
        settings = get_settings()
        self.usd_inr_rate = usd_inr_rate if usd_inr_rate is not None else settings.usd_inr_rate
        self.model = model or settings.ai_model
        self._has_ephemeral_key = bool(api_key and api_key.strip())

    def extract_all_vendors(
        self,
        dataset_dir: str = "./vendor_dataset",
        active_skus: Optional[List[Dict[str, Any]]] = None,
        active_vendors: Optional[Dict[str, str]] = None,
    ) -> Dict[str, VendorBidResponse]:
        """Parse all 5 vendor files in dataset directory into normalized VendorBidResponse structures."""
        results: Dict[str, VendorBidResponse] = {}
        v4_hint = active_vendors.get("vendor_4") if active_vendors else None

        file_map = {
            "vendor_1": ("vendor1_alpha_pack_custom_excel.xlsx", lambda p: parse_vendor1_excel(p, skus=active_skus)),
            "vendor_2": ("vendor2_beta_box_clean_table.pdf", lambda p: parse_vendor2_pdf(p, skus=active_skus)),
            "vendor_3": ("vendor3_gamma_packaging_prose.docx", lambda p: parse_vendor3_docx(p, skus=active_skus)),
            "vendor_4": ("vendor4_delta_angled_ratecard.png", lambda p: parse_vendor4_photo(p, skus=active_skus, vendor_name_hint=v4_hint)),
            "vendor_5": ("vendor5_epsilon_global_raw_email.txt", lambda p: parse_vendor5_email(p, usd_inr_rate=self.usd_inr_rate, skus=active_skus)),
        }

        for vendor_id, (fname, local_parser) in file_map.items():
            fpath = os.path.join(dataset_dir, fname)
            t_start = time.time()

            if not os.path.exists(fpath):
                continue

            try:
                bid_res = local_parser(fpath)
                bid_res.extraction_time_ms = round((time.time() - t_start) * 1000, 2)
                results[vendor_id] = bid_res
            except Exception as exc:
                bid_res = VendorBidResponse(
                    vendor_id=vendor_id,
                    vendor_name=f"Vendor {vendor_id}",
                    source_filename=fname,
                    source_format="Unknown",
                    total_items_quoted=0,
                    parsing_status=f"Error: {str(exc)}",
                    extraction_time_ms=round((time.time() - t_start) * 1000, 2),
                )
                results[vendor_id] = bid_res

        return results
