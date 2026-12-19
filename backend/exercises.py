"""Exercices ciblés : banque vérifiée + génération LLM optionnelle, TOUJOURS validée par exécution.

Règle de validité d'un exercice (vérifiée par `verify_exercise`) :
  1. la solution de référence passe tous les tests ;
  2. le code de départ (fautif) échoue à au moins un test.
Un exercice qui ne respecte pas ces deux règles n'est jamais affiché ; avec un LLM, il est régénéré.
Les tests sont au format pytest (fonctions test_*), exécutés par le bac à sable.
"""
from __future__ import annotations

import random

from .llm import llm
from .sandbox import run_code
from .taxonomy import CLASS_IDS, get


def T(fr, en):
    return {"fr": fr, "en": en}


BANK: list[dict] = [
    # ------------------------------------------------------------------ REF_COPY
    dict(id="REF_COPY-1", cid="REF_COPY", level=1,
         title=T("Ajouter sans abîmer l'original", "Add without damaging the original"),
         statement=T("Écris `ajouter_sans_modifier(liste, x)` qui renvoie une NOUVELLE liste contenant les éléments de `liste` suivis de `x`. La liste d'origine ne doit pas changer.",
                     "Write `ajouter_sans_modifier(liste, x)` returning a NEW list with the items of `liste` followed by `x`. The original list must not change."),
         starter="def ajouter_sans_modifier(liste, x):\n    copie = liste\n    copie.append(x)\n    return copie\n",
         solution="def ajouter_sans_modifier(liste, x):\n    copie = liste.copy()\n    copie.append(x)\n    return copie\n",
         tests="def test_resultat():\n    assert ajouter_sans_modifier([1, 2], 3) == [1, 2, 3]\n\ndef test_original_intact():\n    base = [1, 2]\n    ajouter_sans_modifier(base, 3)\n    assert base == [1, 2], 'la liste de départ a été modifiée'\n\ndef test_vide():\n    assert ajouter_sans_modifier([], 'a') == ['a']\n",
         hint=T("Que fait vraiment `copie = liste` ?", "What does `copie = liste` really do?")),
    dict(id="REF_COPY-2", cid="REF_COPY", level=2,
         title=T("Une grille de zéros", "A grid of zeros"),
         statement=T("Écris `grille(n, m)` qui renvoie une liste de n lignes de m zéros, où chaque ligne est indépendante des autres.",
                     "Write `grille(n, m)` returning a list of n rows of m zeros, where each row is independent of the others."),
         starter="def grille(n, m):\n    return [[0] * m] * n\n",
         solution="def grille(n, m):\n    return [[0] * m for _ in range(n)]\n",
         tests="def test_forme():\n    assert grille(2, 3) == [[0, 0, 0], [0, 0, 0]]\n\ndef test_independance():\n    g = grille(2, 3)\n    g[0][0] = 1\n    assert g == [[1, 0, 0], [0, 0, 0]], 'toutes les lignes ont changé'\n\ndef test_vide():\n    assert grille(0, 3) == []\n",
         hint=T("`[x] * n` répète la même référence.", "`[x] * n` repeats the same reference.")),
    # ------------------------------------------------------------------ SCOPE
    dict(id="SCOPE-1", cid="SCOPE", level=1,
         title=T("Appliquer une remise", "Apply a discount"),
         statement=T("Écris `appliquer_remise(prix, taux)` qui renvoie le prix après remise (taux = 0.1 pour 10 %). N'utilise pas de variable globale.",
                     "Write `appliquer_remise(prix, taux)` returning the price after discount (taux = 0.1 for 10%). Do not use a global variable."),
         starter="prix = 100\n\ndef appliquer_remise(taux):\n    prix = prix * (1 - taux)\n",
         solution="def appliquer_remise(prix, taux):\n    return prix * (1 - taux)\n",
         tests="def test_dix_pour_cent():\n    assert appliquer_remise(100, 0.1) == 90\n\ndef test_zero():\n    assert appliquer_remise(50, 0) == 50\n\ndef test_deux_appels_independants():\n    appliquer_remise(100, 0.5)\n    assert appliquer_remise(100, 0.5) == 50\n",
         hint=T("La fonction a besoin de recevoir `prix` ET de renvoyer le résultat.", "The function must receive `prix` AND return the result.")),
    dict(id="SCOPE-2", cid="SCOPE", level=2,
         title=T("Compter les occurrences", "Count occurrences"),
         statement=T("Écris `compter(liste, valeur)` qui renvoie combien de fois `valeur` apparaît dans `liste`. Deux appels successifs ne doivent pas s'influencer.",
                     "Write `compter(liste, valeur)` returning how many times `valeur` appears in `liste`. Two successive calls must not influence each other."),
         starter="nb = 0\n\ndef compter(liste, valeur):\n    for x in liste:\n        if x == valeur:\n            nb += 1\n    return nb\n",
         solution="def compter(liste, valeur):\n    nb = 0\n    for x in liste:\n        if x == valeur:\n            nb += 1\n    return nb\n",
         tests="def test_simple():\n    assert compter([1, 2, 1], 1) == 2\n\ndef test_deux_appels():\n    assert compter([1], 1) == 1\n    assert compter([1], 1) == 1\n\ndef test_absent():\n    assert compter([1, 2], 9) == 0\n",
         hint=T("Où doit vivre le compteur pour repartir de 0 à chaque appel ?", "Where should the counter live to restart from 0 on each call?")),
    # ------------------------------------------------------------------ OFF_BY_ONE
    dict(id="OFF_BY_ONE-1", cid="OFF_BY_ONE", level=1,
         title=T("Somme de 1 à n", "Sum from 1 to n"),
         statement=T("Écris `somme_jusqua(n)` qui renvoie 1 + 2 + … + n (n inclus). Pour n = 0, renvoie 0.",
                     "Write `somme_jusqua(n)` returning 1 + 2 + … + n (n included). For n = 0, return 0."),
         starter="def somme_jusqua(n):\n    s = 0\n    for i in range(n):\n        s += i\n    return s\n",
         solution="def somme_jusqua(n):\n    s = 0\n    for i in range(1, n + 1):\n        s += i\n    return s\n",
         tests="def test_cinq():\n    assert somme_jusqua(5) == 15\n\ndef test_un():\n    assert somme_jusqua(1) == 1\n\ndef test_zero():\n    assert somme_jusqua(0) == 0\n",
         hint=T("`range(n)` s'arrête à n-1 et commence à 0.", "`range(n)` stops at n-1 and starts at 0.")),
    dict(id="OFF_BY_ONE-2", cid="OFF_BY_ONE", level=2,
         title=T("Dernier élément", "Last element"),
         statement=T("Écris `dernier(liste)` qui renvoie le dernier élément de `liste`, ou `None` si elle est vide.",
                     "Write `dernier(liste)` returning the last element of `liste`, or `None` if it is empty."),
         starter="def dernier(liste):\n    if len(liste) == 0:\n        return None\n    return liste[len(liste)]\n",
         solution="def dernier(liste):\n    if len(liste) == 0:\n        return None\n    return liste[len(liste) - 1]\n",
         tests="def test_normal():\n    assert dernier([4, 7, 1]) == 1\n\ndef test_un_element():\n    assert dernier(['a']) == 'a'\n\ndef test_vide():\n    assert dernier([]) is None\n",
         hint=T("Pour n éléments, quel est le plus grand indice valide ?", "For n items, what is the largest valid index?")),
    # ------------------------------------------------------------------ ASSIGN_EQ
    dict(id="ASSIGN_EQ-1", cid="ASSIGN_EQ", level=1,
         title=T("Majeur ou mineur", "Adult or minor"),
         statement=T("Corrige `est_majeur(age)` : elle renvoie True à partir de 18 ans, False sinon.",
                     "Fix `est_majeur(age)`: it returns True from age 18, False otherwise."),
         starter="def est_majeur(age):\n    if age = 18 or age > 18:\n        return True\n    return False\n",
         solution="def est_majeur(age):\n    if age == 18 or age > 18:\n        return True\n    return False\n",
         tests="def test_dix_huit():\n    assert est_majeur(18) is True\n\ndef test_mineur():\n    assert est_majeur(17) is False\n\ndef test_adulte():\n    assert est_majeur(40) is True\n",
         hint=T("Dans une condition, tu poses une question, pas un ordre.", "In a condition you ask a question, not give an order.")),
    dict(id="ASSIGN_EQ-2", cid="ASSIGN_EQ", level=2,
         title=T("Pair ou impair", "Even or odd"),
         statement=T("Corrige `est_pair(n)` : renvoie True si n est pair.",
                     "Fix `est_pair(n)`: return True if n is even."),
         starter="def est_pair(n):\n    if n % 2 = 0:\n        return True\n    return False\n",
         solution="def est_pair(n):\n    if n % 2 == 0:\n        return True\n    return False\n",
         tests="def test_pair():\n    assert est_pair(10) is True\n\ndef test_impair():\n    assert est_pair(7) is False\n\ndef test_zero():\n    assert est_pair(0) is True\n",
         hint=T("Le `=` dans le `if` ne compare pas.", "The `=` in the `if` does not compare.")),
    # ------------------------------------------------------------------ MUT_DEFAULT
    dict(id="MUT_DEFAULT-1", cid="MUT_DEFAULT", level=1,
         title=T("Un panier par appel", "One basket per call"),
         statement=T("Écris `ajouter(x, liste=None)` qui renvoie une liste contenant x (à la suite de `liste` si elle est donnée). Chaque appel sans `liste` repart d'une liste vide.",
                     "Write `ajouter(x, liste=None)` returning a list containing x (after `liste` if given). Each call without `liste` starts from an empty list."),
         starter="def ajouter(x, liste=[]):\n    liste.append(x)\n    return liste\n",
         solution="def ajouter(x, liste=None):\n    if liste is None:\n        liste = []\n    liste.append(x)\n    return liste\n",
         tests="def test_premier():\n    assert ajouter(1) == [1]\n\ndef test_deuxieme_appel():\n    ajouter(1)\n    assert ajouter(2) == [2], 'la liste a gardé la mémoire du premier appel'\n\ndef test_liste_fournie():\n    assert ajouter(3, [1, 2]) == [1, 2, 3]\n",
         hint=T("Quand la valeur par défaut est-elle créée ?", "When is the default value created?")),
    dict(id="MUT_DEFAULT-2", cid="MUT_DEFAULT", level=2,
         title=T("Compter des mots", "Count words"),
         statement=T("Écris `compter(mot, comptes=None)` qui renvoie un dictionnaire des occurrences (ajoute `mot` à `comptes` s'il est fourni). Sans `comptes`, repars d'un dictionnaire vide.",
                     "Write `compter(mot, comptes=None)` returning a dict of occurrences (add `mot` to `comptes` if provided). Without `comptes`, start from an empty dict."),
         starter="def compter(mot, comptes={}):\n    comptes[mot] = comptes.get(mot, 0) + 1\n    return comptes\n",
         solution="def compter(mot, comptes=None):\n    if comptes is None:\n        comptes = {}\n    comptes[mot] = comptes.get(mot, 0) + 1\n    return comptes\n",
         tests="def test_un_mot():\n    assert compter('a') == {'a': 1}\n\ndef test_appels_independants():\n    compter('a')\n    assert compter('b') == {'b': 1}\n\ndef test_accumulation():\n    c = compter('a')\n    c = compter('a', c)\n    assert c == {'a': 2}\n",
         hint=T("Utilise None comme valeur par défaut.", "Use None as the default value.")),
    # ------------------------------------------------------------------ TYPE_INPUT
    dict(id="TYPE_INPUT-1", cid="TYPE_INPUT", level=1,
         title=T("Additionner deux saisies", "Add two inputs"),
         statement=T("`input()` renvoie du texte. Écris `somme_saisies(a, b)` où a et b sont des chaînes comme '2' et '3', et renvoie leur somme numérique (entier).",
                     "`input()` returns text. Write `somme_saisies(a, b)` where a and b are strings like '2' and '3', returning their numeric sum (an integer)."),
         starter="def somme_saisies(a, b):\n    return a + b\n",
         solution="def somme_saisies(a, b):\n    return int(a) + int(b)\n",
         tests="def test_somme():\n    assert somme_saisies('2', '3') == 5\n\ndef test_grands():\n    assert somme_saisies('10', '20') == 30\n\ndef test_type():\n    assert isinstance(somme_saisies('1', '1'), int)\n",
         hint=T("'2' + '3' donne quoi en Python ?", "What does '2' + '3' give in Python?")),
    dict(id="TYPE_INPUT-2", cid="TYPE_INPUT", level=2,
         title=T("Nombre plus grand que 10 ?", "Number greater than 10?"),
         statement=T("Écris `est_grand(saisie)` : `saisie` est un texte (comme '12'). Renvoie True si le nombre est strictement supérieur à 10.",
                     "Write `est_grand(saisie)`: `saisie` is text (like '12'). Return True if the number is strictly greater than 10."),
         starter="def est_grand(saisie):\n    return saisie > 10\n",
         solution="def est_grand(saisie):\n    return int(saisie) > 10\n",
         tests="def test_grand():\n    assert est_grand('12') is True\n\ndef test_petit():\n    assert est_grand('9') is False\n\ndef test_ordre_numerique():\n    assert est_grand('100') is True\n    assert est_grand('7') is False\n",
         hint=T("Compare des nombres, pas des textes.", "Compare numbers, not text.")),
    # ------------------------------------------------------------------ MOD_ITER
    dict(id="MOD_ITER-1", cid="MOD_ITER", level=1,
         title=T("Retirer les nombres pairs", "Remove even numbers"),
         statement=T("Écris `retirer_pairs(liste)` qui renvoie la liste sans ses nombres pairs.",
                     "Write `retirer_pairs(liste)` returning the list without its even numbers."),
         starter="def retirer_pairs(liste):\n    for n in liste:\n        if n % 2 == 0:\n            liste.remove(n)\n    return liste\n",
         solution="def retirer_pairs(liste):\n    return [n for n in liste if n % 2 != 0]\n",
         tests="def test_alterne():\n    assert retirer_pairs([1, 2, 3, 4, 5, 6]) == [1, 3, 5]\n\ndef test_consecutifs():\n    assert retirer_pairs([2, 4, 6, 1]) == [1]\n\ndef test_vide():\n    assert retirer_pairs([]) == []\n",
         hint=T("Que se passe-t-il quand on retire un élément pendant qu'on parcourt ?", "What happens when you remove an item while looping?")),
    dict(id="MOD_ITER-2", cid="MOD_ITER", level=2,
         title=T("Supprimer les chaînes vides", "Remove empty strings"),
         statement=T("Écris `supprimer_vides(liste)` qui renvoie la liste sans les chaînes vides.",
                     "Write `supprimer_vides(liste)` returning the list without empty strings."),
         starter="def supprimer_vides(liste):\n    for s in liste:\n        if s == '':\n            liste.remove(s)\n    return liste\n",
         solution="def supprimer_vides(liste):\n    return [s for s in liste if s != '']\n",
         tests="def test_normal():\n    assert supprimer_vides(['a', '', 'b']) == ['a', 'b']\n\ndef test_vides_consecutifs():\n    assert supprimer_vides(['a', '', '', 'b', '']) == ['a', 'b']\n\ndef test_tout_vide():\n    assert supprimer_vides(['', '']) == []\n",
         hint=T("Construis une nouvelle liste.", "Build a new list.")),
    # ------------------------------------------------------------------ IS_EQ
    dict(id="IS_EQ-1", cid="IS_EQ", level=1,
         title=T("Répondre oui", "Answer yes"),
         statement=T("Écris `est_oui(mot)` qui renvoie True si `mot` vaut 'oui'.",
                     "Write `est_oui(mot)` returning True if `mot` equals 'oui'."),
         starter="def est_oui(mot):\n    return mot is 'oui'\n",
         solution="def est_oui(mot):\n    return mot == 'oui'\n",
         tests="def test_litteral():\n    assert est_oui('oui') is True\n\ndef test_construit():\n    assert est_oui(''.join(['o', 'u', 'i'])) is True\n\ndef test_non():\n    assert est_oui('non') is False\n",
         hint=T("`is` compare l'identité, pas la valeur.", "`is` compares identity, not value.")),
    dict(id="IS_EQ-2", cid="IS_EQ", level=2,
         title=T("Deux nombres égaux", "Two equal numbers"),
         statement=T("Écris `sont_egaux(a, b)` qui renvoie True si a et b ont la même valeur.",
                     "Write `sont_egaux(a, b)` returning True if a and b have the same value."),
         starter="def sont_egaux(a, b):\n    return a is b\n",
         solution="def sont_egaux(a, b):\n    return a == b\n",
         tests="def test_grands_entiers():\n    assert sont_egaux(int('1000'), int('1000')) is True\n\ndef test_listes():\n    assert sont_egaux([1, 2], [1, 2]) is True\n\ndef test_differents():\n    assert sont_egaux(1, 2) is False\n",
         hint=T("Deux objets distincts peuvent avoir la même valeur.", "Two distinct objects can have the same value.")),
    # ------------------------------------------------------------------ RET_PRINT
    dict(id="RET_PRINT-1", cid="RET_PRINT", level=1,
         title=T("Le carré", "The square"),
         statement=T("Écris `carre(x)` qui RENVOIE x au carré (sans l'afficher).",
                     "Write `carre(x)` that RETURNS x squared (without printing it)."),
         starter="def carre(x):\n    print(x * x)\n",
         solution="def carre(x):\n    return x * x\n",
         tests="def test_valeur():\n    assert carre(4) == 16\n\ndef test_calcul_avec_resultat():\n    assert carre(3) + 1 == 10\n\ndef test_negatif():\n    assert carre(-2) == 4\n",
         hint=T("Qui a besoin du résultat : l'écran ou le reste du programme ?", "Who needs the result: the screen or the rest of the program?")),
    dict(id="RET_PRINT-2", cid="RET_PRINT", level=2,
         title=T("Test de parité", "Parity test"),
         statement=T("Écris `est_pair(n)` qui RENVOIE True ou False.",
                     "Write `est_pair(n)` that RETURNS True or False."),
         starter="def est_pair(n):\n    if n % 2 == 0:\n        print(True)\n    else:\n        print(False)\n",
         solution="def est_pair(n):\n    return n % 2 == 0\n",
         tests="def test_pair():\n    assert est_pair(4) is True\n\ndef test_impair():\n    assert est_pair(5) is False\n\ndef test_dans_un_if():\n    ok = False\n    if est_pair(8):\n        ok = True\n    assert ok\n",
         hint=T("Un `if` a besoin d'une valeur, pas d'un affichage.", "An `if` needs a value, not a display.")),
    # ------------------------------------------------------------------ INPLACE
    dict(id="INPLACE-1", cid="INPLACE", level=1,
         title=T("Trier sans toucher l'original", "Sort without touching the original"),
         statement=T("Écris `trier_copie(liste)` qui renvoie une nouvelle liste triée, sans modifier `liste`.",
                     "Write `trier_copie(liste)` returning a new sorted list, without changing `liste`."),
         starter="def trier_copie(liste):\n    return liste.sort()\n",
         solution="def trier_copie(liste):\n    return sorted(liste)\n",
         tests="def test_tri():\n    assert trier_copie([3, 1, 2]) == [1, 2, 3]\n\ndef test_original_intact():\n    base = [3, 1, 2]\n    trier_copie(base)\n    assert base == [3, 1, 2]\n\ndef test_vide():\n    assert trier_copie([]) == []\n",
         hint=T("`sort()` renvoie quoi ?", "What does `sort()` return?")),
    dict(id="INPLACE-2", cid="INPLACE", level=2,
         title=T("Tout en majuscules", "All uppercase"),
         statement=T("Écris `en_majuscules(texte)` qui renvoie le texte en majuscules.",
                     "Write `en_majuscules(texte)` returning the text in uppercase."),
         starter="def en_majuscules(texte):\n    texte.upper()\n    return texte\n",
         solution="def en_majuscules(texte):\n    return texte.upper()\n",
         tests="def test_simple():\n    assert en_majuscules('abc') == 'ABC'\n\ndef test_accents():\n    assert en_majuscules('été') == 'ÉTÉ'\n\ndef test_deja_majuscule():\n    assert en_majuscules('A') == 'A'\n",
         hint=T("Les chaînes ne changent jamais : on obtient une nouvelle chaîne.", "Strings never change: you get a new string.")),
]

BY_ID = {e["id"]: e for e in BANK}


def public(ex: dict, lang: str, with_solution: bool = False) -> dict:
    lg = "fr" if lang == "fr" else "en"
    d = {"id": ex["id"], "cid": ex["cid"], "level": ex["level"], "title": ex["title"][lg],
         "statement": ex["statement"][lg], "starter": ex["starter"], "hint": ex["hint"][lg],
         "concept": get(ex["cid"])["name"][lg], "generated": ex.get("generated", False),
         "verified": ex.get("verified", True)}
    if with_solution:
        d["solution"] = ex["solution"]
    return d


def verify_exercise(ex: dict) -> dict:
    """Valide un exercice par exécution : solution OK, code de départ KO."""
    sol = run_code(ex["solution"], tests=ex["tests"])
    st = run_code(ex["starter"], tests=ex["tests"])
    sol_ok = bool(sol.ok and sol.tests and all(t["passed"] for t in sol.tests))
    starter_fails = (not st.ok) or not st.tests or any(not t["passed"] for t in st.tests)
    return {"solution_passes": sol_ok, "starter_fails": starter_fails, "valid": sol_ok and starter_fails,
            "n_tests": len(sol.tests or [])}


def run_attempt(ex: dict, code: str) -> dict:
    res = run_code(code, tests=ex["tests"])
    tests = res.tests or []
    passed = bool(res.ok and tests and all(t["passed"] for t in tests))
    return {"passed": passed, "tests": tests, "error": res.error_line, "line": res.line,
            "stdout": res.stdout, "timed_out": res.timed_out}


def recommend(cids_by_priority: list[str], solved: set[str], lang: str, n: int = 4) -> list[dict]:
    """Exercices non résolus, ordonnés par faiblesse (classes les plus faibles d'abord)."""
    order = cids_by_priority + [c for c in CLASS_IDS if c not in cids_by_priority]
    out = []
    for c in order:
        for ex in BANK:
            if ex["cid"] == c and ex["id"] not in solved:
                out.append(public(ex, lang))
                break
        if len(out) >= n:
            break
    return out


def next_for_class(cid: str, solved: set[str], lang: str, avoid: str | None = None) -> dict | None:
    cands = [e for e in BANK if e["cid"] == cid and e["id"] != avoid]
    cands.sort(key=lambda e: (e["id"] in solved, e["level"]))
    return public(cands[0], lang) if cands else None


_GEN_SYSTEM = ("Tu es un générateur d'exercices Python pédagogiques. Réponds UNIQUEMENT par un objet JSON "
               "avec les clés : title_fr, title_en, statement_fr, statement_en, starter, solution, tests, hint_fr, hint_en. "
               "`starter` contient une version FAUTIVE illustrant la conception erronée demandée ; `solution` la version correcte ; "
               "`tests` des fonctions pytest `test_*` (assert simples, sans import, sans entrée clavier). "
               "Les tests doivent PASSER sur `solution` et ÉCHOUER sur `starter`. Pas d'input(), pas de fichiers.")


def generate(cid: str, lang: str, max_tries: int = 3, client=None) -> dict | None:
    """Génère un nouvel exercice via LLM, validé par exécution ; régénère si la vérification échoue."""
    client = client or llm
    if not getattr(client, "available", False):
        return None
    c = get(cid)
    prompt = (f"Conception erronée : {c['name']['fr']} / {c['name']['en']}.\n"
              f"Croyance fausse : {c['belief']['fr']}\nVérité : {c['truth']['fr']}\n"
              f"Écris un nouvel exercice (différent de : {', '.join(e['title']['fr'] for e in BANK if e['cid'] == cid)}).")
    for attempt in range(max_tries):
        d = client.json_complete(_GEN_SYSTEM, prompt + f"\n(tentative {attempt + 1})")
        if not d or not all(k in d for k in ("statement_fr", "starter", "solution", "tests")):
            continue
        ex = dict(id=f"{cid}-gen{random.randint(1000, 9999)}", cid=cid, level=2, generated=True,
                  title=T(d.get("title_fr", "Exercice généré"), d.get("title_en", "Generated exercise")),
                  statement=T(d["statement_fr"], d.get("statement_en", d["statement_fr"])),
                  starter=d["starter"], solution=d["solution"], tests=d["tests"],
                  hint=T(d.get("hint_fr", ""), d.get("hint_en", "")))
        v = verify_exercise(ex)
        if v["valid"]:
            ex["verified"] = True
            BY_ID[ex["id"]] = ex
            return ex
    return None
