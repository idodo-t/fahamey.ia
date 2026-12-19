"""Évaluation hors-ligne du classifieur : règles seules, ML seul, hybride (validation croisée par groupes)."""
from __future__ import annotations

import json
import time
from pathlib import Path

import numpy as np
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score
from sklearn.model_selection import GroupKFold

from .classifier import ROOT, TextModel, combine, load_dataset, rank
from .detectors import analyze
from .taxonomy import CLASS_IDS

RESULTS = ROOT / "data" / "eval_results.json"


def evaluate(n_splits: int = 5, llm_fn=None) -> dict:
    rows = load_dataset()
    y = np.array([r["cid"] for r in rows])
    groups = np.array([r["group"] for r in rows])
    # détecteurs : calculés une fois par exemple (pas d'apprentissage)
    findings = [analyze(r["code"], r["error"])[0] for r in rows]
    preds = {"rules": [None] * len(rows), "ml": [None] * len(rows), "hybrid": [None] * len(rows)}
    if llm_fn:
        preds["llm_few_shot"] = [None] * len(rows)
    for tr, te in GroupKFold(n_splits=n_splits).split(rows, y, groups):
        model = TextModel().fit([rows[i] for i in tr])
        for i in te:
            r = rows[i]
            ml = model.predict_proba(r["code"], r["error"], r["comment"])
            preds["ml"][i] = rank(ml, 1)[0][0]
            preds["rules"][i] = rank(combine(None, findings[i], r["error"]), 1)[0][0]
            preds["hybrid"][i] = rank(combine(ml, findings[i], r["error"]), 1)[0][0]
            if llm_fn:
                preds["llm_few_shot"][i] = llm_fn(r)
    out = {"n": len(rows), "n_groups": int(len(set(groups))), "classes": CLASS_IDS,
           "protocol": f"GroupKFold k={n_splits} : aucune amorce d'origine n'est partagée entre entraînement et test",
           "systems": {}, "generated_at": time.strftime("%Y-%m-%d %H:%M")}
    for name, p in preds.items():
        p = np.array(p)
        by_lang = {lg: float(accuracy_score(y[[r["lang"] == lg for r in rows]], p[[r["lang"] == lg for r in rows]]))
                   for lg in ("fr", "en")}
        out["systems"][name] = {
            "accuracy": float(accuracy_score(y, p)),
            "macro_f1": float(f1_score(y, p, average="macro", labels=CLASS_IDS, zero_division=0)),
            "accuracy_fr": by_lang["fr"], "accuracy_en": by_lang["en"],
            "silent_bug_accuracy": float(accuracy_score(
                y[[not r["error"] for r in rows]], p[[not r["error"] for r in rows]])),
            "confusion": confusion_matrix(y, p, labels=CLASS_IDS).tolist(),
            "per_class_recall": {c: float(np.mean(p[y == c] == c)) for c in CLASS_IDS},
        }
    RESULTS.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf8")
    return out


def cached() -> dict | None:
    return json.loads(RESULTS.read_text(encoding="utf8")) if RESULTS.exists() else None
