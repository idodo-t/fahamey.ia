"""Construit data/dataset.jsonl : amorces annotées x variantes (renommage) x langues (FR/EN).

Le message d'erreur de chaque exemple est le VRAI message obtenu en exécutant le code
dans le bac à sable. Le champ `group` identifie l'amorce d'origine : l'évaluation du
classifieur sépare les groupes (GroupKFold) pour ne pas mesurer de la mémorisation.

Usage : python scripts/build_dataset.py
"""
import json
import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "data"))

from backend.sandbox import run_code  # noqa: E402
from seed_samples import SEEDS  # noqa: E402

POOL = ["val", "data", "tab", "res", "tmp", "elem", "liste_a", "mes_nombres", "v1", "cpt", "texte_x", "item", "k", "z", "q"]
FUNC_POOL = ["traiter", "calculer", "fonction_a", "faire", "run", "go", "operation"]


def rename(code: str, names: list[str], rng: random.Random) -> str:
    pool = POOL[:]
    rng.shuffle(pool)
    used = set()
    for nm in names:
        if len(nm) == 1 and nm.islower() and nm in "i":  # garder i en boucle la plupart du temps
            if rng.random() < 0.6:
                continue
        new = pool.pop()
        while new in used or new in code:
            new = pool.pop()
        used.add(new)
        code = re.sub(rf"\b{re.escape(nm)}\b", new, code)
    return code


def main() -> None:
    rng = random.Random(42)
    rows = []
    for gi, (cid, code, fr, en, names) in enumerate(SEEDS):
        variants = [code, rename(code, names, rng), rename(code, names, rng)]
        for vi, v in enumerate(variants):
            res = run_code(v)
            err = res.error_line or ("; ".join(res.warnings) if res.warnings else "")
            for lang, comment in (("fr", fr), ("en", en)):
                rows.append({
                    "id": f"{gi:03d}-{vi}-{lang}", "group": gi, "cid": cid, "lang": lang,
                    "code": v, "error": err, "comment": comment, "source": "synthetic",
                })
    out = ROOT / "data" / "dataset.jsonl"
    out.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf8")
    from collections import Counter
    print(f"{len(rows)} exemples ->", out)
    print(Counter(r["cid"] for r in rows))
    print("sans message d'erreur :", sum(1 for r in rows if not r["error"]))


if __name__ == "__main__":
    main()
