"""Persistance SQLite : étudiants, soumissions (base d'erreurs du groupe), exercices, maîtrise (révision espacée)."""
from __future__ import annotations

import os
import sqlite3
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LEITNER_DAYS = [0, 1, 3, 7, 14, 30]  # intervalle de révision selon la boîte (1..5)

_lock = threading.RLock()
_conn: sqlite3.Connection | None = None
_path: str | None = None

SCHEMA = """
CREATE TABLE IF NOT EXISTS students(id INTEGER PRIMARY KEY, name TEXT UNIQUE NOT NULL, grp TEXT DEFAULT '5IASD6-G2',
  is_demo INTEGER DEFAULT 0, created_at TEXT);
CREATE TABLE IF NOT EXISTS submissions(id INTEGER PRIMARY KEY, student_id INTEGER, code TEXT, error_text TEXT, comment TEXT,
  lang TEXT, cid TEXT, confidence REAL, verified TEXT, is_demo INTEGER DEFAULT 0, created_at TEXT);
CREATE TABLE IF NOT EXISTS attempts(id INTEGER PRIMARY KEY, student_id INTEGER, exercise_id TEXT, cid TEXT, passed INTEGER, created_at TEXT);
CREATE TABLE IF NOT EXISTS mastery(student_id INTEGER, cid TEXT, box INTEGER DEFAULT 1, due_at TEXT, errors INTEGER DEFAULT 0,
  passes INTEGER DEFAULT 0, PRIMARY KEY(student_id, cid));
CREATE TABLE IF NOT EXISTS feedback(id INTEGER PRIMARY KEY, student_id INTEGER, submission_id INTEGER, helpful INTEGER, created_at TEXT);
"""


def now() -> datetime:
    return datetime.now(timezone.utc)


def iso(d: datetime) -> str:
    return d.strftime("%Y-%m-%dT%H:%M:%S")


def conn() -> sqlite3.Connection:
    global _conn, _path
    path = os.environ.get("FAHAMEY_DB", str(ROOT / "data" / "fahameyai.db"))
    if _conn is None or path != _path:
        _conn = sqlite3.connect(path, check_same_thread=False)
        _conn.row_factory = sqlite3.Row
        _conn.executescript(SCHEMA)
        _path = path
    return _conn


def q(sql: str, args: tuple = (), one: bool = False):
    with _lock:
        cur = conn().execute(sql, args)
        rows = cur.fetchall()
        conn().commit()
    rows = [dict(r) for r in rows]
    return (rows[0] if rows else None) if one else rows


def execute(sql: str, args: tuple = ()) -> int:
    with _lock:
        cur = conn().execute(sql, args)
        conn().commit()
        return cur.lastrowid


# ---------------------------------------------------------------- étudiants
def upsert_student(name: str, group: str = "5IASD6-G2", demo: bool = False) -> dict:
    name = name.strip()[:60]
    row = q("SELECT * FROM students WHERE name=?", (name,), one=True)
    if row:
        return row
    sid = execute("INSERT INTO students(name,grp,is_demo,created_at) VALUES(?,?,?,?)",
                  (name, group, int(demo), iso(now())))
    return q("SELECT * FROM students WHERE id=?", (sid,), one=True)


def get_student(sid: int) -> dict | None:
    return q("SELECT * FROM students WHERE id=?", (sid,), one=True)


# ---------------------------------------------------------------- soumissions
def add_submission(student_id: int | None, code: str, error_text: str, comment: str, lang: str, cid: str | None,
                   confidence: float, verified: str, demo: bool = False, created_at: str | None = None) -> int:
    sid = execute(
        "INSERT INTO submissions(student_id,code,error_text,comment,lang,cid,confidence,verified,is_demo,created_at) VALUES(?,?,?,?,?,?,?,?,?,?)",
        (student_id, code, error_text, comment, lang, cid, confidence, verified, int(demo), created_at or iso(now())))
    if student_id and cid:
        record_error(student_id, cid)
    return sid


def record_error(student_id: int, cid: str) -> None:
    due = iso(now() + timedelta(days=LEITNER_DAYS[1]))
    q("INSERT INTO mastery(student_id,cid,box,due_at,errors,passes) VALUES(?,?,1,?,1,0) "
      "ON CONFLICT(student_id,cid) DO UPDATE SET errors=errors+1, box=1, due_at=?", (student_id, cid, due, due))


def record_attempt(student_id: int, exercise_id: str, cid: str, passed: bool) -> dict:
    execute("INSERT INTO attempts(student_id,exercise_id,cid,passed,created_at) VALUES(?,?,?,?,?)",
            (student_id, exercise_id, cid, int(passed), iso(now())))
    m = q("SELECT * FROM mastery WHERE student_id=? AND cid=?", (student_id, cid), one=True)
    box = (m["box"] if m else 1)
    box = min(box + 1, 5) if passed else 1
    due = iso(now() + timedelta(days=LEITNER_DAYS[box]))
    q("INSERT INTO mastery(student_id,cid,box,due_at,errors,passes) VALUES(?,?,?,?,0,?) "
      "ON CONFLICT(student_id,cid) DO UPDATE SET box=?, due_at=?, passes=passes+?",
      (student_id, cid, box, due, int(passed), box, due, int(passed)))
    return {"box": box, "due_at": due}


def solved_exercises(student_id: int) -> set[str]:
    return {r["exercise_id"] for r in q("SELECT DISTINCT exercise_id FROM attempts WHERE student_id=? AND passed=1", (student_id,))}


def profile(student_id: int) -> dict:
    mastery = q("SELECT * FROM mastery WHERE student_id=?", (student_id,))
    subs = q("SELECT id,cid,confidence,verified,lang,created_at,substr(code,1,160) AS code FROM submissions "
             "WHERE student_id=? ORDER BY id DESC LIMIT 15", (student_id,))
    attempts = q("SELECT exercise_id,cid,passed,created_at FROM attempts WHERE student_id=? ORDER BY id DESC LIMIT 15", (student_id,))
    total_attempts = q("SELECT COUNT(*) n, COALESCE(SUM(passed),0) ok FROM attempts WHERE student_id=?", (student_id,), one=True)
    today = iso(now())
    due = [m for m in mastery if m["due_at"] and m["due_at"] <= today]
    return {"mastery": mastery, "history": subs, "attempts": attempts, "due": due,
            "totals": {"errors": sum(m["errors"] for m in mastery), "attempts": total_attempts["n"],
                       "passed": total_attempts["ok"]}}


def weakest_classes(student_id: int) -> list[str]:
    rows = q("SELECT cid, errors, passes, box FROM mastery WHERE student_id=?", (student_id,))
    rows.sort(key=lambda r: (-(r["errors"] - r["passes"]), r["box"]))
    return [r["cid"] for r in rows if r["errors"] > r["passes"] or r["box"] < 3]


# ---------------------------------------------------------------- enseignant
def class_submissions(limit: int = 2000) -> list[dict]:
    return q("SELECT s.*, st.name AS student FROM submissions s LEFT JOIN students st ON st.id=s.student_id "
             "WHERE s.cid IS NOT NULL ORDER BY s.id DESC LIMIT ?", (limit,))


def clear_demo() -> None:
    q("DELETE FROM submissions WHERE is_demo=1")
    q("DELETE FROM mastery WHERE student_id IN (SELECT id FROM students WHERE is_demo=1)")
    q("DELETE FROM attempts WHERE student_id IN (SELECT id FROM students WHERE is_demo=1)")
    q("DELETE FROM students WHERE is_demo=1")
