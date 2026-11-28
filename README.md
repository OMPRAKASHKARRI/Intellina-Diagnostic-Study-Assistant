# Intellina - AI-Powered Diagnostic Study Assistant

Intellina works like a personal study doctor. Upload your syllabus, notes and past papers; it maps the syllabus into
topics, quizzes you **only from your own material**, diagnoses weak topics, and builds a revision timetable that
re-plans itself as your accuracy changes.

## Features
- JWT authentication (bcrypt-hashed passwords), user-isolated data, persistent sessions
- PDF/TXT ingestion with page-aware chunking (600 chars, 100 overlap) and per-chunk citation metadata
- Syllabus -> topic/subtopic hierarchy (Groq with schema validation, plus a deterministic fallback parser)
- Past-paper analysis: question extraction, topic matching, frequency/weightage, uncertain matches flagged
- Strict two-stage RAG (retrieval and generation are separate functions)
- Diagnostic quizzes (MCQ + short answer) with source citations; answers hidden until submission
- Gap report: Weak (<50%) / Medium (50-79%) / Strong (>=80%), priority score and plain-language diagnosis
- Adaptive revision planner (never exceeds daily hours; auto-regenerates after every quiz)
- Grounded AI tutor with citations and persistent conversation history
- Dashboard with Recharts: score trend, topic accuracy, revision progress - all from real data

## Architecture
```
React (Vite, Tailwind) --axios--> FastAPI --> SQLAlchemy/SQLite   (users, docs, topics, quizzes, plans, chat)
                                      |
                                      +--> rag_engine.retrieve()  --> ChromaDB (filter: user_id + doc_type)
                                      +--> rag_engine.generate_grounded_answer() / diagnostic.* --> Groq
```
### RAG workflow
1. **Ingest** - extract text per page, detect section headings, chunk (600/100), embed, store in ChromaDB with
   `{filename, doc_type, page_number, section_heading, user_id, document_id}`.
2. **Stage A - `rag_engine.retrieve(user_id, query, k<=5, doc_types=("study_material",))`** - the Chroma `where` filter always
   contains `user_id`, so one student can never retrieve another's chunks (re-checked on every hit). Returns passages + metadata.
   Hits under a similarity threshold are dropped; with no hits, nothing is generated.
3. **Stage B - `rag_engine.generate_grounded_answer(question, chunks)`** - receives *only* the retrieved chunks (no user id, no DB,
   no search). The system prompt is the one mandated by the spec. Inline citations not matching a retrieved `file, Page N` are replaced
   with `[citation removed: not in retrieved sources]`. Quiz items whose citation was not retrieved are discarded.
4. Empty/irrelevant retrieval -> "The uploaded material does not cover this topic." No fabricated content.

### Demo mode (no `GROQ_API_KEY`)
Everything runs, and **fallback output is labelled, never passed off as AI**:
syllabus parsing uses a heuristic parser (`extraction_method: fallback-parser`); quizzes are fill-in-the-blank items extracted from
retrieved sentences (`[Demo]` prefix, `generated_by: demo-extractive`); short answers get a keyword check; tutor replies are extractive
passages with citations. The UI shows a "Demo mode" badge. Retrieval and grounding are identical in both modes.
If Groq fails or returns invalid JSON mid-request, the same labelled fallback is used.
The default `GROQ_MODEL` is `openai/gpt-oss-20b`; override it in the project-root `.env` if needed.

### Embeddings
Default `EMBEDDING_BACKEND=hash` is a deterministic offline bag-of-words embedder (no model download; weaker semantics than a neural model - it matches on shared vocabulary, not paraphrase).
For semantic retrieval: `pip install sentence-transformers`, set `EMBEDDING_BACKEND=sentence-transformers` (downloads `all-MiniLM-L6-v2` on first use) and re-upload documents (vectors live in a per-backend collection).

## Gap report and planner formulas
- `accuracy = correct / questions answered` (cumulative across submitted quizzes, per topic)
- Unattempted topic: **Weak** if high-weightage (past-paper weightage >= average share `100/#topics`), else "Not attempted"
- Exam weightage = share of all extracted past-paper questions mapped to the topic. **Defaults:** no past-paper data -> equal share
  (`100/#topics`); topic absent from analysed papers -> floor of `1.0`. Shown in the UI with its source.
- `priority = (1 - accuracy) x exam_weightage` (unattempted non-high topics use neutral accuracy 0.5)
- Planner: time in 15-minute blocks; each day reserves a practice-quiz slot (30 min if >= 2 h/day, 15 min if >= 1 h); study blocks are divided
  by priority (largest remainder) and filled in tier order: weak+high-weightage, weak+low, medium/unattempted, strong. Daily total never exceeds
  your hours (rounded down to 15 min). Submitting a quiz rebuilds the active plan (ticked tasks reset).

## Tech stack
React 18, Vite, Tailwind 3, React Router, Axios, Recharts, Lucide - Python 3.10+, FastAPI, SQLAlchemy 2, Pydantic 2, SQLite, PyJWT, bcrypt,
PyMuPDF, ChromaDB, Groq.

## Folder structure
```
backend/  main.py config.py database.py models.py schemas.py auth.py ingestion.py rag_engine.py diagnostic.py
          revision_planner.py ai_service.py textutil.py seed_demo.py routers/{auth,documents,topics,quizzes,analytics,revision,tutor}.py tests/
frontend/ src/{components,pages,context,services,hooks} App.jsx main.jsx
storage/  uploads/ chroma_db/ (+ study_app.db)
```

## Installation
```bash
cp .env.example .env            # add GROQ_API_KEY (optional) and a SECRET_KEY
cd backend
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python seed_demo.py             # creates tables, demo user, sample Physics documents
uvicorn main:app --reload --port 8000

# second terminal
cd frontend && npm install && npm run dev        # http://localhost:5173
```
Run backend commands from `backend/`. Tables are also auto-created on API startup. Interactive API docs: http://localhost:8000/docs

**Demo login:** `student@demo.com` / `demo123` (sample documents: `Physics_Syllabus.txt`, `Physics_Notes.txt`, `Physics_Past_Paper_2023.txt`).
Seeding creates no quiz attempts or analytics: take quizzes to generate real data.

## API
| Area | Endpoints |
|---|---|
| Auth | `POST /api/auth/register` `POST /api/auth/login` `GET/PATCH /api/auth/me` |
| Documents | `POST /api/documents/upload` (form: `doc_type`, `file`) `GET /api/documents` `POST /api/documents/search` `DELETE /api/documents/{id}` |
| Topics | `GET /api/topics` `GET /api/topics/{id}` `POST /api/topics/extract` `POST /api/topics/analyze-papers` |
| Quiz | `POST /api/quizzes/generate` `POST /api/quizzes/submit` `GET /api/quizzes/history` |
| Analytics | `GET /api/analytics/gap-report` `GET /api/analytics/dashboard` |
| Revision | `POST /api/revision/generate` `GET /api/revision/current` `PATCH /api/revision/tasks/{id}` |
| Tutor | `POST /api/tutor/chat` `GET/DELETE /api/tutor/history` |
| Misc | `GET /api/health` |

All except register/login/health require `Authorization: Bearer <token>`.

## Database
SQLite via SQLAlchemy: `users, documents, topics, subtopics, paper_questions, quiz_attempts, quiz_questions, revision_plans, revision_tasks, tutor_messages`
(foreign keys enforced, indexes on user/topic/document ids, UTC timestamps). Vectors are in ChromaDB (`storage/chroma_db`).

## Testing
```bash
cd backend && python -m pytest tests -q
```
40 tests (FastAPI TestClient, isolated temp DB/vector store, Groq disabled or mocked): auth, token protection, upload validation, path safety, PDF page citations,
chunking, topic extraction, past-paper analysis, retrieval isolation between users, tutor grounding/refusal, quiz hiding/grading, gap classification,
revision limits and auto-regeneration, dashboard, cascades, plus mocked-Groq checks (invented citations dropped, invalid JSON fallback).

## Security notes
Passwords hashed with bcrypt; JWT HS256 (set a real `SECRET_KEY`); uploads limited by extension, magic bytes and size, stored under
`uploads/<user_id>/` with sanitised names; every query filters by the authenticated user; CORS limited to `CORS_ORIGINS`; the Groq key stays server-side.
The token is kept in `localStorage` (convenient, but exposed to XSS - use httpOnly cookies for a hardened deployment).

## Known limitations
- Scanned/image-only PDFs are rejected (no OCR).
- Default hash embeddings are lexical; paraphrased questions may miss relevant chunks. Use sentence-transformers for better recall.
- Past-paper mapping is keyword/similarity based; low-confidence mappings are flagged "uncertain" and still counted (shown separately).
- Short-answer grading in demo mode is a keyword check. Real grading needs Groq.
- Auto-regenerating a plan resets ticked tasks.
- Groq code paths are tested with mocks only; they were not exercised against the live API.

## Screenshots
_Placeholders - add your own:_ `docs/login.png`, `docs/dashboard.png`, `docs/gap-report.png`, `docs/quiz.png`, `docs/revision.png`, `docs/tutor.png`
