"""RAG sur le cours de l'enseignant : découpage par section, TF-IDF (mots + caractères), citation de la source.

Les sections portent une balise <!-- concepts: ID,ID --> qui relie le cours à la taxonomie ; elle sert à
privilégier les passages liés à la conception erronée diagnostiquée. L'enseignant peut ajouter ses
propres documents (texte/Markdown) depuis le tableau de bord. L'interface `Retriever` permet de remplacer
le TF-IDF par multilingual-e5 + ChromaDB/FAISS sans toucher au reste.
"""
from __future__ import annotations

import re
import threading
from dataclasses import dataclass
from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

COURSE_DIR = Path(__file__).resolve().parent.parent / "course"


@dataclass
class Chunk:
    source: str
    section: str
    lang: str
    text: str
    concepts: list[str]
    origin: str = "file"


def split_markdown(text: str, source: str, lang: str, origin: str = "file") -> list[Chunk]:
    title = source
    m = re.search(r"^#\s+(.+)$", text, re.M)
    if m:
        title = m.group(1).strip()
    parts = re.split(r"^##\s+", text, flags=re.M)
    chunks = []
    for part in parts[1:] or [text]:
        lines = part.strip().splitlines()
        if not lines:
            continue
        section = lines[0].strip() if len(parts) > 1 else title
        body = "\n".join(lines[1:] if len(parts) > 1 else lines).strip()
        cm = re.search(r"<!--\s*concepts:\s*([A-Z_,\s]+?)\s*-->", body)
        concepts = [c.strip() for c in cm.group(1).split(",")] if cm else []
        body = re.sub(r"<!--.*?-->", "", body).strip()
        if body:
            chunks.append(Chunk(title, section, lang, body, concepts, origin))
    return chunks


class Retriever:
    def __init__(self) -> None:
        self.chunks: list[Chunk] = []
        self.vec: TfidfVectorizer | None = None
        self.mat = None
        self.lock = threading.Lock()

    def load_files(self) -> None:
        chunks: list[Chunk] = []
        for f in sorted(COURSE_DIR.glob("*.md")):
            lang = "en" if f.stem.endswith(".en") else "fr"
            chunks += split_markdown(f.read_text(encoding="utf8"), f.stem, lang)
        self.chunks = chunks
        self._index()

    def add_document(self, title: str, text: str, lang: str) -> int:
        new = split_markdown(f"# {title}\n\n" + (text if "## " in text else f"## {title}\n{text}"), title, lang, "upload")
        with self.lock:
            self.chunks += new
            self._index()
        return len(new)

    def remove_uploads(self) -> None:
        with self.lock:
            self.chunks = [c for c in self.chunks if c.origin != "upload"]
            self._index()

    def _index(self) -> None:
        if not self.chunks:
            self.vec, self.mat = None, None
            return
        self.vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True)
        self.mat = self.vec.fit_transform([f"{c.section}. {c.text}" for c in self.chunks])

    def search(self, query: str, cid: str | None = None, lang: str = "fr", k: int = 2) -> list[dict]:
        if not self.chunks or self.vec is None:
            return []
        sims = cosine_similarity(self.vec.transform([query]), self.mat)[0]
        scored = []
        for i, c in enumerate(self.chunks):
            s = float(sims[i])
            if cid and cid in c.concepts:
                s += 0.6
            if c.lang == lang:
                s += 0.15
            scored.append((s, i))
        scored.sort(reverse=True)
        out, seen = [], set()
        for s, i in scored:
            c = self.chunks[i]
            if (c.source, c.section) in seen:
                continue
            seen.add((c.source, c.section))
            out.append({"source": c.source, "section": c.section, "lang": c.lang, "text": c.text,
                        "score": round(s, 3), "origin": c.origin, "concepts": c.concepts})
            if len(out) >= k:
                break
        return out

    def listing(self) -> list[dict]:
        agg: dict[tuple, dict] = {}
        for c in self.chunks:
            d = agg.setdefault((c.source, c.lang, c.origin), {"source": c.source, "lang": c.lang, "origin": c.origin, "sections": 0})
            d["sections"] += 1
        return list(agg.values())


retriever = Retriever()
retriever.load_files()
