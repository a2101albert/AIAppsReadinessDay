
"""
Ingest Markdown KB files from ./data/kb into Azure AI Search.
Usage:
  python infra/ingest_search.py
Requires env vars (see .env.example): AZURE_SEARCH_ENDPOINT, AZURE_SEARCH_API_KEY, AZURE_SEARCH_INDEX
"""
import os, glob, uuid
from dotenv import load_dotenv
from azure.search.documents import SearchClient
from azure.core.credentials import AzureKeyCredential

load_dotenv()

ENDPOINT = os.getenv("AZURE_SEARCH_ENDPOINT")
API_KEY = os.getenv("AZURE_SEARCH_API_KEY")
INDEX = os.getenv("AZURE_SEARCH_INDEX", "microsoft-museum-kb")

assert ENDPOINT and API_KEY, "Set AZURE_SEARCH_ENDPOINT and AZURE_SEARCH_API_KEY in .env"

client = SearchClient(ENDPOINT, INDEX, AzureKeyCredential(API_KEY))

batch = []
for path in glob.glob(os.path.join("data", "kb", "*.md")):
    title = os.path.basename(path).replace('.md','')
    with open(path, 'r', encoding='utf-8') as f:
        text = f.read()
    # simple split by paragraphs
    parts = [p.strip() for p in text.split('
') if p.strip()]
    for i, part in enumerate(parts):
        if part.startswith('Source:'):
            source_url = part.replace('Source: ', '')
        else:
            source_url = ''
        doc = {
            "id": f"{title}-{i}-{uuid.uuid4().hex[:8]}",
            "title": title,
            "product": title,
            "year": 0,
            "date": "",
            "content": part,
            "source_url": source_url,
        }
        batch.append(doc)

print(f"Uploading {len(batch)} documents to index '{INDEX}'...")
result = client.upload_documents(documents=batch)
print("Done.", result)
