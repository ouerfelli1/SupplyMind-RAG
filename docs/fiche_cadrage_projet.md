# Fiche de Cadrage d'Ingénierie — Projet Fédérateur AI-BD_BI
## Spécification du Moteur RAG Hybride & Gouvernance Supply Chain

### 1. Fiche d'Identité du Projet
- **Nom du Projet :** SupplyMind-RAG (Plateforme Intelligente d'Audit Qualité ISO 9001, Incoterms & Supply Chain)
- **Réalisé par :** Ouerfelli Oumaima — Rôle : Lead Data Engineering, Backend MLOps & Frontend Streaming
- **Lien du Dépôt GitHub :** https://github.com
- **Branche de travail principale :** `main`

### 2. Cadrage du Problème Métier ("Problem-First")
- **Utilisateur visé :** Responsable Supply Chain, Responsable Qualité (Quality Manager) et Auditeur Logistique International.
- **Point de douleur majeur :** Croiser manuellement des centaines de pages de normes qualité (`ISO 9001:2015`), de règles commerciales (`Incoterms 2020 ICC`), de codes douaniers (`HS Codes`) et de rapports d'actions correctives (`CAPA`).
- **Limite des approches classiques :** Une recherche `Ctrl+F` échoue face aux formulations sémantiques variées des incidents logistiques, tandis qu'une recherche vectorielle dense seule échoue à matcher avec exactitude les codes normatifs stricts (`ISO 9001 Clause 8.4.2`, `Incoterm DDP`, `CAPA-2026-04`).

### 3. Données & Volumétrie
- **Format des données sources :** Markdown, JSON et rapports structurés (procédures ISO, règles Incoterms, fiches incidents CAPA).
- **Volumétrie initiale (PoC) :** 15 à 25 documents structurés (~2 000 chunks).
- **Volumétrie cible en production :** 10 000 documents (~2 000 000 chunks indexés).

### 4. Architecture Technique & Composants RAG
- **Stratégie de Chunking :** Recursive Character (512 tokens, overlap 64 tokens) avec préservation des titres et tableaux Markdown.
- **Modèle d'Embeddings :** `BAAI/bge-m3` (Dimension 1024, multilingue FR/EN).
- **Base Vectorielle :** Qdrant v1.9.0 (index HNSW $m=16, ef\_construct=100$, distance Cosine, filtrage par métadonnées à chaud).
- **Retrieval Hybride & Reranker :** Recherche Dense (Qdrant Top-20) + Recherche Sparse Lexicale (**BM25** Top-20) fusionnées via **Reciprocal Rank Fusion (RRF, $k=60$)**, suivie d'un reclassement par Cross-Encoder **`BAAI/bge-reranker-base`** (Top-5).
- **Backend & Frontend :** FastAPI (Python 3.11+ async) + Pydantic v2 + SQLAlchemy 2.0 async (`asyncpg`) + PostgreSQL 16 + SSE (`sse-starlette`) + Next.js 14 (React 18, TypeScript, TailwindCSS).

### 5. Métriques Quantitatives & SLAs
- **Recall@5 :** >= 80% | **Recall@10 :** >= 85%
- **Faithfulness (Ragas) :** >= 0.85 | **Answer Relevance (Ragas) :** >= 0.80
- **Latence Reranking :** < 150 ms | **TTFT Streaming :** < 800 ms | **Latence E2E P95 :** < 3.5 s

### 6. Garde-fous & Sécurité
- **Anti-hallucination :** Prompt système strict imposant de répondre uniquement à partir des extraits fournis avec citations `[1]`, `[2]`.
- **Sécurité :** Secrets isolés dans `.env` (exclu de Git via `.gitignore`), réseau Docker privé, conteneurs non-root (`USER 10001`).
