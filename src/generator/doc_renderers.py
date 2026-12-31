"""Heterogeneous Multi-Artifact Vendor Document Renderers.

Renders authentic B2B vendor response packets spanning corporate templates down to
old-school local wholesalers:
- Standard 4-tab filled Excel (.xlsx)
- Chaotic custom Excel (.xlsx) with mixed units, [HIDDEN_ROW], subtotal, dupes & conflicts
- Vector PDF quote + multi-rule rate-card PDF + valid/expired PDF certificates (ISO_9001, ECT_TEST, FSC)
- Word (.docx) proposal & commercial terms addendum
- Clean inline email (.eml) & casual old-school email (.eml) with typos/shorthand/Hinglish tone
- Image realism engine ('good' | 'bad' | 'combo'):
    - good: crisp flat high-res scan
    - bad: skewed phone photo, uneven lighting shadow vignette, mild blur, JPEG grain, red stamp & handwritten markup
    - combo: clean digital page 1 + bad angled phone photo page 2

ZERO-LEAKAGE GUARANTEE: Every function accepts ONLY stripped VendorRenderPayload /
public quote dicts — never ground_truth, never expected INR normalized values, never buyer notes.
"""
from __future__ import annotations

import io
import os
import random
from datetime import date, timedelta
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from docx import Document
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import HRFlowable, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from decimal import Decimal
from src.generator.pricing_math import D, format_currency_str, q_display
from src.models.rfx_benchmark_schemas import CertStatus, VendorRenderPayload


# ---------------------------------------------------------------------------
# FONT & IMAGE HELPERS (reuses proven cross-platform TrueType loading)
# ---------------------------------------------------------------------------
def _load_font(size: int = 20, bold: bool = False) -> ImageFont.ImageFont:
    candidates = (
        [
            "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
            "/Library/Fonts/Arial Bold.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        ]
        if bold
        else [
            "/System/Library/Fonts/Supplemental/Arial.ttf",
            "/Library/Fonts/Arial.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        ]
    )
    for p in candidates:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size=size)
            except OSError:
                continue
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def _wrap_text(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.ImageFont, max_w: int) -> List[str]:
    words = text.split()
    if not words:
        return [""]
    lines: List[str] = []
    cur = words[0]
    for w in words[1:]:
        cand = f"{cur} {w}"
        bb = draw.textbbox((0, 0), cand, font=font)
        if bb[2] - bb[0] <= max_w:
            cur = cand
        else:
            lines.append(cur)
            cur = w
    lines.append(cur)
    return lines


def _pdf_safe(text: str) -> str:
    """Replace glyphs missing from standard ReportLab Helvetica (₹, €) with ASCII tags."""
    return (
        str(text)
        .replace("₹", "INR ")
        .replace("€", "EUR ")
        .replace("—", "-")
        .replace("–", "-")
        .replace("’", "'")
        .replace("“", '"')
        .replace("”", '"')
    )


def _apply_bad_photo_effect(img: Image.Image, rng: random.Random) -> Image.Image:
    """Apply realistic smartphone photo degradation while staying OCR-legible.

    Bounded degradations: skew 2-5%, uneven warm shadow gradient, mild Gaussian blur
    (radius <= 1.0), slight grain, and JPEG compression artifact pass (quality 45-62).
    """
    w, h = img.size
    arr = np.array(img, dtype=np.float32)

    # Diagonal uneven lighting shadow gradient (simulates desk lamp / phone shadow)
    yy, xx = np.mgrid[0:h, 0:w]
    grad = 0.78 + 0.24 * (1.0 - (0.65 * xx / w + 0.35 * yy / h))
    arr = np.clip(arr * grad[..., None], 0, 255)

    # Subtle sensor grain
    noise = rng.random()
    rng_np = np.random.default_rng(int(noise * 1_000_000))
    arr = np.clip(arr + rng_np.normal(0, 4.5, arr.shape), 0, 255).astype(np.uint8)
    degraded = Image.fromarray(arr)

    # Perspective tilt simulating angled handheld phone shot
    skew_l = int(w * rng.uniform(0.025, 0.055))
    skew_r = int(w * rng.uniform(0.945, 0.985))
    top_l = int(h * rng.uniform(0.02, 0.05))
    top_r = int(h * rng.uniform(0.01, 0.035))
    bot_l = int(h * rng.uniform(0.955, 0.985))
    bot_r = int(h * rng.uniform(0.935, 0.975))

    src_pts = [(0, 0), (w, 0), (w, h), (0, h)]
    dst_pts = [(skew_l, top_l), (skew_r, top_r), (int(w * 0.98), bot_r), (int(w * 0.015), bot_l)]

    matrix = []
    for p1, p2 in zip(dst_pts, src_pts):
        matrix.append([p1[0], p1[1], 1, 0, 0, 0, -p2[0] * p1[0], -p2[0] * p1[1]])
        matrix.append([0, 0, 0, p1[0], p1[1], 1, -p2[1] * p1[0], -p2[1] * p1[1]])
    coeffs = np.linalg.solve(np.array(matrix, dtype=float), np.array(src_pts).reshape(8, 1)).flatten()

    warped = degraded.transform((w, h), Image.PERSPECTIVE, coeffs, Image.BICUBIC, fillcolor=(46, 44, 42))
    blurred = warped.filter(ImageFilter.GaussianBlur(radius=rng.uniform(0.45, 0.9)))
    contrasted = ImageEnhance.Contrast(blurred).enhance(0.90)
    tinted = ImageEnhance.Color(contrasted).enhance(0.85)

    # Round-trip JPEG compression to mimic WhatsApp / mobile forwarded image
    buf = io.BytesIO()
    tinted.save(buf, format="JPEG", quality=rng.randint(46, 62))
    buf.seek(0)
    return Image.open(buf).convert("RGB")


def _render_rate_card_page(
    payload: VendorRenderPayload,
    rows: List[Dict[str, Any]],
    part_label: str,
    quality: str,
    rng: random.Random,
    include_rules_box: bool = True,
) -> Image.Image:
    """Render one rate-card page as either crisp 'good' scan or degraded 'bad' phone snap."""
    w, h = 1520, 1180
    bg = (252, 251, 248) if quality == "good" else (243, 238, 226)
    img = Image.new("RGB", (w, h), color=bg)
    draw = ImageDraw.Draw(img)

    f_title = _load_font(27, bold=True)
    f_sub = _load_font(17, bold=False)
    f_hdr = _load_font(18, bold=True)
    f_row = _load_font(17, bold=False)
    f_note = _load_font(16, bold=True)

    header_col = (28, 30, 38) if quality == "good" else (48, 56, 74)
    draw.rectangle([(40, 30), (w - 40, 120)], fill=header_col)
    draw.text((64, 44), f"{payload.vendor.name.upper()} — RATE CARD [{part_label}]", fill=(255, 255, 255), font=f_title)
    draw.text(
        (64, 84),
        f"Ref: {payload.quote_ref}  |  Date: {payload.quote_date}  |  Currency: {payload.vendor.default_currency}  |  {payload.vendor.origin_city}",
        fill=(215, 220, 235),
        font=f_sub,
    )

    y = 140
    if include_rules_box:
        draw.rectangle([(40, y), (w - 40, y + 62)], fill=(255, 248, 220), outline=(210, 180, 95), width=2)
        draw.text(
            (58, y + 10),
            "RATE RULES: 3-Ply Plain Rs. 68/kg  |  5-Ply Plain Rs. 72/kg  |  Printed +Rs. 6/kg  |  Die-Cut +Rs. 8/kg",
            fill=(95, 62, 0),
            font=f_note,
        )
        draw.text(
            (58, y + 34),
            "GST extra as applicable. Loading/unloading & local transport extra unless stated FOR plant.",
            fill=(110, 80, 20),
            font=f_sub,
        )
        y += 78

    col_x = {"code": 58, "desc": 162, "qty": 825, "rate": 935, "basis": 1275}
    desc_w = col_x["qty"] - col_x["desc"] - 18
    rate_w = col_x["basis"] - col_x["rate"] - 18

    draw.rectangle([(40, y), (w - 40, y + 38)], fill=(228, 233, 242))
    draw.text((col_x["code"], y + 8), "Item", fill=(20, 24, 34), font=f_hdr)
    draw.text((col_x["desc"], y + 8), "Description", fill=(20, 24, 34), font=f_hdr)
    draw.text((col_x["qty"], y + 8), "Qty", fill=(20, 24, 34), font=f_hdr)
    draw.text((col_x["rate"], y + 8), "Rate", fill=(20, 24, 34), font=f_hdr)
    draw.text((col_x["basis"], y + 8), "Unit Basis", fill=(20, 24, 34), font=f_hdr)
    y += 42

    for idx, ln in enumerate(rows):
        wrapped = _wrap_text(draw, str(ln["description"]), f_row, desc_w)
        wrapped_rate = _wrap_text(draw, _pdf_safe(ln["raw_price_str"]), f_row, rate_w)
        n_lines = max(1, min(2, max(len(wrapped), len(wrapped_rate))))
        row_h = max(44, n_lines * 22 + 16)
        if y + row_h > h - 125:
            break
        if idx % 2 == 1:
            draw.rectangle([(40, y), (w - 40, y + row_h)], fill=(244, 246, 250) if quality == "good" else (236, 231, 219))
        draw.text((col_x["code"], y + 10), str(ln["item_code"]), fill=(24, 28, 36), font=f_row)
        for li, line_txt in enumerate(wrapped[:2]):
            draw.text((col_x["desc"], y + 8 + li * 22), line_txt, fill=(24, 28, 36), font=f_row)
        draw.text((col_x["qty"], y + 10), f"{ln['annual_qty']:,}", fill=(24, 28, 36), font=f_row)
        for ri, rline in enumerate(wrapped_rate[:2]):
            draw.text((col_x["rate"], y + 8 + ri * 22), rline, fill=(24, 28, 36), font=f_row)
        draw.text((col_x["basis"], y + 10), str(ln.get("raw_unit_basis") or "-"), fill=(45, 50, 62), font=f_row)
        draw.line([(40, y + row_h), (w - 40, y + row_h)], fill=(205, 210, 220), width=1)
        y += row_h

    # Old-school rubber stamp & circled note on bad images
    if quality == "bad":
        draw.ellipse([(w - 310, h - 185), (w - 75, h - 55)], outline=(170, 35, 35), width=4)
        draw.text((w - 275, h - 140), "ORIGINAL RATE", fill=(170, 35, 35), font=_load_font(18, bold=True))
        draw.text((w - 262, h - 110), "SUBJECT TO GST", fill=(170, 35, 35), font=_load_font(14, bold=True))
        draw.text((64, h - 98), "* Call before PO - paper rate changing weekly! No return on custom print.", fill=(35, 55, 145), font=_load_font(18, bold=True))

    draw.rectangle([(40, h - 62), (w - 40, h - 22)], fill=(235, 238, 244))
    draw.text(
        (58, h - 50),
        f"Payment: {payload.packet_spec.quoted_payment_terms_raw or 'Net 30'}  |  Lead Time: {payload.packet_spec.quoted_lead_time_raw or 'TBC'}  |  Validity: {payload.packet_spec.quoted_validity_raw or 'Not specified'}",
        fill=(45, 52, 65),
        font=f_sub,
    )

    if quality == "bad":
        return _apply_bad_photo_effect(img, rng)
    return img


# ---------------------------------------------------------------------------
# EXCEL RENDERERS (Standard 4-Tab & Messy Custom)
# ---------------------------------------------------------------------------
def _write_filled_standard_xlsx(payload: VendorRenderPayload, out_path: str) -> str:
    wb = openpyxl.Workbook()
    hdr_fill = PatternFill(start_color="1C1C1E", end_color="1C1C1E", fill_type="solid")
    hdr_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")

    ws_inst = wb.active
    ws_inst.title = "Instructions"
    ws_inst.append([f"{payload.rfx_header.title} — Completed Vendor Submission"])
    ws_inst.append([f"Submitted by: {payload.vendor.name} ({payload.vendor.vendor_code})"])
    ws_inst.append([f"Quote Ref: {payload.quote_ref} | Date: {payload.quote_date}"])

    ws_info = wb.create_sheet("Vendor Info & Terms")
    ws_info.append(["Field", "Vendor Entry"])
    for c in ws_info[1]:
        c.fill, c.font = hdr_fill, hdr_font
    spec = payload.packet_spec
    info_rows = [
        ("Vendor Legal Name", payload.vendor.name),
        ("Vendor Code", payload.vendor.vendor_code),
        ("Contact Name", payload.vendor.contact_name),
        ("Email", payload.vendor.email),
        ("Phone", payload.vendor.phone),
        ("Dispatch City", payload.vendor.origin_city),
        ("Dispatch State", payload.vendor.origin_state),
        ("Dispatch Country", payload.vendor.origin_country),
        ("GSTIN / Tax ID", payload.vendor.gstin or "N/A (Export Supplier)"),
        ("Quote Currency", payload.vendor.default_currency),
        ("Tax Basis", payload.vendor.typical_tax_basis),
        ("Tax Rate %", "12%" if payload.vendor.default_currency == "INR" else "Import Duty + IGST as applicable"),
        ("Incoterms / Freight Basis", payload.vendor.shipping_responsibility),
        ("Freight Charge", f"{spec.freight_mode}: {spec.freight_value if spec.freight_value is not None else 'Extra at actuals'}"),
        ("Lead Time (Calendar Days)", spec.quoted_lead_time_raw or "TBC"),
        ("Payment / Credit Terms", spec.quoted_payment_terms_raw or f"Net {payload.vendor.typical_credit_days} days"),
        ("Quote Validity", spec.quoted_validity_raw or ""),
        ("Quote Date", payload.quote_date),
    ]
    for k, v in info_rows:
        ws_info.append([k, v])
    ws_info.column_dimensions["A"].width = 30
    ws_info.column_dimensions["B"].width = 48

    ws_li = wb.create_sheet("Line Items Quote")
    hdrs = [
        "Line #", "Item Code", "Description", "Annual Qty", "UOM", "Unit Price",
        "Currency", "Unit Basis", "Pack Size", "Freight/pc (INR)", "MOQ", "Lead Time", "Remarks",
    ]
    ws_li.append(hdrs)
    for c in ws_li[1]:
        c.fill, c.font, c.alignment = hdr_fill, hdr_font, Alignment(horizontal="center")
    for ln in payload.quote_lines:
        ws_li.append([
            ln["line_number"], ln["item_code"], ln["description"], ln["annual_qty"], ln["uom"],
            ln["raw_price_str"], ln.get("raw_currency", payload.vendor.default_currency),
            ln.get("raw_unit_basis") or "", ln.get("pack_size") or "",
            ln.get("freight_display", "0.00"), ln.get("moq", 100),
            spec.quoted_lead_time_raw or "", ln.get("remarks", ""),
        ])
    ws_li.column_dimensions["C"].width = 46

    ws_q = wb.create_sheet("Questionnaire")
    ws_q.append(["Q#", "Question", "Mandatory", "Proof Required", "Vendor Response", "Attached File"])
    for c in ws_q[1]:
        c.fill, c.font = hdr_fill, hdr_font
    for q_item, ans in zip(payload.questionnaire, payload.answers):
        ws_q.append([
            q_item.question_id, q_item.question_text,
            "Yes" if q_item.is_mandatory else "Optional",
            q_item.proof_required or "", ans.answer_text, ans.proof_filename or "",
        ])
    ws_q.column_dimensions["B"].width = 56
    ws_q.column_dimensions["E"].width = 48

    wb.save(out_path)
    return os.path.basename(out_path)


def _write_messy_xlsx(payload: VendorRenderPayload, out_path: str) -> str:
    """Create intentionally messy Excel (altered headers, mixed units, dupes, [HIDDEN_ROW], subtotal, footnotes)."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Quote_Sheet_FINAL_v2"
    ws.append([f"{payload.vendor.name.upper()} — COMMERCIAL RATE OFFER"])
    ws.append([f"Date: {payload.quote_date}", f"Ref: {payload.quote_ref}", f"Curr: {payload.vendor.default_currency}"])
    ws.append([])
    ws.append(["SKU Ref", "Item Name / Grade", "Qty Est", "Quoted Rate", "Unit / Pack", "MOQ", "Notes"])
    for c in ws[4]:
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill(start_color="2F4F4F", end_color="2F4F4F", fill_type="solid")

    spec = payload.packet_spec
    for idx, ln in enumerate(payload.quote_lines):
        unit_label = ln.get("raw_unit_basis") or ""
        if ln.get("pack_size"):
            unit_label = f"{unit_label} (pack of {ln['pack_size']})"
        ws.append([
            ln["item_code"], ln["description"], ln["annual_qty"],
            ln["raw_price_str"], unit_label, ln.get("moq", 100), ln.get("remarks", ""),
        ])
        if spec.has_duplicate_rows and idx == 1:
            # Exact duplicate row + rephrased near-duplicate + hidden old draft row
            draft_price_str = (
                format_currency_str(
                    q_display(D(ln["raw_price_numeric"]) * Decimal("1.18")),
                    ln.get("raw_currency", payload.vendor.default_currency),
                )
                if ln.get("raw_price_numeric") is not None
                else str(ln["raw_price_str"])
            )
            ws.append([ln["item_code"], ln["description"], ln["annual_qty"], ln["raw_price_str"], unit_label, ln.get("moq", 100), "repeat row"])
            ws.append([ln["item_code"], f"{ln['description']} [OLD DRAFT]", ln["annual_qty"], draft_price_str, unit_label, ln.get("moq", 100), "[HIDDEN_ROW]"])
            ws.row_dimensions[ws.max_row].hidden = True
            ws.append([f"{ln['item_code']}-ALT", ln["description"].replace("Box", "Carton"), ln["annual_qty"], ln["raw_price_str"], unit_label, ln.get("moq", 100), "near duplicate"])

    ws.append(["SUBTOTAL", "Quoted lines total (indicative only — excl. GST & freight)", "", "See line items", "", "", "Subtotal row"])
    ws.append([])
    # Conflicting discount or buried commercial terms
    if spec.has_internal_conflict:
        ws.append(["* Commercial Note: 3% early-award discount applies on consolidated PO. (GST extra; Freight terms per sheet.)"])
    if spec.has_volume_rebate and spec.rebate_threshold_native and spec.rebate_pct:
        ws.append([
            f"* Rebate Clause: {spec.rebate_pct}% annual volume rebate if total spend exceeds "
            f"{payload.vendor.default_currency} {spec.rebate_threshold_native:,.0f} standalone."
        ])
    if spec.has_qty_breaks:
        ws.append(["* Tier Break: Quantity >= 5,000 units qualifies for ~12% lower unit price; else standard listed rate."])
    if spec.has_relative_clauses:
        ws.append(["* Pricing Rule: 5% increase for paper products and 10% increase in packing tape vs FY2025-26."])
        ws.append(["* Plastics Rule: 15% discount for plastics items vs prior-year reference."])
    ws.append([f"* Terms: Payment {spec.quoted_payment_terms_raw or 'Net 30'} | Lead time: {spec.quoted_lead_time_raw or 'TBC'} | Validity: {spec.quoted_validity_raw or 'Not specified'}."])
    ws.column_dimensions["B"].width = 48
    ws.column_dimensions["G"].width = 28
    wb.save(out_path)
    return os.path.basename(out_path)


# ---------------------------------------------------------------------------
# PDF RENDERERS (Vector Quote + Certificates)
# ---------------------------------------------------------------------------
def _write_pdf_quote(payload: VendorRenderPayload, out_path: str) -> str:
    doc = SimpleDocTemplate(out_path, pagesize=A4, rightMargin=26, leftMargin=26, topMargin=24, bottomMargin=24)
    styles = getSampleStyleSheet()
    story = []
    title_s = ParagraphStyle("T", parent=styles["Heading1"], fontSize=13, textColor=colors.HexColor("#1C1C1E"), spaceAfter=4)
    meta_s = ParagraphStyle("M", parent=styles["Normal"], fontSize=7.5, leading=10, textColor=colors.HexColor("#4B5563"))
    cell_s = ParagraphStyle("C", parent=styles["Normal"], fontSize=7.2, leading=9, textColor=colors.HexColor("#111827"))
    note_s = ParagraphStyle("N", parent=styles["Normal"], fontSize=7.8, leading=10.5, textColor=colors.HexColor("#991B1B"))

    story.append(Paragraph(_pdf_safe(payload.vendor.name.upper()), title_s))
    story.append(Paragraph(
        _pdf_safe(
            f"Quote Ref: {payload.quote_ref} | Date: {payload.quote_date} | Origin: {payload.vendor.origin_city}, "
            f"{payload.vendor.origin_state}, {payload.vendor.origin_country} | Currency: {payload.vendor.default_currency}"
        ),
        meta_s,
    ))
    story.append(Spacer(1, 6))
    story.append(HRFlowable(width="100%", thickness=1.2, color=colors.HexColor("#1C1C1E"), spaceAfter=6))

    tdata = [["Item", "Description", "Qty", "Rate", "Basis", "Note"]]
    for ln in payload.quote_lines:
        tdata.append([
            _pdf_safe(ln["item_code"]),
            Paragraph(_pdf_safe(ln["description"]), cell_s),
            f"{ln['annual_qty']:,}",
            _pdf_safe(ln["raw_price_str"]),
            _pdf_safe(ln.get("raw_unit_basis") or "-"),
            Paragraph(_pdf_safe(ln.get("remarks", "")), cell_s),
        ])
    t = Table(tdata, colWidths=[46, 210, 44, 72, 68, 98], repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1C1C1E")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 7.2),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#E5E7EB")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F9FAFB")]),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    story.append(t)
    story.append(Spacer(1, 8))

    spec = payload.packet_spec
    story.append(Paragraph("<b>COMMERCIAL TERMS & FOOTNOTES:</b>", meta_s))
    story.append(Paragraph(
        _pdf_safe(
            f"Freight: {spec.freight_mode} ({spec.freight_value if spec.freight_value is not None else 'Extra at actuals'}) | "
            f"Payment: {spec.quoted_payment_terms_raw or 'Net 30'} | Lead Time: {spec.quoted_lead_time_raw or 'TBC'} | "
            f"Validity: {spec.quoted_validity_raw or 'Not specified'}."
        ),
        meta_s,
    ))
    if spec.has_volume_rebate and spec.rebate_threshold_native and spec.rebate_pct:
        story.append(Paragraph(
            _pdf_safe(
                f"CONDITIONAL REBATE: {spec.rebate_pct}% rebate applies if annual standalone spend exceeds "
                f"{payload.vendor.default_currency} {spec.rebate_threshold_native:,.0f}."
            ),
            note_s,
        ))
    if spec.has_relative_clauses:
        story.append(Paragraph(
            _pdf_safe("REFERENTIAL TERMS: 'Same as last year' for standard plain boxes; 10% more than last year on specialty lines."),
            note_s,
        ))
    doc.build(story)
    return os.path.basename(out_path)


def _write_certificate_pdf(
    vendor_name: str,
    cert_type: str,
    status: CertStatus,
    issue_dt: date,
    out_path: str,
) -> str:
    doc = SimpleDocTemplate(out_path, pagesize=A4, rightMargin=42, leftMargin=42, topMargin=42, bottomMargin=42)
    styles = getSampleStyleSheet()
    is_expired = status == "expired"
    valid_from = issue_dt - timedelta(days=1150 if is_expired else 240)
    valid_to = issue_dt - timedelta(days=55) if is_expired else issue_dt + timedelta(days=480)
    color_hex = "#991B1B" if is_expired else "#065F46"

    labels = {
        "ISO_9001": ("ISO 9001:2015 Quality Management Certificate", "TUV InterCert Quality Assurance"),
        "ECT_TEST": ("Independent Lab ECT / BCT Burst Test Report", "National Packaging Testing Laboratory"),
        "FSC": ("FSC Chain-of-Custody Sustainability Certificate", "Forest Stewardship Certification Body"),
    }
    title_txt, issuer = labels.get(cert_type, (cert_type, "Accredited Body"))
    story = [
        Paragraph(_pdf_safe(issuer.upper()), ParagraphStyle("I", parent=styles["Normal"], fontSize=10, textColor=colors.HexColor("#4B5563"))),
        Spacer(1, 8),
        Paragraph(_pdf_safe(title_txt), ParagraphStyle("CT", parent=styles["Heading1"], fontSize=18, textColor=colors.HexColor("#111827"))),
        HRFlowable(width="100%", thickness=2, color=colors.HexColor(color_hex), spaceAfter=14),
        Paragraph(_pdf_safe(f"<b>Certified Organization:</b> {vendor_name}"), styles["Normal"]),
        Spacer(1, 6),
        Paragraph(_pdf_safe(f"<b>Certificate No:</b> {cert_type}-{valid_from.year}-{abs(hash(vendor_name)) % 9000 + 1000}"), styles["Normal"]),
        Spacer(1, 6),
        Paragraph(_pdf_safe(f"<b>Issue Date:</b> {valid_from.isoformat()}"), styles["Normal"]),
        Spacer(1, 6),
        Paragraph(_pdf_safe(f"<b>Valid Until:</b> {valid_to.isoformat()}"), ParagraphStyle("V", parent=styles["Normal"], textColor=colors.HexColor(color_hex), fontName="Helvetica-Bold")),
        Spacer(1, 14),
        Paragraph(
            _pdf_safe(
                "STATUS: EXPIRED — Renewal audit pending."
                if is_expired
                else "STATUS: ACTIVE & VALID — Conforms to applicable standard."
            ),
            ParagraphStyle("S", parent=styles["Normal"], fontSize=11, textColor=colors.HexColor(color_hex), fontName="Helvetica-Bold"),
        ),
    ]
    doc.build(story)
    return os.path.basename(out_path)


# ---------------------------------------------------------------------------
# WORD (.DOCX) PROPOSAL & ADDENDUM
# ---------------------------------------------------------------------------
def _write_docx_proposal(payload: VendorRenderPayload, out_path: str, is_addendum: bool = False) -> str:
    doc = Document()
    heading = "Commercial Terms Addendum" if is_addendum else "Commercial Bid Proposal"
    doc.add_heading(f"{payload.vendor.name} — {heading}", level=1)
    doc.add_paragraph(f"RFx: {payload.rfx_header.rfx_id} | Ref: {payload.quote_ref} | Date: {payload.quote_date}")

    spec = payload.packet_spec
    if not is_addendum:
        tbl = doc.add_table(rows=1, cols=5)
        tbl.style = "Table Grid"
        hdr = tbl.rows[0].cells
        hdr[0].text, hdr[1].text, hdr[2].text, hdr[3].text, hdr[4].text = ("Code", "Description", "Qty", "Quoted Rate", "Unit")
        for ln in payload.quote_lines:
            r = tbl.add_row().cells
            r[0].text = str(ln["item_code"])
            r[1].text = str(ln["description"])
            r[2].text = f"{ln['annual_qty']:,}"
            r[3].text = str(ln["raw_price_str"])
            r[4].text = str(ln.get("raw_unit_basis") or "-")

    doc.add_heading("Terms, Conditions & Special Notes", level=2)
    doc.add_paragraph(
        f"Freight & Incoterms: {spec.freight_mode} "
        f"({spec.freight_value if spec.freight_value is not None else 'Extra at actuals, buyer scope'}). "
        f"Payment terms: {spec.quoted_payment_terms_raw or f'Net {payload.vendor.typical_credit_days} days'}. "
        f"Lead time: {spec.quoted_lead_time_raw or 'To be confirmed upon PO'}."
    )
    if spec.has_relative_clauses:
        doc.add_paragraph(
            "Note on annual indexing: Standard kraft boxes quoted at 10% more than last year; "
            "15% discount for plastics category; 5% increase for paper products and 10% increase in packing tape. "
            "Terse shorthand summary: 72/kg for 5-ply, 68 for 3-ply, die-cut +8/kg, freight extra."
        )
    if spec.has_substitute_line:
        doc.add_paragraph(
            f"Substitute Proposal: For item {spec.has_substitute_line}, we don't stock that exact grade; "
            "our closest stronger equivalent is quoted in the table above."
        )
    doc.add_paragraph(
        "Buried Condition: Any order below INR 25,000 attracts small-lot handling of INR 750. "
        "Quote validity: " + (spec.quoted_validity_raw or "Subject to confirmation (not fixed).")
    )
    doc.save(out_path)
    return os.path.basename(out_path)


# ---------------------------------------------------------------------------
# EMAIL RENDERERS (Clean Inline vs Old-School Casual / Bad Email)
# ---------------------------------------------------------------------------
def _write_email(
    payload: VendorRenderPayload,
    out_path: str,
    casual_old_school: bool,
    attached_files: List[str],
    include_inline_lines: bool = True,
) -> str:
    spec = payload.packet_spec
    v = payload.vendor
    if payload.email_flavor_override:
        intro = payload.email_flavor_override
    elif casual_old_school:
        intro = (
            f"Sir/Madam,\n"
            f"Pls find our best rate below for {payload.rfx_header.title}.. sorry for late reply busy season.\n"
            f"GST extra as applicable. Transport your side / extra at actuals — call me directly if urgent dispatch needed.\n"
            f"Note: 72/kg for 5ply, 68 for 3ply, die-cut +8/kg extra. Attached photo copy also."
        )
    else:
        intro = (
            f"Dear {payload.rfx_header.delivery_office.office_name} Procurement Team,\n\n"
            f"Please find {v.name}'s formal quotation for {payload.rfx_header.rfx_id} "
            f"(Ref: {payload.quote_ref}, Date: {payload.quote_date})."
        )

    lines = [
        f"From: {v.contact_name} <{v.email}>",
        f"To: {payload.rfx_header.delivery_office.office_name} Sourcing <sourcing@samplecompany.in>",
        f"Subject: {'Re: box rates!! ' if casual_old_school else 'Quotation Submission: '}{payload.rfx_header.rfx_id} - {v.name}",
        f"Date: {payload.quote_date} 11:24:00 +0530",
        "MIME-Version: 1.0",
        "Content-Type: text/plain; charset=utf-8",
        "",
        intro,
        "",
    ]
    if attached_files:
        lines.append("Attachments: " + ", ".join(attached_files))
        lines.append("")

    if spec.has_internal_conflict:
        lines.append("SPECIAL OFFER: As discussed, please apply 5% discount on total order value if PO issued this week!")
        lines.append("")

    if include_inline_lines:
        lines.append("--- QUOTED ITEMS ---" if not casual_old_school else "--- rates ---")
        for ln in payload.quote_lines:
            if casual_old_school:
                lines.append(
                    f"{ln['item_code']} - {ln['description'][:42]} -> {ln['raw_price_str']} ({ln.get('raw_unit_basis') or 'rate'}) {ln.get('remarks', '')}"
                )
            else:
                lines.append(
                    f"{ln['line_number']:02d}. [{ln['item_code']}] {ln['description']} | Qty: {ln['annual_qty']:,} {ln['uom']} "
                    f"| Rate: {ln['raw_price_str']} ({ln.get('raw_unit_basis') or 'N/A'})"
                    + (f" | Note: {ln['remarks']}" if ln.get("remarks") else "")
                )
        lines.append("")

    lines.append("--- TERMS ---" if not casual_old_school else "terms:")
    lines.append(f"Currency: {v.default_currency} | Origin: {v.origin_city}, {v.origin_state}, {v.origin_country}")
    lines.append(f"Freight: {spec.freight_mode} ({spec.freight_value if spec.freight_value is not None else 'extra / TBC'})")
    lines.append(f"Payment: {spec.quoted_payment_terms_raw or f'Net {v.typical_credit_days} days'}")
    lines.append(f"Lead Time: {spec.quoted_lead_time_raw or 'TBC'} | Validity: {spec.quoted_validity_raw or 'Not specified'}")
    if spec.has_volume_rebate and spec.rebate_threshold_native and spec.rebate_pct:
        lines.append(f"Volume Rebate: {spec.rebate_pct}% rebate above {v.default_currency} {spec.rebate_threshold_native:,.0f} annual spend.")
    if spec.has_stale_fx_date and spec.stale_fx_date:
        lines.append(f"Note: Prices calculated using earlier FX reference dated {spec.stale_fx_date}.")
    lines.append("")
    lines.append("--- QUESTIONNAIRE RESPONSES ---")
    for ans in payload.answers:
        lines.append(f"{ans.question_id}. {ans.answer_text}" + (f" [File: {ans.proof_filename}]" if ans.proof_filename else ""))
    lines.append("")
    lines.append(f"{'Thanks,' if casual_old_school else 'Best regards,'}\n{v.contact_name}\n{v.name} | {v.phone}")

    with open(out_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    return os.path.basename(out_path)


def _write_questionnaire_txt(payload: VendorRenderPayload, out_path: str) -> str:
    lines = [
        f"QUESTIONNAIRE RESPONSE — {payload.vendor.name} ({payload.vendor.vendor_code})",
        f"RFx: {payload.rfx_header.rfx_id} | Date: {payload.quote_date}",
        "=" * 72,
    ]
    for q_item, ans in zip(payload.questionnaire, payload.answers):
        tag = "MANDATORY" if q_item.is_mandatory else "OPTIONAL"
        lines.append(f"\n[{q_item.question_id}] ({tag}) {q_item.question_text}")
        lines.append(f"Answer: {ans.answer_text}")
        if ans.proof_filename:
            lines.append(f"Attachment: {ans.proof_filename}")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    return os.path.basename(out_path)


# ---------------------------------------------------------------------------
# MAIN PER-VENDOR PACKET RENDERER
# ---------------------------------------------------------------------------
def render_vendor_packet(
    payload: VendorRenderPayload,
    vendor_dir: str,
    rng: random.Random,
) -> List[str]:
    """Render all files inside vendors/vendor_<N>_<slug>/ according to packet_type & image_quality."""
    os.makedirs(vendor_dir, exist_ok=True)
    created: List[str] = []
    spec = payload.packet_spec
    issue_dt = date.fromisoformat(payload.rfx_header.issue_date)
    slug = payload.vendor.vendor_code.lower()

    # 1. Supporting Certificates (valid / expired — neutral filenames so evaluators must inspect dates!)
    certs_created: Dict[str, str] = {}
    for cert_key, status in (
        ("ISO_9001", spec.iso_9001_status),
        ("ECT_TEST", spec.ect_test_status),
        ("FSC", spec.fsc_status),
    ):
        if status in ("valid", "expired"):
            cfname = f"cert_{cert_key}_{slug}.pdf"
            _write_certificate_pdf(payload.vendor.name, cert_key, status, issue_dt, os.path.join(vendor_dir, cfname))
            certs_created[cert_key] = cfname
            created.append(cfname)

    # Link proof filenames onto answers (for missing_claimed, reference non-existent file!)
    for ans in payload.answers:
        q = next((x for x in payload.questionnaire if x.question_id == ans.question_id), None)
        if q and q.proof_required:
            if q.proof_required in certs_created:
                ans.proof_filename = certs_created[q.proof_required]
            elif getattr(spec, f"{q.proof_required.lower()}_status", None) == "missing_claimed":
                ans.proof_filename = f"{q.proof_required}_certificate.pdf (NOT FOUND IN PACKET)"

    # Helper to emit rate-card images with good / bad / combo quality
    def emit_rate_card_images(prefix: str = "rate_card") -> List[str]:
        q_mode = spec.image_quality or "good"
        ql = payload.quote_lines
        mid = max(1, (len(ql) + 1) // 2)
        parts = [ql[:mid], ql[mid:]] if len(ql) >= 8 else [ql]
        out_imgs: List[str] = []
        for pi, part_rows in enumerate(parts, start=1):
            if q_mode == "combo":
                eff_q = "good" if pi == 1 else "bad"
            else:
                eff_q = q_mode
            ext = "jpg" if eff_q == "bad" else "png"
            iname = f"{prefix}_p{pi}_{eff_q}.{ext}"
            img = _render_rate_card_page(
                payload, part_rows, f"PART {pi} OF {len(parts)}", eff_q, rng
            )
            save_path = os.path.join(vendor_dir, iname)
            if eff_q == "bad":
                img.save(save_path, format="JPEG", quality=62)
            else:
                img.save(save_path, format="PNG")
            out_imgs.append(iname)
            created.append(iname)
        return out_imgs

    # 2. Primary packet files by PacketType
    ptype = spec.packet_type
    if ptype == "standard_excel_template":
        f_xls = _write_filled_standard_xlsx(payload, os.path.join(vendor_dir, f"{slug}_standard_quote.xlsx"))
        created.append(f_xls)
        f_eml = _write_email(payload, os.path.join(vendor_dir, f"{slug}_cover_email.eml"), casual_old_school=False, attached_files=[f_xls] + list(certs_created.values()), include_inline_lines=False)
        created.append(f_eml)

    elif ptype == "messy_excel_plus_email":
        f_xls = _write_messy_xlsx(payload, os.path.join(vendor_dir, f"{slug}_quote_sheet.xlsx"))
        created.append(f_xls)
        f_q = _write_questionnaire_txt(payload, os.path.join(vendor_dir, f"{slug}_questionnaire.txt"))
        created.append(f_q)
        f_eml = _write_email(payload, os.path.join(vendor_dir, f"{slug}_cover_email.eml"), casual_old_school=False, attached_files=[f_xls, f_q] + list(certs_created.values()), include_inline_lines=False)
        created.append(f_eml)

    elif ptype == "clean_pdf_bundle":
        f_pdf = _write_pdf_quote(payload, os.path.join(vendor_dir, f"{slug}_formal_quote.pdf"))
        created.append(f_pdf)
        f_q = _write_questionnaire_txt(payload, os.path.join(vendor_dir, f"{slug}_questionnaire.txt"))
        created.append(f_q)
        f_eml = _write_email(payload, os.path.join(vendor_dir, f"{slug}_cover_email.eml"), casual_old_school=False, attached_files=[f_pdf, f_q] + list(certs_created.values()), include_inline_lines=False)
        created.append(f_eml)

    elif ptype == "good_email_inline":
        f_eml = _write_email(payload, os.path.join(vendor_dir, f"{slug}_full_quote_email.eml"), casual_old_school=False, attached_files=list(certs_created.values()), include_inline_lines=True)
        created.append(f_eml)

    elif ptype == "bad_email_with_images":
        imgs = emit_rate_card_images(prefix=f"{slug}_photo_slip")
        f_eml = _write_email(payload, os.path.join(vendor_dir, f"{slug}_reply_email.eml"), casual_old_school=True, attached_files=imgs + list(certs_created.values()), include_inline_lines=True)
        created.append(f_eml)

    elif ptype == "rate_card_pdf_or_photo":
        imgs = emit_rate_card_images(prefix=f"{slug}_ratecard")
        f_pdf = _write_pdf_quote(payload, os.path.join(vendor_dir, f"{slug}_ratecard_summary.pdf"))
        created.append(f_pdf)
        f_eml = _write_email(payload, os.path.join(vendor_dir, f"{slug}_email.eml"), casual_old_school=True, attached_files=[f_pdf] + imgs, include_inline_lines=False)
        created.append(f_eml)

    elif ptype == "word_prose_bundle":
        f_doc = _write_docx_proposal(payload, os.path.join(vendor_dir, f"{slug}_proposal.docx"), is_addendum=False)
        created.append(f_doc)
        f_eml = _write_email(payload, os.path.join(vendor_dir, f"{slug}_cover_email.eml"), casual_old_school=False, attached_files=[f_doc] + list(certs_created.values()), include_inline_lines=False)
        created.append(f_eml)

    elif ptype == "combo_everything":
        f_xls = _write_messy_xlsx(payload, os.path.join(vendor_dir, f"{slug}_pricing_sheet.xlsx"))
        f_pdf = _write_pdf_quote(payload, os.path.join(vendor_dir, f"{slug}_rate_sheet.pdf"))
        f_doc = _write_docx_proposal(payload, os.path.join(vendor_dir, f"{slug}_terms_addendum.docx"), is_addendum=True)
        imgs = emit_rate_card_images(prefix=f"{slug}_revised_snap")
        created.extend([f_xls, f_pdf, f_doc])
        f_eml = _write_email(
            payload,
            os.path.join(vendor_dir, f"{slug}_cover_email.eml"),
            casual_old_school=(payload.vendor.archetype == "old_school_wholesaler"),
            attached_files=[f_xls, f_pdf, f_doc] + imgs + list(certs_created.values()),
            include_inline_lines=True,
        )
        created.append(f_eml)

    return created
