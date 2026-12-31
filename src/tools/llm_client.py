"""Unified Multi-Provider LLM Client supporting OpenAI, Gemini, OpenRouter, and Ollama.

Security guarantee:
- Uses ONLY the API key passed explicitly in memory from the Web UI (never reads `.env`
  or environment variables). API keys are never persisted anywhere and clear on refresh.
"""
import re
import json
from typing import Optional, Dict, Any, List, Tuple
from google import genai
from google.genai import types
from openai import OpenAI

from src.config.settings import get_settings
from src.models.schemas import CopilotQueryResponse, GeneratedCatalogResponse


_ALLOWED_UOMS = {"Piece", "Kg", "Metre", "Roll", "Pack", "Set"}


def _supports_temperature(model_name: str) -> bool:
    """Return False for reasoning-tier OpenAI models where explicit temperature can conflict."""
    m = model_name.lower()
    return not any(tag in m for tag in ["-sol", "-astra", "o1-", "o3-", "o4-"]) and m not in {"o1", "o3", "o4", "sol", "astra"}


def _extract_json_object(raw_text: str) -> Dict[str, Any]:
    """Extract and parse a JSON object from raw LLM output (stripping optional markdown fences)."""
    cleaned = raw_text.strip()
    fence_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, flags=re.DOTALL)
    if fence_match:
        cleaned = fence_match.group(1).strip()
    else:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end != -1 and end > start:
            cleaned = cleaned[start : end + 1]
    return json.loads(cleaned)


def _normalize_ai_sku_records(parsed: GeneratedCatalogResponse) -> List[Dict[str, Any]]:
    """Convert validated GeneratedSKUItem records to normalized generator dicts with unique volumes."""
    normalized: List[Dict[str, Any]] = []
    seen_codes: set[str] = set()
    used_vols: set[int] = set()
    for idx, item in enumerate(parsed.skus, start=1):
        code = item.code.strip().upper()
        if not code.startswith("PKG-") or code in seen_codes:
            code = f"PKG-{idx:03d}"
        seen_codes.add(code)
        uom = item.uom.strip().title()
        if uom not in _ALLOWED_UOMS:
            uom = "Piece"
        vol = max(50, min(500, int(item.annual_volume)))
        if vol in used_vols:
            for offset in range(1, 452):
                for cand in (vol + offset, vol - offset):
                    if 50 <= cand <= 500 and cand not in used_vols:
                        vol = cand
                        break
                else:
                    continue
                break
        used_vols.add(vol)
        normalized.append({
            "code": code,
            "name": item.name.strip(),
            "uom": uom,
            "base_rate": round(float(item.base_rate), 2),
            "category": item.category.strip(),
            "annual_volume": vol,
        })
    return normalized


class UnifiedProcurementLLM:
    """Unified client orchestrating LLM calls across Gemini, OpenAI, OpenRouter, and Ollama."""

    def __init__(
        self,
        provider: Optional[str] = None,
        model: Optional[str] = None,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
    ):
        """Initialize the LLM client using ONLY the explicitly supplied in-memory API key.

        Args:
            provider: One of 'openai', 'gemini', 'openrouter', or 'ollama'.
            model: Model identifier string (configured or custom).
            api_key: Ephemeral API key from Web UI. Never read from .env or env vars.
            base_url: Optional endpoint URL override.
        """
        settings = get_settings()
        self.provider = (provider or settings.llm_provider).lower().strip()
        self.model_name = (model or settings.ai_model).strip()

        self._gemini_client: Optional[genai.Client] = None
        self._openai_client: Optional[OpenAI] = None

        provided_key = (api_key or "").strip()

        if self.provider == "gemini":
            if provided_key:
                self._gemini_client = genai.Client(api_key=provided_key)

        elif self.provider == "openai":
            url = (base_url or settings.openai_base_url).strip()
            if provided_key:
                self._openai_client = OpenAI(api_key=provided_key, base_url=url)

        elif self.provider == "openrouter":
            url = (base_url or settings.openrouter_base_url).strip()
            if provided_key:
                self._openai_client = OpenAI(
                    api_key=provided_key,
                    base_url=url,
                    default_headers={
                        "HTTP-Referer": "https://enterprise-procurement.local",
                        "X-Title": "Autonomous Procurement Intelligence",
                    },
                )

        elif self.provider == "ollama":
            url = (base_url or settings.ollama_base_url).strip()
            if url:
                self._openai_client = OpenAI(api_key="ollama", base_url=url)

    @property
    def is_available(self) -> bool:
        """Check if active provider client is configured and initialized."""
        if self.provider == "gemini":
            return self._gemini_client is not None
        if self.provider in ["openai", "openrouter", "ollama"]:
            return self._openai_client is not None
        return False

    def _call_text(self, system_instruction: str, user_prompt: str, json_mode: bool = False, temperature: float = 0.2) -> str:
        """Invoke active provider and return raw text response."""
        if self.provider == "gemini" and self._gemini_client:
            cfg = types.GenerateContentConfig(
                temperature=temperature,
                response_mime_type="application/json" if json_mode else None,
            )
            response = self._gemini_client.models.generate_content(
                model=self.model_name,
                contents=f"{system_instruction}\n\n{user_prompt}",
                config=cfg,
            )
            return response.text or ""

        if self.provider in ["openai", "openrouter", "ollama"] and self._openai_client:
            kwargs: Dict[str, Any] = {
                "model": self.model_name,
                "messages": [
                    {"role": "system", "content": system_instruction},
                    {"role": "user", "content": user_prompt},
                ],
            }
            if _supports_temperature(self.model_name):
                kwargs["temperature"] = temperature
            if json_mode and self.provider in ["openai", "ollama"]:
                kwargs["response_format"] = {"type": "json_object"}
            response = self._openai_client.chat.completions.create(**kwargs)
            return response.choices[0].message.content or ""

        raise RuntimeError(f"Provider '{self.provider}' is not configured with an active API key or endpoint.")

    def generate_catalog_with_ai(
        self,
        scenario_prompt: str = "",
        sku_count: int = 30,
    ) -> Tuple[Optional[List[Dict[str, Any]]], Optional[Dict[str, str]], str]:
        """Generate a fresh SKU catalog and 5 realistic vendor names via the active LLM provider.

        Returns:
            Tuple of (skus_list_or_None, vendor_names_or_None, status_message).
        """
        if not self.is_available:
            return None, None, "AI provider not configured (enter an API key or select Ollama)."

        system_instruction = (
            "You are a Strategic Sourcing Data Architect generating realistic Indian B2B procurement test data "
            "for packaging consumables RFx evaluation. Output ONLY valid JSON matching the requested schema."
        )
        guidance = scenario_prompt.strip() or "Standard industrial packaging consumables portfolio for an Indian e-commerce & manufacturing enterprise."
        user_prompt = f"""
Generate a fresh realistic catalog of EXACTLY {sku_count} packaging consumable SKUs plus 5 distinct B2B supplier names.
Scenario guidance: {guidance}

STRICT CONSTRAINTS:
- SKU codes must be PKG-001 through PKG-{sku_count:03d}.
- Each `annual_volume` MUST be a UNIQUE integer between 50 and 500 inclusive (no two SKUs may share the same quantity).
- Each `uom` MUST be one of: "Piece", "Kg", "Metre", "Roll", "Pack", "Set" (include Piece, Kg, and Metre).
- Each `base_rate` MUST be a positive realistic INR unit price.
- `vendor_names` must map keys "vendor_1".."vendor_5" to realistic company names (vendor_5 should be an international/export supplier).

Return ONLY JSON:
{{
  "skus": [
    {{
      "code": "PKG-001",
      "name": "Full descriptive specification",
      "uom": "Piece",
      "base_rate": 18.5,
      "category": "Cartons",
      "annual_volume": 320
    }}
  ],
  "vendor_names": {{
    "vendor_1": "Company Name",
    "vendor_2": "Company Name",
    "vendor_3": "Company Name",
    "vendor_4": "Company Name",
    "vendor_5": "Company Name Pte Ltd"
  }},
  "generation_summary": "One sentence summary"
}}
"""
        try:
            raw_text = self._call_text(system_instruction, user_prompt, json_mode=True, temperature=0.5)
            data = _extract_json_object(raw_text)
            validated = GeneratedCatalogResponse.model_validate(data)
            skus = _normalize_ai_sku_records(validated)
            if len(skus) < max(5, sku_count // 2):
                return None, None, f"AI returned too few SKUs ({len(skus)}); using deterministic generator."
            vendors = validated.vendor_names
            if vendors and set(vendors.keys()) != {"vendor_1", "vendor_2", "vendor_3", "vendor_4", "vendor_5"}:
                vendors = None
            summary = validated.generation_summary or f"Generated {len(skus)} SKUs via {self.provider.upper()} ({self.model_name})."
            return skus, vendors, summary
        except Exception as exc:
            return None, None, f"AI generation failed ({type(exc).__name__}); falling back to deterministic generator."

    def apply_feedback_with_ai(
        self,
        existing_skus: List[Dict[str, Any]],
        feedback_prompt: str,
    ) -> Tuple[Optional[List[Dict[str, Any]]], str]:
        """Mutate an existing SKU catalog based on natural-language feedback using the active LLM provider."""
        if not self.is_available:
            return None, "AI provider not configured (enter an API key or select Ollama)."

        system_instruction = (
            "You are a Strategic Sourcing Data Architect updating an existing packaging SKU catalog strictly "
            "according to the user's feedback. Preserve SKU codes and untouched fields. Output ONLY valid JSON."
        )
        user_prompt = f"""
Existing SKU catalog (JSON):
{json.dumps(existing_skus, indent=2)}

User feedback to apply:
{feedback_prompt}

STRICT CONSTRAINTS:
- Keep ALL {len(existing_skus)} SKU codes unchanged unless explicitly instructed otherwise.
- Keep every `annual_volume` an integer between 50 and 500 inclusive.
- Keep every `uom` one of: "Piece", "Kg", "Metre", "Roll", "Pack", "Set".
- Keep every `base_rate` > 0 (INR).
- Apply percentage increases/decreases ONLY to the categories/items mentioned in the feedback.

Return ONLY JSON:
{{
  "skus": [ ... updated SKU objects ... ],
  "generation_summary": "Brief summary of changes applied"
}}
"""
        try:
            raw_text = self._call_text(system_instruction, user_prompt, json_mode=True, temperature=0.1)
            data = _extract_json_object(raw_text)
            validated = GeneratedCatalogResponse.model_validate(data)
            skus = _normalize_ai_sku_records(validated)
            if not skus:
                return None, "AI returned empty SKU list; using deterministic feedback."
            summary = validated.generation_summary or f"Applied feedback via {self.provider.upper()} ({self.model_name})."
            return skus, summary
        except Exception as exc:
            return None, f"AI feedback failed ({type(exc).__name__}); falling back to deterministic feedback."

    def interrogate_procurement_matrix(
        self,
        query: str,
        matrix_context: str,
        conversation_history: Optional[List[Dict[str, str]]] = None,
    ) -> CopilotQueryResponse:
        """Execute procurement copilot interrogation query across active provider."""
        system_instruction = """
You are a Senior Strategic Procurement Copilot & Negotiation Advisor.
You have direct access to the normalized 5-vendor packaging RFx comparison matrix computed strictly from the uploaded/generated dataset.

Your duties:
1. Answer the user's strategic procurement question with precision, mathematical accuracy, and data-backed rationale computed strictly from the provided matrix context.
2. Factor in Vendor 2's 5% volume discount (applicable if total order quantity exceeds 1,500 units/kg/metres), Vendor 3's 3% freight charge, Vendor 4's 2% freight charge, and Vendor 5's flat $350 ocean freight + FX exposure.
3. Highlight actionable negotiation leverage points (price spreads, MOQ constraints, unquoted OOS lines).
4. Format response in executive-grade Markdown with tables and bullet points.
5. Suggest 2-3 logical follow-up questions.
"""
        prompt = f"""
### NORMALIZED RFX COMPARISON MATRIX CONTEXT:
{matrix_context}

### USER INTERROGATION QUERY:
{query}
"""
        if self.is_available:
            try:
                if self.provider == "gemini" and self._gemini_client:
                    text = self._call_text(system_instruction, prompt, json_mode=False, temperature=0.2)
                else:
                    messages = [{"role": "system", "content": system_instruction}]
                    if conversation_history:
                        messages.extend(conversation_history)
                    messages.append({"role": "user", "content": prompt})
                    chat_kwargs: Dict[str, Any] = {
                        "model": self.model_name,
                        "messages": messages,
                    }
                    if _supports_temperature(self.model_name):
                        chat_kwargs["temperature"] = 0.2
                    response = self._openai_client.chat.completions.create(**chat_kwargs)
                    text = response.choices[0].message.content or "No text generated."
                return CopilotQueryResponse(
                    query=query,
                    answer_markdown=text,
                    suggested_followups=self._get_default_followups(),
                )
            except Exception as exc:
                return self._offline_interrogate(query, matrix_context, error_msg=f"{self.provider.capitalize()} Error: {type(exc).__name__}")

        return self._offline_interrogate(query, matrix_context)

    def _get_default_followups(self) -> List[str]:
        """Return default strategic follow-up interrogation prompts."""
        return [
            "What is the cost impact if Vendor 2 matches Vendor 1 on Cartons?",
            "Simulate a 2-Vendor split award between Vendor 1 and Vendor 3",
            "How does USD/INR fluctuation impact Vendor 5's competitiveness?",
        ]

    def _offline_interrogate(
        self,
        query: str,
        matrix_context: str,
        error_msg: Optional[str] = None,
    ) -> CopilotQueryResponse:
        """Deterministic offline rule-based procurement advisor computed from actual matrix context."""
        q = query.lower()
        rows: List[Dict[str, Any]] = []
        try:
            parsed = json.loads(matrix_context) if matrix_context else []
            if isinstance(parsed, list):
                rows = parsed
        except (ValueError, TypeError):
            rows = []

        total_skus = len(rows)
        total_units = sum(int(r.get("annual_volume", 0)) for r in rows)
        baseline_total = sum(float(r.get("baseline_rate", 0)) * int(r.get("annual_volume", 0)) for r in rows)
        optimal_total = sum(
            float(r.get("lowest_rate") if r.get("lowest_rate") is not None else r.get("baseline_rate", 0))
            * int(r.get("annual_volume", 0))
            for r in rows
        )
        savings = baseline_total - optimal_total
        savings_pct = (savings / baseline_total * 100) if baseline_total > 0 else 0.0

        wins: Dict[str, int] = {}
        for r in rows:
            bv = r.get("best_vendor")
            if bv:
                wins[bv] = wins.get(bv, 0) + 1
        top_vendors = ", ".join(f"**{k}** ({v} SKUs)" for k, v in sorted(wins.items(), key=lambda x: -x[1])[:3]) or "N/A"

        if "split" in q or "optimal" in q or "award" in q or "recommend" in q:
            answer = (
                f"### Strategic Split-Award Optimization Analysis\n\n"
                f"- **SKUs Analyzed**: {total_skus} packaging SKUs ({total_units:,} total units/kg/metres)\n"
                f"- **Baseline Total**: INR {baseline_total:,.2f}\n"
                f"- **Optimal L1 Split Total**: INR {optimal_total:,.2f} (**Savings: INR {savings:,.2f} / {savings_pct:.1f}%**)\n"
                f"- **Top L1 Winners**: {top_vendors}\n"
                f"- **Footnote Alert**: Vendor 2 applies a **5% Volume Discount** when total PO quantity exceeds **1,500 units/kg/metres**.\n"
                f"- **Risk Check**: Review Vendor 3 (+3% freight), Vendor 4 (+2% freight), and Vendor 5 (USD FX + $350 flat ocean freight + OOS lines)."
            )
        elif "vendor 2" in q or "discount" in q or "footnote" in q:
            qualifies = "YES" if total_units > 1500 else "NO"
            answer = (
                f"### Footnote Intelligence & Volume Discount Analysis (Vendor 2)\n\n"
                f"- **Extracted Clause**: *\"A 5% Volume Discount is applied to the Total PO Value if total order quantity exceeds 1,500 units/kg/metres across items.\"*\n"
                f"- **Current Portfolio Volume**: {total_units:,} units/kg/metres (Qualifies: **{qualifies}**)\n"
                f"- **Note**: Factor the 5% discount at the total PO level before comparing against unit-level L1 prices."
            )
        elif "vendor 5" in q or "currency" in q or "usd" in q or "eur" in q:
            answer = (
                "### Vendor 5 FX & Coverage Analysis\n\n"
                "- **Currency Base**: Quoted in USD ($) and normalized to INR using the configured FX rate.\n"
                "- **Freight Clause**: Extra flat $350 ocean freight ex-factory Singapore hub.\n"
                "- **Coverage**: Check unquoted OUT OF STOCK lines in the comparison matrix before awarding."
            )
        else:
            answer = (
                f"### Procurement Analysis\n\n"
                f"**Query**: {query}\n\n"
                f"- **Portfolio Scope**: {total_skus} SKUs | {total_units:,} total units/kg/metres | Baseline INR {baseline_total:,.2f}\n"
                f"- **Optimal L1 Total**: INR {optimal_total:,.2f} (Savings: {savings_pct:.1f}%)\n"
                f"- **Leading L1 Vendors**: {top_vendors}"
            )

        if error_msg:
            answer += (
                f"\n\n> *Notice: Running in local deterministic analysis mode ({error_msg}). "
                f"Enter a valid API key in the sidebar (or configure Ollama) to enable live AI generation.*"
            )

        return CopilotQueryResponse(
            query=query,
            answer_markdown=answer,
            suggested_followups=self._get_default_followups(),
        )

    def answer_rfx_questions_as_vendor(
        self,
        vendor_profile: Dict[str, Any],
        questions: List[Dict[str, Any]],
        rfx_summary: str,
    ) -> Tuple[Optional[Dict[str, str]], str]:
        """Draft persona-consistent answers to RFx questions using the active LLM provider.

        Used strictly when generating vendor responses (especially for user-uploaded RFx docs).
        Never receives ground-truth flags or buyer internal notes.

        Returns:
            Tuple of (dict mapping question_id -> answer_text, status_message).
        """
        if not self.is_available or not questions:
            return None, "AI unavailable or no questions provided; using deterministic persona answers."

        system_instruction = (
            "You role-play a B2B packaging/industrial supplier responding to an RFx questionnaire. "
            "Match the supplier's exact archetype tone: 'systematic_corporate' is formal & structured; "
            "'old_school_wholesaler' is brief, informal, occasionally vague/colloquial; "
            "'international_exporter' cites export Incoterms (FOB/CIF) and foreign currency. "
            "Output ONLY a JSON object mapping each question_id to a short realistic answer string."
        )
        user_prompt = (
            f"RFx Context: {rfx_summary}\n"
            f"Vendor Facts: {json.dumps(vendor_profile)}\n"
            f"Questions: {json.dumps(questions)}\n\n"
            'Return ONLY JSON like: {"answers": {"Q01": "Yes, attached.", "Q02": "..."}}'
        )
        try:
            raw_text = self._call_text(system_instruction, user_prompt, json_mode=True, temperature=0.35)
            data = _extract_json_object(raw_text)
            answers = data.get("answers") if isinstance(data, dict) else None
            if not isinstance(answers, dict) or not answers:
                return None, "AI returned malformed questionnaire JSON; using deterministic fallback."
            cleaned = {str(k): str(v).strip() for k, v in answers.items() if str(v).strip()}
            return cleaned, f"Answered {len(cleaned)} question(s) via {self.provider.upper()} ({self.model_name})."
        except Exception as exc:
            return None, f"AI Q&A failed ({type(exc).__name__}); using deterministic fallback."

    def draft_old_school_email_flavor(
        self,
        vendor_name: str,
        archetype: str,
        rfx_title: str,
        currency: str,
    ) -> Optional[str]:
        """Optional short email greeting drafted via LLM for natural heterogeneity."""
        if not self.is_available:
            return None
        tone = (
            "informal Indian local wholesaler (brief, friendly, slightly casual, mentions GST/transport extra)"
            if archetype == "old_school_wholesaler"
            else f"realistic {archetype.replace('_', ' ')} sales manager"
        )
        system_instruction = "Write a 2-3 sentence B2B quote email intro ONLY. No prices, no JSON, no markdown."
        user_prompt = f"Vendor: {vendor_name}. Archetype tone: {tone}. RFx: {rfx_title}. Currency: {currency}."
        try:
            text = self._call_text(system_instruction, user_prompt, json_mode=False, temperature=0.6).strip()
            return text[:500] if text else None
        except Exception:
            return None
