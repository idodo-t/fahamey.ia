"""API FastAPI de FahameyAI. La logique du tuteur est séparée de l'interface (réutilisable, p. ex. WhatsApp)."""
from __future__ import annotations

import os
from pathlib import Path

from fastapi import Depends, FastAPI, File, Header, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import clustering, db, evaluation, exercises, seed, tutor
from .lang import detect_lang
from .llm import llm
from .ocr import read_image
from .rag import retriever
from .sandbox import run_code
from .taxonomy import CLASS_IDS, NOTIONS, TAXONOMY, localized
from .translator import translate_error

ROOT = Path(__file__).resolve().parent.parent
TEACHER_PIN = os.environ.get("FAHAMEY_TEACHER_PIN", "1234")

app = FastAPI(title="FahameyAI", version="1.0.0",
              description="Tuteur pédagogique intelligent bilingue pour le diagnostic des erreurs en Python")


def teacher(x_teacher_pin: str = Header(default="")):
    if x_teacher_pin != TEACHER_PIN:
        raise HTTPException(401, "PIN enseignant invalide")


class DiagnoseIn(BaseModel):
    code: str = Field(min_length=1, max_length=20000)
    error_text: str = ""
    comment: str = ""
    lang: str = "auto"
    stdin: str | None = None
    expected_output: str | None = None
    student_id: int | None = None


class RunIn(BaseModel):
    code: str = Field(max_length=20000)
    stdin: str | None = None


class StudentIn(BaseModel):
    name: str = Field(min_length=1, max_length=60)


class TranslateIn(BaseModel):
    text: str
    lang: str = "fr"


class SubmitIn(BaseModel):
    code: str = Field(max_length=20000)
    student_id: int | None = None
    lang: str = "fr"


class GenerateIn(BaseModel):
    cid: str
    lang: str = "fr"


class LessonIn(BaseModel):
    cid: str
    lang: str = "fr"


class CourseIn(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    text: str = Field(min_length=20, max_length=60000)
    lang: str = "fr"


@app.get("/api/health")
def health():
    return {"status": "ok", "llm": llm.available, "classes": len(CLASS_IDS)}


@app.get("/api/config")
def config():
    try:
        import pytesseract  # noqa: F401
        import shutil
        tess = bool(shutil.which("tesseract"))
    except Exception:
        tess = False
    return {"llm": llm.available, "ocr": "llm-vision" if llm.available else ("tesseract" if tess else None),
            "classes": len(CLASS_IDS), "exercises": len(exercises.BANK)}


@app.get("/api/taxonomy")
def taxonomy(lang: str = "fr"):
    return {"notions": {k: v[lang if lang in ("fr", "en") else "fr"] for k, v in NOTIONS.items()},
            "classes": [localized(c["id"], lang) for c in TAXONOMY]}


@app.post("/api/students")
def create_student(body: StudentIn):
    return db.upsert_student(body.name)


@app.get("/api/students/{sid}/profile")
def student_profile(sid: int, lang: str = "fr"):
    st = db.get_student(sid)
    if not st:
        raise HTTPException(404, "étudiant inconnu")
    p = db.profile(sid)
    lg = lang if lang in ("fr", "en") else "fr"
    for m in p["mastery"]:
        m["name"] = localized(m["cid"], lg)["name"]
    for h in p["history"]:
        h["name"] = localized(h["cid"], lg)["name"] if h["cid"] else ""
    for a in p["attempts"]:
        a["name"] = localized(a["cid"], lg)["name"]
    p["due"] = [m for m in p["mastery"] if m in p["due"]]
    return {"student": st, **p}


@app.post("/api/diagnose")
def diagnose(body: DiagnoseIn):
    return tutor.diagnose(body.code, body.error_text, body.comment, body.lang, body.stdin, body.expected_output, body.student_id)


@app.post("/api/run")
def run(body: RunIn):
    return run_code(body.code, stdin=body.stdin).to_dict()


@app.post("/api/translate-error")
def translate(body: TranslateIn):
    lang = body.lang if body.lang in ("fr", "en") else detect_lang(body.text)
    return translate_error(body.text, lang) or {"raw": "", "explanation": "", "tip": ""}


@app.post("/api/ocr")
async def ocr(file: UploadFile = File(...)):
    data = await file.read()
    if len(data) > 8_000_000:
        raise HTTPException(413, "image trop lourde (8 Mo max)")
    return read_image(data, file.content_type or "image/png")


@app.get("/api/exercises")
def list_exercises(student_id: int | None = None, lang: str = "fr"):
    lg = lang if lang in ("fr", "en") else "fr"
    solved = db.solved_exercises(student_id) if student_id else set()
    weak = db.weakest_classes(student_id) if student_id else []
    return {"recommended": exercises.recommend(weak, solved, lg, 4),
            "all": [dict(exercises.public(e, lg), solved=e["id"] in solved) for e in exercises.BY_ID.values()],
            "weak": weak}


@app.get("/api/exercises/{eid}")
def get_exercise(eid: str, lang: str = "fr"):
    ex = exercises.BY_ID.get(eid)
    if not ex:
        raise HTTPException(404, "exercice inconnu")
    return exercises.public(ex, lang)


@app.post("/api/exercises/{eid}/submit")
def submit_exercise(eid: str, body: SubmitIn):
    ex = exercises.BY_ID.get(eid)
    if not ex:
        raise HTTPException(404, "exercice inconnu")
    res = exercises.run_attempt(ex, body.code)
    out = {**res}
    if body.student_id:
        out["mastery"] = db.record_attempt(body.student_id, eid, ex["cid"], res["passed"])
    if res["passed"]:
        solved = db.solved_exercises(body.student_id) if body.student_id else set()
        out["next"] = exercises.next_for_class(ex["cid"], solved | {eid}, body.lang, avoid=eid)
    return out


@app.get("/api/exercises/{eid}/solution")
def exercise_solution(eid: str, lang: str = "fr"):
    ex = exercises.BY_ID.get(eid)
    if not ex:
        raise HTTPException(404, "exercice inconnu")
    return {"solution": ex["solution"]}


@app.post("/api/exercises/generate")
def generate_exercise(body: GenerateIn):
    if body.cid not in CLASS_IDS:
        raise HTTPException(400, "classe inconnue")
    if not llm.available:
        raise HTTPException(503, "génération indisponible : aucune clé ANTHROPIC_API_KEY (la banque vérifiée reste utilisable)")
    ex = exercises.generate(body.cid, body.lang)
    if not ex:
        raise HTTPException(502, "aucun exercice valide après 3 tentatives (chaque tentative est vérifiée par exécution)")
    return exercises.public(ex, body.lang)


# ---------------------------------------------------------------- enseignant
@app.get("/api/teacher/dashboard", dependencies=[Depends(teacher)])
def dashboard(lang: str = "fr"):
    ov = clustering.class_overview()
    lg = lang if lang in ("fr", "en") else "fr"
    for f in ov["frequencies"]:
        f["name"] = localized(f["cid"], lg)["name"]
        f["notion"] = localized(f["cid"], lg)["notion_label"]
    for c in ov["clusters"]:
        c["name"] = localized(c["cid"], lg)["name"]
    ov["notions"] = {k: v[lg] for k, v in NOTIONS.items()}
    return ov


@app.post("/api/teacher/lesson", dependencies=[Depends(teacher)])
def lesson(body: LessonIn):
    if body.cid not in CLASS_IDS:
        raise HTTPException(400, "classe inconnue")
    return clustering.mini_lesson(body.cid, body.lang)


@app.get("/api/teacher/course", dependencies=[Depends(teacher)])
def course_list():
    return retriever.listing()


@app.post("/api/teacher/course", dependencies=[Depends(teacher)])
def course_add(body: CourseIn):
    n = retriever.add_document(body.title, body.text, body.lang if body.lang in ("fr", "en") else "fr")
    return {"sections": n}


@app.post("/api/teacher/seed-demo", dependencies=[Depends(teacher)])
def seed_demo():
    return seed.seed_demo()


@app.delete("/api/teacher/demo", dependencies=[Depends(teacher)])
def clear_demo():
    db.clear_demo()
    return {"ok": True}


@app.get("/api/evaluation")
def get_evaluation():
    return evaluation.cached() or {"systems": {}}


@app.post("/api/evaluation/run", dependencies=[Depends(teacher)])
def run_evaluation():
    return evaluation.evaluate()


# ---------------------------------------------------------------- interface
FRONT = ROOT / "frontend"
app.mount("/static", StaticFiles(directory=FRONT), name="static")


@app.get("/")
def index():
    return FileResponse(FRONT / "index.html")
