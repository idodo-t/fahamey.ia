"""Bac à sable d'exécution du code étudiant.

Défense en profondeur (best effort) :
  1. processus séparé, mode isolé (-I), répertoire temporaire jetable, environnement vide ;
  2. limites de CPU, de mémoire, de taille de fichier et de processus (resource.setrlimit) ;
  3. délai maximal (timeout) avec arrêt du processus ;
  4. liste blanche d'imports et suppression d'open/exec/eval/compile dans le code étudiant.

IMPORTANT : ce n'est PAS une isolation de niveau sécurité. En production, exécutez
l'application dans le conteneur fourni (Dockerfile : utilisateur non-root, sans réseau).
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field

try:  # Unix uniquement (Linux/macOS) ; sous Windows seuls le timeout et la liste blanche d'imports s'appliquent
    import resource
except ImportError:  # pragma: no cover
    resource = None

TIMEOUT_S = float(os.environ.get("FAHAMEY_TIMEOUT", "5"))
MEM_BYTES = int(os.environ.get("FAHAMEY_MEM_MB", "256")) * 1024 * 1024
MAX_OUTPUT = 20_000
DEFAULT_STDIN = "5\n3\n2\n1\n4\n"

# Code exécuté dans le processus enfant : lit un JSON {code, stdin, tests} et renvoie un JSON.
_RUNNER = r'''
import sys, json, io, builtins, traceback, contextlib, importlib.abc, importlib.machinery

ALLOWED = {"math","random","time","copy","collections","itertools","functools","string","re",
           "typing","datetime","statistics","json","heapq","bisect","decimal","fractions",
           "operator","textwrap","dataclasses","enum","abc","numbers","array","pprint"}

payload = json.loads(sys.stdin.read())
code, stdin_text, tests = payload["code"], payload.get("stdin", ""), payload.get("tests")

real_import = builtins.__import__
def guarded_import(name, globals=None, locals=None, fromlist=(), level=0):
    root = name.split(".")[0]
    if level == 0 and root not in ALLOWED and root != "__main__":
        raise ImportError(f"import de '{root}' interdit dans le bac à sable")
    return real_import(name, globals, locals, fromlist, level)

safe_builtins = dict(vars(builtins))
for banned in ("open", "exec", "eval", "compile", "breakpoint", "help", "exit", "quit"):
    safe_builtins.pop(banned, None)
safe_builtins["__import__"] = guarded_import

def trace_info(exc, filename):
    tb = exc.__traceback__
    line = None
    while tb is not None:
        if tb.tb_frame.f_code.co_filename == filename:
            line = tb.tb_lineno
        tb = tb.tb_next
    if isinstance(exc, SyntaxError) and exc.lineno:
        line = exc.lineno
    return line

out_buf, err_buf = io.StringIO(), io.StringIO()
sys.stdin = io.StringIO(stdin_text)
result = {"ok": True, "error_type": None, "error_message": None, "line": None,
          "traceback": "", "warnings": [], "tests": None}
env = {"__name__": "__main__", "__builtins__": safe_builtins}

import warnings
with contextlib.redirect_stdout(out_buf), contextlib.redirect_stderr(err_buf):
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        try:
            compiled = compile(code, "<etudiant>", "exec")
            exec(compiled, env)
            if tests:
                tenv = dict(env)
                texec = compile(tests, "<tests>", "exec")
                exec(texec, tenv)
                res = []
                for name in sorted(k for k in tenv if k.startswith("test_") and callable(tenv[k])):
                    try:
                        tenv[name]()
                        res.append({"name": name, "passed": True, "message": ""})
                    except AssertionError as e:
                        res.append({"name": name, "passed": False, "message": str(e) or "assertion échouée"})
                    except BaseException as e:
                        res.append({"name": name, "passed": False, "message": f"{type(e).__name__}: {e}"})
                result["tests"] = res
        except SystemExit:
            pass
        except BaseException as e:
            result["ok"] = False
            result["error_type"] = type(e).__name__
            result["error_message"] = str(e)
            result["line"] = trace_info(e, "<etudiant>")
            result["traceback"] = "".join(traceback.format_exception(type(e), e, e.__traceback__))
    result["warnings"] = [f"{w.category.__name__}: {w.message}" for w in caught]

result["stdout"] = out_buf.getvalue()[:20000]
result["stderr"] = err_buf.getvalue()[:5000]
sys.__stdout__.write("\n@@FAHAMEY@@" + json.dumps(result))
'''


@dataclass
class RunResult:
    ok: bool = True
    timed_out: bool = False
    error_type: str | None = None
    error_message: str | None = None
    line: int | None = None
    traceback: str = ""
    stdout: str = ""
    stderr: str = ""
    warnings: list[str] = field(default_factory=list)
    tests: list[dict] | None = None

    @property
    def error_line(self) -> str:
        if self.error_type:
            return f"{self.error_type}: {self.error_message}"
        return ""

    def to_dict(self) -> dict:
        return {
            "ok": self.ok, "timed_out": self.timed_out, "error_type": self.error_type,
            "error_message": self.error_message, "line": self.line,
            "traceback": self.traceback, "stdout": self.stdout, "stderr": self.stderr,
            "warnings": self.warnings, "tests": self.tests,
        }


def _limits() -> None:  # exécuté dans l'enfant avant exec (Unix)
    resource.setrlimit(resource.RLIMIT_CPU, (int(TIMEOUT_S) + 1, int(TIMEOUT_S) + 1))
    resource.setrlimit(resource.RLIMIT_AS, (MEM_BYTES, MEM_BYTES))
    resource.setrlimit(resource.RLIMIT_FSIZE, (1_000_000, 1_000_000))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    try:
        resource.setrlimit(resource.RLIMIT_NPROC, (64, 64))
    except (ValueError, OSError):
        pass
    os.setsid()


def _child_env() -> dict:
    env = {"PYTHONHASHSEED": "0", "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}
    if os.name == "nt":  # Windows : Python a besoin de SystemRoot pour démarrer
        env["SystemRoot"] = os.environ.get("SystemRoot", r"C:\Windows")
    else:
        env["PATH"] = "/usr/bin:/bin"
    return env


def run_code(code: str, stdin: str | None = None, tests: str | None = None,
             timeout: float | None = None) -> RunResult:
    """Exécute `code` (et éventuellement des tests de type pytest) dans le bac à sable."""
    timeout = timeout or TIMEOUT_S
    if len(code) > 50_000:
        return RunResult(ok=False, error_type="ValueError", error_message="code trop long (> 50 000 caractères)")
    payload = json.dumps({"code": code, "stdin": DEFAULT_STDIN if stdin is None else stdin, "tests": tests})
    with tempfile.TemporaryDirectory(prefix="fahamey_") as tmp:
        try:
            proc = subprocess.run(
                [sys.executable, "-I", "-c", _RUNNER],
                input=payload, capture_output=True, text=True, timeout=timeout,
                cwd=tmp, env=_child_env(), encoding="utf-8", errors="replace",
                **({"preexec_fn": _limits} if resource else {}),
            )
        except subprocess.TimeoutExpired:
            return RunResult(ok=False, timed_out=True, error_type="TimeoutError",
                             error_message=f"exécution interrompue après {timeout:g} s (boucle infinie ?)")
    stdout = proc.stdout
    marker = "@@FAHAMEY@@"
    if marker not in stdout:
        msg = (proc.stderr or "le processus s'est arrêté brutalement (mémoire ou CPU dépassés ?)")[-500:]
        return RunResult(ok=False, error_type="SandboxError", error_message=msg)
    data = json.loads(stdout.split(marker, 1)[1])
    return RunResult(
        ok=data["ok"], error_type=data["error_type"], error_message=data["error_message"],
        line=data["line"], traceback=data["traceback"], stdout=data["stdout"][:MAX_OUTPUT],
        stderr=data["stderr"], warnings=data["warnings"], tests=data["tests"],
    )
