# -*- coding: utf-8 -*-
"""Base de connaissances Python et RAG local (Chroma + embeddings Ollama) — Projet H.
Composante : YASSIR Rahhil. Repli lexical automatique si le modèle d'embedding est indisponible.
"""
import math
import re
import uuid
from pathlib import Path

import chromadb
from chromadb.config import Settings
import requests

from . import config


def _split_markdown(path):
    """Découpe un document Markdown en chunks par sections (##) et paragraphes."""
    text = path.read_text(encoding="utf-8")
    title = path.stem.replace("_", " ")
    lines = text.splitlines()
    if lines and lines[0].startswith("# "):
        title = lines[0][2:].strip()
        lines = lines[1:]
    docs, current_section, buf = [], title, []
    def flush():
        nonlocal buf
        if buf:
            body = "\n".join(buf).strip()
            # sous-découpe si trop long
            if len(body) > 700:
                parts = re.split(r"\n\n+", body)
                chunk = ""
                for part in parts:
                    if len(chunk) + len(part) > 650 and chunk:
                        docs.append({"title": title, "section": current_section, "source": path.name, "text": chunk.strip()})
                        chunk = ""
                    chunk += ("\n\n" if chunk else "") + part
                if chunk.strip():
                    docs.append({"title": title, "section": current_section, "source": path.name, "text": chunk.strip()})
            else:
                docs.append({"title": title, "section": current_section, "source": path.name, "text": body})
        buf = []
    for line in lines:
        if line.startswith("## "):
            flush()
            current_section = line[3:].strip()
        else:
            buf.append(line)
    flush()
    return docs


def _tokens(text):
    return set(re.findall(r"[a-zàâçéèêëîïôûùüÿ0-9_]+", (text or "").lower())) - {
        "le", "la", "les", "de", "des", "du", "un", "une", "et", "ou", "en", "est", "sont", "pour", "par", "sur",
        "dans", "que", "qui", "quoi", "comment", "avec", "sans", "au", "aux", "ce", "cette", "il", "elle", "on", "à",
    }


class MentorRAG:
    def __init__(self):
        self.docs = []
        for p in sorted(config.DOCS_DIR.glob("*.md")):
            self.docs.extend(_split_markdown(p))
        self.ollama_ok = False
        self.embed_ok = False
        self.collection = None
        self.error = None
        self._init_backend()

    def _ping(self):
        try:
            r = requests.get(f"{config.OLLAMA_URL}/api/tags", timeout=3)
            r.raise_for_status()
            names = [m.get("name", "") for m in r.json().get("models", [])]
            self.ollama_ok = True
            return any(n.startswith(config.EMBED_MODEL.split(":")[0]) for n in names)
        except Exception as exc:
            self.error = str(exc)
            self.ollama_ok = False
            return False

    def _embed(self, texts):
        r = requests.post(f"{config.OLLAMA_URL}/api/embed",
                          json={"model": config.EMBED_MODEL, "input": texts}, timeout=120)
        r.raise_for_status()
        return r.json()["embeddings"]

    def _init_backend(self):
        has_embed = self._ping()
        if has_embed:
            try:
                vectors = self._embed([d["text"] for d in self.docs])
                client = chromadb.Client(Settings(anonymized_telemetry=False, allow_reset=True))
                self.collection = client.create_collection("mentor_docs_" + uuid.uuid4().hex[:8],
                                                            metadata={"hnsw:space": "cosine"})
                self.collection.add(ids=[f"doc{i}" for i in range(len(self.docs))], embeddings=vectors,
                                    documents=[d["text"] for d in self.docs],
                                    metadatas=[{"title": d["title"], "section": d["section"], "source": d["source"]}
                                               for d in self.docs])
                self.embed_ok = True
            except Exception as exc:
                self.error = f"Embeddings indisponibles : {exc}"
                self.embed_ok = False
        if not self.embed_ok:
            # repli lexical : pré-calcul des tokens
            for d in self.docs:
                d["_tokens"] = _tokens(d["title"] + " " + d["section"] + " " + d["text"])

    def search(self, query, top_k=3):
        query = (query or "").strip()
        if not query:
            return []
        if self.embed_ok and self.collection is not None:
            try:
                qv = self._embed([query])[0]
                res = self.collection.query(query_embeddings=[qv], n_results=min(top_k, len(self.docs)),
                                             include=["documents", "metadatas", "distances"])
                out = []
                for doc, meta, dist in zip(res["documents"][0], res["metadatas"][0], res["distances"][0]):
                    out.append({"title": meta["title"], "section": meta["section"], "source": meta["source"],
                                "text": doc, "score": round(max(0.0, 1.0 - float(dist)), 4)})
                return out
            except Exception as exc:
                self.error = str(exc)
        # repli lexical (Jaccard + recouvrement)
        qt = _tokens(query)
        scored = []
        for d in self.docs:
            dt = d.get("_tokens") or _tokens(d["text"])
            inter = len(qt & dt)
            if inter:
                score = inter / (len(qt) ** 0.6 + 1)
                scored.append((score, d))
        scored.sort(key=lambda x: x[0], reverse=True)
        return [{"title": d["title"], "section": d["section"], "source": d["source"], "text": d["text"],
                 "score": round(min(1.0, s / 2.5), 4)} for s, d in scored[:top_k]]

    def status(self):
        return {"documents": len({d["source"] for d in self.docs}), "chunks": len(self.docs),
                "backend": "chroma+ollama" if self.embed_ok else "lexical (repli)", "ollama": self.ollama_ok,
                "embed_model": config.EMBED_MODEL, "error": self.error}


_rag = None


def get_rag():
    global _rag
    if _rag is None:
        _rag = MentorRAG()
    return _rag


def search_docs(query, top_k=3):
    return get_rag().search(query, top_k=top_k)
