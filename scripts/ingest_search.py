
"""
Ingest Markdown KB files from ./data/kb into Azure AI Search.
Usage:
  python infra/ingest_search.py
Requires env vars (see .env): AZURE_SEARCH_ENDPOINT, AZURE_SEARCH_API_KEY, AZURE_SEARCH_INDEX
Optional env vars for vectorization: AZURE_AI_ENDPOINT, AZURE_EMBEDDING_DEPLOYMENT_NAME
"""
import os, glob, uuid, re, json
from pathlib import Path
from dotenv import load_dotenv
from azure.search.documents import SearchClient
from azure.search.documents.indexes import SearchIndexClient
from azure.search.documents.indexes.models import (
    SearchIndex, 
    SimpleField, 
    SearchableField, 
    SearchFieldDataType,
    SearchField,
    VectorSearch,
    HnswAlgorithmConfiguration,
    HnswParameters,
    VectorSearchProfile,
    AzureOpenAIVectorizer,
    AzureOpenAIVectorizerParameters
)
from azure.core.credentials import AzureKeyCredential

# Load .env from project root (parent of infra/)
project_root = Path(__file__).parent.parent
load_dotenv(project_root / ".env")

ENDPOINT = os.getenv("AZURE_SEARCH_ENDPOINT")
API_KEY = os.getenv("AZURE_SEARCH_API_KEY")
INDEX = os.getenv("AZURE_SEARCH_INDEX", "microsoft-museum-kb")

# Optional: Azure OpenAI for embeddings
AZURE_AI_ENDPOINT = os.getenv("AZURE_AI_ENDPOINT")
AZURE_EMBEDDING_DEPLOYMENT = os.getenv("AZURE_EMBEDDING_DEPLOYMENT_NAME", "text-embedding-ada-002")
AZURE_OPENAI_API_KEY = os.getenv("AZURE_OPENAI_API_KEY")  # Optional if using managed identity

assert ENDPOINT and API_KEY, "Set AZURE_SEARCH_ENDPOINT and AZURE_SEARCH_API_KEY in .env"

index_client = SearchIndexClient(ENDPOINT, AzureKeyCredential(API_KEY))
client = SearchClient(ENDPOINT, INDEX, AzureKeyCredential(API_KEY))

def delete_index_if_exists():
    """Delete the index if it exists."""
    try:
        index_client.delete_index(INDEX)
        print(f"Deleted existing index '{INDEX}'")
    except Exception:
        pass  # Index doesn't exist

def ensure_index():
    """Create the index if it does not exist, using infra/search_index.json if present, else a default schema."""
    # Always recreate the index to ensure schema is up to date
    delete_index_if_exists()
    
    schema_path = os.path.join(project_root, "infra", "search_index.json")
    if os.path.exists(schema_path):
        try:
            with open(schema_path, "r", encoding="utf-8") as f:
                schema = json.load(f)
            
            # Substitute environment variables in the schema
            schema_str = json.dumps(schema)
            schema_str = schema_str.replace("${AZURE_AI_ENDPOINT}", AZURE_AI_ENDPOINT or "")
            schema_str = schema_str.replace("${AZURE_EMBEDDING_DEPLOYMENT_NAME}", AZURE_EMBEDDING_DEPLOYMENT or "")
            schema = json.loads(schema_str)
            
            name = schema.get("name", INDEX)
            fields_def = schema.get("fields", [])
            fields = []
            
            # Map Edm types to SearchFieldDataType
            type_mapping = {
                "Edm.String": SearchFieldDataType.String,
                "Edm.Int32": SearchFieldDataType.Int32,
                "Edm.Int64": SearchFieldDataType.Int64,
                "Edm.Double": SearchFieldDataType.Double,
                "Edm.Boolean": SearchFieldDataType.Boolean,
                "Edm.DateTimeOffset": SearchFieldDataType.DateTimeOffset,
                "Edm.GeographyPoint": SearchFieldDataType.GeographyPoint,
                "Collection(Edm.String)": SearchFieldDataType.Collection(SearchFieldDataType.String),
                "Collection(Edm.Single)": SearchFieldDataType.Collection(SearchFieldDataType.Single),
            }
            
            for fld in fields_def:
                fld_type = fld["type"]
                dtype = type_mapping.get(fld_type, SearchFieldDataType.String)
                
                # Check if this is a vector field
                if fld.get("dimensions"):
                    fields.append(SearchField(
                        name=fld["name"],
                        type=dtype,
                        searchable=fld.get("searchable", True),
                        filterable=fld.get("filterable", False),
                        sortable=fld.get("sortable", False),
                        facetable=fld.get("facetable", False),
                        retrievable=fld.get("retrievable", True),
                        vector_search_dimensions=fld.get("dimensions"),
                        vector_search_profile_name=fld.get("vectorSearchProfile")
                    ))
                elif fld.get("searchable"):
                    fields.append(SearchableField(
                        name=fld["name"], type=dtype,
                        searchable=True,
                        filterable=fld.get("filterable", False),
                        sortable=fld.get("sortable", False),
                        facetable=fld.get("facetable", False),
                        analyzer_name=fld.get("analyzer"),
                    ))
                else:
                    fields.append(SimpleField(
                        name=fld["name"], type=dtype,
                        key=fld.get("key", False),
                        filterable=fld.get("filterable", False),
                        sortable=fld.get("sortable", False),
                        facetable=fld.get("facetable", False),
                    ))
            
            # Build vector search configuration if present
            vector_search = None
            if "vectorSearch" in schema:
                vs_config = schema["vectorSearch"]
                
                # Build algorithms
                algorithms = []
                for algo in vs_config.get("algorithms", []):
                    if algo.get("kind") == "hnsw":
                        params = algo.get("hnswParameters", {})
                        algorithms.append(HnswAlgorithmConfiguration(
                            name=algo["name"],
                            parameters=HnswParameters(
                                m=params.get("m", 4),
                                ef_construction=params.get("efConstruction", 400),
                                ef_search=params.get("efSearch", 500),
                                metric=params.get("metric", "cosine"),
                            )
                        ))
                
                # Build vectorizers
                vectorizers = []
                for vec in vs_config.get("vectorizers", []):
                    if vec.get("kind") == "azureOpenAI":
                        params = vec.get("azureOpenAIParameters", {})
                        resource_uri = params.get("resourceUri", "")
                        deployment_name = params.get("deploymentId", "")
                        model_name = params.get("modelName", "text-embedding-ada-002")
                        # Only add vectorizer if we have a valid endpoint and deployment
                        if resource_uri and deployment_name:
                            vectorizers.append(AzureOpenAIVectorizer(
                                vectorizer_name=vec["name"],
                                parameters=AzureOpenAIVectorizerParameters(
                                    resource_uri=resource_uri,
                                    deployment_name=deployment_name,
                                    model_name=model_name,
                                    api_key=AZURE_OPENAI_API_KEY if AZURE_OPENAI_API_KEY else None
                                )
                            ))
                        else:
                            print("Warning: Skipping Azure OpenAI vectorizer because resourceUri or deploymentId is missing after env substitution.")
                
                # Build profiles
                profiles = []
                for profile in vs_config.get("profiles", []):
                    profiles.append(VectorSearchProfile(
                        name=profile["name"],
                        algorithm_configuration_name=profile["algorithm"],
                        vectorizer_name=profile.get("vectorizer") if vectorizers else None
                    ))
                
                vector_search = VectorSearch(
                    algorithms=algorithms,
                    profiles=profiles,
                    vectorizers=vectorizers if vectorizers else None
                )
            
            index = SearchIndex(
                name=name, 
                fields=fields,
                vector_search=vector_search
            )
            index_client.create_index(index)
            print(f"Created index '{name}' from infra/search_index.json")
            if vector_search:
                print(f"  - Vector search enabled with {len(algorithms)} algorithm(s) and {len(vectorizers)} vectorizer(s)")
            return
        except Exception as e:
            print(f"Failed to create index from schema: {e}. Falling back to default schema.")
    # Default schema (without vector search)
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
    # split by two or more newlines to get logical chunks
    parts = [p.strip() for p in re.split(r"\n{2,}", text) if p.strip()]
    for i, part in enumerate(parts):
        # extract Source: line anywhere in the chunk
        m = re.search(r"^Source:\s*(.+)$", part, flags=re.MULTILINE)
        source_url = m.group(1).strip() if m else Path(path).as_posix()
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
