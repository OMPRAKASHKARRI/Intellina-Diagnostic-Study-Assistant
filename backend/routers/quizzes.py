from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

import auth
import diagnostic
import rag_engine
import revision_planner
from database import get_db
from models import QuizAttempt, RevisionPlan, Topic, User
from schemas import QuizGenerateIn, QuizSubmitIn

router = APIRouter(prefix="/api/quizzes", tags=["quizzes"])


@router.post("/generate")
def generate(body: QuizGenerateIn, user: User = Depends(auth.get_current_user), db: Session = Depends(get_db)):
    topic = db.query(Topic).filter(Topic.id == body.topic_id, Topic.user_id == user.id).first()
    if not topic:
        raise HTTPException(404, "Topic not found")
    try:
        quiz = diagnostic.generate_quiz(db, user.id, topic, body.num_mcq, body.num_short)
        db.commit()
    except diagnostic.NoMaterialError as e:
        db.rollback(); raise HTTPException(422, str(e))
    except rag_engine.RetrievalError as e:
        db.rollback(); raise HTTPException(503, str(e))
    return quiz


@router.post("/submit")
def submit(body: QuizSubmitIn, user: User = Depends(auth.get_current_user), db: Session = Depends(get_db)):
    try:
        result = diagnostic.submit_quiz(db, user.id, body.quiz_id, body.answers)
    except ValueError as e:
        db.rollback(); raise HTTPException(409, str(e))
    if result is None:
        raise HTTPException(404, "Quiz not found")
    regenerated = False
    plan = db.query(RevisionPlan).filter(RevisionPlan.user_id == user.id, RevisionPlan.is_active.is_(True)).first()
    if plan:  # accuracy changed -> rebuild the active plan with the same constraints
        try:
            revision_planner.generate_plan(db, user.id, plan.days, plan.hours_per_day,
                                           reason=f"Auto-regenerated after quiz on {result['topic']}")
            regenerated = True
        except ValueError:
            pass
    db.commit()
    return {**result, "revision_plan_regenerated": regenerated}


@router.get("/history")
def history(topic_id: int | None = None, user: User = Depends(auth.get_current_user), db: Session = Depends(get_db)):
    q = db.query(QuizAttempt).filter(QuizAttempt.user_id == user.id, QuizAttempt.submitted.is_(True))
    if topic_id:
        q = q.filter(QuizAttempt.topic_id == topic_id)
    return [{"id": a.id, "topic_id": a.topic_id, "topic": a.topic.name, "correct": a.correct, "total": a.total,
             "score_pct": a.score_pct, "generated_by": a.generated_by,
             "submitted_at": a.submitted_at.isoformat() if a.submitted_at else None}
            for a in q.order_by(QuizAttempt.submitted_at.desc())]
