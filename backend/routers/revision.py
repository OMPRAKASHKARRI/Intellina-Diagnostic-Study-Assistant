from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

import auth
import revision_planner
from database import get_db
from models import RevisionPlan, RevisionTask, User
from schemas import RevisionGenerateIn, TaskUpdate

router = APIRouter(prefix="/api/revision", tags=["revision"])


@router.post("/generate", status_code=201)
def generate(body: RevisionGenerateIn, user: User = Depends(auth.get_current_user), db: Session = Depends(get_db)):
    try:
        plan = revision_planner.generate_plan(db, user.id, body.days, body.hours_per_day)
        db.commit(); db.refresh(plan)
    except ValueError as e:
        db.rollback(); raise HTTPException(422, str(e))
    return revision_planner.serialize_plan(plan)


@router.get("/current")
def current(user: User = Depends(auth.get_current_user), db: Session = Depends(get_db)):
    plan = db.query(RevisionPlan).filter(RevisionPlan.user_id == user.id, RevisionPlan.is_active.is_(True)).first()
    if not plan:
        raise HTTPException(404, "No active revision plan")
    return revision_planner.serialize_plan(plan)


@router.patch("/tasks/{task_id}")
def update_task(task_id: int, body: TaskUpdate, user: User = Depends(auth.get_current_user), db: Session = Depends(get_db)):
    task = (db.query(RevisionTask).join(RevisionPlan).filter(RevisionTask.id == task_id,
            RevisionPlan.user_id == user.id).first())
    if not task:
        raise HTTPException(404, "Task not found")
    task.completed = body.completed
    db.commit()
    return revision_planner.serialize_plan(task.plan)
