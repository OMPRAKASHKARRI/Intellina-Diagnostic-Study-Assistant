from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

import auth
import ingestion
from database import get_db
from models import Document, PaperQuestion, Topic, User
from schemas import ExtractIn

router = APIRouter(prefix="/api/topics", tags=["topics"])


def topic_out(t: Topic) -> dict:
    return {"id": t.id, "subject": t.subject, "name": t.name, "document_id": t.document_id,
            "paper_occurrences": t.paper_occurrences, "uncertain_occurrences": t.uncertain_occurrences,
            "weightage": t.weightage, "extraction_method": t.extraction_method,
            "subtopics": [{"id": s.id, "name": s.name} for s in t.subtopics]}


@router.get("")
def list_topics(user: User = Depends(auth.get_current_user), db: Session = Depends(get_db)):
    return [topic_out(t) for t in db.query(Topic).filter(Topic.user_id == user.id).order_by(Topic.id)]


@router.post("/extract")
def extract(body: ExtractIn, user: User = Depends(auth.get_current_user), db: Session = Depends(get_db)):
    q = db.query(Document).filter(Document.user_id == user.id, Document.doc_type == "syllabus")
    if body.document_id:
        q = q.filter(Document.id == body.document_id)
    docs = q.all()
    if not docs:
        raise HTTPException(404, "No syllabus document found. Upload a syllabus first.")
    created, methods = 0, set()
    try:
        for d in docs:
            text = "\n".join(t for _, t in ingestion.extract_pages(Path(d.stored_path)))
            syllabus, method = ingestion.extract_syllabus(text, d.filename)
            created += ingestion.save_topics(db, user.id, d.id, syllabus, method)
            methods.add(method)
        db.commit()
    except ingestion.IngestionError as e:
        db.rollback(); raise HTTPException(e.status, str(e))
    return {"topics_created": created, "methods": sorted(methods),
            "topics": [topic_out(t) for t in db.query(Topic).filter(Topic.user_id == user.id).order_by(Topic.id)]}


@router.post("/analyze-papers")
def analyze(user: User = Depends(auth.get_current_user), db: Session = Depends(get_db)):
    try:
        summary = ingestion.analyze_papers(db, user.id)
        db.commit()
    except ingestion.IngestionError as e:
        db.rollback(); raise HTTPException(e.status, str(e))
    topics = db.query(Topic).filter(Topic.user_id == user.id).order_by(Topic.weightage.desc()).all()
    return {**summary, "topics": [topic_out(t) for t in topics]}


@router.get("/{topic_id}")
def get_topic(topic_id: int, user: User = Depends(auth.get_current_user), db: Session = Depends(get_db)):
    t = db.query(Topic).filter(Topic.id == topic_id, Topic.user_id == user.id).first()
    if not t:
        raise HTTPException(404, "Topic not found")
    qs = db.query(PaperQuestion).filter(PaperQuestion.topic_id == t.id, PaperQuestion.user_id == user.id).all()
    return {**topic_out(t), "paper_questions": [
        {"id": q.id, "text": q.text, "uncertain": q.uncertain, "match_score": q.match_score} for q in qs]}
