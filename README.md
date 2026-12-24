# SupplyMind-RAG — Plateforme Intelligente d'Audit Qualité, Logistique & Supply Chain

> **Projet Fédérateur d'Ingénierie IA, Big Data & Business Intelligence (M2 AI-BD_BI)**  
> **Réalisé par :** Ouerfelli Oumaima

---

## 1. Vision Produit & Problème Métier
**SupplyMind-RAG** est un assistant d'entreprise basé sur une architecture **RAG Hybride (Retrieval-Augmented Generation)** conçu pour les **Supply Chain Managers**, **Quality Managers** et **Auditeurs Logistiques**. 

Il permet d'interroger en langage naturel un corpus documentaire complexe (norme **ISO 9001:2015**, règles **Incoterms 2020 ICC**, nomenclatures douanières et fiches d'actions correctives **CAPA**) afin d'obtenir des réponses synthétiques en streaming temps réel, accompagnées de **citations vérifiables** et d'un score de fidélité factuelle (`Faithfulness` >= 0.85).

---

## 2. Architecture Technique Industrielle
- **Ingestion & VectorDB :** Python 3.11+, `BAAI/bge-m3` (dim 1024), **Qdrant v1.9.0** (HNSW + filtrage payload à chaud).
- **Retrieval Hybride & Reranking :** Dense Search (Qdrant) + Sparse Search (**BM25**) + **Reciprocal Rank Fusion (RRF)** + Reranker **`BAAI/bge-reranker-base`**.
- **Backend & Persistance :** **FastAPI** (100 % asynchrone), **Pydantic v2**, **SQLAlchemy 2.0 async (`asyncpg`)**, **PostgreSQL 16**, **Server-Sent Events (`sse-starlette`)**.
- **Frontend UI :** **Next.js 14 (App Router)**, React 18, TypeScript strict, TailwindCSS, `@microsoft/fetch-event-source`.
- **Qualité & DevOps :** **Pytest** (`pytest-asyncio` + `AsyncMock`), **Ruff**, **Mypy**, **GitHub Actions**, **Docker Multi-Stage (rootless)** et **Kubernetes**.
