"""Upload validation, text extraction, chunking, syllabus mapping and past-paper analysis."""
import os
import re
import uuid
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from pydantic import BaseModel, Field, ValidationError, field_validator
from sqlalchemy.orm import Session

import ai_service
import config
from models import Document, PaperQuestion, Subtopic, Topic
from textutil import coverage

ALLOWED_EXT = {".pdf", ".txt"}
DOC_TYPES = {"syllabus", "study_material", "past_paper"}
VIRTUAL_PAGE_CHARS = 3000


class IngestionError(Exception):
    def __init__(self, message: str, status: int = 422):
        super().__init__(message)
        self.status = status


# ---------- upload handling ----------
def sanitize_filename(name: str) -> str:
    name = os.path.basename((name or "").replace("\\", "/"))
    stem, ext = os.path.splitext(name)
    stem = re.sub(r"[^A-Za-z0-9._-]+", "_", stem).strip("._-") or "file"
    return stem[:80] + ext.lower()


def validate_upload(filename: str, content: bytes, doc_type: str) -> str:
    if doc_type not in DOC_TYPES:
        raise IngestionError(f"doc_type must be one of: {', '.join(sorted(DOC_TYPES))}", 400)
    safe = sanitize_filename(filename)
    ext = os.path.splitext(safe)[1]
    if ext not in ALLOWED_EXT:
        raise IngestionError("Only PDF and TXT files are supported", 415)
    if not content:
        raise IngestionError("The uploaded file is empty", 400)
    if len(content) > config.MAX_UPLOAD_MB * 1024 * 1024:
        raise IngestionError(f"File exceeds the {config.MAX_UPLOAD_MB} MB limit", 413)
    if ext == ".pdf" and not content.startswith(b"%PDF"):
        raise IngestionError("File is not a valid PDF", 415)
    if ext == ".txt" and b"\x00" in content[:4096]:
        raise IngestionError("File is not a plain-text file", 415)
    return safe


def store_file(user_id: int, safe_name: str, content: bytes) -> Path:
    folder = (config.UPLOAD_DIR / str(user_id)).resolve()
    folder.mkdir(parents=True, exist_ok=True)
    path = (folder / f"{uuid.uuid4().hex[:12]}_{safe_name}").resolve()
    if folder not in path.parents:
        raise IngestionError("Unsafe upload path", 400)
    path.write_bytes(content)
    return path


# ---------- extraction ----------
def extract_pages(path: Path) -> List[Tuple[int, str]]:
    ext = path.suffix.lower()
    pages: List[Tuple[int, str]] = []
    if ext == ".pdf":
        import pymupdf
        try:
            with pymupdf.open(str(path)) as pdf:
                for i, page in enumerate(pdf, start=1):
                    pages.append((i, page.get_text("text") or ""))
        except Exception as exc:
            raise IngestionError(f"Could not read PDF: {exc}")
    else:
        text = path.read_bytes().decode("utf-8", errors="replace")
        if "\f" in text:
            parts = text.split("\f")
        else:  # virtual pages on paragraph boundaries
            parts, cur = [], ""
            for para in re.split(r"\n\s*\n", text):
                if cur and len(cur) + len(para) > VIRTUAL_PAGE_CHARS:
                    parts.append(cur)
                    cur = ""
                cur += para + "\n\n"
            parts.append(cur)
        pages = [(i, p) for i, p in enumerate(parts, start=1)]
    pages = [(n, t.strip()) for n, t in pages if t.strip()]
    if not pages:
        raise IngestionError("No extractable text found (scanned PDFs need OCR, which is not supported)")
    return pages


# ---------- chunking ----------
def is_heading(line: str) -> bool:
    s = line.strip()
    if not (3 <= len(s) <= 80) or s.endswith((".", ",", ";")) or len(s.split()) > 10:
        return False
    if re.match(r"^(chapter|unit|module|section|topic)\b", s, re.I) or re.match(r"^\d+(\.\d+)*[.)]?\s+[A-Z]", s):
        return True
    letters = [c for c in s if c.isalpha()]
    if letters and s.isupper():
        return True
    words = s.split()
    return len(words) <= 6 and all(w[0].isupper() or w.lower() in {"of", "and", "the", "in", "to", "a"} for w in words if w[0].isalpha())


def chunk_pages(pages: List[Tuple[int, str]], size: int = config.CHUNK_SIZE,
                overlap: int = config.CHUNK_OVERLAP) -> List[Dict]:
    chunks, carried = [], ""
    for page_no, raw in pages:
        text, heads, off = "", [], 0
        for line in raw.splitlines():
            line = line.strip()
            if not line:
                text += "\n"; off += 1
                continue
            if is_heading(line):
                heads.append((off, line))
                line = line.rstrip(":") + "."
            text += line + "\n"; off += len(line) + 1
        n, start = len(text), 0
        while start < n:
            end = min(start + size, n)
            if end < n:
                ws = text.rfind(" ", start + size - 80, end)
                end = ws if ws > start else end
            piece = re.sub(r"\s+", " ", text[start:end]).strip()
            heading = carried
            for o, h in heads:
                if o <= start + 1:
                    heading = h
            if len(piece) >= 30 or (not chunks and piece):
                chunks.append({"text": piece, "page_number": page_no, "section_heading": heading})
            if end >= n:
                break
            start = max(end - overlap, start + 1)
        if heads:
            carried = heads[-1][1]
    return chunks


# ---------- syllabus mapping ----------
class _TopicModel(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    subtopics: List[str] = Field(default_factory=list)

    @field_validator("name")
    @classmethod
    def _n(cls, v): return v.strip()

    @field_validator("subtopics")
    @classmethod
    def _s(cls, v):
        seen, out = set(), []
        for s in v:
            s = str(s).strip()
            if s and s.lower() not in seen:
                seen.add(s.lower()); out.append(s[:200])
        return out[:40]


class _SyllabusModel(BaseModel):
    subject: str = Field(default="", max_length=200)
    topics: List[_TopicModel] = Field(min_length=1, max_length=80)


_TOPIC_RES = [
    re.compile(r"^\s*(?:chapter|unit|module|topic|section)\s*(?:(?:\d+|[IVXivx]+)\b)?\s*[:.\-–—]?\s*(?P<t>\S.*)$", re.I),
    re.compile(r"^\s*(?:\d{1,2}|[IVX]{1,4})\s*[.)\-–]\s+(?P<t>[A-Za-z].*)$"),
]
_SUB_RES = [
    re.compile(r"^\s*\d+\.\d+(?:\.\d+)*[.)]?\s+(?P<t>\S.*)$"),
    re.compile(r"^\s*[-•*–▪◦]\s+(?P<t>\S.*)$"),
    re.compile(r"^\s*\(?[a-z]\)\s+(?P<t>\S.*)$"),
]


def parse_syllabus_fallback(text: str, filename: str = "") -> dict:
    subject, topics, current = "", [], None
    for raw in text.splitlines():
        line = raw.rstrip()
        s = line.strip()
        if not s:
            continue
        m = re.match(r"^\s*subject\s*[:\-–]\s*(?P<t>.+)$", s, re.I)
        if m:
            subject = m.group("t").strip(); continue
        sub = next((r.match(line) for r in _SUB_RES if r.match(line)), None)
        if sub and current is not None:
            current["subtopics"].append(sub.group("t").strip(" .;")); continue
        top = next((r.match(line) for r in _TOPIC_RES if r.match(line)), None)
        if top:
            name = top.group("t").strip(" .:;")
            subs = []
            pm = re.match(r"^(?P<n>[^(]+)\((?P<s>[^)]+)\)\s*$", name)  # "Topic (a, b, c)"
            if pm:
                name, subs = pm.group("n").strip(), [x.strip() for x in re.split(r"[;,]", pm.group("s")) if x.strip()]
            current = {"name": name, "subtopics": subs}
            topics.append(current); continue
        if current is None and not subject and len(s) < 80:
            subject = s.replace("Syllabus", "").strip(" -:") or s
        elif current is not None and re.match(r"^\s{2,}|\t", line) and len(s) < 120:
            current["subtopics"].append(s.strip(" .;"))
    if not subject:
        subject = Path(filename).stem.replace("_", " ") if filename else "Subject"
    return {"subject": subject, "topics": topics}


def extract_syllabus(text: str, filename: str) -> Tuple[dict, str]:
    """Return (validated syllabus dict, method). Method: 'groq' or 'fallback-parser'."""
    if ai_service.is_available():
        try:
            data = ai_service.generate_json(
                "You extract syllabus structure. Respond with JSON only.",
                'Extract the hierarchical syllabus from the text below. Return JSON exactly shaped as '
                '{"subject": str, "topics": [{"name": str, "subtopics": [str]}]}. Use only headings '
                f"present in the text; do not invent topics.\n\nSYLLABUS TEXT:\n{text[:14000]}")
            return _SyllabusModel.model_validate(data).model_dump(), "groq"
        except (ai_service.AIUnavailable, ValidationError):
            pass
    parsed = parse_syllabus_fallback(text, filename)
    try:
        return _SyllabusModel.model_validate(parsed).model_dump(), "fallback-parser"
    except ValidationError:
        raise IngestionError("No chapters or topics could be detected in this syllabus. "
                             "Use headings like 'Chapter 1: Thermodynamics' with bulleted subtopics.")


def save_topics(db: Session, user_id: int, document_id: int, syllabus: dict, method: str) -> int:
    existing = {t.name.lower(): t for t in db.query(Topic).filter(Topic.user_id == user_id)}
    created = 0
    for t in syllabus["topics"]:
        row = existing.get(t["name"].lower())
        if row is None:
            row = Topic(user_id=user_id, document_id=document_id, subject=syllabus["subject"],
                        name=t["name"], extraction_method=method)
            db.add(row); db.flush(); created += 1
            existing[t["name"].lower()] = row
        have = {s.name.lower() for s in row.subtopics}
        for s in t["subtopics"]:
            if s.lower() not in have:
                db.add(Subtopic(topic_id=row.id, name=s)); have.add(s.lower())
    db.flush()
    return created


# ---------- past papers ----------
def split_questions(text: str) -> List[str]:
    pat = re.compile(r"(?m)^[ \t]*(?:Q(?:uestion)?\.?\s*)?(\d{1,3})[ \t]*[.)\]:][ \t]+")
    ms = list(pat.finditer(text))
    qs = []
    if len(ms) >= 2:
        for i, m in enumerate(ms):
            end = ms[i + 1].start() if i + 1 < len(ms) else len(text)
            qs.append(text[m.end():end])
    else:
        qs = [p for p in re.split(r"\n\s*\n", text) if "?" in p]
    out = []
    for q in qs:
        q = re.sub(r"\[?\(?\d+\s*marks?\)?\]?", "", re.sub(r"\s+", " ", q), flags=re.I).strip()
        if len(q) >= 15:
            out.append(q)
    return out


def match_topic(question: str, topics: List[Topic]) -> Tuple[Optional[Topic], float, bool]:
    q = question.lower()
    best, best_score = None, 0.0
    for t in topics:
        score = 1.0 if t.name.lower() in q else coverage(t.name, question)
        for s in t.subtopics:
            sc = 0.95 if s.name.lower() in q else 0.9 * coverage(s.name, question)
            score = max(score, sc)
        if score > best_score:
            best, best_score = t, score
    if best_score >= 0.6:
        return best, round(best_score, 2), False
    if best_score >= 0.3:
        return best, round(best_score, 2), True  # similarity match, flagged uncertain
    return None, round(best_score, 2), False


def analyze_papers(db: Session, user_id: int) -> dict:
    topics = db.query(Topic).filter(Topic.user_id == user_id).all()
    papers = db.query(Document).filter(Document.user_id == user_id, Document.doc_type == "past_paper").all()
    if not topics:
        raise IngestionError("Upload a syllabus and extract topics before analysing past papers", 409)
    if not papers:
        raise IngestionError("Upload at least one past paper first", 409)
    db.query(PaperQuestion).filter(PaperQuestion.user_id == user_id).delete()
    for t in topics:
        t.paper_occurrences = t.uncertain_occurrences = 0; t.weightage = 0.0
    total = mapped = uncertain = 0
    for p in papers:
        try:
            text = "\n".join(t for _, t in extract_pages(Path(p.stored_path)))
        except IngestionError:
            continue
        for q in split_questions(text):
            topic, score, unc = match_topic(q, topics)
            db.add(PaperQuestion(user_id=user_id, document_id=p.id, topic_id=topic.id if topic else None,
                                 text=q[:1500], match_score=score, uncertain=unc))
            total += 1
            if topic:
                mapped += 1; topic.paper_occurrences += 1
                if unc:
                    uncertain += 1; topic.uncertain_occurrences += 1
    for t in topics:
        t.weightage = round(100.0 * t.paper_occurrences / total, 2) if total else 0.0
    db.flush()
    return {"papers": len(papers), "total_questions": total, "mapped": mapped,
            "uncertain": uncertain, "unmapped": total - mapped}


# ---------- full pipeline (shared by the upload route and seed script) ----------
def ingest_file(db: Session, user_id: int, filename: str, content: bytes, doc_type: str) -> dict:
    import rag_engine
    safe = validate_upload(filename, content, doc_type)
    path = store_file(user_id, safe, content)
    doc = None
    try:
        pages = extract_pages(path)
        chunks = chunk_pages(pages)
        doc = Document(user_id=user_id, filename=safe, stored_path=str(path), doc_type=doc_type,
                       size_bytes=len(content), page_count=len(pages), chunk_count=len(chunks))
        db.add(doc); db.flush()
        rag_engine.index_chunks(user_id, doc.id, safe, doc_type, chunks)
        extra: dict = {}
        if doc_type == "syllabus":
            syllabus, method = extract_syllabus("\n".join(t for _, t in pages), safe)
            extra = {"topics_created": save_topics(db, user_id, doc.id, syllabus, method),
                     "extraction_method": method, "subject": syllabus["subject"]}
        elif doc_type == "past_paper" and db.query(Topic).filter(Topic.user_id == user_id).count():
            db.flush()
            extra = {"paper_analysis": analyze_papers(db, user_id)}
        db.commit()
        db.refresh(doc)
        return {"document": doc, **extra}
    except Exception:
        db.rollback()
        if doc is not None and doc.id:
            try:
                rag_engine.delete_document_chunks(user_id, doc.id)
            except Exception:
                pass
        path.unlink(missing_ok=True)
        raise
