import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

import ai_service
import config
from database import Base, SessionLocal, engine
from routers import analytics, documents, quizzes, revision, topics, tutor
from routers import auth as auth_router

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("intellina")


def ensure_demo_user():
    import auth
    from models import User
    with SessionLocal() as db:
        if not db.query(User).filter(User.email == "student@demo.com").first():
            db.add(User(email="student@demo.com", name="Demo Student", hashed_password=auth.hash_password("demo123")))
            db.commit()


@asynccontextmanager
async def lifespan(app: FastAPI):
    import models  # noqa: F401  (register tables)
    Base.metadata.create_all(bind=engine)
    if config.SEED_DEMO_USER:
        ensure_demo_user()
    if config.INSECURE_SECRET:
        log.warning("SECRET_KEY is not set - using an insecure development key.")
    log.info("AI mode: %s", "Groq" if ai_service.is_available() else "DEMO (no GROQ_API_KEY)")
    yield


app = FastAPI(title="Intellina - Diagnostic Study Assistant", version="1.0.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=config.CORS_ORIGINS, allow_credentials=True,
                   allow_methods=["*"], allow_headers=["*"])
for r in (auth_router.router, documents.router, topics.router, quizzes.router,
          analytics.router, revision.router, tutor.router):
    app.include_router(r)


@app.get("/api/health")
def health():
    return {"status": "ok", "ai_mode": "groq" if ai_service.is_available() else "demo"}


@app.exception_handler(Exception)
async def unhandled(request: Request, exc: Exception):
    log.exception("Unhandled error on %s", request.url.path)
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})
