"""Tableau de bord enseignant : fréquence des conceptions erronées, clustering sémantique des erreurs
de la classe, et génération d'une mini-leçon de remédiation (exemples exécutés, jamais inventés)."""
from __future__ import annotations

from collections import Counter, defaultdict

import numpy as np
from sklearn.cluster import KMeans
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import silhouette_score

from . import db
from .classifier import normalize_code
from .exercises import BANK, next_for_class
from .rag import retriever
from .sandbox import run_code
from .taxonomy import CLASS_IDS, NOTIONS, get, localized

# Mini-questions « que va afficher ce code ? » : la réponse est CALCULÉE par exécution.
QUICK_CHECKS = {
    "REF_COPY": ["a = [1, 2]\nb = a\nb.append(3)\nprint(a)", "a = [1, 2]\nb = a.copy()\nb.append(3)\nprint(a)"],
    "SCOPE": ["x = 1\ndef f():\n    x = 2\nf()\nprint(x)", "x = 1\ndef f():\n    global x\n    x = 2\nf()\nprint(x)"],
    "OFF_BY_ONE": ["print(list(range(4)))", "print(list(range(1, 4)))"],
    "ASSIGN_EQ": ["x = 3\nx == 5\nprint(x)", "x = 3\nprint(x == 5)"],
    "MUT_DEFAULT": ["def f(x, l=[]):\n    l.append(x)\n    return l\nf(1)\nprint(f(2))", "def f(x, l=None):\n    if l is None:\n        l = []\n    l.append(x)\n    return l\nf(1)\nprint(f(2))"],
    "TYPE_INPUT": ["print('2' + '3')", "print(int('2') + int('3'))"],
    "MOD_ITER": ["L = [1, 2, 2, 3]\nfor x in L:\n    if x == 2:\n        L.remove(x)\nprint(L)", "L = [1, 2, 2, 3]\nL = [x for x in L if x != 2]\nprint(L)"],
    "IS_EQ": ["a = int('1000')\nb = int('1000')\nprint(a == b, a is b)", "print(None is None)"],
    "RET_PRINT": ["def f(x):\n    print(x)\nr = f(5)\nprint(r)", "def f(x):\n    return x\nr = f(5)\nprint(r)"],
    "INPLACE": ["L = [3, 1, 2]\nprint(L.sort())", "L = [3, 1, 2]\nprint(sorted(L))"],
}


def class_overview() -> dict:
    subs = db.class_submissions()
    freq = Counter(s["cid"] for s in subs)
    students = {s["student_id"] for s in subs if s["student_id"]}
    by_cid_students: dict[str, set] = defaultdict(set)
    for s in subs:
        by_cid_students[s["cid"]].add(s["student_id"])
    frequencies = [{"cid": c, "count": freq.get(c, 0), "students": len(by_cid_students.get(c, ())),
                    "share": (freq.get(c, 0) / len(subs)) if subs else 0.0} for c in CLASS_IDS]
    frequencies.sort(key=lambda d: -d["count"])
    by_notion = Counter()
    for s in subs:
        by_notion[get(s["cid"])["notion"]] += 1
    verified = sum(1 for s in subs if s["verified"] == "verified")
    return {"n_submissions": len(subs), "n_students": len(students), "frequencies": frequencies,
            "by_notion": [{"notion": k, "count": by_notion.get(k, 0)} for k in NOTIONS],
            "verified_rate": (verified / len(subs)) if subs else 0.0, "clusters": cluster_errors(subs)}


def cluster_errors(subs: list[dict], max_k: int = 6) -> list[dict]:
    """Regroupe les erreurs par similarité (TF-IDF caractères sur code normalisé + message + commentaire)."""
    if len(subs) < 6:
        return []
    texts = [f"{normalize_code(s['code'])} {s['error_text'] or ''} {s['comment'] or ''}" for s in subs]
    X = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4), sublinear_tf=True, min_df=2).fit_transform(texts)
    best, best_s = None, -1.0
    for k in range(2, min(max_k, len(subs) - 1) + 1):
        km = KMeans(n_clusters=k, n_init=10, random_state=0).fit(X)
        if len(set(km.labels_)) < 2:
            continue
        s = silhouette_score(X, km.labels_)
        if s > best_s:
            best, best_s = km, s
    if best is None:
        return []
    out = []
    dist = best.transform(X)
    for k in range(best.n_clusters):
        idx = [i for i, l in enumerate(best.labels_) if l == k]
        cids = Counter(subs[i]["cid"] for i in idx)
        top, n_top = cids.most_common(1)[0]
        rep = min(idx, key=lambda i: dist[i][k])
        out.append({"cluster": k, "size": len(idx), "cid": top, "purity": n_top / len(idx),
                    "students": len({subs[i]["student_id"] for i in idx if subs[i]["student_id"]}),
                    "example": subs[rep]["code"][:400], "example_error": subs[rep]["error_text"] or ""})
    out.sort(key=lambda c: -c["size"])
    for c in out:
        c["silhouette"] = round(float(best_s), 3)
    return out


def mini_lesson(cid: str, lang: str) -> dict:
    """Mini-leçon de remédiation de 10 min pour toute la classe, fondée sur la taxonomie + le cours (RAG)."""
    lg = "fr" if lang == "fr" else "en"
    c = localized(cid, lg)
    sources = retriever.search(f"{c['name']} {c['truth']}", cid, lg, k=2)
    checks = []
    for code in QUICK_CHECKS.get(cid, []):
        r = run_code(code)
        checks.append({"code": code, "answer": (r.stdout or r.error_line).strip()})
    ex = next_for_class(cid, set(), lg)
    return {"cid": cid, "lang": lg, "title": c["name"], "notion": c["notion_label"], "duration_min": 10,
            "belief": c["belief"], "truth": c["truth"], "fix": c["fix"], "levels": c["levels"],
            "bad": c["bad"], "good": c["good"], "quick_checks": checks, "course_sources": sources,
            "exercise": ex, "n_exercises": len([e for e in BANK if e["cid"] == cid])}
