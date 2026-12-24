# Backlog Technique MoSCoW — SupplyMind-RAG

## 1. MUST HAVE (Indispensables pour la Livraison Finale S7)
- **US-01 (S2) — Ingestion & Chunking Structuré :** Découpage des documents Supply Chain/ISO (512 tokens, overlap 64) avec métadonnées (`doc_id`, `page`, `chunk_id`, `source`, `category`).
- **US-02 (S2) — Indexation Vectorielle HNSW :** Qdrant & PostgreSQL sous Docker Compose avec volumes persistants, index HNSW ($m=16, ef\_construct=100$), distance Cosine, insertion par batchs de 64.
- **US-03 (S3) — Retrieval Hybride & Reranking :** Fusion RRF ($k=60$) entre Qdrant (Dense) et BM25 (Sparse) + Cross-Encoder `BAAI/bge-reranker-base` (Top-5 en < 150 ms) + évaluation Ragas (`Faithfulness` >= 0.85) sur Golden Dataset (15 triplets).
- **US-04 (S4) — API REST FastAPI & Pydantic v2 :** Validation stricte (rejet HTTP 422 si prompt vide), persistance asynchrone SQLAlchemy 2.0 + `asyncpg` dans PostgreSQL, Swagger UI.
- **US-05 (S4/S5) — Streaming SSE :** Endpoint `POST /api/v1/chat/stream` émettant `status`, `sources`, `token`, `done` avec TTFT < 800 ms.
- **US-06 (S5) — Interface Web Next.js / React :** `ChatWindow` (curseur streaming + bouton Stop `AbortController`), `SourceDrawer` interactif et `AnalyticsDashboard`.
- **US-07 (S6) — Assurance Qualité & CI/CD :** Suite Pytest 100 % mockée (`AsyncMock`, < 3 s, couverture >= 80 %), linters `ruff` et `mypy`, workflow GitHub Actions vert.
- **US-08 (S7) — Conteneurisation Production Multi-Stage :** Dockerfiles sécurisés (`USER 10001`, backend < 350 Mo, frontend standalone) + `docker-compose.prod.yml`.

## 2. SHOULD HAVE
- **US-09 — Tracing MLOps (Langfuse / OpenTelemetry) :** Mesure découpée des latences par étape.
- **US-10 — Cache Sémantique Redis :** Cache des requêtes similaires (> 0.95) servi en < 50 ms.
- **US-11 — Évaluation Continue Ragas :** Script automatisé sur le Golden Dataset.

## 3. COULD HAVE
- **US-12 — Manifests Kubernetes (`k8s-manifests.yaml`) :** Namespace, Deployment, Service, HPA et Ingress Nginx sans buffering SSE.

## 4. WON'T HAVE
- Fine-tuning d'un LLM 70B, facturation Stripe, application mobile native.
