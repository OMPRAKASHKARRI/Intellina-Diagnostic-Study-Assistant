import os
import sys
import tempfile
from pathlib import Path

tmp = tempfile.mkdtemp(prefix="intellina-test-")
os.environ.update({"DATABASE_URL": f"sqlite:///{tmp}/test.db", "CHROMA_DB_PATH": f"{tmp}/chroma",
                   "UPLOAD_DIR": f"{tmp}/uploads", "GROQ_API_KEY": "", "SECRET_KEY": "test-secret",
                   "SEED_DEMO_USER": "true"})
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest
from fastapi.testclient import TestClient

from main import app
from seed_demo import NOTES, PAPER, SYLLABUS


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c


def register(client, email, name="Tester"):
    r = client.post("/api/auth/register", json={"name": name, "email": email, "password": "secret12"})
    assert r.status_code == 201, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def upload(client, headers, name, text, doc_type):
    return client.post("/api/documents/upload", headers=headers, data={"doc_type": doc_type},
                       files={"file": (name, text.encode() if isinstance(text, str) else text, "application/octet-stream")})


@pytest.fixture(scope="session")
def alice(client):
    h = register(client, "alice@example.com", "Alice")
    assert upload(client, h, "Physics_Syllabus.txt", SYLLABUS, "syllabus").status_code == 201
    assert upload(client, h, "Physics_Notes.txt", NOTES, "study_material").status_code == 201
    assert upload(client, h, "Paper_2023.txt", PAPER, "past_paper").status_code == 201
    return h


@pytest.fixture(scope="session")
def bob(client):
    h = register(client, "bob@example.com", "Bob")
    assert upload(client, h, "Bob_Chemistry_Notes.txt",
                  "Chemistry\n\nThe mole is the SI unit for the amount of substance and equals six point zero two times ten to the power twenty three particles.", "study_material").status_code == 201
    return h
