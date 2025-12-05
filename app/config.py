
import os
from dotenv import load_dotenv

load_dotenv()

class Settings:
    # Foundry Agent / OpenAI-compatible endpoint settings.
    # Prefer FOUNDRY_AGENT_* names but fall back to the older AZURE_OPENAI_* names
    FOUNDRY_PROJECT_ENDPOINT = os.getenv("FOUNDRY_PROJECT_ENDPOINT")
    FOUNDRY_PROJECT_API_KEY = os.getenv("FOUNDRY_PROJECT_API_KEY") 
    FOUNDRY_MODEL_NAME = os.getenv("FOUNDRY_MODEL_NAME")

    AZURE_SEARCH_ENDPOINT = os.getenv("AZURE_SEARCH_ENDPOINT")
    AZURE_SEARCH_API_KEY = os.getenv("AZURE_SEARCH_API_KEY")
    AZURE_SEARCH_INDEX_NAME = os.getenv("AZURE_SEARCH_INDEX_NAME", "microsoft-museum-kb")

    TOP_K = int(os.getenv("TOP_K", "3"))
    CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", "256"))
    USE_SEMANTIC_RERANK = os.getenv("USE_SEMANTIC_RERANK", "false").lower() == "true"

    OTLP_ENDPOINT = os.getenv("OTLP_ENDPOINT")

settings = Settings()
