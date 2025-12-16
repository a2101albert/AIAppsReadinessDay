from __future__ import annotations

import os

from dotenv import load_dotenv

load_dotenv()


class Settings:
    # Azure AI Foundry settings (aligned with Bicep outputs)
    AZURE_AI_PROJECT_ENDPOINT: str | None = os.getenv("AZURE_AI_PROJECT_ENDPOINT")
    AZURE_AI_MODEL_DEPLOYMENT_NAME: str | None = os.getenv("AZURE_AI_MODEL_DEPLOYMENT_NAME")
    AZURE_OPENAI_API_VERSION: str = (
        os.getenv("AZURE_OPENAI_API_VERSION")
        or os.getenv("OPENAI_API_VERSION")
        or "2024-12-01-preview"
    )
    AZURE_AI_ENDPOINT: str | None = os.getenv("AZURE_AI_ENDPOINT")
    AZURE_EMBEDDING_DEPLOYMENT_NAME: str | None = os.getenv("AZURE_EMBEDDING_DEPLOYMENT_NAME")
    AZURE_OPENAI_API_KEY: str | None = os.getenv("AZURE_OPENAI_API_KEY")

    # Azure AI Search settings
    AZURE_SEARCH_ENDPOINT: str | None = os.getenv("AZURE_SEARCH_ENDPOINT")
    AZURE_SEARCH_API_KEY: str | None = os.getenv("AZURE_SEARCH_API_KEY")
    AZURE_SEARCH_INDEX: str = os.getenv("AZURE_SEARCH_INDEX", "microsoft-museum-kb")

    # RAG configuration
    TOP_K: int = int(os.getenv("TOP_K", "3"))
    CHUNK_SIZE: int = int(os.getenv("CHUNK_SIZE", "256"))
    USE_SEMANTIC_RERANK: bool = os.getenv("USE_SEMANTIC_RERANK", "false").lower() == "true"

    # Tracing
    OTLP_ENDPOINT: str | None = os.getenv("OTLP_ENDPOINT")
    APPLICATIONINSIGHTS_CONNECTION_STRING: str | None = os.getenv("APPLICATIONINSIGHTS_CONNECTION_STRING")
    ENABLE_SENSITIVE_DATA: bool = os.getenv("ENABLE_SENSITIVE_DATA", "false").lower() == "true"

settings = Settings()
