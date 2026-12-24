import asyncio
import math
import re
from collections.abc import AsyncGenerator
from pathlib import Path

import httpx
from openai import AsyncOpenAI
from rank_bm25 import BM25Okapi
from sentence_transformers import CrossEncoder, SentenceTransformer

from backend.app.core.config import settings
from backend.app.schemas.chat import ChunkCitation


def _tokenize(text: str) -> list[str]:
    return re.findall(r"\w+", text.lower())


class HybridRAGEngine:
    def __init__(self) -> None:
        self.embedder = SentenceTransformer(settings.EMBEDDING_MODEL)
        self.reranker = CrossEncoder(settings.RERANKER_MODEL)
        self.corpus_chunks: list[dict] = []
        self.bm25: BM25Okapi | None = None
        self._load_bm25_corpus()

    def _load_bm25_corpus(self) -> None:
        raw_dir = Path("data/raw")
        if not raw_dir.exists():
            return
        for file_path in sorted(raw_dir.glob("*.md")):
            text = file_path.read_text(encoding="utf-8")
            sections = re.split(r"(?=\n## )", text.strip())
            doc_id = file_path.stem
            for sec_idx, section in enumerate(sections):
                section = section.strip()
                if not section:
                    continue
                start, part_idx = 0, 0
                while start < len(section):
                    chunk_text = section[start : start + 1200].strip()
                    if chunk_text:
                        self.corpus_chunks.append({
                            "chunk_id": f"{doc_id}_s{sec_idx + 1}_c{part_idx + 1}",
                            "source": file_path.name,
                            "page": sec_idx + 1,
                            "content": chunk_text,
                        })
                    start += 1050
                    part_idx += 1
        if self.corpus_chunks:
            self.bm25 = BM25Okapi([_tokenize(c["content"]) for c in self.corpus_chunks])

    async def retrieve_and_rerank(self, query: str, top_k: int = 5, filters: dict | None = None) -> list[ChunkCitation]:
        query_vec = await asyncio.to_thread(
            lambda: self.embedder.encode(query, normalize_embeddings=True).tolist()
        )
        qdrant_payload: dict = {"vector": query_vec, "limit": 20, "with_payload": True}
        if filters:
            qdrant_payload["filter"] = {
                "must": [{"key": k, "match": {"value": v}} for k, v in filters.items()]
            }

        dense_hits: list[dict] = []
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.post(
                f"http://{settings.QDRANT_HOST}:{settings.QDRANT_PORT}/collections/{settings.QDRANT_COLLECTION}/points/search",
                json=qdrant_payload,
            )
            if resp.status_code == 200:
                dense_hits = [h["payload"] for h in resp.json().get("result", [])]

        sparse_hits: list[dict] = []
        if self.bm25 and self.corpus_chunks:
            scores = self.bm25.get_scores(_tokenize(query))
            ranked_indices = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)[:20]
            sparse_hits = [self.corpus_chunks[i] for i in ranked_indices if scores[i] > 0]

        rrf_scores: dict[str, float] = {}
        chunk_map: dict[str, dict] = {}
        for rank, item in enumerate(dense_hits, 1):
            cid = item["chunk_id"]
            chunk_map[cid] = item
            rrf_scores[cid] = rrf_scores.get(cid, 0.0) + 1.0 / (60 + rank)
        for rank, item in enumerate(sparse_hits, 1):
            cid = item["chunk_id"]
            chunk_map[cid] = item
            rrf_scores[cid] = rrf_scores.get(cid, 0.0) + 1.0 / (60 + rank)

        candidates = [chunk_map[cid] for cid in sorted(rrf_scores, key=lambda x: rrf_scores[x], reverse=True)[:15]]
        if not candidates:
            return []

        pairs = [(query, c["content"]) for c in candidates]
        raw_logits = await asyncio.to_thread(self.reranker.predict, pairs)

        scored: list[tuple[float, dict]] = []
        for logit, cand in zip(raw_logits, candidates):
            prob = round(1.0 / (1.0 + math.exp(-float(logit))), 4)
            scored.append((prob, cand))
        scored.sort(key=lambda x: x[0], reverse=True)

        return [
            ChunkCitation(
                chunk_id=c["chunk_id"],
                source=c["source"],
                page=int(c.get("page", 1)),
                score=prob,
                content=c["content"],
            )
            for prob, c in scored[:top_k]
        ]

    async def stream_answer(self, query: str, citations: list[ChunkCitation]) -> AsyncGenerator[str, None]:
        if not citations:
            yield "Le corpus documentaire disponible ne permet pas de répondre avec certitude à cette question."
            return

        context_str = "\n\n".join(
            f"[{idx}] ({c.source}, p.{c.page}): {c.content}" for idx, c in enumerate(citations, 1)
        )
        system_prompt = (
            "Tu es SupplyMind-RAG, auditeur expert Supply Chain, ISO 9001 et Incoterms 2020. "
            "Réponds en français uniquement à partir des extraits fournis en citant les sources, [2]. "
            "Si l'information manque, indique-le clairement sans rien inventer."
        )

        if settings.OPENAI_API_KEY and not settings.OPENAI_API_KEY.startswith("gsk_votre"):
            client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY, base_url=settings.OPENAI_BASE_URL)
            stream = await client.chat.completions.create(
                model=settings.LLM_MODEL,
                temperature=0.1,
                stream=True,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": f"Contexte :\n{context_str}\n\nQuestion : {query}"},
                ],
            )
            async for chunk in stream:
                delta = chunk.choices[0].delta.content
                if delta:
                    yield delta
        else:
            fallback = (
                f"D'après l'analyse documentaire SupplyMind-RAG, voici les éléments vérifiés :\n\n"
                f"{citations[0].content[:480]}...\n\n"
                f"Sources vérifiées : {', '.join(f'[{i}] {c.source}' for i, c in enumerate(citations, 1))}."
            )
            for word in fallback.split(" "):
                yield word + " "
                await asyncio.sleep(0.02)
