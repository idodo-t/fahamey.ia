"""Relance l'évaluation (règles / ML / hybride) et écrit data/eval_results.json. Usage : python scripts/evaluate.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from backend.evaluation import evaluate  # noqa: E402

r = evaluate()
print(r["protocol"], f"({r['n']} exemples)")
for name, s in r["systems"].items():
    print(f"{name:>14} | précision {s['accuracy']:.3f} | F1 macro {s['macro_f1']:.3f} | FR {s['accuracy_fr']:.3f} | EN {s['accuracy_en']:.3f} | bogues silencieux {s['silent_bug_accuracy']:.3f}")
