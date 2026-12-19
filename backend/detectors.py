"""Détecteurs symboliques (AST) des conceptions erronées + correctifs automatiques.

Chaque détecteur renvoie des `Finding` : classe de la taxonomie, ligne fautive, confiance,
preuve (FR/EN) et, quand c'est possible, une liste d'`edits` qui produisent la version
corrigée. Les corrections sont ensuite EXÉCUTÉES avant d'être affichées (voir tutor.py).
"""
from __future__ import annotations

import ast
import re
from dataclasses import dataclass, field

MUTATORS = {"append", "extend", "insert", "remove", "pop", "clear", "sort", "reverse", "add",
            "update", "discard", "setdefault", "popitem"}
NONE_RETURNING = {"sort", "append", "extend", "reverse", "insert", "remove", "clear", "add",
                  "update", "discard"}
STR_METHODS = {"upper", "lower", "strip", "lstrip", "rstrip", "replace", "title", "capitalize",
               "swapcase", "casefold"}

# (ligne, colonne octets, ligne fin, colonne fin, texte)  -- positions 1-indexées pour les lignes
Edit = tuple[int, int, int, int, str]


@dataclass
class Finding:
    cid: str
    line: int | None
    confidence: float
    evidence: dict
    edits: list[Edit] = field(default_factory=list)
    fix_note: dict | None = None

    def to_dict(self) -> dict:
        return {"cid": self.cid, "line": self.line, "confidence": self.confidence,
                "evidence": self.evidence, "auto_fix": bool(self.edits)}


def ev(fr: str, en: str) -> dict:
    return {"fr": fr, "en": en}


# ----------------------------------------------------------------------------- utilitaires
def apply_edits(source: str, edits: list[Edit]) -> str:
    """Applique des remplacements positionnels (offsets UTF-8 comme l'AST). Ordre inverse."""
    lines = [l.encode("utf8") for l in source.split("\n")]
    for (l1, c1, l2, c2, text) in sorted(set(edits), key=lambda e: (e[0], e[1]), reverse=True):
        t = text.encode("utf8")
        if l1 > len(lines):
            lines.append(b"")
        head = lines[l1 - 1][:c1]
        tail = lines[l2 - 1][c2:] if l2 - 1 < len(lines) else b""
        new = (head + t + tail).split(b"\n")
        lines[l1 - 1:l2] = new
    return "\n".join(l.decode("utf8") for l in lines)


def seg(source: str, node: ast.AST) -> str:
    return ast.get_source_segment(source, node) or ""


def node_edit(node: ast.AST, text: str) -> Edit:
    return (node.lineno, node.col_offset, node.end_lineno, node.end_col_offset, text)


def find_op(lines: list[str], left: ast.AST, right: ast.AST, op_regex: str):
    """Position de l'opérateur entre deux opérandes sur une même ligne."""
    if left.end_lineno != right.lineno:
        return None
    ln = left.end_lineno
    raw = lines[ln - 1].encode("utf8")
    a, b = left.end_col_offset, right.col_offset
    chunk = raw[a:b].decode("utf8", "ignore")
    m = re.search(op_regex, chunk)
    if not m:
        return None
    pre = len(chunk[:m.start()].encode("utf8"))
    mlen = len(chunk[m.start():m.end()].encode("utf8"))
    return ln, a + pre, a + pre + mlen, m.group(0)


def parents_map(tree: ast.AST) -> dict:
    return {child: parent for parent in ast.walk(tree) for child in ast.iter_child_nodes(parent)}


def body_indent(lines: list[str], func: ast.FunctionDef) -> tuple[int, int] | None:
    """(ligne d'insertion, indentation) du premier statement exécutable de la fonction."""
    stmts = func.body
    first = stmts[0]
    if first.lineno == func.lineno:
        return None
    if (isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant)
            and isinstance(first.value.value, str)):
        if len(stmts) == 1:
            return first.end_lineno + 1, first.col_offset
        nxt = stmts[1]
        return nxt.lineno, nxt.col_offset
    return first.lineno, first.col_offset


def walk_scope(nodes):
    """Parcourt des statements sans descendre dans les fonctions/classes imbriquées."""
    stack = list(nodes)
    while stack:
        n = stack.pop()
        yield n
        for c in ast.iter_child_nodes(n):
            if isinstance(c, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)):
                continue
            stack.append(c)


def is_mutable_expr(n: ast.AST) -> bool:
    if isinstance(n, (ast.List, ast.Dict, ast.Set, ast.ListComp, ast.DictComp, ast.SetComp)):
        return True
    return (isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
            and n.func.id in {"list", "dict", "set"})


def has_nested_mutable(n: ast.AST) -> bool:
    if isinstance(n, ast.List):
        return any(isinstance(e, (ast.List, ast.Dict, ast.Set)) for e in n.elts)
    if isinstance(n, ast.ListComp):
        return isinstance(n.elt, (ast.List, ast.Dict, ast.Set, ast.ListComp))
    if isinstance(n, ast.Dict):
        return any(isinstance(v, (ast.List, ast.Dict, ast.Set)) for v in n.values)
    return False


def add_import(source: str, module: str) -> list[Edit]:
    if re.search(rf"^\s*import\s+{module}\b", source, re.M):
        return []
    return [(1, 0, 1, 0, f"import {module}\n")]


# ----------------------------------------------------------------------------- détecteurs
def detect_ref_copy(tree, source, lines) -> list[Finding]:
    out: list[Finding] = []
    scopes = [tree.body] + [f.body for f in ast.walk(tree) if isinstance(f, (ast.FunctionDef,))]
    for body in scopes:
        nodes = list(walk_scope(body))
        mutable_defs: dict[str, ast.AST] = {}
        for n in sorted([x for x in nodes if isinstance(x, ast.Assign)], key=lambda x: x.lineno):
            if len(n.targets) == 1 and isinstance(n.targets[0], ast.Name):
                tgt = n.targets[0].id
                v = n.value
                if is_mutable_expr(v):
                    mutable_defs[tgt] = v
                # --- b = a (alias d'un mutable)
                if isinstance(v, ast.Name) and v.id in mutable_defs and v.id != tgt:
                    src_name = v.id
                    mutated_b = [m for m in nodes if getattr(m, "lineno", 0) > n.lineno and _mutates(m, tgt)]
                    mutated_a = [m for m in nodes if getattr(m, "lineno", 0) > n.lineno and _mutates(m, src_name)]
                    if mutated_b or mutated_a:
                        nested = has_nested_mutable(mutable_defs[src_name])
                        who = tgt if mutated_b else src_name
                        other = src_name if mutated_b else tgt
                        edits = [node_edit(v, f"copy.deepcopy({src_name})" if nested else f"{src_name}.copy()")]
                        if nested:
                            edits += add_import(source, "copy")
                        out.append(Finding(
                            "REF_COPY", n.lineno, 0.93,
                            ev(f"`{tgt} = {src_name}` ne copie pas la liste : `{tgt}` et `{src_name}` désignent le même objet, "
                               f"et `{who}` est modifié plus loin, ce qui change aussi `{other}`.",
                               f"`{tgt} = {src_name}` does not copy the list: `{tgt}` and `{src_name}` are the same object, "
                               f"and `{who}` is modified later, which also changes `{other}`."),
                            edits))
                # --- copie superficielle d'une structure imbriquée puis mutation interne
                if _is_shallow_copy(v):
                    base = _shallow_base(v)
                    if base in mutable_defs and has_nested_mutable(mutable_defs[base]):
                        inner = [m for m in nodes if getattr(m, "lineno", 0) > n.lineno and _mutates_inner(m, tgt)]
                        if inner:
                            out.append(Finding(
                                "REF_COPY", n.lineno, 0.88,
                                ev(f"Copie superficielle : `{tgt}` duplique la liste externe mais partage les sous-listes de `{base}`.",
                                   f"Shallow copy: `{tgt}` duplicates the outer list but shares `{base}`'s inner lists."),
                                [node_edit(v, f"copy.deepcopy({base})")] + add_import(source, "copy")))
    # --- [[0]*3]*3
    for n in ast.walk(tree):
        if (isinstance(n, ast.BinOp) and isinstance(n.op, ast.Mult) and isinstance(n.left, ast.List)
                and len(n.left.elts) == 1 and (isinstance(n.left.elts[0], (ast.List, ast.Dict, ast.ListComp))
                     or (isinstance(n.left.elts[0], ast.BinOp) and isinstance(n.left.elts[0].op, ast.Mult)
                         and isinstance(n.left.elts[0].left, ast.List)))):
            elt = seg(source, n.left.elts[0])
            times = seg(source, n.right)
            out.append(Finding(
                "REF_COPY", n.lineno, 0.9,
                ev(f"`[{elt}] * {times}` répète {times} fois la même sous-liste (même référence) : modifier une ligne les modifie toutes.",
                   f"`[{elt}] * {times}` repeats the same inner list {times} times (same reference): changing one row changes them all."),
                [node_edit(n, f"[{elt} for _ in range({times})]")]))
    return out


def _mutates(n: ast.AST, name: str) -> bool:
    if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in MUTATORS:
        return isinstance(n.func.value, ast.Name) and n.func.value.id == name
    if isinstance(n, ast.Assign):
        return any(isinstance(t, ast.Subscript) and isinstance(t.value, ast.Name) and t.value.id == name for t in n.targets)
    if isinstance(n, ast.AugAssign):
        return isinstance(n.target, ast.Name) and n.target.id == name and isinstance(n.op, ast.Add) or (
            isinstance(n.target, ast.Subscript) and isinstance(n.target.value, ast.Name) and n.target.value.id == name)
    if isinstance(n, ast.Delete):
        return any(isinstance(t, ast.Subscript) and isinstance(t.value, ast.Name) and t.value.id == name for t in n.targets)
    return False


def _mutates_inner(n: ast.AST, name: str) -> bool:
    def is_inner(t):
        return (isinstance(t, ast.Subscript) and isinstance(t.value, ast.Subscript)
                and isinstance(t.value.value, ast.Name) and t.value.value.id == name)
    if isinstance(n, ast.Assign):
        return any(is_inner(t) for t in n.targets)
    if isinstance(n, ast.AugAssign):
        return is_inner(n.target)
    if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in MUTATORS:
        v = n.func.value
        return isinstance(v, ast.Subscript) and isinstance(v.value, ast.Name) and v.value.id == name
    return False


def _is_shallow_copy(v: ast.AST) -> bool:
    if isinstance(v, ast.Call) and isinstance(v.func, ast.Attribute) and v.func.attr == "copy" and isinstance(v.func.value, ast.Name):
        return True
    if isinstance(v, ast.Call) and isinstance(v.func, ast.Name) and v.func.id == "list" and len(v.args) == 1 and isinstance(v.args[0], ast.Name):
        return True
    return isinstance(v, ast.Subscript) and isinstance(v.value, ast.Name) and isinstance(v.slice, ast.Slice)


def _shallow_base(v: ast.AST) -> str | None:
    if isinstance(v, ast.Call) and isinstance(v.func, ast.Attribute):
        return v.func.value.id
    if isinstance(v, ast.Call):
        return v.args[0].id
    return v.value.id


def detect_scope(tree, source, lines) -> list[Finding]:
    out: list[Finding] = []
    module_names = set()
    for n in walk_scope(tree.body):
        if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store):
            module_names.add(n.id)
    funcs = [f for f in ast.walk(tree) if isinstance(f, ast.FunctionDef)]
    in_func_names: dict[str, set[str]] = {}
    for f in funcs:
        params = {a.arg for a in f.args.args + f.args.kwonlyargs + f.args.posonlyargs}
        if f.args.vararg:
            params.add(f.args.vararg.arg)
        if f.args.kwarg:
            params.add(f.args.kwarg.arg)
        declared = {n for g in walk_scope(f.body) if isinstance(g, (ast.Global, ast.Nonlocal)) for n in g.names}
        stores: dict[str, list[ast.AST]] = {}
        loads: dict[str, list[ast.AST]] = {}
        for n in walk_scope(f.body):
            if isinstance(n, ast.Name):
                (stores if isinstance(n.ctx, ast.Store) else loads).setdefault(n.id, []).append(n)
        in_func_names[f.name] = set(stores)
        for name, st in stores.items():
            if name not in module_names or name in params or name in declared:
                continue
            first_store = min(s.lineno for s in st)
            aug = [n for n in walk_scope(f.body) if isinstance(n, ast.AugAssign) and isinstance(n.target, ast.Name) and n.target.id == name]
            read_before = [l for l in loads.get(name, []) if l.lineno <= first_store]
            if aug or read_before:
                line = (aug[0].lineno if aug else read_before[0].lineno)
                conf, what_fr, what_en = 0.95, "lit puis réaffecte", "reads then rebinds"
            else:
                after = [n for n in walk_scope(tree.body) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)
                         and n.id == name and n.lineno > f.end_lineno]
                if not after:
                    continue
                line, conf, what_fr, what_en = st[0].lineno, 0.6, "affecte", "assigns"
            ins = body_indent(lines, f)
            edits = []
            if ins:
                edits = [(ins[0], 0, ins[0], 0, " " * ins[1] + f"global {name}\n")]
            out.append(Finding(
                "SCOPE", line, conf,
                ev(f"La fonction `{f.name}` {what_fr} `{name}`, une variable du programme principal, sans la déclarer `global` : "
                   f"Python la traite comme une variable locale.",
                   f"Function `{f.name}` {what_en} `{name}`, a module-level variable, without declaring it `global`: "
                   f"Python treats it as local."),
                edits,
                ev("Correction minimale : `global`. Mieux : passer la valeur en paramètre et la retourner.",
                   "Minimal fix: `global`. Better: pass the value in as a parameter and return it.")))
    return out


def detect_off_by_one(tree, source, lines) -> list[Finding]:
    out: list[Finding] = []

    def uses_direct(body, seqname, var):
        for n in ast.walk(ast.Module(body=body, type_ignores=[])):
            if (isinstance(n, ast.Subscript) and isinstance(n.value, ast.Name) and n.value.id == seqname
                    and isinstance(n.slice, ast.Name) and n.slice.id == var):
                return True
        return False

    for n in ast.walk(tree):
        if (isinstance(n, ast.For) and isinstance(n.iter, ast.Call) and isinstance(n.iter.func, ast.Name)
                and n.iter.func.id == "range" and isinstance(n.target, ast.Name)):
            args = n.iter.args
            stop = args[-1] if args else None
            if (isinstance(stop, ast.BinOp) and isinstance(stop.op, ast.Add) and isinstance(stop.right, ast.Constant)
                    and stop.right.value == 1 and isinstance(stop.left, ast.Call) and isinstance(stop.left.func, ast.Name)
                    and stop.left.func.id == "len" and isinstance(stop.left.args[0], ast.Name)):
                seqname = stop.left.args[0].id
                if uses_direct(n.body, seqname, n.target.id):
                    out.append(Finding(
                        "OFF_BY_ONE", n.lineno, 0.95,
                        ev(f"`range(len({seqname}) + 1)` atteint l'indice {'{'}len{'}'} qui n'existe pas : les indices de `{seqname}` vont de 0 à len-1.",
                           f"`range(len({seqname}) + 1)` reaches index len, which does not exist: `{seqname}`'s indices run from 0 to len-1."),
                        [node_edit(n.iter, f"range(len({seqname}))")]))
            # range(1, len(X)) avec X[i] et sans X[0] / i-1
            elif (len(args) == 2 and isinstance(args[0], ast.Constant) and args[0].value == 1
                  and isinstance(args[1], ast.Call) and isinstance(args[1].func, ast.Name) and args[1].func.id == "len"
                  and isinstance(args[1].args[0], ast.Name)):
                seqname = args[1].args[0].id
                src_all = source
                if uses_direct(n.body, seqname, n.target.id) and f"{seqname}[0]" not in src_all and f"{n.target.id} - 1" not in src_all and f"{n.target.id}-1" not in src_all:
                    out.append(Finding(
                        "OFF_BY_ONE", n.lineno, 0.5,
                        ev(f"`range(1, len({seqname}))` démarre à l'indice 1 : le premier élément `{seqname}[0]` est ignoré.",
                           f"`range(1, len({seqname}))` starts at index 1: the first item `{seqname}[0]` is skipped."),
                        [node_edit(n.iter, f"range(len({seqname}))")]))
        if isinstance(n, ast.While) and isinstance(n.test, ast.Compare) and len(n.test.ops) == 1 and isinstance(n.test.ops[0], ast.LtE):
            r = n.test.comparators[0]
            if (isinstance(r, ast.Call) and isinstance(r.func, ast.Name) and r.func.id == "len"
                    and isinstance(r.args[0], ast.Name) and isinstance(n.test.left, ast.Name)):
                seqname, var = r.args[0].id, n.test.left.id
                if uses_direct(n.body, seqname, var):
                    pos = find_op(lines, n.test.left, r, r"<=")
                    out.append(Finding(
                        "OFF_BY_ONE", n.lineno, 0.93,
                        ev(f"`while {var} <= len({seqname})` laisse `{var}` valoir len({seqname}), un indice hors de la liste : il faut `<`.",
                           f"`while {var} <= len({seqname})` lets `{var}` equal len({seqname}), an index outside the list: use `<`."),
                        [(pos[0], pos[1], pos[0], pos[2], "<")] if pos else []))
        if (isinstance(n, ast.Subscript) and isinstance(n.value, ast.Name) and isinstance(n.slice, ast.Call)
                and isinstance(n.slice.func, ast.Name) and n.slice.func.id == "len" and len(n.slice.args) == 1
                and isinstance(n.slice.args[0], ast.Name) and n.slice.args[0].id == n.value.id):
            out.append(Finding(
                "OFF_BY_ONE", n.lineno, 0.92,
                ev(f"`{n.value.id}[len({n.value.id})]` est hors limites : le dernier indice est len-1 (ou -1).",
                   f"`{n.value.id}[len({n.value.id})]` is out of range: the last index is len-1 (or -1)."),
                [node_edit(n.slice, "-1")]))
    return out


_COND_RE = re.compile(r"^(\s*)(if|elif|while)\b(.*?):\s*(#.*)?$")


def single_eq_positions(cond: str) -> list[int]:
    pos = []
    depth_str = None
    i = 0
    while i < len(cond):
        ch = cond[i]
        if depth_str:
            if ch == depth_str:
                depth_str = None
        elif ch in "'\"":
            depth_str = ch
        elif ch == "=":
            prev = cond[i - 1] if i else ""
            nxt = cond[i + 1] if i + 1 < len(cond) else ""
            if nxt == "=":
                i += 2
                continue
            if prev not in "=!<>:" :
                pos.append(i)
        i += 1
    return pos


def detect_assign_eq(tree, source, lines, syntax_error: bool) -> list[Finding]:
    out: list[Finding] = []
    for idx, text in enumerate(lines, start=1):
        m = _COND_RE.match(text)
        if not m:
            continue
        cond_start = m.start(3)
        for p in single_eq_positions(m.group(3)):
            col = len(text[:cond_start + p].encode("utf8"))
            out.append(Finding(
                "ASSIGN_EQ", idx, 0.97,
                ev("Dans une condition on compare avec `==` ; `=` est l'opérateur d'affectation.",
                   "In a condition you compare with `==`; `=` is the assignment operator."),
                [(idx, col, idx, col + 1, "==")]))
    if tree is not None:
        for n in ast.walk(tree):
            if (isinstance(n, ast.Expr) and isinstance(n.value, ast.Compare) and len(n.value.ops) == 1
                    and isinstance(n.value.ops[0], ast.Eq) and isinstance(n.value.left, ast.Name)):
                c = n.value
                pos = find_op(lines, c.left, c.comparators[0], r"==")
                out.append(Finding(
                    "ASSIGN_EQ", n.lineno, 0.85,
                    ev(f"`{seg(source, n)}` compare mais ne range rien : la ligne n'a aucun effet. Pour affecter, écrire `{c.left.id} = ...`.",
                       f"`{seg(source, n)}` compares but stores nothing: the line has no effect. To assign, write `{c.left.id} = ...`."),
                    [(pos[0], pos[1], pos[0], pos[2], "=")] if pos else []))
    return out


def detect_mut_default(tree, source, lines) -> list[Finding]:
    out: list[Finding] = []
    for f in ast.walk(tree):
        if not isinstance(f, ast.FunctionDef):
            continue
        pos_args = f.args.posonlyargs + f.args.args
        pairs = list(zip(pos_args[len(pos_args) - len(f.args.defaults):], f.args.defaults))
        pairs += [(a, d) for a, d in zip(f.args.kwonlyargs, f.args.kw_defaults) if d is not None]
        for arg, d in pairs:
            if not is_mutable_expr(d):
                continue
            mutated = any(_mutates(n, arg.arg) for n in walk_scope(f.body))
            ins = body_indent(lines, f)
            edits = []
            if ins:
                orig = seg(source, d)
                edits = [node_edit(d, "None"),
                         (ins[0], 0, ins[0], 0,
                          " " * ins[1] + f"if {arg.arg} is None:\n" + " " * (ins[1] + 4) + f"{arg.arg} = {orig}\n")]
            out.append(Finding(
                "MUT_DEFAULT", d.lineno, 0.92 if mutated else 0.75,
                ev(f"La valeur par défaut `{seg(source, d)}` de `{arg.arg}` est créée une seule fois, à la définition de `{f.name}` : "
                   f"elle est partagée entre tous les appels.",
                   f"The default `{seg(source, d)}` for `{arg.arg}` is created once, when `{f.name}` is defined: "
                   f"it is shared by every call."),
                edits))
    return out


def detect_type_input(tree, source, lines) -> list[Finding]:
    out: list[Finding] = []
    par = parents_map(tree)
    str_names: dict[str, ast.Call] = {}
    for n in ast.walk(tree):
        if (isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name)
                and isinstance(n.value, ast.Call) and isinstance(n.value.func, ast.Name) and n.value.func.id == "input"):
            str_names[n.targets[0].id] = n.value
    num = (int, float)
    seen: set[str] = set()
    for n in ast.walk(tree):
        use = None
        if isinstance(n, ast.BinOp) and isinstance(n.op, (ast.Add, ast.Sub, ast.Mult, ast.Div, ast.FloorDiv, ast.Mod, ast.Pow)):
            for a, b in ((n.left, n.right), (n.right, n.left)):
                if isinstance(a, ast.Name) and a.id in str_names and isinstance(b, ast.Constant) and isinstance(b.value, num) and not isinstance(b.value, bool):
                    use = (a.id, n, 0.95 if isinstance(n.op, (ast.Add, ast.Sub, ast.Div)) else 0.8, isinstance(b.value, float))
        elif isinstance(n, ast.Compare) and isinstance(n.left, ast.Name) and n.left.id in str_names:
            c = n.comparators[0]
            if isinstance(c, ast.Constant) and isinstance(c.value, num) and not isinstance(c.value, bool):
                ordering = any(isinstance(o, (ast.Lt, ast.Gt, ast.LtE, ast.GtE)) for o in n.ops)
                use = (n.left.id, n, 0.9 if ordering else 0.8, isinstance(c.value, float))
        elif isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "range":
            for a in n.args:
                if isinstance(a, ast.Name) and a.id in str_names:
                    use = (a.id, n, 0.92, False)
        elif (isinstance(n, ast.BinOp) and isinstance(n.op, ast.Add)
              and isinstance(n.left, ast.Constant) and isinstance(n.left.value, str) and isinstance(n.right, ast.Constant)
              and isinstance(n.right.value, num)):
            out.append(Finding("TYPE_INPUT", n.lineno, 0.85,
                               ev("On ne peut pas additionner un texte et un nombre : il faut convertir l'un des deux.",
                                  "You can't add text and a number: convert one of them.")))
        if use and use[0] not in seen:
            name, node, conf, is_float = use
            call = str_names[name]
            conv = "float" if is_float else "int"
            seen.add(name)
            out.append(Finding(
                "TYPE_INPUT", node.lineno, conf,
                ev(f"`{name}` vient de `input()` : c'est un texte (str), pas un nombre. Il faut le convertir avant de calculer ou de comparer.",
                   f"`{name}` comes from `input()`: it is text (str), not a number. Convert it before computing or comparing."),
                [node_edit(call, f"{conv}({seg(source, call)})")]))
    return out


def detect_mod_iter(tree, source, lines) -> list[Finding]:
    out: list[Finding] = []
    for n in ast.walk(tree):
        if not isinstance(n, ast.For):
            continue
        name = None
        if isinstance(n.iter, ast.Name):
            name = n.iter.id
        if not name:
            continue
        mod = None
        for b in ast.walk(ast.Module(body=n.body, type_ignores=[])):
            if (isinstance(b, ast.Call) and isinstance(b.func, ast.Attribute) and b.func.attr in {"remove", "pop", "insert", "append", "extend", "clear"}
                    and isinstance(b.func.value, ast.Name) and b.func.value.id == name):
                mod = b
            if isinstance(b, ast.Delete) and any(isinstance(t, ast.Subscript) and isinstance(t.value, ast.Name) and t.value.id == name for t in b.targets):
                mod = b
        if mod is None:
            continue
        has_exit = any(isinstance(b, (ast.Break, ast.Return)) for b in ast.walk(ast.Module(body=n.body, type_ignores=[])))
        out.append(Finding(
            "MOD_ITER", mod.lineno, 0.6 if has_exit else 0.92,
            ev(f"`{name}` est modifiée pendant que la boucle la parcourt : les éléments glissent et certains sont sautés.",
               f"`{name}` is modified while the loop walks through it: items shift and some get skipped."),
            [node_edit(n.iter, f"{name}[:]")]))
    return out


def detect_is_eq(tree, source, lines) -> list[Finding]:
    out: list[Finding] = []
    for n in ast.walk(tree):
        if not isinstance(n, ast.Compare):
            continue
        operands = [n.left] + n.comparators
        for i, op in enumerate(n.ops):
            if not isinstance(op, (ast.Is, ast.IsNot)):
                continue
            a, b = operands[i], operands[i + 1]

            def literal(x):
                return ((isinstance(x, ast.Constant) and isinstance(x.value, (str, int, float, bytes))
                         and not isinstance(x.value, bool)) or isinstance(x, (ast.List, ast.Dict, ast.Tuple, ast.Set)))
            if literal(a) or literal(b):
                neg = isinstance(op, ast.IsNot)
                pos = find_op(lines, a, b, r"\bis\s+not\b" if neg else r"\bis\b")
                out.append(Finding(
                    "IS_EQ", n.lineno, 0.96,
                    ev("`is` teste si deux noms désignent le MÊME objet ; pour comparer des valeurs il faut `==` (ou `!=`).",
                       "`is` tests whether two names refer to the SAME object; to compare values use `==` (or `!=`)."),
                    [(pos[0], pos[1], pos[0], pos[2], "!=" if neg else "==")] if pos else []))
    return out


def detect_ret_print(tree, source, lines) -> list[Finding]:
    out: list[Finding] = []
    par = parents_map(tree)
    for f in ast.walk(tree):
        if not isinstance(f, ast.FunctionDef):
            continue
        scope = list(walk_scope(f.body))
        if any(isinstance(n, (ast.Return, ast.Yield, ast.YieldFrom)) and (not isinstance(n, ast.Return) or n.value is not None) for n in scope):
            continue
        prints = [n for n in scope if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "print"]
        if not prints:
            continue
        used = False
        for c in ast.walk(tree):
            if isinstance(c, ast.Call) and isinstance(c.func, ast.Name) and c.func.id == f.name:
                p = par.get(c)
                if not isinstance(p, ast.Expr):
                    used = True
        if not used:
            continue
        edits = []
        for pr in _tail_prints(f.body):
            if len(pr.value.args) == 1 and not pr.value.keywords:
                edits.append(node_edit(pr, "return " + seg(source, pr.value.args[0])))
        out.append(Finding(
            "RET_PRINT", prints[0].lineno, 0.9,
            ev(f"`{f.name}` affiche son résultat avec `print` mais ne le renvoie pas (`return`) : le code qui l'appelle reçoit `None`.",
               f"`{f.name}` displays its result with `print` but does not `return` it: the calling code receives `None`."),
            edits))
    return out


def _tail_prints(stmts) -> list:
    if not stmts:
        return []
    last = stmts[-1]
    if isinstance(last, ast.Expr) and isinstance(last.value, ast.Call) and isinstance(last.value.func, ast.Name) and last.value.func.id == "print":
        return [last]
    if isinstance(last, ast.If):
        return _tail_prints(last.body) + _tail_prints(last.orelse)
    return []


def detect_inplace(tree, source, lines) -> list[Finding]:
    out: list[Finding] = []
    str_names = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name):
            v = n.value
            if (isinstance(v, ast.Constant) and isinstance(v.value, str)) or isinstance(v, ast.JoinedStr) or (
                    isinstance(v, ast.Call) and isinstance(v.func, ast.Name) and v.func.id in {"input", "str"}):
                str_names.add(n.targets[0].id)
    for n in ast.walk(tree):
        if (isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name)
                and isinstance(n.value, ast.Call) and isinstance(n.value.func, ast.Attribute)
                and n.value.func.attr in NONE_RETURNING and isinstance(n.value.func.value, ast.Name)):
            call = n.value
            recv, meth, tgt = call.func.value.id, call.func.attr, n.targets[0].id
            fr = (f"`{meth}()` modifie `{recv}` sur place et renvoie `None` : `{tgt} = {recv}.{meth}(...)` range `None` dans `{tgt}`.")
            en = (f"`{meth}()` changes `{recv}` in place and returns `None`: `{tgt} = {recv}.{meth}(...)` stores `None` in `{tgt}`.")
            if meth == "sort" and tgt != recv:
                parts = [seg(source, a) for a in call.args] + [seg(source, k) for k in call.keywords]
                new = f"{tgt} = sorted({', '.join([recv] + parts)})"
            else:
                new = seg(source, call)
            out.append(Finding("INPLACE", n.lineno, 0.95, ev(fr, en), [node_edit(n, new)]))
        if (isinstance(n, ast.Expr) and isinstance(n.value, ast.Call) and isinstance(n.value.func, ast.Attribute)
                and n.value.func.attr in STR_METHODS and isinstance(n.value.func.value, ast.Name)):
            recv = n.value.func.value.id
            conf = 0.85 if recv in str_names else 0.55
            out.append(Finding(
                "INPLACE", n.lineno, conf,
                ev(f"Les chaînes sont immuables : `{recv}.{n.value.func.attr}()` renvoie une NOUVELLE chaîne, ignorée ici. `{recv}` n'a pas changé.",
                   f"Strings are immutable: `{recv}.{n.value.func.attr}()` returns a NEW string, ignored here. `{recv}` is unchanged."),
                [(n.lineno, n.col_offset, n.lineno, n.col_offset, f"{recv} = ")]))
        if (isinstance(n, ast.Expr) and isinstance(n.value, ast.Call) and isinstance(n.value.func, ast.Name)
                and n.value.func.id == "sorted" and n.value.args and isinstance(n.value.args[0], ast.Name)):
            recv = n.value.args[0].id
            out.append(Finding(
                "INPLACE", n.lineno, 0.85,
                ev(f"`sorted({recv})` renvoie une nouvelle liste triée, ignorée ici : `{recv}` n'a pas changé.",
                   f"`sorted({recv})` returns a new sorted list, ignored here: `{recv}` is unchanged."),
                [(n.lineno, n.col_offset, n.lineno, n.col_offset, f"{recv} = ")]))
        if (isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "print" and len(n.args) == 1
                and isinstance(n.args[0], ast.Call) and isinstance(n.args[0].func, ast.Attribute)
                and n.args[0].func.attr in {"sort", "append", "reverse", "extend", "insert"}):
            m = n.args[0].func
            out.append(Finding(
                "INPLACE", n.lineno, 0.85,
                ev(f"`{m.attr}()` renvoie `None` : `print` affichera `None`. Appelle-la sur sa propre ligne puis affiche la liste.",
                   f"`{m.attr}()` returns `None`: `print` will show `None`. Call it on its own line, then print the list.")))
    return out


# ----------------------------------------------------------------------------- orchestration
_RUNTIME_PRIORS = [
    (r"UnboundLocalError", {"SCOPE": 0.9}),
    (r"NameError: name '(\w+)' is not defined|^NameError", {"SCOPE": 0.3}),
    (r"can only concatenate str|unsupported operand type\(s\).*'str'|not supported between instances of 'str' and 'int'|'str' and 'int'|must be str, not int|cannot be interpreted as an integer",
     {"TYPE_INPUT": 0.7}),
    (r"'NoneType'", {"RET_PRINT": 0.35, "INPLACE": 0.35}),
    (r"IndexError", {"OFF_BY_ONE": 0.5}),
    (r"SyntaxError", {"ASSIGN_EQ": 0.3}),
    (r"SyntaxWarning.*(is|literal)", {"IS_EQ": 0.8}),
    (r"RuntimeError.*(changed size)", {"MOD_ITER": 0.8}),
]


def runtime_priors(error_text: str) -> dict[str, float]:
    pri: dict[str, float] = {}
    for rx, d in _RUNTIME_PRIORS:
        if re.search(rx, error_text, re.I | re.M):
            for k, v in d.items():
                pri[k] = max(pri.get(k, 0), v)
    return pri


def analyze(code: str, error_text: str = "") -> tuple[list[Finding], bool]:
    """Retourne (findings triés, code_syntaxiquement_valide)."""
    lines = code.split("\n")
    try:
        tree = ast.parse(code)
        valid = True
    except SyntaxError:
        tree, valid = None, False
    findings: list[Finding] = detect_assign_eq(tree, code, lines, not valid)
    if tree is not None:
        for det in (detect_ref_copy, detect_scope, detect_off_by_one, detect_mut_default, detect_type_input,
                    detect_mod_iter, detect_is_eq, detect_ret_print, detect_inplace):
            try:
                findings += det(tree, code, lines)
            except Exception:  # un détecteur défaillant ne doit jamais bloquer le tuteur
                continue
    findings.sort(key=lambda f: (-f.confidence, f.line or 0))
    return findings, valid
