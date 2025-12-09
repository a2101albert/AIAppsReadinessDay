
"""
Ingest Markdown KB files from ./data/kb into Azure AI Search.
Usage:
  python infra/ingest_search.py
Requires env vars (see .env.example): AZURE_SEARCH_ENDPOINT, AZURE_SEARCH_API_KEY, AZURE_SEARCH_INDEX
"""
import os, glob, uuid, re, json
from dotenv import load_dotenv
from azure.search.documents import SearchClient
from azure.search.documents.indexes import SearchIndexClient
from azure.search.documents.indexes.models import SearchIndex, SimpleField, SearchableField, SearchFieldDataType
from azure.core.credentials import AzureKeyCredential

load_dotenv()

ENDPOINT = os.getenv("AZURE_SEARCH_ENDPOINT")
API_KEY = os.getenv("AZURE_SEARCH_API_KEY")
INDEX = os.getenv("AZURE_SEARCH_INDEX", "microsoft-museum-kb")

assert ENDPOINT and API_KEY, "Set AZURE_SEARCH_ENDPOINT and AZURE_SEARCH_API_KEY in .env"

index_client = SearchIndexClient(ENDPOINT, AzureKeyCredential(API_KEY))
client = SearchClient(ENDPOINT, INDEX, AzureKeyCredential(API_KEY))

def ensure_index():
    """Create the index if it does not exist, using infra/search_index.json if present, else a default schema."""
    try:
        index_client.get_index(INDEX)
        return
    except Exception:
        pass
    schema_path = os.path.join("infra", "search_index.json")
    if os.path.exists(schema_path):
        try:
            with open(schema_path, "r", encoding="utf-8") as f:
                schema = json.load(f)
            name = schema.get("name", INDEX)
            fields_def = schema.get("fields", [])
            fields = []
            for fld in fields_def:
                dtype = getattr(SearchFieldDataType, fld["type"].upper())
                if fld.get("searchable"):
                    fields.append(SearchableField(
                        name=fld["name"], type=dtype,
                        searchable=True,
                        filterable=fld.get("filterable", False),
                        sortable=fld.get("sortable", False),
                        facetable=fld.get("facetable", False),
                        analyzer=fld.get("analyzer"),
                    ))
                else:
                    fields.append(SimpleField(
                        name=fld["name"], type=dtype,
                        key=fld.get("key", False),
                        filterable=fld.get("filterable", False),
                        sortable=fld.get("sortable", False),
                        facetable=fld.get("facetable", False),
                    ))
            index = SearchIndex(name=name, fields=fields)
            index_client.create_index(index)
            print(f"Created index '{name}' from infra/search_index.json")
            return
        except Exception as e:
            print(f"Failed to create index from schema: {e}. Falling back to default schema.")
    # Default schema
    fields = [
        SimpleField(name="id", type=SearchFieldDataType.String, key=True),
        SimpleField(name="title", type=SearchFieldDataType.String, filterable=True, sortable=True),
        SimpleField(name="product", type=SearchFieldDataType.String, filterable=True, sortable=True),
        SimpleField(name="year", type=SearchFieldDataType.Int32, filterable=True, sortable=True),
        SimpleField(name="date", type=SearchFieldDataType.String, filterable=True, sortable=True),
        SearchableField(name="content", type=SearchFieldDataType.String, searchable=True),
        SimpleField(name="source_url", type=SearchFieldDataType.String, filterable=True),
    ]
    index = SearchIndex(name=INDEX, fields=fields)
    index_client.create_index(index)
    print(f"Created index '{INDEX}' with default schema")

ensure_index()
batch = []
for path in glob.glob(os.path.join("data", "kb", "*.md")):
    title = os.path.basename(path).replace('.md','')
    with open(path, 'r', encoding='utf-8') as f:
        text = f.read()
    # simple split by paragraphs
        # split by two or more newlines to get logical chunks
        parts = [p.strip() for p in re.split(r"\n{2,}", text) if p.strip()]
    for i, part in enumerate(parts):
            # extract Source: line anywhere in the chunk
            m = re.search(r"^Source:\s*(.+)$", part, flags=re.MULTILINE)
            source_url = m.group(1).strip() if m else ''
            # remove Source line from content
            content = re.sub(r"^Source:\s*.+$", "", part, flags=re.MULTILINE).strip()
            doc = {
                "id": f"{title}-{i}-{uuid.uuid4().hex[:8]}",
                "title": title,
                "product": title,
                "year": 0,
                "date": "",
                "content": content,
                "source_url": source_url,
            }
            batch.append(doc)

print(f"Uploading {len(batch)} documents to index '{INDEX}'...")
result = client.upload_documents(documents=batch)
print("Done.", result)
