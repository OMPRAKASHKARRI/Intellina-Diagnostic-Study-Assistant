from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

import auth
import rag_engine
from database import get_db
from models import Topic, TutorMessage, User
from schemas import TutorChatIn

router = APIRouter(prefix="/api/tutor", tags=["tutor"])


def _msg(m: TutorMessage) -> dict:
    return {"id": m.id, "role": m.role, "content": m.content, "citations": m.citations or [],
            "grounded": m.grounded, "generated_by": m.generated_by, "topic_id": m.topic_id,
            "created_at": m.created_at.isoformat() if m.created_at else None}


def _topic(db, user, topic_id):
    if topic_id is None:
        return None
    t = db.query(Topic).filter(Topic.id == topic_id, Topic.user_id == user.id).first()
    if not t:
        raise HTTPException(404, "Topic not found")
    return t


@router.post("/chat")
def chat(body: TutorChatIn, user: User = Depends(auth.get_current_user), db: Session = Depends(get_db)):
    topic = _topic(db, user, body.topic_id)
    history = [{"role": m.role, "content": m.content} for m in
               db.query(TutorMessage).filter(TutorMessage.user_id == user.id, TutorMessage.topic_id == body.topic_id)
               .order_by(TutorMessage.id.desc()).limit(6)][::-1]
    try:
        chunks = rag_engine.retrieve(user.id, body.message, k=4, prefer_terms=topic.name if topic else None)  # Stage A
    except rag_engine.RetrievalError as e:
        raise HTTPException(503, str(e))
    result = rag_engine.generate_grounded_answer(body.message, chunks, history)                          # Stage B
    db.add(TutorMessage(user_id=user.id, topic_id=body.topic_id, role="user", content=body.message))
    reply = TutorMessage(user_id=user.id, topic_id=body.topic_id, role="assistant", content=result["answer"],
                         citations=result["citations"], grounded=result["grounded"], generated_by=result["generated_by"])
    db.add(reply); db.commit(); db.refresh(reply)
    return {**_msg(reply), "sources": [{"citation": c["citation"], "snippet": c["text"][:240],
                                        "similarity": c["similarity"]} for c in chunks]}


@router.get("/history")
def history(topic_id: int | None = None, user: User = Depends(auth.get_current_user), db: Session = Depends(get_db)):
    _topic(db, user, topic_id)
    q = db.query(TutorMessage).filter(TutorMessage.user_id == user.id, TutorMessage.topic_id == topic_id)
    return [_msg(m) for m in q.order_by(TutorMessage.id)]


@router.delete("/history")
def clear(topic_id: int | None = None, user: User = Depends(auth.get_current_user), db: Session = Depends(get_db)):
    n = db.query(TutorMessage).filter(TutorMessage.user_id == user.id, TutorMessage.topic_id == topic_id).delete()
    db.commit()
    return {"deleted": n}
