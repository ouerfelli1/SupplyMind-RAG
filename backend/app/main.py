import json
import time
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from typing import Literal

import httpx
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession
from sse_starlette.sse import EventSourceResponse

from backend.app.core.config import settings
from backend.app.core.database import AsyncSessionLocal, Base, engine, get_db_session
from backend.app.models.chat import ChatMessageModel, ChatSessionModel
from backend.app.schemas.chat import HealthCheckResponse, QueryRequest, QueryResponse
from backend.app.services.rag_engine import HybridRAGEngine


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    app.state.rag_engine = HybridRAGEngine()
    yield
    await engine.dispose()

app = FastAPI(title=settings.APP_NAME, version=settings.APP_VERSION, lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

def get_rag_engine(request: Request) -> HybridRAGEngine:
    return request.app.state.rag_engine

@app.get("/health", response_model=HealthCheckResponse)
async def health_check(request: Request, db: AsyncSession = Depends(get_db_session)) -> HealthCheckResponse:
    pg_ok = False
    try:
        await db.execute(text("SELECT 1"))
        pg_ok = True
    except Exception:
        pg_ok = False

    qdrant_ok = False
    try:
        async with httpx.AsyncClient(timeout=2.0) as client:
            r = await client.get(f"http://{settings.QDRANT_HOST}:{settings.QDRANT_PORT}/collections")
            qdrant_ok = r.status_code == 200
    except Exception:
        qdrant_ok = False

    reranker_ok = hasattr(request.app.state, "rag_engine") and request.app.state.rag_engine is not None
    status: Literal["ok", "degraded"] = "ok" if (pg_ok and qdrant_ok and reranker_ok) else "degraded"
    return HealthCheckResponse(
        status=status,
        postgres=pg_ok,
        qdrant=qdrant_ok,
        reranker_loaded=reranker_ok,
        timestamp=datetime.now(UTC),
    )

@app.post("/api/v1/chat/sync", response_model=QueryResponse)
async def chat_sync(
    payload: QueryRequest,
    rag: HybridRAGEngine = Depends(get_rag_engine),
    db: AsyncSession = Depends(get_db_session),
) -> QueryResponse:
    t0 = time.perf_counter()
    citations = await rag.retrieve_and_rerank(payload.query, top_k=payload.top_k, filters=payload.filters)
    tokens = [tok async for tok in rag.stream_answer(payload.query, citations)]
    answer = "".join(tokens).strip()
    latency_ms = round((time.perf_counter() - t0) * 1000, 2)

    session = await db.get(ChatSessionModel, payload.session_id)
    if not session:
        session = ChatSessionModel(id=payload.session_id)
        db.add(session)
    db.add(ChatMessageModel(session_id=payload.session_id, role="user", content=payload.query))
    db.add(
        ChatMessageModel(
            session_id=payload.session_id,
            role="assistant",
            content=answer,
            latency_ms=latency_ms,
            citations_data=[c.model_dump() for c in citations],
        )
    )
    return QueryResponse(session_id=payload.session_id, answer=answer, citations=citations, latency_ms=latency_ms)

@app.post("/api/v1/chat/stream")
async def chat_stream(
    payload: QueryRequest,
    request: Request,
    rag: HybridRAGEngine = Depends(get_rag_engine),
) -> EventSourceResponse:
    async def event_generator() -> AsyncGenerator[dict, None]:
        t0 = time.perf_counter()
        yield {"event": "status", "data": json.dumps({"step": "retrieval", "message": "Recherche hybride Qdrant + BM25..."})}
        citations = await rag.retrieve_and_rerank(payload.query, top_k=payload.top_k, filters=payload.filters)
        yield {"event": "sources", "data": json.dumps([c.model_dump() for c in citations])}

        full_answer: list[str] = []
        async for token in rag.stream_answer(payload.query, citations):
            if await request.is_disconnected():
                break
            full_answer.append(token)
            yield {"event": "token", "data": json.dumps({"token": token})}

        total_ms = round((time.perf_counter() - t0) * 1000, 2)
        async with AsyncSessionLocal() as db:
            session = await db.get(ChatSessionModel, payload.session_id)
            if not session:
                db.add(ChatSessionModel(id=payload.session_id))
            db.add(ChatMessageModel(session_id=payload.session_id, role="user", content=payload.query))
            db.add(
                ChatMessageModel(
                    session_id=payload.session_id,
                    role="assistant",
                    content="".join(full_answer).strip(),
                    latency_ms=total_ms,
                    citations_data=[c.model_dump() for c in citations],
                )
            )
            await db.commit()

        yield {"event": "done", "data": json.dumps({"session_id": str(payload.session_id), "total_latency_ms": total_ms})}

    return EventSourceResponse(event_generator())

@app.get("/api/v1/history")
async def get_history(limit: int = 10, offset: int = 0, db: AsyncSession = Depends(get_db_session)) -> list[dict]:
    if limit < 1 or limit > 50 or offset < 0:
        raise HTTPException(status_code=422, detail="Paramètres de pagination invalides.")
    stmt = select(ChatMessageModel).order_by(ChatMessageModel.created_at.desc()).limit(limit).offset(offset)
    rows = (await db.execute(stmt)).scalars().all()
    return [
        {
            "id": str(r.id),
            "session_id": str(r.session_id),
            "role": r.role,
            "content": r.content,
            "latency_ms": r.latency_ms,
            "citations": r.citations_data or [],
        }
        for r in rows
    ]
