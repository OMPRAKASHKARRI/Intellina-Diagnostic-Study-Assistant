"""Adaptive revision planner.

priority = (1 - accuracy) * exam_weightage            (see diagnostic.topic_stats for defaults)
  * unattempted, not-high-weightage topics use a neutral accuracy of 0.5
  * no past-paper data  -> equal weightage (100 / number_of_topics)
  * topic absent from analysed papers -> weightage floor of 1.0
Time is allocated in 15-minute blocks; each day reserves a practice-quiz slot, and a day never exceeds
the student's available minutes.
"""
from typing import Dict, List

from sqlalchemy.orm import Session

from diagnostic import topic_stats
from models import RevisionPlan, RevisionTask

BLOCK = 15


def _tier(s: Dict) -> int:
    if s["status"] == "weak":
        return 0 if s["is_high_weightage"] or s["attempted"] == 0 else 1
    return {"medium": 2, "unattempted": 2, "strong": 3}[s["status"]]


def _allocate(stats: List[Dict], blocks: int) -> List[tuple]:
    ordered = sorted(stats, key=lambda s: (_tier(s), -s["priority"], s["topic"]))
    if blocks <= 0 or not ordered:
        return []
    if blocks < len(ordered):
        return [(s, 1) for s in ordered[:blocks]]
    weights = [max(s["priority"], 0.5) for s in ordered]
    total = sum(weights)
    alloc = [1] * len(ordered)
    spare = blocks - len(ordered)
    raw = [w / total * spare for w in weights]
    for i, r in enumerate(raw):
        alloc[i] += int(r)
    left = blocks - sum(alloc)
    for i in sorted(range(len(ordered)), key=lambda i: raw[i] - int(raw[i]), reverse=True)[:left]:
        alloc[i] += 1
    return list(zip(ordered, alloc))


def build_schedule(stats: List[Dict], days: int, hours_per_day: float) -> List[Dict]:
    day_min = int(hours_per_day * 60) // BLOCK * BLOCK
    quiz_min = 30 if day_min >= 120 else 15 if day_min >= 60 else 0
    study_per_day = (day_min - quiz_min) // BLOCK
    allocation = _allocate(stats, study_per_day * days)
    tasks, d, free = [], 1, study_per_day
    day_topics: Dict[int, Dict] = {}
    for s, nblocks in allocation:
        while nblocks > 0 and d <= days:
            take = min(nblocks, free)
            if take:
                focus = ", ".join(s["weak_subtopics"][:3])
                tasks.append({"day": d, "topic_id": s["topic_id"], "title": f"Revise {s['topic']}",
                              "type": "study", "minutes": take * BLOCK,
                              "focus": f"Focus on: {focus}" if focus else f"Status: {s['status']}"})
                day_topics.setdefault(d, s)
                nblocks -= take; free -= take
            if free == 0:
                d += 1; free = study_per_day
    for day, s in day_topics.items():
        if quiz_min:
            tasks.append({"day": day, "topic_id": s["topic_id"], "title": f"Practice quiz: {s['topic']}",
                          "type": "quiz", "minutes": quiz_min, "focus": "Take a diagnostic quiz to update your gap report"})
    tasks.sort(key=lambda t: (t["day"], t["type"] == "quiz"))
    return tasks


def generate_plan(db: Session, user_id: int, days: int, hours_per_day: float,
                  reason: str = "Generated on request") -> RevisionPlan:
    stats = topic_stats(db, user_id)
    if not stats:
        raise ValueError("Add syllabus topics before generating a revision plan")
    if int(hours_per_day * 60) < BLOCK:
        raise ValueError("Available study time per day is too small")
    db.query(RevisionPlan).filter(RevisionPlan.user_id == user_id, RevisionPlan.is_active.is_(True)) \
        .update({"is_active": False})
    plan = RevisionPlan(user_id=user_id, days=days, hours_per_day=hours_per_day, reason=reason)
    db.add(plan); db.flush()
    for pos, t in enumerate(build_schedule(stats, days, hours_per_day)):
        db.add(RevisionTask(plan_id=plan.id, topic_id=t["topic_id"], day_number=t["day"], position=pos,
                            title=t["title"], task_type=t["type"], minutes=t["minutes"], focus=t["focus"]))
    db.flush()
    return plan


def serialize_plan(plan: RevisionPlan) -> Dict:
    days: Dict[int, List[Dict]] = {}
    for t in plan.tasks:
        days.setdefault(t.day_number, []).append({"id": t.id, "topic_id": t.topic_id, "title": t.title,
            "type": t.task_type, "minutes": t.minutes, "focus": t.focus, "completed": t.completed})
    total = sum(t.minutes for t in plan.tasks)
    done = sum(t.minutes for t in plan.tasks if t.completed)
    return {"id": plan.id, "days": plan.days, "hours_per_day": plan.hours_per_day, "reason": plan.reason,
            "created_at": plan.created_at.isoformat() if plan.created_at else None,
            "total_minutes": total, "completed_minutes": done,
            "progress_pct": round(100 * done / total, 1) if total else 0.0,
            "schedule": [{"day": d, "minutes": sum(x["minutes"] for x in ts), "tasks": ts}
                         for d, ts in sorted(days.items())]}
