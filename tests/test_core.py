import os
import sys
import tempfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ["FAHAMEY_DB"] = str(Path(tempfile.mkdtemp()) / "test.db")

from fastapi.testclient import TestClient  # noqa: E402

from backend import exercises  # noqa: E402
from backend.detectors import analyze, apply_edits  # noqa: E402
from backend.main import app  # noqa: E402
from backend.sandbox import run_code  # noqa: E402
from backend.taxonomy import CLASS_IDS  # noqa: E402
from backend.tutor import diagnose  # noqa: E402

client = TestClient(app)
PIN = {"X-Teacher-Pin": "1234"}

CASES = {
    "REF_COPY": "a = [1, 2, 3]\nb = a\nb.append(4)\nprint(a)",
    "SCOPE": "total = 0\ndef add(n):\n    total += n\nadd(5)\nprint(total)",
    "OFF_BY_ONE": "notes = [12, 15, 9]\nfor i in range(len(notes) + 1):\n    print(notes[i])",
    "ASSIGN_EQ": "age = 18\nif age = 18:\n    print('majeur')",
    "MUT_DEFAULT": "def add(x, l=[]):\n    l.append(x)\n    return l\nadd(1)\nprint(add(2))",
    "TYPE_INPUT": "n = input('N ? ')\nprint(n + 1)",
    "MOD_ITER": "L = [1, 2, 2, 3]\nfor x in L:\n    if x == 2:\n        L.remove(x)\nprint(L)",
    "IS_EQ": "m = input()\nif m is 'oui':\n    print('ok')",
    "RET_PRINT": "def carre(x):\n    print(x * x)\ny = carre(4) + 1",
    "INPLACE": "L = [3, 1, 2]\nL = L.sort()\nprint(L[0])",
}


def test_every_class_has_a_case():
    assert set(CASES) == set(CLASS_IDS)


@pytest.mark.parametrize("cid,code", CASES.items())
def test_detect_and_fix_verified(cid, code):
    r = diagnose(code)
    assert r["cause"]["id"] == cid
    assert r["fix"] and r["fix"]["verification"]["status"] == "verified"


def test_grid_aliasing_fix():
    code = "g = [[0] * 3] * 3\ng[0][0] = 1\nprint(g)"
    f, _ = analyze(code)
    new = apply_edits(code, f[0].edits)
    assert run_code(new).stdout.strip() == "[[1, 0, 0], [0, 0, 0], [0, 0, 0]]"


def test_correct_code_is_not_flagged():
    assert diagnose("x = [1, 2, 3]\nprint(sum(x))")["verdict"] == "ok"


def test_sandbox_limits():
    assert run_code("while True: pass", timeout=1).timed_out
    assert "interdit" in run_code("import os").error_message
    assert run_code("open('/etc/passwd')").error_type == "NameError"


@pytest.mark.parametrize("ex", exercises.BANK, ids=lambda e: e["id"])
def test_bank_exercise_is_valid(ex):
    v = exercises.verify_exercise(ex)
    assert v["solution_passes"] and v["starter_fails"]


def test_generation_rejects_invalid_and_retries():
    class Fake:
        available = True
        calls = 0

        def json_complete(self, system, prompt, max_tokens=0):
            Fake.calls += 1
            bad = dict(statement_fr="x", starter="def f(x):\n    return x\n", solution="def f(x):\n    return x\n",
                       tests="def test_a():\n    assert f(1) == 1\n")  # le départ passe : invalide
            good = dict(statement_fr="x", starter="def f(x):\n    return x\n", solution="def f(x):\n    return x + 1\n",
                        tests="def test_a():\n    assert f(1) == 2\n")
            return bad if Fake.calls == 1 else good
    ex = exercises.generate("REF_COPY", "fr", client=Fake())
    assert ex and Fake.calls == 2 and exercises.verify_exercise(ex)["valid"]


def test_api_flow():
    sid = client.post("/api/students", json={"name": "Testeur"}).json()["id"]
    r = client.post("/api/diagnose", json={"code": CASES["REF_COPY"], "student_id": sid, "comment": "ma sauvegarde change"}).json()
    assert r["cause"]["id"] == "REF_COPY" and r["sources"]
    ex = client.post("/api/exercises/REF_COPY-1/submit", json={"code": exercises.BY_ID["REF_COPY-1"]["solution"], "student_id": sid}).json()
    assert ex["passed"]
    prof = client.get(f"/api/students/{sid}/profile").json()
    assert prof["totals"]["errors"] >= 1 and prof["totals"]["passed"] >= 1
    assert client.get("/api/teacher/dashboard").status_code == 401


def test_teacher_dashboard_and_lesson():
    assert client.post("/api/teacher/seed-demo", headers=PIN).json()["submissions"] > 30
    d = client.get("/api/teacher/dashboard", headers=PIN).json()
    assert d["n_submissions"] > 30 and d["clusters"]
    L = client.post("/api/teacher/lesson", json={"cid": "REF_COPY", "lang": "en"}, headers=PIN).json()
    assert L["quick_checks"][0]["answer"] == "[1, 2, 3]"
    client.delete("/api/teacher/demo", headers=PIN)


def test_translate_error_and_ui():
    t = client.post("/api/translate-error", json={"text": "IndexError: list index out of range", "lang": "fr"}).json()
    assert "indice" in t["explanation"]
    assert client.get("/").status_code == 200
