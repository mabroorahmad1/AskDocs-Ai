<div align="center">
  <img src="./assets/hero-banner.svg" alt="AskDocs-AI — Ephemeral, Grounded Document Intelligence" width="100%" />
</div>

<br />

<div align="center">
  <p>
    <strong>An ephemeral, multi-session RAG workspace that turns PDFs, Word docs, text files, and live web pages into strictly cited answers — plus a drop-in embeddable chat widget.</strong>
  </p>
  <p>
    <a href="#features">Features</a> &bull;
    <a href="#architecture">Architecture</a> &bull;
    <a href="#tech-stack">Tech Stack</a> &bull;
    <a href="#getting-started">Getting Started</a> &bull;
    <a href="#api-overview">API Overview</a> &bull;
    <a href="#testing">Testing</a> &bull;
    <a href="#deployment">Deployment</a>
  </p>
</div>

<p align="center">
  <img src="./assets/divider.svg" alt="" width="100%" />
</p>

## Overview

**AskDocs-AI** is a full-stack document assistant built with **FastAPI**, **MongoDB Atlas Vector Search**, **FastEmbed**, **Groq**, and **React 18 + Vite**. Every conversation lives inside an isolated, ephemeral session with strict source grounding: answers are reconstructed with verified inline citations (`[1]`, `[2]`), sanitized against prompt leaks and unsafe markup, and scoped strictly to the documents you attach to that session.

Whether you are querying multi-column research PDFs, scraping technical documentation URLs, reading Urdu/Arabic RTL documents, or embedding a lightweight `/widget.js` assistant on an external site, AskDocs-AI keeps the entire pipeline fast, self-contained, and production-ready.

<p align="center">
  <img src="./assets/divider.svg" alt="" width="100%" />
</p>

## Architecture

<div align="center">
  <img src="./assets/architecture.svg" alt="AskDocs-AI End-to-End RAG Pipeline" width="100%" />
</div>

### Key Architectural Highlights

- **Vertical-Slice Feature Modules:** Both `backend/app/features/` and `frontend/src/features/` group code by domain (`auth`, `sessions`, `documents`, `ask`, `usage`, `users`, `widget`) for clean isolation and maintainability.
- **Session-Scoped Vector Isolation:** Every vector search query is strictly filtered by `owner_id` and `session_id` before ranking.
- **Zero-Secret Codebase:** All credentials (`MONGO_URI`, `JWT_SECRET`, `GROQ_API_KEY`, optional `HF_API_TOKEN`, `JINA_API_KEY`) are loaded strictly from environment variables / `.env` and excluded via `.gitignore`.
- **Single-Origin or Split Deploys:** The FastAPI server can serve both the `/api/v1` REST API, standalone `/widget.js`, and the compiled React SPA from `frontend/dist`.

<p align="center">
  <img src="./assets/divider.svg" alt="" width="100%" />
</p>

## Features

| Capability | Description |
| :--- | :--- |
| **Multi-Source Ingestion** | Upload **PDF** (PyMuPDF multi-column + form widget extraction with `pypdf` fallback), **DOCX**, and **TXT / Markdown**, or ingest live **Web URLs**. |
| **Resilient Web Scraping** | SSRF-protected URL validator, `trafilatura` + `BeautifulSoup` parsing, Next.js/RSC hydration payload extraction, bot-challenge detection, and **Jina Reader** fallback for SPA shells or dropped connections (with optional Playwright). |
| **Structure-Aware Chunking** | Preserves heading breadcrumbs across pages, repeats Markdown table headers when splitting large tables, uses sentence/line-boundary overlap, and hashes chunks with SHA-256. |
| **Local CPU Embeddings** | Default **FastEmbed** (`BAAI/bge-small-en-v1.5`, 384 dimensions) with optional HuggingFace provider fallback and warm startup caching. |
| **Grounded RAG & Citations** | Query rewriting, configurable top-K/score thresholds, `<think>` block & HTML/URL sanitization, canary leak protection, and renumbered verified citations (`[1]`, `[2]`). |
| **Ephemeral Sessions** | Configurable session expiry, inactivity cleanup, pinned sessions, and full session-level document ownership checks. |
| **Embeddable Chat Widget** | Drop-in `/widget.js` with dedicated widget CORS middleware, greeting short-circuits, and proxy-aware per-visitor rate limiting (`X-Forwarded-For`). |
| **Auth, Quotas & Security** | **Argon2id** password hashing, **HS256 JWT** sessions, CSP & security headers (`nosniff`, `X-Frame-Options: DENY`), QPM rate limiting, and daily/monthly upload, scrape, and question quotas. |
| **Modern Accessible UI** | React 18 + TypeScript workspace with cool graphite design tokens, streaming typewriter rendering, citation chips, source inspector panel, usage dashboard, and **RTL / Urdu Nastaliq** font support. |

<p align="center">
  <img src="./assets/divider.svg" alt="" width="100%" />
</p>

## Tech Stack

- **Backend:** Python 3.11+, FastAPI, Uvicorn, Pydantic v2, pydantic-settings, Motor (`pymongo[srv]`), Argon2 (`argon2-cffi`), PyJWT, HTTPX
- **AI & Retrieval:** FastEmbed (`BAAI/bge-small-en-v1.5`), Groq SDK (`qwen/qwen3.8-27b` default), MongoDB Atlas Vector Search
- **Extraction:** PyMuPDF (`pymupdf`), `pypdf`, `python-docx`, `trafilatura`, `beautifulsoup4`, Jina Reader API
- **Frontend:** React 18, TypeScript 5, Vite 5, React Router 6, Lucide Icons
- **Tooling & QA:** Pytest (`pytest-asyncio`, `pytest-cov`), Ruff, Mypy, TypeScript strict build
- **Deployment:** Docker (non-root container), Railway, Render Blueprint

<p align="center">
  <img src="./assets/divider.svg" alt="" width="100%" />
</p>

## Repository Structure

```text
AskDocs-Ai/
├── assets/                   # Self-contained animated SVG assets for README
│   ├── hero-banner.svg
│   ├── divider.svg
│   └── architecture.svg
├── backend/
│   ├── app/
│   │   ├── core/             # Config, MongoDB connection, JWT/Argon2, rate limiter
│   │   ├── features/         # Vertical slices: ask, auth, documents, sessions, usage, users, widget
│   │   ├── shared/           # Embedder, LLM client, error types, clock, pagination
│   │   ├── main.py           # FastAPI app, middleware, health/widget/SPA routes
│   │   └── spa.py            # Static SPA mounting helper
│   ├── .env.example          # Backend environment variable template
│   ├── pyproject.toml        # Ruff, Pytest, and Mypy config
│   └── requirements.txt
├── frontend/
│   ├── public/               # Logos, favicon, standalone widget.js, RTL font
│   ├── src/
│   │   ├── app/              # Shell, routes, workspace dialogs, CSS design tokens
│   │   ├── features/         # auth, chat, library, profile, sessions, sources, usage, widget
│   │   └── shared/           # API client, formatters, typewriter hook, UI primitives
│   ├── package.json
│   └── vite.config.ts
├── .env.example              # Root environment variable template
├── Dockerfile                # Production backend container (caches FastEmbed model)
├── railway.json / railway.toml
├── render.yaml               # Render Infrastructure-as-Code blueprint
└── build.sh                  # Combined frontend + backend build script
```

<p align="center">
  <img src="./assets/divider.svg" alt="" width="100%" />
</p>

## Getting Started

### Prerequisites

- **Python 3.11+**
- **Node.js 20+** and **npm**
- **MongoDB Atlas** cluster with a Vector Search index (`vector_index`, 384 dimensions by default)
- **Groq API Key** (for LLM inference)

### 1. Clone & Configure Environment

```bash
git clone https://github.com/mabroorahmad1/AskDocs-Ai.git
cd AskDocs-Ai

cp backend/.env.example backend/.env
```

Edit `backend/.env` and set your private values (never commit `.env` files):

| Variable | Description |
| :--- | :--- |
| `MONGO_URI` | MongoDB Atlas connection string (`mongodb+srv://...`) |
| `MONGO_DB` | Database name (default: `ask_docs`) |
| `JWT_SECRET` | Cryptographically random secret (`python -c "import secrets; print(secrets.token_hex(32))"`) |
| `GROQ_API_KEY` | Your Groq API key |
| `LLM_MODEL` | Model identifier (default: `qwen/qwen3.8-27b`) |
| `EMBEDDING_MODEL` | FastEmbed model (default: `BAAI/bge-small-en-v1.5`, 384-d) |
| `CORS_ORIGINS` | Comma-separated allowed frontend origins |
| `HF_API_TOKEN` | *(Optional)* HuggingFace token for higher rate limits / fallback |
| `JINA_API_KEY` | *(Optional)* Jina Reader key for higher scraping rate limits |

### 2. Run the Backend

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate

pip install -r backend/requirements.txt
cd backend
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Interactive OpenAPI docs are available at `http://localhost:8000/docs`.

### 3. Run the Frontend

```bash
cd frontend
npm ci
npm run dev
```

Vite runs at `http://localhost:3000` and proxies `/api` requests to `http://localhost:8000`.

<p align="center">
  <img src="./assets/divider.svg" alt="" width="100%" />
</p>

## API Overview

| Group | Prefix / Route | Purpose |
| :--- | :--- | :--- |
| **System** | `GET /health`, `GET /api/v1/health`, `GET /api/v1/ready` | Liveness and MongoDB readiness checks |
| **Auth** | `/api/v1/auth` | Registration, login, logout, current user |
| **Users** | `/api/v1/users` | Profile and password management |
| **Sessions** | `/api/v1/sessions` | Create, list, rename, pin, delete ephemeral sessions & widget tokens |
| **Documents** | `/api/v1/documents` | Upload PDF/DOCX/TXT, scrape web URLs, inspect & delete sources |
| **Ask (RAG)** | `/api/v1/ask` | Grounded question answering with verified inline citations |
| **Usage** | `/api/v1/usage` | Daily/monthly question, upload, scrape, and storage quota stats |
| **Widget** | `/widget.js`, `/api/v1/widget` | Standalone embed script and public token-scoped chat API |

<p align="center">
  <img src="./assets/divider.svg" alt="" width="100%" />
</p>

## Testing

### Backend Unit Tests

```bash
cd backend
pytest -v
```

### Frontend Type Check & Production Build

```bash
cd frontend
npm run build
```

<p align="center">
  <img src="./assets/divider.svg" alt="" width="100%" />
</p>

## Deployment

- **Docker / Railway:** Build from the root [`Dockerfile`](./Dockerfile), which installs dependencies, pre-caches the `BAAI/bge-small-en-v1.5` FastEmbed weights at build time, and runs as a non-root user (`appuser`). Configure variables in your Railway dashboard using [`.env.example`](./.env.example).
- **Render:** Use [`render.yaml`](./render.yaml) as a Blueprint; it runs [`build.sh`](./build.sh), starts Uvicorn, auto-generates `JWT_SECRET`, and monitors `/api/v1/health`.

<p align="center">
  <img src="./assets/divider.svg" alt="" width="100%" />
</p>

## Security Notes

- All `.env` files (`/.env`, `backend/.env`, `.env.*`, `*.env.local`) are excluded in [`.gitignore`](./.gitignore); only `.env.example` templates are tracked.
- `JWT_SECRET` fails closed at runtime if missing or empty.
- Public web scraping enforces SSRF protection blocking localhost, private IP ranges, and unsafe ports.
- LLM responses undergo canary-token leak detection, `<think>` tag removal, HTML/image stripping, and external URL neutralization.

<div align="center">
  <sub>Built with care by <a href="https://github.com/mabroorahmad1">@mabroorahmad1</a></sub>
</div>
