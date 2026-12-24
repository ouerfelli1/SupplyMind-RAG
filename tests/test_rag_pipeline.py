from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from pydantic import ValidationError

from backend.app.schemas.chat import ChunkCitation, QueryRequest
from backend.app.services.rag_engine import HybridRAGEngine


def test_query_request_rejects_blank_string() -> None:
    with pytest.raises(ValidationError):
        QueryRequest(query="     ")


def test_query_request_rejects_too_short() -> None:
    with pytest.raises(ValidationError):
        QueryRequest(query="ab")


def test_query_request_valid_payload() -> None:
    req = QueryRequest(query="  Quelle est la règle DDP ?  ", top_k=5)
    assert req.query == "Quelle est la règle DDP ?"
    assert req.top_k == 5


def test_chunk_citation_is_immutable() -> None:
    citation = ChunkCitation(
        chunk_id="doc_1",
        source="iso_9001.md",
        page=1,
        score=0.91,
        content="Contenu certifié.",
    )
    with pytest.raises(ValidationError):
        citation.score = 0.5  # type: ignore[misc]


def test_rrf_fusion_formula() -> None:
    k = 60
    score_both = (1 / (k + 1)) + (1 / (k + 2))
    score_single = 1 / (k + 1)
    assert score_both > score_single


async def test_hybrid_rag_engine_retrieve_and_stream() -> None:
    with (
        patch("backend.app.services.rag_engine.SentenceTransformer") as mock_emb,
        patch("backend.app.services.rag_engine.CrossEncoder") as mock_rerank,
    ):
        mock_emb.return_value.encode.return_value.tolist.return_value = [0.1, 0.2]
        mock_rerank.return_value.predict.return_value = [2.5, 0.5]

        engine = HybridRAGEngine()
        fake_response = MagicMock()
        fake_response.status_code = 200
        fake_response.json.return_value = {
            "result": [
                {
                    "payload": {
                        "chunk_id": "iso_9001_2015_qualite_s1_c1",
                        "source": "iso_9001_2015_qualite.md",
                        "page": 1,
                        "content": "Clause 8.4.2 OTIF 96.5% fournisseur Tier-1.",
                    }
                }
            ]
        }

        with patch("httpx.AsyncClient.post", new=AsyncMock(return_value=fake_response)):
            citations = await engine.retrieve_and_rerank(
                "OTIF fournisseur Tier-1", top_k=2, filters={"category": "norme_iso"}
            )
            assert len(citations) >= 1
            assert citations[0].score > 0.5

        tokens = [tok async for tok in engine.stream_answer("OTIF ?", citations)]
        assert len("".join(tokens)) > 10
