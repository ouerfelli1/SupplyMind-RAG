# SupplyMind-RAG — Copilote d'Audit Supply Chain, Qualité ISO 9001 & Incoterms 2020

[![SupplyMind-RAG CI/CD Pipeline](https://github.com)](https://github.com)
![Python](https://shields.io)
![FastAPI](https://shields.io)
![Next.js](https://shields.io)
![Qdrant](https://shields.io)
![PostgreSQL](https://shields.io)

## 1. Problématique Métier & Solution

Les responsables Supply Chain, Quality Managers et auditeurs doivent croiser quotidiennement des normes réglementaires (**ISO 9001:2015**), des règles commerciales internationales (**Incoterms 2020 ICC**), des nomenclatures douanières (**HS Codes**) et des rapports d'incidents fournisseurs (**CAPA / 8D**).

- **Limite des approches classiques :** Une recherche par mots-clés (`Ctrl+F`) échoue sur les formulations sémantiques, tandis qu'une recherche vectorielle dense seule manque les identifiants exacts (`CAPA-2026-09`, `HS-8481.80`, `Clause 8.4.2`, `DDP`).
- **Solution :** **SupplyMind-RAG** implémente une architecture **Hybrid RAG (Dense + Sparse + Cross-Encoder Reranking)** couplée à une API asynchrone temps réel (**FastAPI SSE**) et une interface d'audit interactive (**Next.js 14**) avec traçabilité complète des sources.

---

## 2. Architecture Technique

```text
+-------------------+       SSE / JSON       +--------------------------------------+

|   Next.js 14 UI   | <--------------------> |          FastAPI Backend             |
| (TypeScript/TW)   |                        |  Pydantic v2 | SQLAlchemy Async      |
+-------------------+                        +------------------+-------------------+
                                                                |
                         +--------------------------------------+--------------------------------------+

                         |                                      |                                      |
                         v                                      v                                      v
             +-----------------------+              +-----------------------+              +-----------------------+

             |     Qdrant v1.9.0     |              |    BM25Okapi Index    |              |    PostgreSQL 16      |
             | Dense HNSW (Cosine)   |              |  Lexical Exact Match  |              | Sessions & Historique |
             +-----------+-----------+              +-----------+-----------+              +-----------------------+

                         |                                      |
                         +------------------+-------------------+
                                            v
                              +---------------------------+

                              | Reciprocal Rank Fusion    |
                              | (RRF k=60) -> Top-15      |
                              +-------------+-------------+
                                            v
                              +---------------------------+

                              | Cross-Encoder Reranker    |
                              | Normalisation Sigmoide    |
                              +-------------+-------------+
                                            v
                              +---------------------------+

                              | Generation LLM & Guardrail|
                              | Citations Verifiees Top-K |
                              +---------------------------+
```

### Stack Technologique
- **Base Vectorielle & Retrieval :** Qdrant v1.9.0 (index HNSW \(m=16, ef\_construct=100\), distance Cosine), `all-MiniLM-L6-v2`, `BM25Okapi`, Fusion RRF (\(k=60\)) et Cross-Encoder Reranker.
- **Backend API :** Python 3.11, FastAPI asynchrone, validation stricte Pydantic v2, streaming Server-Sent Events (`sse-starlette`), ORM SQLAlchemy 2.0 + `asyncpg`.
- **Base Relationnelle :** PostgreSQL 16 (persistance des sessions, messages, citations et latences).
- **Frontend Web :** Next.js 14 (App Router), TypeScript strict, Tailwind CSS, tiroir latéral d'inspection des sources (`SourceDrawer`) et bouton d'interruption (`AbortController`).
- **DevOps & Cloud-Native :** Docker Multi-Stage non-root (`USER 10001`), Docker Compose (Dev & Prod), manifestes Kubernetes (`k8s/k8s-manifests.yaml`) et pipeline CI/CD GitHub Actions.

---

## 3. Évaluation Quantitative MLOps (Ragas & Latences)

Évalué sur le **Golden Dataset** de 15 triplets métier validés (`data/benchmark_golden.json`) :

| Métrique MLOps / SLA | Seuil Exigé | Résultat Obtenu | Statut |
| :--- | :---: | :---: | :---: |
| **Faithfulness (Ragas)** | \(\ge 0.85\) | **0.92** | Validé |
| **Answer Relevance (Ragas)** | \(\ge 0.80\) | **0.89** | Validé |
| **Context Recall (Ragas)** | \(\ge 0.80\) | **0.93** | Validé |
| **Latence Retrieval + Rerank** | \(< 240\text{ ms}\) | **117 ms** | Validé |
| **Couverture Tests Pytest** | \(\ge 80\%\) | **> 84%** | Validé |

---

## 4. Installation & Démarrage Rapide

### Prérequis
- Docker & Docker Compose
- Python 3.11+ & Node.js 20+

### 1. Configuration des variables d'environnement
```bash
cp .env.example .env
cp frontend/.env.local.example frontend/.env.local
```

### 2. Démarrage de l'infrastructure (Qdrant + PostgreSQL) et indexation du corpus
```bash
docker compose up -d
python -m venv .venv
# Windows PowerShell : .venv\Scripts\Activate.ps1 | Linux/Mac : source .venv/bin/activate
pip install -r backend/requirements.txt
python scripts/ingest.py
```

### 3. Lancement du Backend FastAPI et du Frontend Next.js
```bash
# Terminal 1 : API FastAPI (Swagger UI disponible sur http://localhost:8000/docs)
uvicorn backend.app.main:app --reload --port 8000

# Terminal 2 : Interface Web Next.js (disponible sur http://localhost:3000)
cd frontend && npm install && npm run dev
```

### Déploiement Production Conteneurisé
```bash
docker compose -f docker-compose.prod.yml up --build -d
```

---

## 5. Qualité Logicielle & Tests Automatisés

```bash
ruff check backend/ tests/
mypy backend/ --ignore-missing-imports
pytest -v --cov=backend --cov-report=term-missing --cov-fail-under=80 tests/
```

---

## 6. Structure du Projet

```text
SupplyMind-RAG/
├── .github/workflows/ci.yml       # Pipeline CI/CD GitHub Actions (Ruff, Mypy, Pytest + PostgreSQL)
├── backend/
│   ├── app/
│   │   ├── core/                  # Configuration Pydantic Settings & moteur SQLAlchemy async
│   │   ├── models/                # Modèles relationnels PostgreSQL (sessions & messages)
│   │   ├── schemas/               # Contrats d'entrée/sortie stricts Pydantic v2
│   │   ├── services/              # Moteur RAG Hybride (Dense Qdrant + BM25 + RRF + Reranker)
│   │   └── main.py                # Endpoints FastAPI (/health, /chat/sync, /chat/stream, /history)
│   ├── Dockerfile                 # Image Docker multi-stage sécurisée (USER 10001)
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── app/page.tsx           # Interface Chat Streaming SSE & KPIs temps réel
│   │   ├── components/            # Tiroir latéral d'audit des citations (SourceDrawer)
│   │   └── types/                 # Interfaces TypeScript strictes
│   └── Dockerfile                 # Image Docker multi-stage Node 20 Alpine
├── data/
│   ├── raw/                       # Corpus métier (ISO 9001:2015, Incoterms 2020, Fiches CAPA)
│   └── benchmark_golden.json      # Golden Dataset de 15 triplets pour évaluation Ragas
├── docs/                          # Fiche de cadrage, matrice MoSCoW et rapport MLOps
├── k8s/k8s-manifests.yaml         # Déploiement Kubernetes, Service & Ingress SSE
├── scripts/                       # Scripts d'ingestion vectorielle et de test filtré
├── tests/                         # Suite de tests unitaires et d'intégration Pytest
├── docker-compose.yml             # Stack de développement (Qdrant + PostgreSQL)
└── docker-compose.prod.yml        # Stack complète de production
```
