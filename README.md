# Intellina – AI-Powered Diagnostic Study Assistant

**A document-grounded learning assistant that diagnoses knowledge gaps, generates diagnostic quizzes, and creates adaptive revision plans.**

![React](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=white)
![Vite](https://img.shields.io/badge/Vite-5-646CFF?logo=vite&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.110+-009688?logo=fastapi&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-Database-003B57?logo=sqlite&logoColor=white)
![Groq](https://img.shields.io/badge/Groq-AI-orange)

## Table of Contents

- [Project Overview](#project-overview)
- [Key Features](#key-features)
- [Technology Stack](#technology-stack)
- [System Architecture](#system-architecture)
- [Project Folder Structure](#project-folder-structure)
- [Application Workflow](#application-workflow)
- [Installation and Local Setup](#installation-and-local-setup)
- [Environment Variables](#environment-variables)
- [Running the Application](#running-the-application)
- [Demo Credentials](#demo-credentials)
- [API Documentation](#api-documentation)
- [Testing Guide](#testing-guide)
- [Security Considerations](#security-considerations)
- [Future Enhancements](#future-enhancements)
- [Author and License](#author-and-license)

## Project Overview

Intellina helps students turn their own course documents into a structured diagnostic learning workflow. A student uploads a syllabus, study material, and optionally past examination papers. The application extracts syllabus topics, indexes and retrieves relevant study passages, generates topic-based quizzes, evaluates answers, and prioritizes weak areas.

The system is designed to answer one practical question: **what should the student study next?** Its results are based on quiz accuracy, past-paper topic weightage, and the student's available daily study time.

## Key Features

- **Registration and authentication** with bcrypt password hashing and HS256 JWT bearer tokens.
- **Profile management**, including name updates and password changes.
- **Document upload and library management** for PDF and TXT files.
- **Syllabus topic extraction** using Groq when configured, with a local fallback parser.
- **Past-paper analysis** that splits questions and maps them to extracted topics.
- **AI-powered diagnostic quizzes** with MCQ and short-answer questions grounded in retrieved study material.
- **Automatic answer evaluation**, including Groq evaluation for short answers and direct grading for MCQs.
- **Knowledge gap reporting** with weak, medium, strong, and unattempted topic classifications.
- **Adaptive revision planning** using topic priority, past-paper weightage, and 15-minute scheduling blocks.
- **AI Tutor** that retrieves user-scoped passages and generates grounded answers with filename and page citations.
- **Dashboard analytics** for document/topic counts, accuracy, score trends, recent attempts, and revision progress.
- **Persistent user data** in SQLite, persistent vectors in ChromaDB, and user-specific uploaded files.
- **Demo mode** with extractive answers and fill-in-the-blank quiz questions when `GROQ_API_KEY` is absent.

## Technology Stack

| Area | Technologies |
|---|---|
| Frontend | React 18, React Router DOM 6, Axios, Tailwind CSS 3, Recharts, Lucide React |
| Frontend tooling | Vite 5, PostCSS, Autoprefixer |
| Backend | Python, FastAPI, Uvicorn, Pydantic 2 |
| Authentication | bcrypt, PyJWT (HS256), HTTP Bearer |
| Database | SQLite through SQLAlchemy 2 |
| AI integration | Groq Python SDK; Groq model selected by `GROQ_MODEL` |
| Document processing | PyMuPDF for PDF text extraction; plain UTF-8 TXT processing |
| Retrieval | ChromaDB persistent vector store |
| Embeddings | Deterministic offline hash embedding by default; optional `sentence-transformers` backend |
| Testing | pytest, FastAPI TestClient, HTTPX |

### Default AI Behavior

The `.env.example` default is:

```env
GROQ_MODEL=openai/gpt-oss-20b
EMBEDDING_BACKEND=hash
```

Without `GROQ_API_KEY`, Intellina runs in explicitly labelled demo mode. Syllabus and quiz features use local fallback logic where implemented, and the Tutor uses relevant sentences from retrieved material.

## System Architecture

```mermaid
flowchart LR
    U[Student Browser] --> F[React + Vite Frontend]
    F -->|Axios REST requests| A[FastAPI Backend]

    A --> AUTH[Registration and JWT Authentication]
    A --> DOC[Document Upload and Validation]
    A --> TOP[Topic Extraction]
    A --> QUIZ[Quiz Generation and Evaluation]
    A --> GAP[Knowledge Gap Analysis]
    A --> REV[Revision Planner]
    A --> TUT[AI Tutor]
    A --> ANA[Dashboard Analytics]

    DOC --> PDF[PDF and TXT Text Extraction]
    PDF --> CHUNK[600-character chunks with 100-character overlap]
    CHUNK --> EMB[Hash or Sentence Transformer Embeddings]
    EMB --> CHROMA[(Persistent ChromaDB)]

    TUT --> RET[User-scoped retrieval]
    QUIZ --> RET
    CHROMA --> RET
    RET --> GROQ[Groq Chat Completions]

    AUTH --> SQLITE[(SQLite Database)]
    DOC --> STORAGE[(Uploaded Files)]
    TOP --> SQLITE
    QUIZ --> SQLITE
    GAP --> SQLITE
    REV --> SQLITE
    TUT --> SQLITE
```

### RAG Flow

1. Uploaded document text is split into pages and chunks.
2. Chunk metadata records the user, document, document type, page, and section heading.
3. Embeddings are stored in a persistent ChromaDB collection.
4. Retrieval filters by both `user_id` and document type.
5. The Tutor and quiz generator receive only user-scoped study-material passages.
6. Groq receives the retrieved passages and is instructed to avoid external knowledge.
7. Invalid citations are removed and answers without usable passages remain explicitly ungrounded.

## Project Folder Structure

```text
diagnostic-study-ai/
├── .env.example
├── .gitignore
├── docker-compose.yml
├── README.md
├── backend/
│   ├── ai_service.py
│   ├── auth.py
│   ├── config.py
│   ├── database.py
│   ├── diagnostic.py
│   ├── ingestion.py
│   ├── main.py
│   ├── models.py
│   ├── rag_engine.py
│   ├── revision_planner.py
│   ├── schemas.py
│   ├── seed_demo.py
│   ├── textutil.py
│   ├── requirements.txt
│   ├── routers/
│   │   ├── analytics.py
│   │   ├── auth.py
│   │   ├── documents.py
│   │   ├── quizzes.py
│   │   ├── revision.py
│   │   ├── topics.py
│   │   └── tutor.py
│   └── tests/
│       ├── conftest.py
│       ├── test_api.py
│       ├── test_ai_path.py
│       └── test_ai_service.py
└── frontend/
    ├── index.html
    ├── package.json
    ├── package-lock.json
    ├── postcss.config.js
    ├── tailwind.config.js
    ├── vite.config.js
    └── src/
        ├── App.jsx
        ├── main.jsx
        ├── components/
        ├── context/
        ├── hooks/
        ├── pages/
        └── services/
```

Generated directories such as `.venv`, `node_modules`, `storage`, build output, caches, and environment files are excluded above.

## Application Workflow

1. **Register or log in.** The frontend stores the JWT in browser local storage and sends it as a bearer token.
2. **Upload documents.** Upload a syllabus, study material, and/or past paper. Supported formats are PDF and TXT, subject to the configured size limit.
3. **Extract syllabus topics.** The syllabus extraction endpoint creates topics and subtopics, or uses the local fallback parser if Groq is unavailable.
4. **Analyze past papers.** Past-paper questions are parsed, mapped to topics, and used to calculate topic weightage.
5. **Generate quizzes.** Select a topic and the number of MCQ and short-answer questions.
6. **Submit answers.** MCQs are graded directly; short answers use Groq when available or a local keyword-coverage check in demo mode.
7. **Review knowledge gaps.** Topics are classified as weak below 50%, medium from 50% to below 80%, and strong from 80%. Unattempted topics receive weak or unattempted status based on past-paper priority.
8. **Generate a revision plan.** The planner allocates 15-minute blocks and reserves practice quiz time according to available daily study hours.
9. **Ask the AI Tutor.** Questions are retrieved from that user's uploaded study material and answered with source citations.
10. **Track progress.** The dashboard shows document and topic counts, accuracy, status counts, recent attempts, score trend, and revision progress.

## Installation and Local Setup

### Prerequisites

- Python 3 — the repository includes a local Python 3.11 virtual environment, while `docker-compose.yml` uses Python 3.12. No formal local Python floor is declared.
- Node.js and npm — Docker Compose uses Node.js 22.
- Git.
- Optional: a Groq API key for Groq-backed generation and grading.

### 1. Clone and Enter the Repository

Replace the repository URL placeholder below with the actual URL.

```powershell
git clone <YOUR_GITHUB_REPOSITORY_URL>
cd diagnostic-study-ai
```

### 2. Create the Backend Environment

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
cd ..
```

If PowerShell blocks the activation script, use Command Prompt activation from the project:

```bat
backend\.venv\Scripts\activate.bat
```

### 3. Configure the Root `.env`

The backend loads `.env` from the project root, not `backend/.env`.

```powershell
Copy-Item .env.example .env
```

Edit `.env` and replace secret placeholders. Leave `GROQ_API_KEY` empty to use demo mode.

### 4. Initialize Demo Data

Database tables are created during FastAPI startup. The demo user is also created by the backend lifespan handler when `SEED_DEMO_USER=true`.

To create the demo user and seed sample Physics documents, run:

```powershell
cd backend
.\.venv\Scripts\python.exe seed_demo.py
cd ..
```

The seed script skips document seeding if documents already exist for the demo user.

### 5. Install Frontend Dependencies

```powershell
cd frontend
npm install
cd ..
```

## Environment Variables

The following names are read directly by the backend and frontend configuration.

| Variable | Scope | Default | Purpose |
|---|---|---|---|
| `GROQ_API_KEY` | Backend | Empty | Enables Groq AI features; empty value enables demo mode |
| `GROQ_MODEL` | Backend | `openai/gpt-oss-20b` | Groq model identifier |
| `SECRET_KEY` | Backend | Development fallback used when unset | HS256 JWT signing secret |
| `DATABASE_URL` | Backend | `sqlite:///./storage/study_app.db` | SQLAlchemy database URL |
| `CHROMA_DB_PATH` | Backend | `./storage/chroma_db` | Persistent ChromaDB directory |
| `UPLOAD_DIR` | Backend | `./storage/uploads` | Uploaded document directory |
| `CORS_ORIGINS` | Backend | `http://localhost:5173,http://127.0.0.1:5173` | Comma-separated allowed origins |
| `MAX_UPLOAD_MB` | Backend | `20` | Maximum upload size in megabytes |
| `TOKEN_EXPIRE_MINUTES` | Backend | `1440` | JWT lifetime |
| `SEED_DEMO_USER` | Backend | `true` | Seeds the demo user at startup |
| `EMBEDDING_BACKEND` | Backend | `hash` | `hash` or `sentence-transformers` |
| `VITE_API_URL` | Frontend | Empty | Optional backend origin used by Axios |
| `VITE_PROXY_TARGET` | Vite/Docker | `http://localhost:8000` | Backend target for `/api` proxy |

### Safe `.env` Template

```env
GROQ_API_KEY=<YOUR_GROQ_API_KEY_OR_LEAVE_EMPTY>
GROQ_MODEL=openai/gpt-oss-20b
SECRET_KEY=<YOUR_LONG_RANDOM_SECRET>

DATABASE_URL=sqlite:///./storage/study_app.db
CHROMA_DB_PATH=./storage/chroma_db
UPLOAD_DIR=./storage/uploads

CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
MAX_UPLOAD_MB=20
TOKEN_EXPIRE_MINUTES=1440
SEED_DEMO_USER=true
EMBEDDING_BACKEND=hash
```

Generate a local JWT secret with PowerShell:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Do not commit `.env` or place real credentials in this README.

## Running the Application

### Local Development

Start the backend from `backend`:

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
python -m uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

In a second PowerShell terminal:

```powershell
cd frontend
npm run dev
```

| Service | URL |
|---|---|
| Frontend | `http://localhost:5173` |
| Backend API | `http://127.0.0.1:8000` |
| Health endpoint | `http://127.0.0.1:8000/api/health` |
| Swagger UI | `http://127.0.0.1:8000/docs` |
| ReDoc | `http://127.0.0.1:8000/redoc` |

The Vite development server proxies `/api` to `http://localhost:8000`.

### Docker Compose

Docker Compose is supported and uses `.env` for the backend. Its frontend container uses `VITE_PROXY_TARGET=http://backend:8000`.

```powershell
docker compose up --build
```

Docker URLs remain:

- Frontend: `http://localhost:5173`
- Backend: `http://localhost:8000`
- Swagger: `http://localhost:8000/docs`

## Demo Credentials

The project creates the following development account when `SEED_DEMO_USER=true`:

| Field | Development Value |
|---|---|
| Email | `student@demo.com` |
| Password | `demo123` |

These credentials are intended for local demonstration only. The login screen includes a button that fills them into the form.

The seed script also creates sample Physics syllabus, study, and past-paper data for this account. No quiz attempts or analytics are fabricated by the seed script.

## API Documentation

FastAPI exposes interactive Swagger and ReDoc documentation. Most application routes require `Authorization: Bearer <access_token>`.

### Authentication

| Method | Endpoint | Purpose |
|---|---|---|
| `POST` | `/api/auth/register` | Register a user and return an access token |
| `POST` | `/api/auth/login` | Authenticate and return an access token |
| `GET` | `/api/auth/me` | Return the current user |
| `PATCH` | `/api/auth/me` | Update profile name or password |

### Documents and RAG

| Method | Endpoint | Purpose |
|---|---|---|
| `POST` | `/api/documents/upload` | Upload PDF/TXT content with `doc_type` |
| `GET` | `/api/documents` | List the current user's documents |
| `POST` | `/api/documents/search` | Retrieve study-material passages |
| `DELETE` | `/api/documents/{document_id}` | Delete a user-owned document and its vectors |

Valid upload `doc_type` values are `syllabus`, `study_material`, and `past_paper`.

### Topics and Past Papers

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/api/topics` | List user topics and subtopics |
| `POST` | `/api/topics/extract` | Extract topics from a syllabus |
| `POST` | `/api/topics/analyze-papers` | Map past-paper questions to topics |
| `GET` | `/api/topics/{topic_id}` | Show topic detail and mapped paper questions |

### Quizzes and Analytics

| Method | Endpoint | Purpose |
|---|---|---|
| `POST` | `/api/quizzes/generate` | Generate an MCQ/short-answer quiz |
| `POST` | `/api/quizzes/submit` | Submit and evaluate a quiz |
| `GET` | `/api/quizzes/history` | Retrieve submitted quiz attempts |
| `GET` | `/api/analytics/gap-report` | Return topic statuses and knowledge-gap details |
| `GET` | `/api/analytics/dashboard` | Return dashboard counts and learning trends |

### Revision and Tutor

| Method | Endpoint | Purpose |
|---|---|---|
| `POST` | `/api/revision/generate` | Generate a new active revision plan |
| `GET` | `/api/revision/current` | Return the active plan |
| `PATCH` | `/api/revision/tasks/{task_id}` | Set a revision task as completed or incomplete |
| `POST` | `/api/tutor/chat` | Ask a grounded question |
| `GET` | `/api/tutor/history` | Read tutor message history |
| `DELETE` | `/api/tutor/history` | Clear tutor message history |

### Utility

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/api/health` | Return API status and Groq/demo mode |

## Testing Guide

Run the backend test suite from the backend directory:

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
python -m pytest -q
```

The test suite uses temporary SQLite, ChromaDB, and upload directories. It verifies authentication, password hashing, upload validation, PDF/TXT extraction, topic extraction, past-paper mapping, user isolation, grounding behavior, quizzes, knowledge gaps, revision plans, and dashboard data.

For manual end-to-end verification:

1. Register a new account or log in with the demo account.
2. Upload a TXT/PDF syllabus and confirm topics appear on the Topics page.
3. Upload study material and past papers.
4. Run past-paper analysis and inspect topic weightage.
5. Generate a quiz for a covered topic.
6. Submit both correct and incorrect answers and compare the Knowledge Gap Report.
7. Generate a revision plan and toggle task completion.
8. Ask the AI Tutor a question covered by the notes and one unrelated question.
9. Confirm that dashboard counts, recent attempts, and score trends update.
10. Log out and verify that the protected pages require authentication.

The frontend package currently defines `dev`, `build`, and `preview` scripts; it does not define a frontend test script.

```powershell
cd frontend
npm run build
```

## Security Considerations

- Keep `.env` out of source control. `.gitignore` excludes `.env` and `.env.*`.
- Set a strong `SECRET_KEY` for non-development deployments.
- Passwords are hashed with bcrypt before storage.
- JWT bearer tokens use HS256 and expire according to `TOKEN_EXPIRE_MINUTES`.
- Uploaded files are restricted to PDF/TXT, checked for basic type validity, sanitized, size-limited, and stored below a user-specific directory.
- Scanned PDFs are not supported because OCR is not implemented.
- Documents and retrieval records are scoped by user ID; document deletion and quiz/topic/revision/tutor operations verify ownership.
- Chroma retrieval includes a user-ID filter and a second in-result user-ID check.
- Retrieved passages are the allowed context for grounded generation. The system removes citations not present in retrieved sources.
- CORS is configurable through `CORS_ORIGINS`; tighten it for production.
- `SEED_DEMO_USER=true` should be disabled in production deployments where demo accounts are inappropriate.

## Future Enhancements

The following are suggestions only and are not confirmed implementations:

- OCR support for scanned PDFs.
- Additional document formats and drag-and-drop enhancements.
- Configurable embedding providers and managed vector storage.
- Exam-date-aware revision scheduling.
- Exportable revision plans and progress reports.
- Notifications or study reminders.
- More detailed quiz and tutor analytics.
- Production deployment configuration and managed database support.
- Automated CI workflows and frontend component tests.

## Author and License

| Placeholder | Value |
|---|---|
| Author | `<YOUR_NAME_OR_TEAM>` |
| GitHub repository | `<YOUR_GITHUB_REPOSITORY_URL>` |
| License | `<LICENSE_NAME_OR_LINK>` |

No author, repository URL, or license file was identifiable in the inspected project metadata. Add the appropriate information before publishing the repository.
