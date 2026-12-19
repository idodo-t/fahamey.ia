"""Données de DÉMONSTRATION pour le tableau de bord enseignant (marquées is_demo, supprimables)."""
from __future__ import annotations

import random
from datetime import timedelta

from . import db
from .classifier import load_dataset

WEIGHTS = {"REF_COPY": 9, "SCOPE": 8, "OFF_BY_ONE": 7, "TYPE_INPUT": 5, "MUT_DEFAULT": 4, "MOD_ITER": 4,
           "ASSIGN_EQ": 3, "RET_PRINT": 3, "INPLACE": 3, "IS_EQ": 2}
NAMES = ["Aminata", "Moussa", "Fatima", "Ibrahim", "Khadija", "Yassine", "Awa", "Omar", "Salma", "Adam", "Mariam",
         "Hamza", "Zeinab", "Souleymane"]


def seed_demo(seed: int = 7) -> dict:
    rng = random.Random(seed)
    db.clear_demo()
    rows = load_dataset()
    students = [db.upsert_student(f"Démo · {n}", demo=True) for n in NAMES]
    n = 0
    for cid, w in WEIGHTS.items():
        pool = [r for r in rows if r["cid"] == cid]
        for _ in range(w):
            r = rng.choice(pool)
            st = rng.choice(students[: 10 if cid in ("REF_COPY", "SCOPE") else 14])
            when = db.iso(db.now() - timedelta(days=rng.randint(0, 6), hours=rng.randint(0, 20)))
            db.add_submission(st["id"], r["code"], r["error"], r["comment"], r["lang"], cid,
                              round(rng.uniform(0.72, 0.99), 3), "verified", demo=True, created_at=when)
            n += 1
    return {"students": len(students), "submissions": n}
