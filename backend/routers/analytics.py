from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

import auth
import diagnostic
import revision_planner
from database import get_db
from models import Document, QuizAttempt, RevisionPlan, Topic, User

router = APIRouter(prefix="/api/analytics", tags=["analytics"])


def _summary(stats):
    return {k: sum(1 for s in stats if s["status"] == k) for k in ("weak", "medium", "strong", "unattempted")}


@router.get("/gap-report")
def gap_report(user: User = Depends(auth.get_current_user), db: Session = Depends(get_db)):
    stats = diagnostic.topic_stats(db, user.id)
    return {"summary": _summary(stats), "topics": stats,
            "has_past_paper_data": any(s["weightage_source"] == "past_papers" for s in stats)}


@router.get("/dashboard")
def dashboard(user: User = Depends(auth.get_current_user), db: Session = Depends(get_db)):
    stats = diagnostic.topic_stats(db, user.id)
    attempts = (db.query(QuizAttempt).filter(QuizAttempt.user_id == user.id, QuizAttempt.submitted.is_(True))
                .order_by(QuizAttempt.submitted_at).all())
    answered = sum(s["attempted"] for s in stats)
    correct = sum(s["correct"] for s in stats)
    plan = db.query(RevisionPlan).filter(RevisionPlan.user_id == user.id, RevisionPlan.is_active.is_(True)).first()
    rev = revision_planner.serialize_plan(plan) if plan else None
    fmt = lambda a: {"id": a.id, "topic": a.topic.name, "score_pct": a.score_pct, "correct": a.correct,
                     "total": a.total, "submitted_at": a.submitted_at.isoformat() if a.submitted_at else None}
    return {
        "documents": db.query(Document).filter(Document.user_id == user.id).count(),
        "topics": db.query(Topic).filter(Topic.user_id == user.id).count(),
        "quizzes_attempted": len(attempts),
        "questions_answered": answered,
        "overall_accuracy": round(100 * correct / answered, 1) if answered else None,
        "status_counts": _summary(stats),
        "weak_topics": [s for s in stats if s["status"] == "weak"],
        "medium_topics": [s for s in stats if s["status"] == "medium"],
        "strong_topics": [s for s in stats if s["status"] == "strong"],
        "topic_accuracy": [{"topic": s["topic"], "accuracy_pct": s["accuracy_pct"], "status": s["status"]}
                           for s in stats if s["accuracy_pct"] is not None],
        "recent_attempts": [fmt(a) for a in reversed(attempts[-6:])],
        "score_trend": [{"attempt": i + 1, "topic": a.topic.name, "score_pct": a.score_pct,
                         "date": a.submitted_at.date().isoformat() if a.submitted_at else None}
                        for i, a in enumerate(attempts)],
        "revision": None if not rev else {k: rev[k] for k in ("days", "hours_per_day", "total_minutes",
                                                              "completed_minutes", "progress_pct")},
    }
