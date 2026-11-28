from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

import auth
import config
import ingestion
import rag_engine
import revision_planner
from database import get_db
from models import Document, RevisionPlan, Topic, User
from schemas import SearchIn

router = APIRouter(prefix="/api/documents", tags=["documents"])


def doc_out(d: Document) -> dict:
    return {"id": d.id, "filename": d.filename, "doc_type": d.doc_type, "size_bytes": d.size_bytes,
            "page_count": d.page_count, "chunk_count": d.chunk_count, "status": d.status,
            "created_at": d.created_at.isoformat() if d.created_at else None}


@router.post("/upload", status_code=201)
async def upload(doc_type: str = Form(...), file: UploadFile = File(...),
                 user: User = Depends(auth.get_current_user), db: Session = Depends(get_db)):
    content = await file.read(config.MAX_UPLOAD_MB * 1024 * 1024 + 1)
    try:
        result = ingestion.ingest_file(db, user.id, file.filename or "upload", content, doc_type)
    except ingestion.IngestionError as e:
        raise HTTPException(e.status, str(e))
    except rag_engine.RetrievalError as e:
        raise HTTPException(503, str(e))
    doc = result.pop("document")
    return {"document": doc_out(doc), **result}


@router.get("")
def list_documents(doc_type: str | None = None, user: User = Depends(auth.get_current_user),
                   db: Session = Depends(get_db)):
    q = db.query(Document).filter(Document.user_id == user.id)
    if doc_type:
        q = q.filter(Document.doc_type == doc_type)
    return [doc_out(d) for d in q.order_by(Document.created_at.desc())]


@router.post("/search")
def search(body: SearchIn, user: User = Depends(auth.get_current_user)):
    """Retrieval only (Stage A). Useful for inspecting what the tutor/quiz would see."""
    try:
        return {"results": rag_engine.retrieve(user.id, body.query, k=body.k)}
    except rag_engine.RetrievalError as e:
        raise HTTPException(503, str(e))


@router.delete("/{document_id}")
def delete_document(document_id: int, user: User = Depends(auth.get_current_user), db: Session = Depends(get_db)):
    doc = db.query(Document).filter(Document.id == document_id, Document.user_id == user.id).first()
    if not doc:
        raise HTTPException(404, "Document not found")
    kind, path = doc.doc_type, Path(doc.stored_path)
    was_paper = kind == "past_paper"
    try:
        rag_engine.delete_document_chunks(user.id, doc.id)
    except rag_engine.RetrievalError as e:
        raise HTTPException(503, str(e))
    db.delete(doc)
    db.flush()
    if was_paper:
        try:
            ingestion.analyze_papers(db, user.id)
        except ingestion.IngestionError:
            for t in db.query(Topic).filter(Topic.user_id == user.id):
                t.paper_occurrences = t.uncertain_occurrences = 0; t.weightage = 0.0
    if kind == "syllabus":  # topics were cascade-deleted; keep the revision plan consistent
        plan = db.query(RevisionPlan).filter(RevisionPlan.user_id == user.id, RevisionPlan.is_active.is_(True)).first()
        if plan:
            if db.query(Topic).filter(Topic.user_id == user.id).count():
                revision_planner.generate_plan(db, user.id, plan.days, plan.hours_per_day,
                                               reason="Auto-regenerated after a syllabus was removed")
            else:
                db.query(RevisionPlan).filter(RevisionPlan.user_id == user.id).delete()
    db.commit()
    path.unlink(missing_ok=True)
    return {"deleted": document_id}
