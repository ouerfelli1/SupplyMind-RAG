import os

import httpx
from dotenv import load_dotenv
from sentence_transformers import SentenceTransformer

load_dotenv()

host = os.getenv("QDRANT_HOST", "localhost")
port = os.getenv("QDRANT_PORT", "6333")
collection = os.getenv("QDRANT_COLLECTION", "supplymind_chunks")
model = SentenceTransformer(os.getenv("EMBEDDING_MODEL", "all-MiniLM-L6-v2"))

query = "Qui paie les frais de douane et surestaries en cas de blocage DDP ?"
query_vector = model.encode(query, normalize_embeddings=True).tolist()

response = httpx.post(
    f"http://{host}:{port}/collections/{collection}/points/search",
    json={
        "vector": query_vector,
        "filter": {"must": [{"key": "category", "match": {"value": "incident_capa"}}]},
        "limit": 3,
        "with_payload": True,
    },
)
response.raise_for_status()
results = response.json()["result"]

print(f"\nRequête : {query}")
for rank, hit in enumerate(results, 1):
    p = hit["payload"]
    print(f"[{rank}] Score: {hit['score']:.4f} | Source: {p['source']} | Chunk: {p['chunk_id']}")
    print(f"    {p['content'][:140]}...\n")
