"""Chaîne de traitement du tuteur : langue -> exécution -> diagnostic hybride -> RAG -> correction -> VÉRIFICATION -> trace.

Aucune correction n'est affichée comme « vérifiée » sans avoir été exécutée dans le bac à sable (voir `verify_fix`).
"""
from __future__ import annotations

import difflib

from . import db, exercises
from .classifier import TextModel, combine, rank
from .detectors import Finding, analyze, apply_edits
from .lang import detect_lang
from .llm import llm
from .rag import retriever
from .sandbox import RunResult, run_code
from .taxonomy import CLASS_IDS, get, localized
from .translator import last_error_line, translate_error

_model: TextModel | None = None


def model() -> TextModel:
    global _model
    if _model is None:
        _model = TextModel.load_or_train()
    return _model


def retrain() -> None:
    global _model
    _model = TextModel().fit(__import__("backend.classifier", fromlist=["load_dataset"]).load_dataset())
    try:
        _model.save()
    except OSError:
        pass


# ------------------------------------------------------------------ vérification
def verify_fix(original: str, fixed: str, applied: list[Finding], orig_run: RunResult, stdin: str | None,
               expected: str | None) -> dict:
    """Exécute le code corrigé et contrôle : (1) il s'exécute, (2) le diagnostic a disparu, (3) sortie attendue si fournie."""
    run = run_code(fixed, stdin=stdin)
    remaining, valid = analyze(fixed, "")
    still = [f for f in remaining if f.cid in {a.cid for a in applied} and f.confidence >= 0.6]
    checks = {
        "executes": bool(run.ok),
        "syntax_valid": valid,
        "diagnosis_cleared": not still,
        "expected_match": None if not expected else (run.stdout.strip() == expected.strip()),
    }
    ok = checks["executes"] and checks["syntax_valid"] and checks["diagnosis_cleared"] and checks["expected_match"] is not False
    return {"status": "verified" if ok else "failed", "checks": checks, "run": run.to_dict()}


def fix_code(code: str, findings: list[Finding], orig_run: RunResult, stdin, expected, max_rounds: int = 4):
    """Applique les correctifs en cascade (re-diagnostic à chaque tour) puis vérifie par exécution."""
    cur, applied = code, []
    for _ in range(max_rounds):
        fs, _valid = analyze(cur, "")
        cand = [f for f in fs if f.edits and f.confidence >= 0.6]
        if not cand:
            break
        f = cand[0]
        new = apply_edits(cur, f.edits)
        if new == cur:
            break
        cur = new
        applied.append(f)
    if not applied:
        return None, [], None
    verification = verify_fix(code, cur, applied, orig_run, stdin, expected)
    return cur, applied, verification


def diff_rows(a: str, b: str) -> list[dict]:
    al, bl = a.rstrip("\n").split("\n"), b.rstrip("\n").split("\n")
    rows, i_old, i_new = [], 0, 0
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, al, bl).get_opcodes():
        if tag == "equal":
            for k in range(i2 - i1):
                rows.append({"t": "same", "old": i1 + k + 1, "new": j1 + k + 1, "text": al[i1 + k]})
        else:
            for k in range(i1, i2):
                rows.append({"t": "del", "old": k + 1, "new": None, "text": al[k]})
            for k in range(j1, j2):
                rows.append({"t": "add", "old": None, "new": k + 1, "text": bl[k]})
    return rows


# ------------------------------------------------------------------ diagnostic
def diagnose(code: str, error_text: str = "", comment: str = "", lang: str = "auto", stdin: str | None = None,
             expected: str | None = None, student_id: int | None = None) -> dict:
    code = code.replace("\r\n", "\n").rstrip("\n") + "\n"
    ui_lang = lang if lang in ("fr", "en") else detect_lang(comment or error_text, "fr")
    # 1) exécution du code tel que l'étudiant l'a écrit
    orig = run_code(code, stdin=stdin)
    eff_error = error_text.strip() or (orig.traceback if orig.error_type else "")
    err_line = last_error_line(eff_error) if eff_error else ""
    if not err_line and orig.warnings:
        err_line = orig.warnings[0]
    # 2) diagnostic : détecteurs AST + classifieur + indices du message d'erreur
    findings, valid = analyze(code, (err_line or "") + " " + " ".join(orig.warnings))
    ml = model().predict_proba(code, err_line, comment)
    probs = combine(ml, findings, (err_line or "") + " " + " ".join(orig.warnings))
    top = rank(probs, 3)
    top_cid, top_p = top[0]
    strong = [f for f in findings if f.confidence >= 0.6]
    has_problem = bool(strong) or bool(orig.error_type) or bool(orig.warnings) or top_p >= 0.55
    # code qui tourne sans erreur et sans indice fort : pas de diagnostic fabriqué
    if not strong and orig.ok and not orig.warnings and top_p < 0.55:
        verdict = "ok"
    elif orig.error_type or strong:
        verdict = "incorrect"
    else:
        verdict = "suspect"
    # 3) ligne fautive : celle du détecteur dominant de la classe prédite, sinon celle de l'exception
    main_f = next((f for f in findings if f.cid == top_cid), None) or (strong[0] if strong else None)
    culprit = main_f.line if main_f and main_f.line else orig.line
    culprit_text = code.split("\n")[culprit - 1] if culprit and culprit <= len(code.split("\n")) else ""
    # 4) RAG : passages du cours liés à la cause
    c_loc = localized(top_cid, ui_lang)
    sources = retriever.search(f"{c_loc['name']} {c_loc['truth']} {comment}", top_cid, ui_lang, k=2) if verdict != "ok" else []
    # 5) correction + vérification par exécution
    fixed, applied, verification = (None, [], None)
    if verdict != "ok":
        fixed, applied, verification = fix_code(code, findings, orig, stdin, expected)
    llm_note = None
    if verdict != "ok" and llm.available and sources:
        llm_note = llm.complete(
            "Tu es un tuteur Python bienveillant. Reformule en 4 phrases maximum, dans la langue demandée, en t'appuyant "
            "UNIQUEMENT sur les passages du cours fournis. Ne donne pas le code corrigé complet.",
            f"Langue : {ui_lang}\nCause diagnostiquée : {c_loc['name']}\nCode étudiant :\n{code}\nPassages du cours :\n"
            + "\n".join(f"- {s['section']}: {s['text']}" for s in sources), 400)
    # 6) exercice recommandé + trace dans la base du groupe
    solved = db.solved_exercises(student_id) if student_id else set()
    next_ex = exercises.next_for_class(top_cid, solved, ui_lang) if verdict != "ok" else None
    sub_id = None
    if verdict != "ok":
        status = verification["status"] if verification else "no_fix"
        sub_id = db.add_submission(student_id, code, err_line or "", comment, ui_lang, top_cid, top_p, status)
    return {
        "submission_id": sub_id, "lang": ui_lang, "verdict": verdict,
        "line": culprit, "line_text": culprit_text,
        "cause": c_loc, "confidence": round(top_p, 3),
        "ranking": [{"cid": c, "name": get(c)["name"][ui_lang], "p": round(p, 3)} for c, p in top],
        "evidence": [dict(f.evidence, line=f.line, cid=f.cid, confidence=f.confidence) for f in findings if f.confidence >= 0.5][:4],
        "evidence_text": [f.evidence[ui_lang] for f in findings if f.cid == top_cid][:1],
        "sources": sources,
        "error": translate_error(eff_error, ui_lang) if eff_error else (
            translate_error(orig.warnings[0], ui_lang) if orig.warnings else None),
        "run": orig.to_dict(),
        "fix": None if not fixed else {
            "code": fixed, "diff": diff_rows(code, fixed), "applied": [f.to_dict() for f in applied],
            "notes": [f.fix_note[ui_lang] for f in applied if f.fix_note], "verification": verification,
        },
        "next_exercise": next_ex, "llm_note": llm_note, "llm_used": bool(llm_note),
    }
