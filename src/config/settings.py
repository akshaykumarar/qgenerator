"""Configuration settings for Intelligent Procurement Assistant.

No `.env` file is loaded and no API keys are stored in settings or environment variables.
All API keys are supplied strictly at runtime via the Web UI (in-memory, session-only).
"""
from typing import List
from pydantic import BaseModel, Field


class AppSettings(BaseModel):
    """Static application defaults and dynamic model catalogs (no .env or API keys)."""

    # Default Provider & Model: OpenAI / gpt-6.2-sol
    llm_provider: str = Field(default="openai", description="Default LLM Provider")
    ai_model: str = Field(default="gpt-6.2-sol", description="Default AI Model identifier")

    # Model Catalogs for UI dropdowns
    gemini_models: str = Field(
        default="gemini-2.5-flash,gemini-2.5-pro,gemini-1.5-pro,gemini-1.5-flash",
        description="Comma-separated Gemini model identifiers",
    )
    openai_models: str = Field(
        default="gpt-6.2-sol,gpt-6.1-sol,gpt-6-sol,gpt-5.6-sol,gpt-6.3-astra,gpt-6.1-terra,gpt-6-luna,gpt-4o,gpt-4o-mini",
        description="Comma-separated OpenAI model identifiers",
    )
    openrouter_models: str = Field(
        default="anthropic/claude-3.5-sonnet,deepseek/deepseek-r1,meta-llama/llama-3.3-70b-instruct,google/gemini-2.5-flash,mistralai/mistral-large-2411",
        description="Comma-separated OpenRouter model identifiers",
    )
    ollama_models: str = Field(
        default="llama3.2,mistral,qwen2.5:7b,deepseek-r1:8b,phi4,llava",
        description="Comma-separated Ollama model identifiers",
    )

    # Default Provider Endpoints (no API keys stored here)
    openai_base_url: str = Field(default="https://api.openai.com/v1", description="OpenAI Base URL")
    openrouter_base_url: str = Field(default="https://openrouter.ai/api/v1", description="OpenRouter Base URL")
    ollama_base_url: str = Field(default="http://localhost:11434/v1", description="Ollama Local Base URL")

    # Application Defaults
    usd_inr_rate: float = Field(default=84.0, description="Standard USD to INR conversion rate")
    dataset_dir: str = Field(default="./vendor_dataset", description="Directory storing generated vendor bid files")
    app_title: str = Field(default="Autonomous RFx Normalization & Interrogation Engine", description="Application Title")
    debug: bool = Field(default=False, description="Enable debug logging")

    # Agent API Server Defaults (non-secret; LLM API keys remain strictly ephemeral per request)
    api_host: str = Field(default="127.0.0.1", description="Bind host for standalone API server")
    api_port: int = Field(default=8000, ge=1, le=65535, description="Bind port for standalone API server")
    api_runs_dir: str = Field(
        default="./vendor_dataset/api_runs",
        description="Isolated root directory for concurrent API/MCP benchmark runs",
    )
    api_max_vendors: int = Field(
        default=25,
        ge=1,
        le=200,
        description="Safety cap on number of vendors allowed per API/MCP run",
    )
    api_max_upload_bytes: int = Field(
        default=10 * 1024 * 1024,
        ge=1024,
        description="Maximum uploaded existing-RFx file size in bytes (default 10 MB)",
    )
    api_run_ttl_hours: int = Field(
        default=24,
        ge=1,
        description="Retention window in hours before expired API runs may be pruned",
    )
    api_max_workers: int = Field(
        default=2,
        ge=1,
        le=8,
        description="Maximum concurrent background generation worker threads",
    )

    def get_models_for_provider(self, provider: str) -> List[str]:
        """Retrieve model list for a given provider."""
        p = provider.lower().strip()
        raw_str = ""
        if p == "gemini":
            raw_str = self.gemini_models
        elif p == "openai":
            raw_str = self.openai_models
        elif p == "openrouter":
            raw_str = self.openrouter_models
        elif p == "ollama":
            raw_str = self.ollama_models

        models = [m.strip() for m in raw_str.split(",") if m.strip()]
        if p == self.llm_provider.lower() and self.ai_model and self.ai_model not in models:
            models.insert(0, self.ai_model)
        return models if models else [self.ai_model]


def get_settings() -> AppSettings:
    """Retrieve an instance of application settings."""
    return AppSettings()
