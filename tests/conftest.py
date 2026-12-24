from collections.abc import AsyncGenerator
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import ASGITransport, AsyncClient

from backend.app.core.database import get_db_session
from backend.app.main import app, get_rag_engine
from backend.app.schemas.chat import ChunkCitation


@pytest.fixture
def mock_citations() -> list[ChunkCitation]:
    return [
        ChunkCitation(
            chunk_id="incoterms_2020_icc_s1_c1",
            source="incoterms_2020_icc.md",
            page=1,
            score=0.94,
            content="Sous l'Incoterm DDP, le vendeur paie le dédouanement import et les droits de douane.",
        )
    ]


@pytest.fixture
def mock_rag_engine(mock_citations: list[ChunkCitation]) -> MagicMock:
    engine = MagicMock()
    engine.retrieve_and_rerank = AsyncMock(return_value=mock_citations)

    async def fake_stream(query: str, citations: list[ChunkCitation]) -> AsyncGenerator[str, None]:
        for word in ["Sous ", "DDP, ", "le ", "vendeur ", "paie ", "[1]."]:
            yield word

    engine.stream_answer = fake_stream
    return engine


@pytest.fixture
def mock_db_session() -> AsyncMock:
    session = AsyncMock()
    session.add = MagicMock()
    session.get = AsyncMock(return_value=None)
    session.execute = AsyncMock()
    session.commit = AsyncMock()
    return session


@pytest.fixture
async def async_client(mock_rag_engine: MagicMock, mock_db_session: AsyncMock) -> AsyncGenerator[AsyncClient, None]:
    app.dependency_overrides[get_rag_engine] = lambda: mock_rag_engine
    app.dependency_overrides[get_db_session] = lambda: mock_db_session
    app.state.rag_engine = mock_rag_engine

    fake_session_ctx = MagicMock()
    fake_session_ctx.__aenter__ = AsyncMock(return_value=mock_db_session)
    fake_session_ctx.__aexit__ = AsyncMock(return_value=None)

    with patch("backend.app.main.AsyncSessionLocal", return_value=fake_session_ctx):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            yield client

    app.dependency_overrides.clear()
