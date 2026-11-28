"""Groq code path with ai_service mocked: validates grounding guards without network access."""
import pytest

import ai_service
import rag_engine
from tests.conftest import register, upload
from seed_demo import NOTES, SYLLABUS

pytestmark = pytest.mark.filterwarnings("ignore")


@pytest.fixture()
def carol(client):
    import uuid
    h = register(client, f"carol-{uuid.uuid4().hex[:6]}@example.com")
    upload(client, h, "Physics_Syllabus.txt", SYLLABUS, "syllabus")
    upload(client, h, "Physics_Notes.txt", NOTES, "study_material")
    return h


def _topic(client, h, name="Thermodynamics"):
    return next(t for t in client.get("/api/topics", headers=h).json() if t["name"] == name)


def test_ai_quiz_drops_invented_citations_and_bad_items(client, carol, monkeypatch):
    monkeypatch.setattr(ai_service, "is_available", lambda: True)
    good = {"type": "mcq", "question": "What does the efficiency of a heat engine compare?", "citation": "Physics_Notes.txt, Page 2",
            "options": {"A": "Work output to heat absorbed", "B": "Mass to volume", "C": "Heat to mass", "D": "Work to time"},
            "correct_answer": "A", "explanation": "Efficiency is work output divided by heat absorbed.", "subtopic": "Heat Engines"}
    fake_cite = dict(good, question="Invented citation?", citation="Made_Up_Book.pdf, Page 99")
    bad_options = dict(good, question="Broken options?", options={"A": "x", "B": "y"})
    bad_answer = dict(good, question="Bad answer letter?", correct_answer="E")
    monkeypatch.setattr(ai_service, "generate_json", lambda *a, **k: {"questions": [good, fake_cite, bad_options, bad_answer]})
    r = client.post("/api/quizzes/generate", headers=carol, json={"topic_id": _topic(client, carol)["id"], "num_mcq": 4, "num_short": 0})
    assert r.status_code == 200, r.text
    q = r.json()
    assert q["generated_by"] == "groq" and len(q["questions"]) == 1
    assert q["questions"][0]["subtopic"] == "Heat Engines" and "correct_answer" not in q["questions"][0]


def test_ai_invalid_json_falls_back_and_is_labelled(client, carol, monkeypatch):
    monkeypatch.setattr(ai_service, "is_available", lambda: True)
    def boom(*a, **k): raise ai_service.AIUnavailable("Groq returned invalid JSON")
    monkeypatch.setattr(ai_service, "generate_json", boom)
    q = client.post("/api/quizzes/generate", headers=carol, json={"topic_id": _topic(client, carol)["id"], "num_mcq": 2, "num_short": 0}).json()
    assert q["generated_by"] == "demo-extractive" and "invalid JSON" in q["notice"]


def test_ai_short_answer_grading_uses_stored_context(client, carol, monkeypatch):
    t = _topic(client, carol)
    q = client.post("/api/quizzes/generate", headers=carol, json={"topic_id": t["id"], "num_mcq": 0, "num_short": 1}).json()
    seen = {}
    monkeypatch.setattr(ai_service, "generate_json", lambda system, prompt, **k: seen.update(system=system, prompt=prompt) or {"correct": True, "feedback": "Matches the notes."})
    sid = str(q["questions"][0]["id"])
    r = client.post("/api/quizzes/submit", headers=carol, json={"quiz_id": q["quiz_id"], "answers": {sid: "anything"}}).json()
    assert r["results"][0]["is_correct"] and "STUDENT STUDY MATERIAL" in seen["prompt"]
    assert "Use ONLY the provided student study material" in seen["system"]


def test_tutor_stage_b_receives_only_retrieved_context_and_strips_fake_citations(client, carol, monkeypatch):
    captured = {}
    def fake_text(system, prompt, temperature=0.2):
        captured.update(system=system, prompt=prompt)
        return "Heat engines convert heat to work [Physics_Notes.txt, Page 2]. Also see [Imaginary.pdf, Page 7]."
    monkeypatch.setattr(ai_service, "is_available", lambda: True)
    monkeypatch.setattr(ai_service, "generate_text", fake_text)
    r = client.post("/api/tutor/chat", headers=carol, json={"message": "How does a heat engine work?"}).json()
    assert r["generated_by"] == "groq" and "[Physics_Notes.txt, Page 2]" in r["content"]
    assert "Imaginary.pdf" not in r["content"] and "citation removed" in r["content"]
    assert "Gauss" not in captured["prompt"] or "[Source" in captured["prompt"]
    assert "Never use external knowledge" in captured["system"]


def test_stage_b_without_chunks_never_calls_the_model(monkeypatch):
    def forbidden(*a, **k): raise AssertionError("model must not be called without context")
    monkeypatch.setattr(ai_service, "generate_text", forbidden)
    out = rag_engine.generate_grounded_answer("anything", [])
    assert not out["grounded"] and "does not cover" in out["answer"]


def test_syllabus_ai_invalid_json_uses_fallback(client, monkeypatch):
    monkeypatch.setattr(ai_service, "is_available", lambda: True)
    monkeypatch.setattr(ai_service, "generate_json", lambda *a, **k: {"subject": "X", "topics": "not-a-list"})
    import uuid
    h = register(client, f"dave-{uuid.uuid4().hex[:6]}@example.com")
    r = upload(client, h, "S.txt", SYLLABUS, "syllabus").json()
    assert r["extraction_method"] == "fallback-parser" and r["topics_created"] == 3
