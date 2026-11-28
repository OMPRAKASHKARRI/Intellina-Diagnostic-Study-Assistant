"""Quiz generation (Stage B on retrieved context), grading, and the gap report."""
import random
import re
from collections import Counter
from datetime import datetime, timezone
from typing import Dict, List, Optional

from sqlalchemy.orm import Session

import ai_service
import rag_engine
from models import QuizAttempt, QuizQuestion, Topic
from textutil import STOPWORDS, coverage, split_sentences, token_set

WEAK_BELOW, STRONG_FROM = 0.50, 0.80
NEUTRAL_ACCURACY = 0.5  # planner prior for unattempted, non-high-weightage topics


class NoMaterialError(Exception):
    pass


# ---------------- question generation ----------------
def _topic_query(topic: Topic) -> str:
    return topic.name + " " + " ".join(s.name for s in topic.subtopics[:8])


def _public(q: QuizQuestion, topic_name: str) -> Dict:
    return {"id": q.id, "type": q.qtype, "question": q.question, "options": q.options,
            "subtopic": q.subtopic, "topic": topic_name}


def _tag_subtopic(topic: Topic, text: str, hint: Optional[str] = None) -> Optional[str]:
    names = [s.name for s in topic.subtopics]
    if hint and hint.lower() in {n.lower() for n in names}:
        return next(n for n in names if n.lower() == hint.lower())
    best, score = None, 0.0
    for n in names:
        sc = coverage(n, text)
        if sc > score:
            best, score = n, sc
    return best if score >= 0.5 else None


def _validate_ai_items(data, topic: Topic, chunks: List[Dict]) -> List[Dict]:
    allowed = {c["citation"] for c in chunks}
    items = []
    for raw in (data.get("questions") if isinstance(data, dict) else data) or []:
        try:
            qtype = str(raw.get("type", "")).lower()
            cite = next((a for a in allowed if a.lower() in str(raw.get("citation", "")).lower()), None)
            if not cite or not str(raw.get("question", "")).strip() or not str(raw.get("explanation", "")).strip():
                continue  # never keep a question with a citation we did not retrieve
            item = {"qtype": qtype, "question": str(raw["question"]).strip(),
                    "explanation": str(raw["explanation"]).strip(), "citation": cite,
                    "subtopic": _tag_subtopic(topic, raw["question"], raw.get("subtopic"))}
            if qtype == "mcq":
                opts = {k: str(v).strip() for k, v in dict(raw["options"]).items()}
                ans = str(raw["correct_answer"]).strip().upper()[:1]
                if set(opts) != {"A", "B", "C", "D"} or not all(opts.values()) or ans not in opts:
                    continue
                item.update(options=opts, correct_answer=ans)
            elif qtype == "short" and str(raw.get("correct_answer", "")).strip():
                item.update(options=None, correct_answer=str(raw["correct_answer"]).strip())
            else:
                continue
            items.append(item)
        except (KeyError, TypeError, ValueError, AttributeError):
            continue
    return items


def _ai_questions(topic, chunks, n_mcq, n_short) -> List[Dict]:
    prompt = (f"STUDENT STUDY MATERIAL (the only allowed knowledge):\n{rag_engine.format_context(chunks)}\n\n"
              f"TOPIC: {topic.name}\nSUBTOPICS: {', '.join(s.name for s in topic.subtopics) or 'n/a'}\n\n"
              f"Write {n_mcq} multiple-choice questions and {n_short} short-answer questions answerable strictly "
              "from the material. Return JSON: {\"questions\":[{\"type\":\"mcq\",\"question\":str,"
              "\"options\":{\"A\":str,\"B\":str,\"C\":str,\"D\":str},\"correct_answer\":\"A\",\"explanation\":str,"
              "\"citation\":str,\"subtopic\":str}, {\"type\":\"short\",\"question\":str,\"correct_answer\":str,"
              "\"explanation\":str,\"citation\":str,\"subtopic\":str}]}. "
              "citation MUST be exactly one of: " + "; ".join(sorted({c['citation'] for c in chunks})))
    data = ai_service.generate_json(ai_service.GROUNDING_SYSTEM_PROMPT, prompt, temperature=0.4)
    items = _validate_ai_items(data, topic, chunks)
    mcq = [i for i in items if i["qtype"] == "mcq"][:n_mcq]
    short = [i for i in items if i["qtype"] == "short"][:n_short]
    return mcq + short


def _key_term(sentence: str, avoid: set) -> Optional[str]:
    words = [w for w in re.findall(r"[A-Za-z][A-Za-z-]{5,}", sentence)
             if w.lower() not in STOPWORDS and token_set(w).isdisjoint(avoid)]
    words = [w for w in words if len(re.findall(rf"\b{re.escape(w)}\b", sentence, re.I)) == 1]
    return max(words, key=len) if words else None


def _fallback_questions(topic, chunks, n_mcq, n_short) -> List[Dict]:
    """Cloze questions built directly from retrieved sentences. Clearly labelled demo content."""
    avoid = token_set(topic.name)
    cands, seen = [], set()
    for c in chunks:
        for s in split_sentences(c["text"]):
            if 40 <= len(s) <= 240 and s not in seen:
                term = _key_term(s, avoid)
                if term:
                    seen.add(s)
                    cands.append({"sentence": s, "term": term, "citation": c["citation"]})
    random.shuffle(cands)
    items = []
    need_pool = {c["term"].lower() for c in cands}
    for kind, count in (("mcq", n_mcq), ("short", n_short)):
        made = 0
        while made < count and cands:
            c = cands.pop()
            blank = re.sub(rf"\b{re.escape(c['term'])}\b", "_____", c["sentence"], count=1, flags=re.I)
            base = {"qtype": kind, "explanation": f'From your notes: "{c["sentence"]}"', "citation": c["citation"],
                    "subtopic": _tag_subtopic(topic, c["sentence"])}
            if kind == "mcq":
                stem_c, sent_tokens = token_set(c["term"]), token_set(c["sentence"])
                pool = [t for t in need_pool if token_set(t).isdisjoint(stem_c | sent_tokens)]
                dist, used = [], set(stem_c)
                random.shuffle(pool)
                for t in pool:  # distractors must not share a stem with the answer or each other
                    if token_set(t).isdisjoint(used):
                        dist.append(t); used |= token_set(t)
                    if len(dist) == 3:
                        break
                if len(dist) < 3:
                    continue
                opts = dist + [c["term"].lower()]
                random.shuffle(opts)
                letters = dict(zip("ABCD", [o.capitalize() if c["term"][0].isupper() else o for o in opts]))
                ans = next(k for k, v in letters.items() if v.lower() == c["term"].lower())
                base.update(question=f"[Demo] Fill in the blank from your notes: {blank}",
                            options=letters, correct_answer=ans)
            else:
                base.update(question=f"[Demo] Which term completes this statement from your notes? {blank}",
                            options=None, correct_answer=c["term"])
            items.append(base); made += 1
    return items


def generate_quiz(db: Session, user_id: int, topic: Topic, num_mcq: int, num_short: int) -> Dict:
    chunks = rag_engine.retrieve(user_id, _topic_query(topic), k=5, prefer_terms=topic.name)  # STAGE A
    if not chunks:
        raise NoMaterialError(f"Your uploaded study material does not cover '{topic.name}'. "
                              "Upload study material for this topic first.")
    generated_by, note = "groq", None
    try:                                                                                       # STAGE B
        items = _ai_questions(topic, chunks, num_mcq, num_short)
        if not items:
            raise ai_service.AIUnavailable("Groq returned no valid, citable questions")
    except ai_service.AIUnavailable as exc:
        generated_by = "demo-extractive"
        note = ("Demo mode: questions are fill-in-the-blank items extracted directly from your material "
                f"(not AI-generated). Reason: {exc}")
        items = _fallback_questions(topic, chunks, num_mcq, num_short)
    if not items:
        raise NoMaterialError("The retrieved material is too short to build questions. Upload more detailed notes.")
    attempt = QuizAttempt(user_id=user_id, topic_id=topic.id, total=len(items), generated_by=generated_by)
    db.add(attempt); db.flush()
    ctx = [{"text": c["text"], "citation": c["citation"]} for c in chunks]
    rows = []
    for it in items:
        row = QuizQuestion(attempt_id=attempt.id, user_id=user_id, topic_id=topic.id, qtype=it["qtype"],
                           question=it["question"], options=it["options"], correct_answer=it["correct_answer"],
                           explanation=it["explanation"], citation=it["citation"], subtopic=it["subtopic"],
                           source_context=ctx)
        db.add(row); rows.append(row)
    db.flush()
    return {"quiz_id": attempt.id, "topic_id": topic.id, "topic": topic.name, "generated_by": generated_by,
            "notice": note, "sources": sorted({c["citation"] for c in chunks}),
            "questions": [_public(r, topic.name) for r in rows]}


# ---------------- grading ----------------
def evaluate_short_answer(q: QuizQuestion, answer: str) -> Dict:
    answer = (answer or "").strip()
    if not answer:
        return {"correct": False, "feedback": "No answer given."}
    ctx = "\n\n".join(f"[{p['citation']}]\n{p['text']}" for p in (q.source_context or []))
    try:
        data = ai_service.generate_json(
            ai_service.GROUNDING_SYSTEM_PROMPT,
            f"STUDENT STUDY MATERIAL:\n{ctx}\n\nQUESTION: {q.question}\nREFERENCE ANSWER: {q.correct_answer}\n"
            f"STUDENT ANSWER: {answer}\n\nJudge the student answer using only the material. Return JSON "
            f'{{"correct": bool, "feedback": str}}; feedback must be 1-2 sentences and cite [{q.citation}].')
        return {"correct": bool(data["correct"]), "feedback": str(data["feedback"])}
    except (ai_service.AIUnavailable, KeyError, TypeError):
        score = coverage(q.correct_answer, answer)
        ok = score >= 0.6
        return {"correct": ok, "feedback": ("Demo keyword check (not AI-graded): "
                + ("your answer contains the key terms from the source." if ok else
                   f"expected key idea: '{q.correct_answer}'.") + f" See {q.citation}.")}


def submit_quiz(db: Session, user_id: int, quiz_id: int, answers: Dict[str, str]) -> Optional[Dict]:
    attempt = db.query(QuizAttempt).filter(QuizAttempt.id == quiz_id, QuizAttempt.user_id == user_id).first()
    if attempt is None:
        return None
    if attempt.submitted:
        raise ValueError("This quiz has already been submitted")
    results, correct = [], 0
    for q in attempt.questions:
        given = (answers.get(str(q.id)) or "").strip()
        if q.qtype == "mcq":
            letter = given.upper()[:1]
            ok = letter == q.correct_answer
            fb = None if ok else ("No answer selected." if not given else f"The correct answer is {q.correct_answer}.")
            q.user_answer = letter or None
        else:
            ev = evaluate_short_answer(q, given)
            ok, fb = ev["correct"], ev["feedback"]
            q.user_answer = given or None
        q.is_correct, q.feedback = ok, fb
        correct += int(ok)
        results.append({"question_id": q.id, "type": q.qtype, "question": q.question, "options": q.options,
                        "your_answer": q.user_answer, "correct_answer": q.correct_answer, "is_correct": ok,
                        "explanation": q.explanation, "citation": q.citation, "feedback": fb,
                        "subtopic": q.subtopic, "topic": attempt.topic.name})
    attempt.correct, attempt.total = correct, len(attempt.questions)
    attempt.score_pct = round(100.0 * correct / attempt.total, 1) if attempt.total else 0.0
    attempt.submitted, attempt.submitted_at = True, datetime.now(timezone.utc)
    db.flush()
    return {"quiz_id": attempt.id, "topic_id": attempt.topic_id, "topic": attempt.topic.name,
            "correct": correct, "total": attempt.total, "score_pct": attempt.score_pct,
            "generated_by": attempt.generated_by, "results": results}


# ---------------- gap report ----------------
def _explain(name: str, status: str, total: int, correct: int, misses: Counter,
             weight: float, source: str) -> str:
    wrong = total - correct
    if total == 0:
        if status == "weak":
            return (f"{name} accounts for {weight:g}% of your past-paper questions and you haven't attempted it yet, "
                    "so it is treated as a weak area until you take a quiz.")
        return f"{name} has not been attempted yet. Take a quiz to see where you stand."
    focus = [s for s, _ in misses.most_common(2)]
    part = f", particularly those involving {' and '.join(focus)}" if focus else ""
    label = {"weak": "a weak area", "medium": "a medium-strength area", "strong": "a strong area"}[status]
    if wrong == 0:
        return f"{name} is currently {label}. You answered all {total} questions correctly."
    return f"{name} is currently {label}. You missed {wrong} out of {total} questions{part}."


def topic_stats(db: Session, user_id: int) -> List[Dict]:
    topics = db.query(Topic).filter(Topic.user_id == user_id).order_by(Topic.id).all()
    if not topics:
        return []
    qs = (db.query(QuizQuestion).join(QuizAttempt, QuizAttempt.id == QuizQuestion.attempt_id)
          .filter(QuizQuestion.user_id == user_id, QuizAttempt.submitted.is_(True)).all())
    by_topic: Dict[int, List[QuizQuestion]] = {}
    for q in qs:
        by_topic.setdefault(q.topic_id, []).append(q)
    n = len(topics)
    has_papers = any(t.paper_occurrences > 0 for t in topics)
    avg = 100.0 / n
    out = []
    for t in topics:
        rows = by_topic.get(t.id, [])
        total, correct = len(rows), sum(1 for r in rows if r.is_correct)
        misses = Counter(r.subtopic for r in rows if not r.is_correct and r.subtopic)
        if has_papers:
            weight, source = (t.weightage, "past_papers") if t.weightage > 0 else (1.0, "floor")
        else:
            weight, source = round(avg, 2), "default_equal"
        high = source == "past_papers" and weight >= avg
        if total:
            acc = correct / total
            status = "weak" if acc < WEAK_BELOW else "medium" if acc < STRONG_FROM else "strong"
            prio_acc = acc
        else:
            acc = None
            status = "weak" if high else "unattempted"
            prio_acc = 0.0 if high else NEUTRAL_ACCURACY
        out.append({"topic_id": t.id, "topic": t.name, "subject": t.subject, "status": status,
                    "accuracy": acc, "accuracy_pct": None if acc is None else round(acc * 100, 1),
                    "attempted": total, "correct": correct, "incorrect": total - correct,
                    "exam_weightage": round(weight, 2), "weightage_source": source, "is_high_weightage": high,
                    "priority": round((1 - prio_acc) * weight, 2),
                    "weak_subtopics": [s for s, _ in misses.most_common()],
                    "explanation": _explain(t.name, status, total, correct, misses, round(weight, 2), source)})
    order = {"weak": 0, "medium": 1, "unattempted": 2, "strong": 3}
    out.sort(key=lambda r: (order[r["status"]], -r["priority"], r["topic"]))
    return out
