"""Classifieur de causes d'erreurs (classification multi-classes texte + code).

Modèle ML : TF-IDF (mots + caractères) sur [code normalisé | message d'erreur | description]
puis régression logistique. Léger, sans GPU, entraînable en quelques secondes.
Il est ensuite combiné aux détecteurs symboliques (AST) et aux indices du message d'erreur
(« hybride »). Une version CodeBERT / XLM-R fine-tunée peut remplacer `TextModel`
sans toucher au reste (même interface `predict_proba`) : voir README, section Extensions.
"""
from __future__ import annotations

import io
import json
import keyword
import builtins
import tokenize
from pathlib import Path

import joblib
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import FeatureUnion, Pipeline

from .detectors import analyze, runtime_priors
from .taxonomy import CLASS_IDS

ROOT = Path(__file__).resolve().parent.parent
DATASET = ROOT / "data" / "dataset.jsonl"
MODEL_PATH = ROOT / "data" / "model.joblib"

_KEEP = set(keyword.kwlist) | set(dir(builtins)) | {
    "append", "extend", "insert", "remove", "pop", "sort", "sorted", "reverse", "copy", "deepcopy", "upper",
    "lower", "strip", "len", "range", "input", "print", "int", "float", "str", "global", "nonlocal"}


def normalize_code(code: str) -> str:
    """Remplace les identifiants utilisateur par ID : le modèle apprend la structure, pas les noms."""
    try:
        out = []
        for tok in tokenize.generate_tokens(io.StringIO(code).readline):
            if tok.type == tokenize.NAME and tok.string not in _KEEP:
                out.append("ID")
            elif tok.type == tokenize.STRING:
                out.append("STR")
            elif tok.type == tokenize.NUMBER:
                out.append("NUM" if tok.string not in {"0", "1"} else tok.string)
            elif tok.type in (tokenize.NEWLINE, tokenize.NL):
                out.append("NL")
            elif tok.type in (tokenize.INDENT, tokenize.DEDENT):
                out.append("IND" if tok.type == tokenize.INDENT else "DED")
            elif tok.type not in (tokenize.COMMENT, tokenize.ENDMARKER):
                out.append(tok.string)
        return " ".join(out)
    except (tokenize.TokenError, IndentationError, SyntaxError):
        return code


def build_text(code: str, error: str = "", comment: str = "") -> str:
    return f"{normalize_code(code)} ||ERR|| {error} ||SAY|| {comment}"


def make_pipeline() -> Pipeline:
    feats = FeatureUnion([
        ("words", TfidfVectorizer(token_pattern=r"[A-Za-zÀ-ÿ_]+|\d+|[^\sA-Za-z0-9_]{1,3}", ngram_range=(1, 3),
                                  sublinear_tf=True, min_df=1, lowercase=True)),
        ("chars", TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4), sublinear_tf=True, min_df=2)),
    ])
    return Pipeline([("tfidf", feats), ("clf", LogisticRegression(C=20, max_iter=2000))])


def load_dataset(path: Path = DATASET) -> list[dict]:
    return [json.loads(l) for l in path.read_text(encoding="utf8").splitlines() if l.strip()]


class TextModel:
    def __init__(self) -> None:
        self.pipe: Pipeline | None = None
        self.classes: list[str] = []

    def fit(self, rows: list[dict]) -> "TextModel":
        X = [build_text(r["code"], r.get("error", ""), r.get("comment", "")) for r in rows]
        y = [r["cid"] for r in rows]
        self.pipe = make_pipeline().fit(X, y)
        self.classes = list(self.pipe.named_steps["clf"].classes_)
        return self

    def predict_proba(self, code: str, error: str = "", comment: str = "") -> dict[str, float]:
        p = self.pipe.predict_proba([build_text(code, error, comment)])[0]
        d = {c: 0.0 for c in CLASS_IDS}
        d.update({c: float(v) for c, v in zip(self.classes, p)})
        return d

    def save(self, path: Path = MODEL_PATH) -> None:
        joblib.dump({"pipe": self.pipe, "classes": self.classes}, path)

    @classmethod
    def load_or_train(cls, path: Path = MODEL_PATH) -> "TextModel":
        m = cls()
        if path.exists():
            try:
                blob = joblib.load(path)
                m.pipe, m.classes = blob["pipe"], blob["classes"]
                return m
            except Exception:
                pass
        m.fit(load_dataset())
        try:
            m.save(path)
        except OSError:
            pass
        return m


# ----------------------------------------------------------------------------- hybride
def combine(ml: dict[str, float] | None, findings, error_text: str,
            w_ml: float = 1.0, w_rule: float = 2.0, w_rt: float = 0.6) -> dict[str, float]:
    """Fusion pondérée : ML + preuves symboliques (AST) + indices du message d'erreur."""
    score = {c: 0.0 for c in CLASS_IDS}
    if ml:
        for c, v in ml.items():
            score[c] += w_ml * v
    best: dict[str, float] = {}
    for f in findings:
        best[f.cid] = max(best.get(f.cid, 0.0), f.confidence)
    for c, v in best.items():
        score[c] += w_rule * v
    for c, v in runtime_priors(error_text).items():
        score[c] += w_rt * v
    total = sum(score.values()) or 1.0
    return {c: v / total for c, v in score.items()}


def rank(probs: dict[str, float], k: int = 3) -> list[tuple[str, float]]:
    return sorted(probs.items(), key=lambda kv: -kv[1])[:k]


def rules_only(code: str, error_text: str = "") -> dict[str, float]:
    findings, _ = analyze(code, error_text)
    return combine(None, findings, error_text)
