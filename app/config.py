
import os
from dotenv import load_dotenv

load_dotenv()

class Settings:
    # Azure AI Foundry settings (aligned with Bicep outputs)
    AZURE_AI_PROJECT_ENDPOINT = os.getenv("AZURE_AI_PROJECT_ENDPOINT")
    AZURE_AI_MODEL_DEPLOYMENT_NAME = os.getenv("AZURE_AI_MODEL_DEPLOYMENT_NAME")
    AZURE_OPENAI_API_VERSION = os.getenv("AZURE_OPENAI_API_VERSION", "preview")

    # Azure AI Search settings
    AZURE_SEARCH_ENDPOINT = os.getenv("AZURE_SEARCH_ENDPOINT")
    AZURE_SEARCH_API_KEY = os.getenv("AZURE_SEARCH_API_KEY")
    AZURE_SEARCH_INDEX = os.getenv("AZURE_SEARCH_INDEX", "microsoft-museum-kb")

    # RAG configuration
    TOP_K = int(os.getenv("TOP_K", "3"))
    CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", "256"))
    USE_SEMANTIC_RERANK = os.getenv("USE_SEMANTIC_RERANK", "false").lower() == "true"

    # Tracing
    OTLP_ENDPOINT = os.getenv("OTLP_ENDPOINT")
    APPLICATIONINSIGHTS_CONNECTION_STRING = os.getenv("APPLICATIONINSIGHTS_CONNECTION_STRING")

settings = Settings()
