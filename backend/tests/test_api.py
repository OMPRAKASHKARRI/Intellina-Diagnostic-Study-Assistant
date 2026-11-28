import pymupdf
import pytest

import ingestion
from tests.conftest import register, upload

pytestmark = pytest.mark.filterwarnings("ignore")


# ---------------- auth ----------------
def test_demo_user_login_and_me(client):
    r = client.post("/api/auth/login", json={"email": "student@demo.com", "password": "demo123"})
    assert r.status_code == 200
    token = r.json()["access_token"]
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200 and me.json()["email"] == "student@demo.com"


def test_login_rejects_bad_password_and_register_duplicates(client):
    assert client.post("/api/auth/login", json={"email": "student@demo.com", "password": "nope"}).status_code == 401
    register(client, "dup@example.com")
    r = client.post("/api/auth/register", json={"name": "x", "email": "dup@example.com", "password": "secret12"})
    assert r.status_code == 409


def test_password_is_hashed(client):
    from database import SessionLocal
    from models import User
    with SessionLocal() as db:
        u = db.query(User).filter_by(email="student@demo.com").one()
        assert u.hashed_password != "demo123" and u.hashed_password.startswith("$2")


@pytest.mark.parametrize("method,path", [("get", "/api/documents"), ("get", "/api/topics"),
    ("get", "/api/analytics/gap-report"), ("get", "/api/analytics/dashboard"), ("get", "/api/revision/current"),
    ("post", "/api/quizzes/generate"), ("post", "/api/tutor/chat"), ("get", "/api/quizzes/history")])
def test_protected_endpoints_require_token(client, method, path):
    assert getattr(client, method)(path).status_code == 401
    assert getattr(client, method)(path, headers={"Authorization": "Bearer garbage"}).status_code == 401


# ---------------- ingestion ----------------
def test_upload_validation(client, alice):
    assert upload(client, alice, "evil.exe", "x", "study_material").status_code == 415
    assert upload(client, alice, "fake.pdf", "not a pdf", "study_material").status_code == 415
    assert upload(client, alice, "empty.txt", "", "study_material").status_code == 400
    assert upload(client, alice, "a.txt", "hello world text", "bogus").status_code == 400


def test_filename_sanitised_and_path_safe(client, alice):
    r = upload(client, alice, "../../etc/pass wd!.txt", "Some study text about heat that is long enough to keep.", "study_material")
    assert r.status_code == 201
    name = r.json()["document"]["filename"]
    assert "/" not in name and ".." not in name and " " not in name
    client.delete(f"/api/documents/{r.json()['document']['id']}", headers=alice)


def test_pdf_extraction_pages_and_citations(client, alice):
    doc = pymupdf.open()
    for i, txt in enumerate(["Photosynthesis converts light energy into chemical energy in chloroplasts of plant cells.",
                             "Respiration releases stored energy from glucose inside mitochondria of living cells."]):
        page = doc.new_page(); page.insert_text((72, 72), txt)
    r = upload(client, alice, "Biology_Notes.pdf", doc.tobytes(), "study_material")
    assert r.status_code == 201 and r.json()["document"]["page_count"] == 2
    hits = client.post("/api/documents/search", headers=alice, json={"query": "mitochondria glucose respiration"}).json()["results"]
    assert hits and hits[0]["citation"] == "Biology_Notes.pdf, Page 2"
    client.delete(f"/api/documents/{r.json()['document']['id']}", headers=alice)


def test_chunking_size_overlap_metadata():
    text = ("Thermodynamics\n" + " ".join(f"Sentence number {i} explains heat flow in detail." for i in range(60)))
    chunks = ingestion.chunk_pages([(7, text)])
    assert len(chunks) > 3 and all(len(c["text"]) <= 620 for c in chunks)
    assert all(c["page_number"] == 7 and c["section_heading"] == "Thermodynamics" for c in chunks)
    assert chunks[0]["text"][-60:].split()[-3] in chunks[1]["text"]  # overlap


# ---------------- topics & papers ----------------
def test_topic_extraction_hierarchy(client, alice):
    topics = client.get("/api/topics", headers=alice).json()
    names = {t["name"] for t in topics}
    assert {"Thermodynamics", "Laws of Motion", "Electrostatics"} <= names
    thermo = next(t for t in topics if t["name"] == "Thermodynamics")
    assert [s["name"] for s in thermo["subtopics"]] == ["First Law of Thermodynamics", "Heat Engines", "Adiabatic Processes"]
    r = client.post("/api/topics/extract", headers=alice, json={})
    assert r.status_code == 200 and r.json()["topics_created"] == 0  # idempotent


def test_extract_without_syllabus_404(client):
    h = register(client, "nosyl@example.com")
    assert client.post("/api/topics/extract", headers=h, json={}).status_code == 404


def test_past_paper_analysis_counts(client, alice):
    r = client.post("/api/topics/analyze-papers", headers=alice)
    assert r.status_code == 200
    d = r.json()
    assert d["total_questions"] == 12 and d["mapped"] + d["unmapped"] == 12 and d["unmapped"] >= 1
    by = {t["name"]: t for t in d["topics"]}
    assert by["Thermodynamics"]["paper_occurrences"] >= by["Electrostatics"]["paper_occurrences"] > 0
    assert round(by["Thermodynamics"]["weightage"], 2) == round(100 * by["Thermodynamics"]["paper_occurrences"] / 12, 2)


# ---------------- RAG / isolation ----------------
def test_retrieval_only_study_material_and_user_scoped(client, alice, bob):
    r = client.post("/api/documents/search", headers=alice, json={"query": "Carnot engine efficiency reservoirs", "k": 5}).json()["results"]
    assert 1 <= len(r) <= 5 and all(c["doc_type"] == "study_material" for c in r)
    assert r[0]["citation"].startswith("Physics_Notes.txt, Page ")
    # Bob must not see Alice's notes, and Alice must not see Bob's
    rb = client.post("/api/documents/search", headers=bob, json={"query": "Carnot engine efficiency reservoirs"}).json()["results"]
    assert all("Physics" not in c["filename"] for c in rb)
    ra = client.post("/api/documents/search", headers=alice, json={"query": "mole amount of substance particles"}).json()["results"]
    assert all("Chemistry" not in c["filename"] for c in ra)


def test_cannot_delete_other_users_document(client, alice, bob):
    doc_id = client.get("/api/documents", headers=alice).json()[0]["id"]
    assert client.delete(f"/api/documents/{doc_id}", headers=bob).status_code == 404
    assert all(d["id"] != doc_id for d in client.get("/api/documents", headers=bob).json())


def test_tutor_grounded_and_refuses_uncovered(client, alice):
    topics = client.get("/api/topics", headers=alice).json()
    tid = next(t["id"] for t in topics if t["name"] == "Thermodynamics")
    r = client.post("/api/tutor/chat", headers=alice, json={"message": "What is an adiabatic process?", "topic_id": tid})
    assert r.status_code == 200
    d = r.json()
    assert d["grounded"] and d["citations"] and all(c.startswith("Physics_Notes.txt, Page") for c in d["citations"])
    assert d["generated_by"] == "demo-extractive" and "Demo mode" in d["content"]
    r2 = client.post("/api/tutor/chat", headers=alice, json={"message": "Who won the football world cup in 1998?", "topic_id": tid})
    d2 = r2.json()
    assert not d2["grounded"] and d2["citations"] == [] and "does not cover" in d2["content"]
    hist = client.get(f"/api/tutor/history?topic_id={tid}", headers=alice).json()
    assert len(hist) == 4


def test_tutor_with_no_documents_does_not_fabricate(client):
    h = register(client, "empty@example.com")
    d = client.post("/api/tutor/chat", headers=h, json={"message": "Explain entropy please"}).json()
    assert not d["grounded"] and "does not cover" in d["content"]


# ---------------- quiz / gap / revision / dashboard ----------------
def _topic(client, h, name):
    return next(t for t in client.get("/api/topics", headers=h).json() if t["name"] == name)


def test_quiz_generate_hides_answers_and_grades(client, alice):
    t = _topic(client, alice, "Thermodynamics")
    r = client.post("/api/quizzes/generate", headers=alice, json={"topic_id": t["id"], "num_mcq": 3, "num_short": 1})
    assert r.status_code == 200, r.text
    q = r.json()
    assert q["generated_by"] == "demo-extractive" and q["notice"]
    assert q["questions"]
    for item in q["questions"]:
        assert not ({"correct_answer", "explanation", "citation"} & set(item))
    # answer wrongly on purpose for every question
    answers = {str(i["id"]): ("Z" if i["type"] == "mcq" else "banana") for i in q["questions"]}
    s = client.post("/api/quizzes/submit", headers=alice, json={"quiz_id": q["quiz_id"], "answers": answers})
    assert s.status_code == 200
    res = s.json()
    assert res["correct"] == 0 and res["score_pct"] == 0
    for item in res["results"]:
        assert item["citation"].startswith("Physics_Notes.txt, Page") and item["explanation"] and item["correct_answer"]
    # resubmission blocked
    assert client.post("/api/quizzes/submit", headers=alice, json={"quiz_id": q["quiz_id"], "answers": {}}).status_code == 409


def test_quiz_correct_answers_score_100(client, alice):
    t = _topic(client, alice, "Laws of Motion")
    q = client.post("/api/quizzes/generate", headers=alice, json={"topic_id": t["id"], "num_mcq": 2, "num_short": 0}).json()
    from database import SessionLocal
    from models import QuizQuestion
    with SessionLocal() as db:
        ans = {str(x.id): x.correct_answer for x in db.query(QuizQuestion).filter_by(attempt_id=q["quiz_id"])}
    res = client.post("/api/quizzes/submit", headers=alice, json={"quiz_id": q["quiz_id"], "answers": ans}).json()
    assert res["score_pct"] == 100 and res["correct"] == res["total"]


def test_quiz_for_uncovered_topic_refused(client, bob):
    # Bob has notes but no syllabus topics; create one the notes do not cover
    upload(client, bob, "Chem_Syllabus.txt", "Subject: Chemistry\nChapter 1: Astronomy\n  - Black holes\n", "syllabus")
    t = _topic(client, bob, "Astronomy")
    r = client.post("/api/quizzes/generate", headers=bob, json={"topic_id": t["id"]})
    assert r.status_code == 422 and "does not cover" in r.json()["detail"]


def test_quiz_other_users_topic_404(client, alice, bob):
    t = _topic(client, alice, "Thermodynamics")
    assert client.post("/api/quizzes/generate", headers=bob, json={"topic_id": t["id"]}).status_code == 404


def test_gap_report_classification(client, alice):
    rep = client.get("/api/analytics/gap-report", headers=alice).json()
    assert rep["has_past_paper_data"]
    by = {t["topic"]: t for t in rep["topics"]}
    thermo = by["Thermodynamics"]
    assert thermo["attempted"] >= 3 and thermo["status"] == "weak" and thermo["accuracy_pct"] < 50
    assert "weak area" in thermo["explanation"] and "missed" in thermo["explanation"]
    assert by["Laws of Motion"]["accuracy_pct"] == 100 and by["Laws of Motion"]["status"] == "strong"
    assert thermo["priority"] == round((1 - thermo["accuracy"]) * thermo["exam_weightage"], 2)
    statuses = [t["status"] for t in rep["topics"]]
    assert statuses == sorted(statuses, key=["weak", "medium", "unattempted", "strong"].index)
    # Electrostatics: unattempted; high-weightage rule decides weak vs unattempted
    e = by["Electrostatics"]
    assert e["attempted"] == 0 and e["status"] == ("weak" if e["is_high_weightage"] else "unattempted")


def test_revision_plan_respects_daily_hours_and_regenerates(client, alice):
    r = client.post("/api/revision/generate", headers=alice, json={"days": 5, "hours_per_day": 2})
    assert r.status_code == 201
    plan = r.json()
    assert len(plan["schedule"]) <= 5 and all(d["minutes"] <= 120 for d in plan["schedule"])
    assert any(t["type"] == "quiz" for d in plan["schedule"] for t in d["tasks"])
    first_topic = plan["schedule"][0]["tasks"][0]["title"]
    assert "Thermodynamics" in first_topic  # weakest high-priority topic first
    assert client.get("/api/revision/current", headers=alice).json()["id"] == plan["id"]
    # new quiz changes accuracy -> plan auto-regenerates
    t = _topic(client, alice, "Electrostatics")
    q = client.post("/api/quizzes/generate", headers=alice, json={"topic_id": t["id"], "num_mcq": 2, "num_short": 0}).json()
    s = client.post("/api/quizzes/submit", headers=alice, json={"quiz_id": q["quiz_id"], "answers": {}}).json()
    assert s["revision_plan_regenerated"] is True
    new = client.get("/api/revision/current", headers=alice).json()
    assert new["id"] != plan["id"] and "Auto-regenerated" in new["reason"]
    assert all(d["minutes"] <= 120 for d in new["schedule"])


def test_revision_small_budgets_and_validation(client, alice):
    r = client.post("/api/revision/generate", headers=alice, json={"days": 1, "hours_per_day": 0.5})
    assert r.status_code == 201 and all(d["minutes"] <= 30 for d in r.json()["schedule"])
    assert client.post("/api/revision/generate", headers=alice, json={"days": 0, "hours_per_day": 2}).status_code == 422
    assert client.post("/api/revision/generate", headers=alice, json={"days": 3, "hours_per_day": 99}).status_code == 422


def test_revision_task_toggle_and_isolation(client, alice, bob):
    plan = client.post("/api/revision/generate", headers=alice, json={"days": 3, "hours_per_day": 2}).json()
    tid = plan["schedule"][0]["tasks"][0]["id"]
    assert client.patch(f"/api/revision/tasks/{tid}", headers=bob, json={"completed": True}).status_code == 404
    done = client.patch(f"/api/revision/tasks/{tid}", headers=alice, json={"completed": True}).json()
    assert done["completed_minutes"] > 0 and done["progress_pct"] > 0


def test_dashboard_reflects_real_data(client, alice):
    d = client.get("/api/analytics/dashboard", headers=alice).json()
    hist = client.get("/api/quizzes/history", headers=alice).json()
    assert d["quizzes_attempted"] == len(hist) >= 3
    assert d["documents"] == len(client.get("/api/documents", headers=alice).json())
    assert d["topics"] == 3 and len(d["score_trend"]) == d["quizzes_attempted"]
    assert d["revision"]["progress_pct"] > 0
    assert sum(d["status_counts"].values()) == 3
    fresh = register(client, "fresh@example.com")
    f = client.get("/api/analytics/dashboard", headers=fresh).json()
    assert f["quizzes_attempted"] == 0 and f["overall_accuracy"] is None and f["documents"] == 0


def test_delete_past_paper_resets_weightage(client, alice):
    papers = client.get("/api/documents?doc_type=past_paper", headers=alice).json()
    assert client.delete(f"/api/documents/{papers[0]['id']}", headers=alice).status_code == 200
    assert all(t["weightage"] == 0 for t in client.get("/api/topics", headers=alice).json())
    rep = client.get("/api/analytics/gap-report", headers=alice).json()
    assert not rep["has_past_paper_data"]


def test_profile_update(client):
    h = register(client, "prof@example.com")
    assert client.patch("/api/auth/me", headers=h, json={"name": "New Name"}).json()["name"] == "New Name"
    bad = client.patch("/api/auth/me", headers=h, json={"new_password": "newsecret1", "current_password": "wrong"})
    assert bad.status_code == 400
    ok = client.patch("/api/auth/me", headers=h, json={"new_password": "newsecret1", "current_password": "secret12"})
    assert ok.status_code == 200
    assert client.post("/api/auth/login", json={"email": "prof@example.com", "password": "newsecret1"}).status_code == 200


def test_deleting_syllabus_removes_topics_and_clears_stale_plan(client):
    from seed_demo import NOTES, SYLLABUS
    h = register(client, "cascade@example.com")
    upload(client, h, "Syl.txt", SYLLABUS, "syllabus"); upload(client, h, "Notes.txt", NOTES, "study_material")
    assert client.post("/api/revision/generate", headers=h, json={"days": 2, "hours_per_day": 1}).status_code == 201
    sid = next(d["id"] for d in client.get("/api/documents", headers=h).json() if d["doc_type"] == "syllabus")
    assert client.delete(f"/api/documents/{sid}", headers=h).status_code == 200
    assert client.get("/api/topics", headers=h).json() == []
    assert client.get("/api/revision/current", headers=h).status_code == 404
