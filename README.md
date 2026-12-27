# LearnLens AI

**LearnLens AI** is a teacher-first learning intelligence and assessment platform designed for Indian schools. It helps teachers create curriculum-aligned assessments, generate fresh offline questions without external AI API quotas, produce printable black-and-white worksheets with unique opaque QR codes, and prepare for future paper-sheet scanning and analytics workflows.

Students do **not** use a separate app or login — they complete printed paper worksheets.

---

## Problem Statement

Teachers spend hours writing skill-based tests, formatting printable worksheets, checking answers, and tracking where individual students struggle across subjects and classes. Tools that rely on paid or rate-limited external LLM APIs often stall on daily quotas, expose student workflows to connectivity issues, and fail to align reliably with Indian education board curricula.

## Solution

LearnLens AI provides a calm, uncluttered web workspace for teachers backed by a **local, offline-capable, multi-subject, multi-board question generation engine** (zero Gemini/OpenAI API dependency) and an **evidence-backed official curriculum verification pipeline**. Every question is validated deterministically, linked to curriculum metadata, and rendered cleanly into printable A4 PDF worksheets with opaque QR tokens (zero student PII inside QR codes).

---

## Key Features

- **Calm, Teacher-First Workspace:** Modern pastel SaaS interface (sage green, warm off-white, sky blue, lavender, pastel yellow) with responsive desktop and mobile navigation across seven primary sections.
- **Classroom & Roster Management:** Create/edit/delete classes, manage student rosters, validate roll-number uniqueness per class, and import students via transactional bulk CSV upload.
- **Guided Curriculum-Aware Assessment Builder:** Select Board, Class (1–12), Academic Stream (Classes 11–12 only), Academic Year, Subject, Chapter, Topic, Skills, 5-tier Difficulty (`Very Easy` to `Very Hard`), Question Count, and engine-supported Question Types.
- **Offline Universal Question Generation Engine:** 8 modular subject engines generating fresh, seeded, reproducible questions with zero external API keys:
  - **Mathematics** (`Fraction` + `SymPy` algorithmic solver with independent answer recomputation)
  - **Science** (algorithmic Physics numericals + sourced Physics/Chemistry/Biology concept bank)
  - **English** (grammar, tenses, parts of speech, punctuation, vocabulary, original reading passages)
  - **Hindi** (Unicode Devanagari grammar, synonyms, antonyms, idioms, reading comprehension)
  - **Social Studies** (History, Geography, Civics, Economics)
  - **EVS** (primary environmental studies & everyday science)
  - **Computer Science** (base conversions, Boolean logic, Python loop tracing, fundamentals)
  - **General Knowledge** (evergreen sourced facts + DB `VerifiedContent`)
- **Deterministic Validation & Teacher Review:** Blocks invalid counts, duplicate stems/options, missing explanations, invalid skills, misconception errors, and arithmetic recomputation mismatches (`math_recomputation_mismatch`). Teachers can edit, regenerate individual items, delete, validate, and approve assessments.
- **Printable PDF Worksheets & Opaque QR Issuance:** Generates black-and-white A4 student worksheets (individual or combined class PDF) and confidential teacher answer keys using ReportLab and `qrcode`. QR payloads contain only opaque tokens (`ll_...`), never student names or personal data.
- **Official Curriculum Verification Pipeline:** Tracks authoritative source documents (`official_sources`), queues PDF/JSON/CSV extractions for mandatory human review (`curriculum_extraction_items`), enforces 5 verification states (`NOT_AVAILABLE`, `IN_PROGRESS`, `IMPORTED`, `VERIFIED`, `OUTDATED`), requires evidence metadata before promoting any record to `VERIFIED`, and blocks cross-board leakage (e.g., CBSE chapters cannot be used under GSEB).
- **Curriculum Coverage & Sources Dashboard (`/curriculum-coverage`):** Reports separate `VERIFIED`, `IMPORTED`, `IN_PROGRESS`, and `OUTDATED / NOT_AVAILABLE` counts alongside the official source registry.

---

## Supported Boards & Classes (Actual Verified vs. Planned Coverage)

> **Transparency Notice:** LearnLens AI **does not** claim verified official syllabus coverage across all Classes 1–12 or all seven boards. Only the pilot scope below has been verified against official NCERT PDFs.

### Registered Boards (7)

| Code | Board | Notes |
| --- | --- | --- |
| `CBSE` | Central Board of Secondary Education | National board (CBSE schools in Delhi use `CBSE`, not `DBSE`) |
| `GSEB` | Gujarat Secondary & Higher Secondary Education Board | State board aligned with GCERT / *Ganit Gammat* |
| `MSBSHSE` | Maharashtra State Board | State board aligned with Balbharati |
| `UPMSP` | Uttar Pradesh Madhyamik Shiksha Parishad | State board aligned with SCERT UP |
| `RBSE` | Board of Secondary Education, Rajasthan | State board aligned with Rajasthan education frameworks |
| `DBSE` | Delhi Board of School Education | Delhi state board only |
| `CISCE` | Council for the Indian School Certificate Examinations | Covers ICSE (Class 10) and ISC (Class 12) |

### Actual Verified Coverage vs. Imported Foundations

| Scope | Status | Details |
| --- | --- | --- |
| **CBSE — Class 5 Mathematics (*Math-Magic* pilot)** | **Partially Verified (Pilot)** | **10 chapters**, **10 topics**, and **13 chapter-scoped LO links (10 unique NCERT codes)** verified against official NCERT *Math-Magic Book 5* (`eemh1ps.pdf`, Reprint 2024–25) and *Learning Outcomes at the Elementary Stage* (`tilops101.pdf`, pp. 64–65 / PDF pp. 82–83). *Maths Mela* (`Code 0533`, Reprint 2026–27) is registered as the superseding 2026–27 textbook pending chapter migration. |
| **GSEB — Class 5 Mathematics (*Ganit Gammat*)** | **In Progress (`IMPORTED`)** | 9 chapter outlines with Gujarati titles imported; **0 `VERIFIED`** pending direct download/inspection of official GCERT PDFs. |
| **All other boards, Classes 1–4, 6–12, and non-Math subjects** | **Imported / In Progress** | Structural registry and foundational outlines imported across 15 subjects, Classes 1–12, and Streams (`Science`, `Commerce`, `Humanities` for Classes 11–12 only). **0 `VERIFIED`** learning outcomes yet. |

---

## Technology Stack

- **Frontend:** React 18, Vite 6, TypeScript 5.7, Tailwind CSS v4, React Router v7, TanStack Query v5, Lucide Icons
- **Backend:** Python 3.11+, FastAPI, Pydantic v2, pydantic-settings, SQLAlchemy 2.x, Alembic
- **Generation, Math & PDFs:** SymPy, Python `fractions.Fraction`, ReportLab, `qrcode[pil]`, `pypdf`
- **Database:** SQLite (default for local development with `PRAGMA foreign_keys=ON`), PostgreSQL-ready via `DATABASE_URL`
- **Testing:** `pytest` (isolated temporary SQLite databases), TypeScript (`tsc -b --noEmit`), Vite production build

---

## System Architecture

```mermaid
flowchart LR
    Teacher["Teacher Browser (React + Vite)"] -->|"REST /api/v1"| API["FastAPI Backend"]
    API --> CurSvc["Curriculum & Verification Services"]
    API --> GenOrch["QuestionGenerationOrchestrator (Offline)"]
    API --> Validator["Deterministic Validator (AST / Fraction)"]
    API --> PdfSvc["ReportLab PDF + Opaque QR Service"]
    GenOrch --> Engines["8 Subject Engines (Math, Science, English, Hindi, SST, EVS, CS, GK)"]
    CurSvc --> DB[("SQLite / PostgreSQL")]
    GenOrch --> DB
    PdfSvc --> DB
```

---

## Project Folder Structure

```text
learnlens-ai/
├── .env.example
├── .gitignore
├── README.md
├── backend/
│   ├── .env.example
│   ├── alembic.ini
│   ├── alembic/
│   │   ├── env.py
│   │   └── versions/          # 0001..0004 reversible migrations
│   ├── pyproject.toml
│   ├── pytest.ini
│   ├── requirements.txt
│   ├── scripts/               # Pilot verification helper scripts
│   ├── app/
│   │   ├── main.py            # FastAPI app factory, CORS, lifespan seeding
│   │   ├── api/v1/            # health, classes, students, assessments, curriculum, admin_curriculum, workspace
│   │   ├── core/              # config, exceptions, logging
│   │   ├── data/
│   │   │   ├── curriculum_packs/  # registry_seed.json, official_sources_registry.json
│   │   │   └── official_docs/     # Gitignored local downloaded PDFs
│   │   ├── db/                # SQLAlchemy Base & session management
│   │   ├── models/            # Classroom, Student, Assessment, Question, Worksheet, Curriculum, Generation
│   │   ├── schemas/           # Pydantic request/response models
│   │   └── services/
│   │       ├── generator/     # Universal orchestrator, registry, template engine, 8 subject engines
│   │       └── ...            # CRUD, validation, PDF/QR, curriculum import/extraction/verification
│   └── tests/                 # 36 automated pytest tests
└── frontend/
    ├── .env.example
    ├── package.json
    ├── vite.config.ts
    └── src/
        ├── app/               # App, providers, router
        ├── components/        # Layout shell & reusable UI primitives
        ├── context/           # WorkspaceContext (TanStack Query backed)
        ├── features/          # dashboard, classes, assessments, curriculum, scan, insights, teaching-plans, progress
        ├── lib/               # API client, health helper, migration helper
        ├── services/          # Typed API calls, CSV parser, curriculum helpers
        └── types/             # Shared TypeScript interfaces
```

---

## Installation & Setup (Windows PowerShell)

### Prerequisites

- **Python 3.11+**
- **Node.js 20+** and **npm**

### Backend Setup

```powershell
cd backend
Copy-Item .env.example .env
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### Database Migrations

From `backend/` (with `.venv` activated):

```powershell
alembic upgrade head
alembic current
```

> Default development uses `sqlite:///./learnlens.db`. On startup, the backend automatically seeds the 7-board / 12-grade registry and 12 official portal/source entries idempotently when empty.

### Start Backend Server

```powershell
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

- Health check: `http://127.0.0.1:8000/api/v1/health`
- Generator status: `http://127.0.0.1:8000/api/v1/assessments/generator-status`
- Interactive OpenAPI docs: `http://127.0.0.1:8000/docs`

### Frontend Setup & Startup

In a second terminal:

```powershell
cd frontend
Copy-Item .env.example .env
npm install
npm run dev
```

Open `http://localhost:5173`. Local `/api/v1/...` requests proxy automatically to `http://127.0.0.1:8000`.

---

## Environment Variables

Copy `.env.example` files into `.env` (never commit real `.env` files):

### Backend (`backend/.env`)

| Variable | Default | Purpose |
| --- | --- | --- |
| `DATABASE_URL` | `sqlite:///./learnlens.db` | SQLite locally or `postgresql+psycopg://USER:PASSWORD@HOST:5432/learnlens` |
| `CORS_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173` | Allowed frontend origins |
| `GENERATOR_VERSION` | `universal-engine-v1.0.0` | Reported local engine version |
| `GENERATOR_MAX_ATTEMPTS_MULTIPLIER` | `12` | Bounded generation retry factor |
| `AUTO_SEED_CURRICULUM` | `true` | Auto-seed base board/grade registry if empty |
| `ADMIN_API_KEY` | `""` (dev only) | Required in staging/production via `X-Admin-API-Key` to protect `/api/v1/admin/curriculum/*` |

### Frontend (`frontend/.env`)

| Variable | Default | Purpose |
| --- | --- | --- |
| `VITE_API_BASE_URL` | `""` | Empty uses Vite dev proxy; set explicit origin for separate hosting |
| `VITE_API_PROXY_TARGET` | `http://127.0.0.1:8000` | Local backend proxy target |

---

## Running Tests & Quality Checks

### Backend (`pytest`)

```powershell
cd backend
.\.venv\Scripts\pytest.exe -v
```

### Frontend Typecheck & Production Build

```powershell
cd frontend
npm run typecheck
npm run build
```

---

## Screenshots

Screenshots are not included in this repository yet. Add captures here after running the local app:

- _Placeholder: Dashboard (`/` )_
- _Placeholder: My Classes (`/classes`)_
- _Placeholder: Curriculum-Aware Assessment Builder (`/assessments`)_
- _Placeholder: Question Review & Printable PDF Modal_
- _Placeholder: Curriculum Coverage & Verification Report (`/curriculum-coverage`)_

---

## Current Limitations & Roadmap

### Current Limitations
- **Pilot-only curriculum verification:** Only CBSE Class 5 Mathematics (10 classic *Math-Magic* chapters/topics & 10 unique NCERT LO codes) is verified. GSEB and all other boards/classes remain `IMPORTED` or `IN_PROGRESS`.
- **Textbook edition transition:** NCERT *Maths Mela* (`Code 0533`, Reprint 2026–27) supersedes *Math-Magic* and still needs a dedicated 15-chapter curriculum version.
- **Partial auth hardening:** `/api/v1/admin/curriculum/*` is protected by `ADMIN_API_KEY` (`X-Admin-API-Key`) and fails closed in non-development environments when unset. Full teacher login/RBAC is still needed before multi-user public deployment.
- **Finite content banks:** Non-algorithmic subject banks (GK, EVS, Social Studies, Hindi, English passages) report template exhaustion cleanly when unique requested counts exceed current bank depth.
- **Future phases not started:** Scan Answers (QR decoding + OMR evaluation), Learning Insights analytics, Teaching Plans generation, and Progress Tracking computations are UI-ready shells awaiting Phase 5+ backend integration.

### Roadmap
1. Migrate CBSE Class 5 Mathematics to a 2026–27 *Maths Mela* (`Code 0533`) version alongside *Math-Magic*.
2. Complete official GCERT PDF ingestion & verification for GSEB Class 5 Mathematics.
3. Expand verified curriculum packs across Classes 1–12 and all 7 registered boards.
4. Add teacher/admin authentication and RBAC.
5. Implement Phase 5 QR decoding and OMR answer-sheet processing.
6. Implement Phase 6 learning-gap diagnosis and teaching recommendation engines.

---

## Vercel Production Deployment

LearnLens AI is configured for single-project **Vercel Services** *(Beta on all plans)* via the root [`vercel.json`](vercel.json):
- **`frontend` service (`frontend/`):** React 18 + Vite SPA with catch-all fallback to `/index.html`.
- **`backend` service (`backend/`):** FastAPI Python serverless function (`app.main:app`) on Fluid Compute, handling `/api/*` on the same origin.

> **Important:** Local SQLite (`learnlens.db`) is for local development only and **will not persist on Vercel**. Configure a managed PostgreSQL database (such as Neon or Prisma Postgres via the Vercel Marketplace) for production.

### Required Environment Variables (Names Only)

Configure these in **Vercel Project Settings -> Environment Variables**:
- `ENVIRONMENT` — set to `production`
- `DATABASE_URL` — managed PostgreSQL connection string (`postgres://`, `postgresql://`, or `postgresql+psycopg://`; automatically normalized to `postgresql+psycopg://`)
- `ADMIN_API_KEY` — strong random server-only secret protecting `/api/v1/admin/*` (**never** prefix with `VITE_`)
- `CORS_ORIGINS` — exact deployed frontend origin(s), comma-separated (wildcard `*` is automatically stripped outside development/test)
- `VITE_API_BASE_URL` — leave empty for same-origin Vercel Services deploys, or set an explicit backend origin for split-host deployments
- `DB_USE_NULL_POOL` *(optional)* — set `true` if using an external transaction pooler or strict connection limits

### Deployment Steps

```powershell
# 1. Authenticate Vercel CLI (one-time)
vercel login

# 2. Link or create project at the repo root (do not overwrite an unrelated project)
vercel link

# 3. Provision managed PostgreSQL via Vercel Marketplace (e.g. Neon) and confirm DATABASE_URL
vercel install neon

# 4. Run Alembic migrations against the production PostgreSQL database
cd backend
$env:DATABASE_URL="postgresql+psycopg://USER:PASSWORD@HOST:5432/DB?sslmode=require"
.\.venv\Scripts\alembic.exe upgrade head
cd ..

# 5. Add production environment variables (ENVIRONMENT, ADMIN_API_KEY, CORS_ORIGINS, VITE_API_BASE_URL)
#    then deploy:
vercel --prod
```

### Deployment Limitations & Security Notes
- **Multi-user authentication prerequisite:** `/api/v1/admin/curriculum/*` requires `ADMIN_API_KEY` and fails closed (`503`) in production if unset, while teacher-facing class/student/assessment endpoints currently have no user login/RBAC. Do not store real sensitive student records on a publicly shared production URL until teacher authentication is added.
- **Unicode PDF fonts on Linux:** Local Windows machines use `Nirmala.ttc` for Devanagari/Gujarati PDFs. On Vercel Linux serverless instances, `worksheet_service.py` checks for `NotoSansDevanagari-Regular.ttf` / `DejaVuSans.ttf` and falls back to `Helvetica` (Latin only) when absent; bundle an open-source Indic TTF font if Hindi/Gujarati PDF export is required in production.
- **Request/response body limit:** Vercel Functions cap payloads at 4.5 MB. Admin curriculum text imports validate up to 4 MB.

---

## Contributing

1. Fork the repository and create a feature branch.
2. Keep changes focused, preserve existing database migrations, and never commit `.env` files, `.db` files, or downloaded copyrighted PDFs.
3. For curriculum packs, cite genuine official sources and never mark content `VERIFIED` without document and page evidence.
4. Run `pytest`, `npm run typecheck`, and `npm run build` before opening a pull request.
