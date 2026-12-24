import os
import re
import uuid
from pathlib import Path

from dotenv import load_dotenv
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, HnswConfigDiff, PointStruct, VectorParams
from sentence_transformers import SentenceTransformer

load_dotenv()

QDRANT_HOST = os.getenv("QDRANT_HOST", "localhost")
QDRANT_PORT = int(os.getenv("QDRANT_PORT", "6333"))
COLLECTION_NAME = os.getenv("QDRANT_COLLECTION", "supplymind_chunks")
EMBEDDING_MODEL_NAME = os.getenv("EMBEDDING_MODEL", "all-MiniLM-L6-v2")
RAW_DATA_DIR = Path("data/raw")
BATCH_SIZE = 64

def smart_markdown_chunker(text: str, source: str, category: str, max_chars: int = 1200, overlap: int = 150) -> list[dict]:
    sections = re.split(r"(?=\n## )", text.strip())
    chunks = []
    doc_id = Path(source).stem
    for sec_idx, section in enumerate(sections):
        section = section.strip()
        if not section:
            continue
        start, part_idx = 0, 0
        while start < len(section):
            chunk_text = section[start : start + max_chars].strip()
            if chunk_text:
                chunks.append({
                    "id": str(uuid.uuid4()),
                    "doc_id": doc_id,
                    "source": source,
                    "page": sec_idx + 1,
                    "category": category,
                    "chunk_id": f"{doc_id}_s{sec_idx + 1}_c{part_idx + 1}",
                    "content": chunk_text,
                })
            start += max_chars - overlap
            part_idx += 1
    return chunks

def detect_category(filename: str) -> str:
    lower = filename.lower()
    if "iso" in lower:
        return "norme_iso"
    if "incoterm" in lower:
        return "incoterms_douane"
    if "capa" in lower:
        return "incident_capa"
    return "general"

def main() -> None:
    print(f"[1/4] Chargement modèle : {EMBEDDING_MODEL_NAME}...")
    model = SentenceTransformer(EMBEDDING_MODEL_NAME)
    vector_size = model.get_sentence_embedding_dimension()
    assert vector_size is not None

    print(f"[2/4] Connexion Qdrant ({QDRANT_HOST}:{QDRANT_PORT})...")
    client = QdrantClient(host=QDRANT_HOST, port=QDRANT_PORT)
    if client.collection_exists(COLLECTION_NAME):
        client.delete_collection(COLLECTION_NAME)

    client.create_collection(
        collection_name=COLLECTION_NAME,
        vectors_config=VectorParams(size=vector_size, distance=Distance.COSINE),
        hnsw_config=HnswConfigDiff(m=16, ef_construct=100),
    )

    print(f"[3/4] Lecture et découpage dans {RAW_DATA_DIR}...")
    all_chunks: list[dict] = []
    for file_path in sorted(RAW_DATA_DIR.glob("*.md")):
        content = file_path.read_text(encoding="utf-8")
        file_chunks = smart_markdown_chunker(content, source=file_path.name, category=detect_category(file_path.name))
        all_chunks.extend(file_chunks)
        print(f"  - {file_path.name} -> {len(file_chunks)} chunks")

    print(f"[4/4] Indexation de {len(all_chunks)} chunks dans Qdrant...")
    for i in range(0, len(all_chunks), BATCH_SIZE):
        batch = all_chunks[i : i + BATCH_SIZE]
        vectors = model.encode([item["content"] for item in batch], normalize_embeddings=True).tolist()
        points = [
            PointStruct(
                id=item["id"],
                vector=vec,
                payload={k: item[k] for k in ("doc_id", "source", "page", "category", "chunk_id", "content")},
            )
            for item, vec in zip(batch, vectors)
        ]
        client.upsert(collection_name=COLLECTION_NAME, points=points)

    print(f"SUCCÈS ! Total points dans Qdrant : {client.get_collection(COLLECTION_NAME).points_count}")
if __name__ == "__main__":
    main()
    
