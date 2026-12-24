from httpx import AsyncClient


async def test_health_endpoint(async_client: AsyncClient) -> None:
    resp = await async_client.get("/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["postgres"] is True
    assert data["reranker_loaded"] is True


async def test_chat_sync_valid_query(async_client: AsyncClient) -> None:
    resp = await async_client.post("/api/v1/chat/sync", json={"query": "Qui paie les droits de douane en DDP ?"})
    assert resp.status_code == 200
    body = resp.json()
    assert "vendeur" in body["answer"]
    assert len(body["citations"]) == 1
    assert body["citations"][0]["chunk_id"] == "incoterms_2020_icc_s1_c1"


async def test_chat_sync_rejects_empty_query_with_422(async_client: AsyncClient) -> None:
    resp = await async_client.post("/api/v1/chat/sync", json={"query": "   "})
    assert resp.status_code == 422


async def test_chat_stream_sse_events(async_client: AsyncClient) -> None:
    async with async_client.stream(
        "POST", "/api/v1/chat/stream", json={"query": "Explique l'Incoterm DDP"}
    ) as response:
        assert response.status_code == 200
        assert "text/event-stream" in response.headers["content-type"]
        raw_text = (await response.aread()).decode("utf-8")
        assert "event: status" in raw_text
        assert "event: sources" in raw_text
        assert "event: token" in raw_text
