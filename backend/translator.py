"""Traduction pédagogique des messages d'erreur Python (anglais -> explication FR/EN + conseil)."""
from __future__ import annotations

import re

# (regex, explication FR, explication EN, conseil FR, conseil EN, notion technique FR/EN)
RULES = [
    (r"UnboundLocalError: .*variable '(\w+)'",
     "La variable « {0} » est utilisée dans la fonction avant d'avoir reçu une valeur : Python la considère locale à la fonction.",
     "Variable “{0}” is used in the function before it has a value: Python treats it as local to the function.",
     "Passe-la en paramètre et retourne le résultat, ou déclare `global {0}`.", "Pass it as a parameter and return the result, or declare `global {0}`."),
    (r"NameError: name '(\w+)' is not defined",
     "Le nom « {0} » n'existe pas à cet endroit : faute de frappe, variable pas encore créée, ou créée dans une autre portée (une fonction).",
     "The name “{0}” does not exist here: typo, not created yet, or created in another scope (a function).",
     "Vérifie l'orthographe et où la variable est créée.", "Check the spelling and where the variable is created."),
    (r"TypeError: can only concatenate str \(not \"(\w+)\"\) to str",
     "On essaie d'ajouter un nombre (type {0}) à du texte. Python ne convertit pas automatiquement.",
     "You're adding a number ({0}) to text. Python does not convert automatically.",
     "Convertis avec int(...) ou str(...).", "Convert with int(...) or str(...)."),
    (r"TypeError: unsupported operand type\(s\) for ([^:]+): '(\w+)' and '(\w+)'",
     "L'opérateur {0} ne fonctionne pas entre un « {1} » et un « {2} ».",
     "Operator {0} does not work between a “{1}” and a “{2}”.",
     "Si l'un est NoneType, une fonction n'a pas renvoyé de valeur (return manquant). Si l'un est str, convertis-le.",
     "If one is NoneType, a function returned nothing (missing return). If one is str, convert it."),
    (r"TypeError: '(<|>|<=|>=)' not supported between instances of '(\w+)' and '(\w+)'",
     "Impossible de comparer ({0}) un « {1} » et un « {2} ».",
     "Cannot compare ({0}) a “{1}” and a “{2}”.",
     "Convertis les deux au même type avant de comparer.", "Convert both to the same type before comparing."),
    (r"TypeError: '(\w+)' object is not subscriptable",
     "On utilise des crochets [ ] sur un objet de type « {0} » qui ne sait pas les gérer.",
     "You use brackets [ ] on a “{0}” object, which does not support them.",
     "Si c'est NoneType, une méthode en place (sort, append…) ou une fonction sans return a donné None.",
     "If it's NoneType, an in-place method (sort, append…) or a function without return produced None."),
    (r"TypeError: '(\w+)' object is not iterable",
     "On essaie de parcourir un objet de type « {0} » avec une boucle ou une fonction qui attend une séquence.",
     "You try to loop over a “{0}” object, which is not a sequence.",
     "Vérifie ce que renvoie la fonction : peut-être None ou un nombre.", "Check what the function returns: maybe None or a number."),
    (r"TypeError: '(\w+)' object cannot be interpreted as an integer",
     "Une fonction (comme range) attend un entier mais reçoit un « {0} ».",
     "A function (like range) expects an integer but received a “{0}”.",
     "Utilise int(...) sur la valeur, surtout si elle vient de input().", "Use int(...) on the value, especially if it comes from input()."),
    (r"TypeError: (\w+)\(\) takes (\d+) positional arguments? but (\d+) (?:was|were) given",
     "La fonction {0} attend {1} argument(s) mais en reçoit {2}.", "Function {0} expects {1} argument(s) but got {2}.",
     "Compare l'appel avec la définition (def).", "Compare the call with the definition (def)."),
    (r"IndexError: (list|string|tuple) index out of range",
     "Tu demandes un indice qui n'existe pas dans cette séquence. Pour n éléments, les indices vont de 0 à n-1.",
     "You ask for an index that does not exist. For n items, indices run from 0 to n-1.",
     "Vérifie les bornes de ta boucle et le cas d'une liste vide.", "Check your loop bounds and the empty-list case."),
    (r"KeyError: (.+)",
     "La clé {0} n'existe pas dans le dictionnaire.", "The key {0} does not exist in the dictionary.",
     "Utilise `d.get(cle)` ou teste `cle in d` avant.", "Use `d.get(key)` or test `key in d` first."),
    (r"ValueError: invalid literal for int\(\) with base 10: (.+)",
     "Le texte {0} ne représente pas un entier valide.", "The text {0} is not a valid integer.",
     "Vérifie la saisie ; utilise try/except ValueError.", "Check the input; use try/except ValueError."),
    (r"ZeroDivisionError",
     "Division par zéro : le diviseur vaut 0.", "Division by zero: the divisor is 0.",
     "Teste le diviseur avant de diviser.", "Test the divisor before dividing."),
    (r"AttributeError: '(\w+)' object has no attribute '(\w+)'",
     "Un objet de type « {0} » n'a pas de méthode ou d'attribut « {1} ».",
     "A “{0}” object has no method or attribute “{1}”.",
     "Si c'est NoneType, regarde ce que renvoie l'appel précédent. Sinon vérifie l'orthographe.",
     "If it's NoneType, look at what the previous call returns. Otherwise check the spelling."),
    (r"IndentationError",
     "L'indentation (les espaces au début de ligne) est incohérente ou manquante.", "Indentation (leading spaces) is inconsistent or missing.",
     "Utilise 4 espaces par niveau et ne mélange pas tabulations et espaces.", "Use 4 spaces per level and do not mix tabs and spaces."),
    (r"SyntaxError: .*(?:Maybe you meant '==' or ':='|expected ':'|invalid syntax)",
     "La ligne ne respecte pas la grammaire de Python.", "The line does not follow Python's grammar.",
     "Dans une condition, `=` est une affectation : il faut `==`. Vérifie aussi les `:` et les parenthèses.",
     "In a condition, `=` is an assignment: use `==`. Also check `:` and parentheses."),
    (r"SyntaxError",
     "Erreur de syntaxe : Python ne comprend pas cette ligne.", "Syntax error: Python cannot parse this line.",
     "Regarde la ligne indiquée et celle d'avant.", "Look at the indicated line and the one before."),
    (r"RecursionError",
     "La fonction s'appelle elle-même sans jamais s'arrêter.", "The function calls itself and never stops.",
     "Ajoute un cas de base.", "Add a base case."),
    (r"TimeoutError|interrompue après",
     "Le programme a tourné trop longtemps : probablement une boucle infinie.", "The program ran too long: probably an infinite loop.",
     "Vérifie que la condition du while finit par devenir fausse.", "Check that the while condition eventually becomes false."),
    (r"EOFError",
     "input() attend une saisie mais il n'y en a plus.", "input() waits for input but there is none left.",
     "Renseigne le champ « Entrées simulées ».", "Fill in the “Simulated inputs” field."),
    (r"ImportError|ModuleNotFoundError",
     "Ce module n'est pas disponible dans l'environnement d'exécution.", "This module is not available in the runtime.",
     "Seuls les modules standards courants sont autorisés ici.", "Only common standard-library modules are allowed here."),
    (r"RuntimeError: .*changed size during iteration",
     "On a changé la taille d'un dictionnaire ou d'un ensemble pendant qu'on le parcourait.",
     "The size of a dict or set changed while iterating over it.", "Itère sur une copie : list(d).", "Iterate over a copy: list(d)."),
]

_LAST = re.compile(r"^(\w+(?:Error|Warning|Exception)\b.*)$", re.M)


def last_error_line(text: str) -> str:
    text = (text or "").strip()
    if not text:
        return ""
    m = list(re.finditer(r"^([A-Za-z_.]*(?:Error|Warning|Exception|Exit)\b.*)$", text, re.M))
    return m[-1].group(1).strip() if m else text.splitlines()[-1].strip()


def translate_error(text: str, lang: str = "fr") -> dict | None:
    line = last_error_line(text)
    if not line:
        return None
    lg = 0 if lang == "fr" else 1
    for rx, fr, en, tip_fr, tip_en in RULES:
        m = re.search(rx, line)
        if m:
            g = m.groups()
            def fmt(s):
                try:
                    return s.format(*g)
                except (IndexError, KeyError):
                    return s
            return {"raw": line, "type": line.split(":")[0], "explanation": fmt((fr, en)[lg]), "tip": fmt((tip_fr, tip_en)[lg])}
    return {"raw": line, "type": line.split(":")[0], "explanation": ("Message d'erreur Python non répertorié." if lang == "fr" else "Unlisted Python error message."), "tip": ""}
