"""Two-stage RAG.

STAGE A  retrieve()                  - vector search, scoped to one user, returns passages + metadata.
STAGE B  generate_grounded_answer()  - sees ONLY the passages handed to it (no user id, no DB, no search).
The two functions share no state; callers must run A and pass its output to B.
"""
import hashlib
import logging
import math
import re
import zlib
from typing import Dict, List, Optional, Sequence

import chromadb

import ai_service
import config
from textutil import split_sentences, token_set, tokens

log = logging.getLogger("intellina.rag")


class RetrievalError(Exception):
    pass


# ---------------- embeddings ----------------
class HashEmbedder:
    """Deterministic, offline bag-of-words(+bigram) hashing embedder (no model download)."""
    name, dim, min_similarity = "hash", 1024, 0.12

    def embed(self, texts: Sequence[str]) -> List[List[float]]:
        out = []
        for t in texts:
            toks = tokens(t)
            feats = toks + [f"{a}_{b}" for a, b in zip(toks, toks[1:])]
            vec = [0.0] * self.dim
            counts: Dict[str, int] = {}
            for f in feats:
                counts[f] = counts.get(f, 0) + 1
            for f, c in counts.items():
                h = zlib.crc32(f.encode())
                vec[h % self.dim] += (1 + math.log(c)) * (1.0 if "_" not in f else 0.7)
            norm = math.sqrt(sum(v * v for v in vec)) or 1.0
            out.append([v / norm for v in vec])
        return out


class STEmbedder:
    name, min_similarity = "sentence-transformers", 0.30

    def __init__(self):
        from sentence_transformers import SentenceTransformer
        self.model = SentenceTransformer("all-MiniLM-L6-v2")

    def embed(self, texts):
        return self.model.encode(list(texts), normalize_embeddings=True).tolist()


_embedder = None


def get_embedder():
    global _embedder
    if _embedder is None:
        if config.EMBEDDING_BACKEND == "sentence-transformers":
            try:
                _embedder = STEmbedder()
            except Exception as exc:
                log.warning("sentence-transformers unavailable (%s); using hash embedder", exc)
        _embedder = _embedder or HashEmbedder()
    return _embedder


# ---------------- chroma ----------------
_client = None


def get_collection():
    global _client
    try:
        if _client is None:
            _client = chromadb.PersistentClient(path=str(config.CHROMA_DB_PATH))
        return _client.get_or_create_collection(
            f"chunks_{get_embedder().name}", metadata={"hnsw:space": "cosine"})
    except Exception as exc:
        raise RetrievalError(f"Vector store unavailable: {exc}") from exc


def index_chunks(user_id: int, document_id: int, filename: str, doc_type: str, chunks: List[Dict]) -> int:
    if not chunks:
        return 0
    col = get_collection()
    try:
        ids, docs, metas = [], [], []
        for i, c in enumerate(chunks):
            ids.append(f"u{user_id}-d{document_id}-c{i}")
            docs.append(c["text"])
            metas.append({"filename": filename, "doc_type": doc_type, "page_number": int(c["page_number"]),
                          "section_heading": c.get("section_heading") or "", "user_id": int(user_id),
                          "document_id": int(document_id)})
        col.upsert(ids=ids, documents=docs, metadatas=metas, embeddings=get_embedder().embed(docs))
        return len(ids)
    except Exception as exc:
        raise RetrievalError(f"Indexing failed: {exc}") from exc


def delete_document_chunks(user_id: int, document_id: int) -> None:
    try:
        get_collection().delete(where={"$and": [{"user_id": int(user_id)}, {"document_id": int(document_id)}]})
    except RetrievalError:
        raise
    except Exception as exc:
        raise RetrievalError(f"Could not remove vectors: {exc}") from exc


def citation_of(meta: Dict) -> str:
    return f"{meta['filename']}, Page {meta['page_number']}"


# ---------------- STAGE A: retrieval ----------------
def retrieve(user_id: int, query: str, k: int = 4, doc_types: Sequence[str] = ("study_material",),
             prefer_terms: Optional[str] = None, min_similarity: Optional[float] = None) -> List[Dict]:
    """Top-k (3-5 by default policy) passages for `user_id`, filtered by doc type. Always user-scoped."""
    k = max(1, min(int(k), 5))
    emb = get_embedder()
    threshold = emb.min_similarity if min_similarity is None else min_similarity
    clauses = [{"user_id": int(user_id)}]
    clauses.append({"doc_type": doc_types[0]} if len(doc_types) == 1 else {"doc_type": {"$in": list(doc_types)}})
    col = get_collection()
    try:
        if col.count() == 0:
            return []
        res = col.query(query_embeddings=emb.embed([query]), n_results=min(k * 3, max(col.count(), 1)),
                        where={"$and": clauses}, include=["documents", "metadatas", "distances"])
    except Exception as exc:
        raise RetrievalError(f"Retrieval failed: {exc}") from exc
    out = []
    pref = token_set(prefer_terms) if prefer_terms else set()
    for doc, meta, dist in zip(res["documents"][0], res["metadatas"][0], res["distances"][0]):
        sim = 1.0 - float(dist)
        if sim < threshold or int(meta["user_id"]) != int(user_id):  # defence in depth
            continue
        bonus = 0.08 if pref and pref & (token_set(doc) | token_set(meta.get("section_heading", ""))) else 0.0
        out.append({"text": doc, "filename": meta["filename"], "doc_type": meta["doc_type"],
                    "page_number": meta["page_number"], "section_heading": meta.get("section_heading", ""),
                    "document_id": meta["document_id"], "similarity": round(sim, 4),
                    "citation": citation_of(meta), "_rank": sim + bonus})
    out.sort(key=lambda c: c["_rank"], reverse=True)
    for c in out:
        c.pop("_rank")
    return out[:k]


# ---------------- STAGE B: generation ----------------
NOT_COVERED = ("The uploaded material does not cover this topic. Upload study material that explains it "
               "and I can answer from your own notes.")


def format_context(chunks: List[Dict]) -> str:
    return "\n\n".join(f"[Source {i}: {c['citation']}]\n{c['text']}" for i, c in enumerate(chunks, 1))


def _sanitize_citations(answer: str, chunks: List[Dict]) -> str:
    allowed = {c["citation"].lower() for c in chunks}

    def fix(m):
        inner = m.group(1)
        if re.search(r"page\s*\d+", inner, re.I) and inner.strip().lower() not in allowed:
            return "[citation removed: not in retrieved sources]"
        return m.group(0)
    return re.sub(r"\[([^\]\n]{3,150})\]", fix, answer)


def generate_grounded_answer(question: str, chunks: List[Dict], history: Optional[List[Dict]] = None) -> Dict:
    """STAGE B. Operates only on `chunks`. Returns {answer, citations, grounded, generated_by}."""
    if not chunks:
        return {"answer": NOT_COVERED, "citations": [], "grounded": False, "generated_by": "none"}
    citations = sorted({c["citation"] for c in chunks})
    hist = "\n".join(f"{h['role']}: {h['content'][:400]}" for h in (history or [])[-6:])
    prompt = (f"STUDENT STUDY MATERIAL (the only allowed knowledge):\n{format_context(chunks)}\n\n"
              + (f"CONVERSATION SO FAR (for reference resolution only):\n{hist}\n\n" if hist else "")
              + f"QUESTION: {question}\n\nAnswer concisely. Cite as [filename, Page N] after each fact. "
                "If the material does not answer the question, say the uploaded material does not cover it.")
    try:
        text = ai_service.generate_text(ai_service.GROUNDING_SYSTEM_PROMPT, prompt)
        return {"answer": _sanitize_citations(text, chunks), "citations": citations,
                "grounded": True, "generated_by": "groq"}
    except ai_service.AIUnavailable as exc:
        return _extractive_answer(question, chunks, citations, str(exc))


def _extractive_answer(question: str, chunks: List[Dict], citations: List[str], reason: str) -> Dict:
    q = token_set(question)
    scored = []
    for c in chunks:
        for s in split_sentences(c["text"]):
            ov = len(q & token_set(s))
            if ov:
                scored.append((ov, s, c["citation"]))
    scored.sort(key=lambda x: -x[0])
    seen, lines = set(), []
    for _, s, cit in scored:
        if s not in seen and len(lines) < 3:
            seen.add(s); lines.append(f"- {s} [{cit}]")
    if not lines:
        return {"answer": NOT_COVERED, "citations": [], "grounded": False, "generated_by": "demo-extractive"}
    note = ("**Demo mode** - Groq is not configured, so this is not an AI explanation. "
            "These are the most relevant sentences found in your own material:\n\n")
    return {"answer": note + "\n".join(lines), "citations": citations, "grounded": True,
            "generated_by": "demo-extractive"}
