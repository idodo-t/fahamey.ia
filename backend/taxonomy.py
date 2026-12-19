"""Taxonomie des 10 conceptions erronées (misconceptions) couvertes par FahameyAI.

Chaque classe porte : une définition, la croyance fausse de l'étudiant, la bonne
représentation mentale, un exemple faux/juste, et une explication à trois niveaux
(débutant, intermédiaire, avancé) en français et en anglais, avec le terme technique
dans les deux langues.
"""
from __future__ import annotations

NOTIONS = {
    "variables": {"fr": "Variables et références", "en": "Variables and references"},
    "boucles": {"fr": "Boucles", "en": "Loops"},
    "portee": {"fr": "Fonctions et portée des variables", "en": "Functions and variable scope"},
}

TAXONOMY: list[dict] = [
    {
        "id": "REF_COPY",
        "notion": "variables",
        "term": {"fr": "référence / copie", "en": "reference / copy"},
        "name": {"fr": "Référence confondue avec copie", "en": "Reference mistaken for a copy"},
        "belief": {
            "fr": "« b = a fabrique une deuxième liste indépendante. »",
            "en": "“b = a creates a second, independent list.”",
        },
        "truth": {
            "fr": "b = a ne copie rien : a et b sont deux noms pour le même objet en mémoire. Modifier l'un modifie l'autre.",
            "en": "b = a copies nothing: a and b are two names for the same object in memory. Changing one changes the other.",
        },
        "fix": {
            "fr": "Faire une vraie copie : b = a.copy() (ou list(a), a[:]). Pour des listes imbriquées : copy.deepcopy(a).",
            "en": "Make a real copy: b = a.copy() (or list(a), a[:]). For nested lists: copy.deepcopy(a).",
        },
        "bad": "a = [1, 2, 3]\nb = a\nb.append(4)\nprint(a)   # [1, 2, 3, 4] !",
        "good": "a = [1, 2, 3]\nb = a.copy()\nb.append(4)\nprint(a)   # [1, 2, 3]",
        "levels": {
            "beginner": {
                "fr": "Imagine une liste comme un cahier. Écrire b = a, ce n'est pas photocopier le cahier : c'est coller une deuxième étiquette « b » sur le même cahier. Si tu écris dedans via b, tu le vois via a.",
                "en": "Think of a list as a notebook. Writing b = a does not photocopy the notebook: it sticks a second label “b” on the same notebook. If you write in it through b, you see it through a.",
            },
            "intermediate": {
                "fr": "Les listes, dictionnaires et ensembles sont mutables : l'affectation copie la référence, pas l'objet. Utilise id(a) == id(b) ou a is b pour le vérifier. Une copie superficielle (a.copy()) duplique la liste externe mais partage les objets internes.",
                "en": "Lists, dicts and sets are mutable: assignment copies the reference, not the object. Use id(a) == id(b) or a is b to check. A shallow copy (a.copy()) duplicates the outer list but shares inner objects.",
            },
            "advanced": {
                "fr": "Le modèle de Python est « noms liés à des objets » (name binding). [[0]*3]*3 répète 3 fois la même référence interne. copy.deepcopy parcourt le graphe d'objets avec une table mémo pour gérer les cycles.",
                "en": "Python's model is “names bound to objects”. [[0]*3]*3 repeats the same inner reference 3 times. copy.deepcopy walks the object graph with a memo table to handle cycles.",
            },
        },
    },
    {
        "id": "SCOPE",
        "notion": "portee",
        "term": {"fr": "portée (locale / globale)", "en": "scope (local / global)"},
        "name": {"fr": "Portée des variables mal comprise", "en": "Variable scope misunderstood"},
        "belief": {
            "fr": "« Une fonction peut modifier une variable définie en dehors d'elle comme si elle était à elle. »",
            "en": "“A function can modify a variable defined outside of it as if it were its own.”",
        },
        "truth": {
            "fr": "Dès qu'une fonction affecte un nom (x = ..., x += ...), Python le considère local à toute la fonction. Le lire avant l'affectation provoque UnboundLocalError.",
            "en": "As soon as a function assigns a name (x = ..., x += ...), Python treats it as local to the whole function. Reading it before assignment raises UnboundLocalError.",
        },
        "fix": {
            "fr": "Passer la valeur en paramètre et retourner le résultat (recommandé), ou déclarer global x (à éviter).",
            "en": "Pass the value as a parameter and return the result (recommended), or declare global x (avoid).",
        },
        "bad": "total = 0\ndef add(n):\n    total += n   # UnboundLocalError\nadd(5)",
        "good": "total = 0\ndef add(total, n):\n    return total + n\ntotal = add(total, 5)",
        "levels": {
            "beginner": {
                "fr": "Une fonction est une pièce fermée. Les variables créées dedans restent dedans. Pour qu'une valeur sorte, on la retourne ; pour qu'elle entre, on la passe en paramètre.",
                "en": "A function is a closed room. Variables created inside stay inside. To get a value out you return it; to get one in you pass it as a parameter.",
            },
            "intermediate": {
                "fr": "Règle LEGB : Local, Enclosing, Global, Built-in. À la compilation, tout nom affecté dans la fonction est local. Pour réaffecter un global il faut global x ; pour une fonction imbriquée, nonlocal x.",
                "en": "LEGB rule: Local, Enclosing, Global, Built-in. At compile time, any name assigned in the function is local. To rebind a global you need global x; for a nested function, nonlocal x.",
            },
            "advanced": {
                "fr": "La résolution est statique : le compilateur marque les variables locales avant l'exécution (d'où l'erreur avant même l'affectation). Les fermetures capturent des cellules, pas des valeurs.",
                "en": "Resolution is static: the compiler marks locals before execution (hence the error before the assignment). Closures capture cells, not values.",
            },
        },
    },
    {
        "id": "OFF_BY_ONE",
        "notion": "boucles",
        "term": {"fr": "décalage d'indice", "en": "off-by-one error"},
        "name": {"fr": "Décalage d'indice dans une boucle", "en": "Off-by-one error in a loop"},
        "belief": {
            "fr": "« Une liste de n éléments a des indices de 1 à n, et range(n) inclut n. »",
            "en": "“A list of n items has indices 1 to n, and range(n) includes n.”",
        },
        "truth": {
            "fr": "Les indices vont de 0 à n-1. range(n) produit 0, 1, …, n-1 : la borne de fin est exclue.",
            "en": "Indices run from 0 to n-1. range(n) yields 0, 1, …, n-1: the end bound is excluded.",
        },
        "fix": {
            "fr": "Utiliser range(len(x)) ou, mieux, parcourir directement : for v in x. Dernier élément : x[-1].",
            "en": "Use range(len(x)) or, better, iterate directly: for v in x. Last item: x[-1].",
        },
        "bad": "notes = [12, 15, 9]\nfor i in range(len(notes) + 1):\n    print(notes[i])   # IndexError",
        "good": "notes = [12, 15, 9]\nfor n in notes:\n    print(n)",
        "levels": {
            "beginner": {
                "fr": "Compte les marches d'un escalier : le rez-de-chaussée est la marche 0. Un escalier de 3 marches monte de 0 à 2. La marche 3 n'existe pas.",
                "en": "Count the steps of a staircase: the ground floor is step 0. A 3-step staircase goes from 0 to 2. Step 3 does not exist.",
            },
            "intermediate": {
                "fr": "range(a, b) est un intervalle semi-ouvert [a, b). Sa longueur est b - a, ce qui évite la plupart des erreurs. Avec while i <= len(x), la dernière valeur de i sort de la liste.",
                "en": "range(a, b) is a half-open interval [a, b). Its length is b - a, which prevents most mistakes. With while i <= len(x), the last value of i falls outside the list.",
            },
            "advanced": {
                "fr": "Préfère les itérateurs (for v in x, enumerate, zip) : ils rendent les erreurs de borne impossibles. Teste toujours le cas vide et le cas à un élément.",
                "en": "Prefer iterators (for v in x, enumerate, zip): they make bound errors impossible. Always test the empty and single-element cases.",
            },
        },
    },
    {
        "id": "ASSIGN_EQ",
        "notion": "variables",
        "term": {"fr": "affectation (=) / égalité (==)", "en": "assignment (=) / equality (==)"},
        "name": {"fr": "Confusion entre = et ==", "en": "Confusing = with =="},
        "belief": {
            "fr": "« Le signe = veut dire égal, comme en mathématiques. »",
            "en": "“The = sign means equals, like in mathematics.”",
        },
        "truth": {
            "fr": "= est une action (ranger une valeur dans un nom). == est une question (ces deux valeurs sont-elles égales ?) qui répond True ou False.",
            "en": "= is an action (store a value under a name). == is a question (are these two values equal?) answering True or False.",
        },
        "fix": {
            "fr": "Dans une condition (if, while), utiliser ==. Une ligne comme x == 5 seule ne fait rien : il faut x = 5 pour affecter.",
            "en": "In a condition (if, while), use ==. A lone x == 5 does nothing: use x = 5 to assign.",
        },
        "bad": "age = 18\nif age = 18:\n    print('majeur')",
        "good": "age = 18\nif age == 18:\n    print('majeur')",
        "levels": {
            "beginner": {
                "fr": "= est un ordre : « range 18 dans age ». == est une question : « age vaut-il 18 ? ». On ne pose pas une question avec un ordre.",
                "en": "= is a command: “put 18 into age”. == is a question: “is age 18?”. You don't ask a question with a command.",
            },
            "intermediate": {
                "fr": "En Python, l'affectation est une instruction, pas une expression : if x = 5 est une SyntaxError. L'opérateur := (morse) fait exception, mais ce n'est pas ce que l'on cherche ici.",
                "en": "In Python, assignment is a statement, not an expression: if x = 5 is a SyntaxError. The := (walrus) operator is the exception, but it's not what you want here.",
            },
            "advanced": {
                "fr": "== appelle __eq__ ; il peut être surchargé. Une comparaison sans effet (x == 5 en instruction seule) est syntaxiquement valide, d'où des bogues silencieux que les linters signalent.",
                "en": "== calls __eq__ and can be overloaded. A comparison with no effect (a bare x == 5) is syntactically valid, hence silent bugs that linters flag.",
            },
        },
    },
    {
        "id": "MUT_DEFAULT",
        "notion": "portee",
        "term": {"fr": "argument par défaut mutable", "en": "mutable default argument"},
        "name": {"fr": "Valeur par défaut mutable", "en": "Mutable default argument"},
        "belief": {
            "fr": "« La valeur par défaut [] est recréée à chaque appel de la fonction. »",
            "en": "“The default value [] is recreated on every call.”",
        },
        "truth": {
            "fr": "La valeur par défaut est évaluée une seule fois, à la définition de la fonction. Si elle est mutable, elle est partagée entre tous les appels.",
            "en": "The default value is evaluated once, when the function is defined. If it is mutable, it is shared across all calls.",
        },
        "fix": {
            "fr": "Utiliser None comme défaut et créer la liste dans la fonction : if l is None: l = [].",
            "en": "Use None as the default and create the list inside the function: if l is None: l = [].",
        },
        "bad": "def add(x, l=[]):\n    l.append(x)\n    return l\nadd(1); print(add(2))   # [1, 2] !",
        "good": "def add(x, l=None):\n    if l is None:\n        l = []\n    l.append(x)\n    return l",
        "levels": {
            "beginner": {
                "fr": "Le [] écrit dans def n'est pas une recette refaite à chaque appel : c'est une boîte fabriquée une seule fois et réutilisée à chaque fois que tu ne donnes pas d'argument.",
                "en": "The [] written in def is not a recipe redone on every call: it is a box built once and reused every time you give no argument.",
            },
            "intermediate": {
                "fr": "def s'exécute au moment où Python lit la fonction. Les défauts sont stockés dans f.__defaults__. Les types immuables (int, str, tuple, None) sont sans danger.",
                "en": "def runs when Python reads the function. Defaults are stored in f.__defaults__. Immutable types (int, str, tuple, None) are safe.",
            },
            "advanced": {
                "fr": "Le motif « sentinelle None » est l'idiome standard. Pour distinguer None d'un « non fourni », on utilise un objet sentinelle privé : _MISSING = object().",
                "en": "The “None sentinel” pattern is the standard idiom. To tell None from “not provided”, use a private sentinel object: _MISSING = object().",
            },
        },
    },
    {
        "id": "TYPE_INPUT",
        "notion": "variables",
        "term": {"fr": "type de données (str / int)", "en": "data type (str / int)"},
        "name": {"fr": "input() renvoie toujours du texte", "en": "input() always returns text"},
        "belief": {
            "fr": "« Si l'utilisateur tape 5, la variable contient le nombre 5. »",
            "en": "“If the user types 5, the variable holds the number 5.”",
        },
        "truth": {
            "fr": "input() renvoie toujours une chaîne (str). '5' et 5 sont deux objets de types différents : '5' + 3 est une TypeError, et '5' * 3 donne '555'.",
            "en": "input() always returns a string (str). '5' and 5 are different types: '5' + 3 is a TypeError, and '5' * 3 gives '555'.",
        },
        "fix": {
            "fr": "Convertir explicitement : n = int(input(...)) ou float(input(...)).",
            "en": "Convert explicitly: n = int(input(...)) or float(input(...)).",
        },
        "bad": "n = input('Nombre ? ')\nprint(n + 1)   # TypeError",
        "good": "n = int(input('Nombre ? '))\nprint(n + 1)",
        "levels": {
            "beginner": {
                "fr": "Le clavier ne tape que des caractères. « 5 » est le caractère cinq, pas le nombre cinq. Il faut dire à Python : « transforme ce texte en nombre » avec int().",
                "en": "A keyboard only types characters. “5” is the character five, not the number five. You must tell Python: “turn this text into a number” with int().",
            },
            "intermediate": {
                "fr": "Python est fortement typé : il ne convertit pas implicitement str et int. Compare aussi : '10' < '9' est True (ordre alphabétique) alors que 10 < 9 est False.",
                "en": "Python is strongly typed: it does not implicitly convert str and int. Also: '10' < '9' is True (alphabetical order) while 10 < 9 is False.",
            },
            "advanced": {
                "fr": "Valide les entrées avec try/except ValueError autour de int(). type(x) et isinstance(x, int) permettent de vérifier les types ; évite de te reposer sur la conversion implicite.",
                "en": "Validate input with try/except ValueError around int(). type(x) and isinstance(x, int) check types; don't rely on implicit conversion.",
            },
        },
    },
    {
        "id": "MOD_ITER",
        "notion": "boucles",
        "term": {"fr": "modification pendant l'itération", "en": "mutation during iteration"},
        "name": {"fr": "Modifier une liste en la parcourant", "en": "Modifying a list while looping over it"},
        "belief": {
            "fr": "« La boucle for voit la liste à jour et passe sur tous les éléments restants. »",
            "en": "“The for loop sees the updated list and visits all remaining items.”",
        },
        "truth": {
            "fr": "La boucle avance avec un compteur interne. Quand on retire un élément, les suivants glissent d'un cran et l'un d'eux est sauté.",
            "en": "The loop advances with an internal counter. When you remove an item, the following ones shift left and one of them is skipped.",
        },
        "fix": {
            "fr": "Parcourir une copie (for x in L[:]) ou construire une nouvelle liste : [x for x in L if condition].",
            "en": "Iterate over a copy (for x in L[:]) or build a new list: [x for x in L if condition].",
        },
        "bad": "L = [1, 2, 2, 3]\nfor x in L:\n    if x == 2:\n        L.remove(x)\nprint(L)   # [1, 2, 3] : un 2 a survécu",
        "good": "L = [1, 2, 2, 3]\nL = [x for x in L if x != 2]\nprint(L)   # [1, 3]",
        "levels": {
            "beginner": {
                "fr": "Tu lis une file de gens dans l'ordre, et tu en fais sortir un : tout le monde avance d'un pas, et tu passes à côté de la personne qui a pris sa place.",
                "en": "You read a queue of people in order and send one out: everyone steps forward, and you skip the person who took their place.",
            },
            "intermediate": {
                "fr": "L'itérateur de liste garde un indice. remove/pop/del décalent les éléments sans que l'indice recule. Ajouter pendant la boucle peut même la rendre infinie.",
                "en": "The list iterator keeps an index. remove/pop/del shift items without the index moving back. Appending during the loop can even make it infinite.",
            },
            "advanced": {
                "fr": "Pour un dict ou un set, modifier la taille pendant l'itération lève RuntimeError. Les compréhensions et filter() sont l'approche fonctionnelle, sans effet de bord.",
                "en": "For a dict or set, changing size during iteration raises RuntimeError. Comprehensions and filter() are the side-effect-free approach.",
            },
        },
    },
    {
        "id": "IS_EQ",
        "notion": "variables",
        "term": {"fr": "identité (is) / égalité (==)", "en": "identity (is) / equality (==)"},
        "name": {"fr": "is utilisé à la place de ==", "en": "is used instead of =="},
        "belief": {
            "fr": "« is veut dire « est égal à » en plus joli. »",
            "en": "“is just a prettier way of saying equals.”",
        },
        "truth": {
            "fr": "is teste l'identité (même objet en mémoire), == teste l'égalité de valeur. Deux valeurs égales peuvent être deux objets distincts.",
            "en": "is tests identity (same object in memory), == tests value equality. Two equal values can be two distinct objects.",
        },
        "fix": {
            "fr": "Comparer des valeurs avec == et !=. Réserver is / is not à None, True, False.",
            "en": "Compare values with == and !=. Keep is / is not for None, True, False.",
        },
        "bad": "mot = input()\nif mot is 'oui':   # peut être False\n    print('ok')",
        "good": "mot = input()\nif mot == 'oui':\n    print('ok')",
        "levels": {
            "beginner": {
                "fr": "Deux jumeaux se ressemblent (==) mais ne sont pas la même personne (is). Pour comparer des valeurs, demande « se ressemblent-ils ? », pas « sont-ils la même personne ? ».",
                "en": "Twins look alike (==) but are not the same person (is). To compare values, ask “do they look alike?”, not “are they the same person?”.",
            },
            "intermediate": {
                "fr": "CPython met en cache certains petits entiers et chaînes, donc is marche parfois par hasard, puis échoue ailleurs. Depuis Python 3.8, is avec un littéral lève un SyntaxWarning.",
                "en": "CPython caches some small ints and strings, so is works by accident sometimes and fails elsewhere. Since Python 3.8, is with a literal raises a SyntaxWarning.",
            },
            "advanced": {
                "fr": "L'internement (interning) est un détail d'implémentation, jamais une garantie du langage. is None est correct car None est un singleton.",
                "en": "Interning is an implementation detail, never a language guarantee. is None is correct because None is a singleton.",
            },
        },
    },
    {
        "id": "RET_PRINT",
        "notion": "portee",
        "term": {"fr": "return / print", "en": "return / print"},
        "name": {"fr": "print confondu avec return", "en": "print mistaken for return"},
        "belief": {
            "fr": "« Si ma fonction affiche le résultat, elle le renvoie. »",
            "en": "“If my function displays the result, it returns it.”",
        },
        "truth": {
            "fr": "print écrit à l'écran pour un humain. return renvoie une valeur au code appelant. Une fonction sans return renvoie None.",
            "en": "print writes to the screen for a human. return gives a value back to the calling code. A function without return gives back None.",
        },
        "fix": {
            "fr": "Remplacer print(résultat) par return résultat dans la fonction, et afficher à l'extérieur : print(f(...)).",
            "en": "Replace print(result) with return result in the function, and display outside: print(f(...)).",
        },
        "bad": "def carre(x):\n    print(x * x)\ny = carre(4) + 1   # TypeError : None + 1",
        "good": "def carre(x):\n    return x * x\ny = carre(4) + 1",
        "levels": {
            "beginner": {
                "fr": "print, c'est parler à voix haute : l'écran entend, mais le reste du programme n'a rien reçu. return, c'est tendre le résultat à celui qui t'a appelé.",
                "en": "print is speaking out loud: the screen hears it, but the rest of the program received nothing. return is handing the result to whoever called you.",
            },
            "intermediate": {
                "fr": "Une fonction qui retourne peut être testée, composée (f(g(x))) et réutilisée. Une fonction qui affiche ne le peut pas. Sépare le calcul de l'affichage.",
                "en": "A function that returns can be tested, composed (f(g(x))) and reused. One that prints cannot. Separate computing from displaying.",
            },
            "advanced": {
                "fr": "Fonctions pures : mêmes entrées, même sortie, pas d'effet de bord. C'est ce qui permet de tester avec assert f(2) == 4. print est un effet de bord.",
                "en": "Pure functions: same inputs, same output, no side effects. That is what allows assert f(2) == 4. print is a side effect.",
            },
        },
    },
    {
        "id": "INPLACE",
        "notion": "variables",
        "term": {"fr": "méthode en place / chaîne immuable", "en": "in-place method / immutable string"},
        "name": {"fr": "Méthode en place ou valeur retournée ?", "en": "In-place method or returned value?"},
        "belief": {
            "fr": "« L.sort() renvoie la liste triée ; s.upper() modifie s. »",
            "en": "“L.sort() returns the sorted list; s.upper() modifies s.”",
        },
        "truth": {
            "fr": "Les méthodes des listes (sort, append, reverse…) modifient en place et renvoient None. Les chaînes sont immuables : s.upper() renvoie une nouvelle chaîne et s ne change pas.",
            "en": "List methods (sort, append, reverse…) change the list in place and return None. Strings are immutable: s.upper() returns a new string and s does not change.",
        },
        "fix": {
            "fr": "Listes : L.sort() seul, ou L2 = sorted(L). Chaînes : s = s.upper().",
            "en": "Lists: L.sort() alone, or L2 = sorted(L). Strings: s = s.upper().",
        },
        "bad": "L = [3, 1, 2]\nL = L.sort()\nprint(L[0])   # TypeError : L vaut None",
        "good": "L = [3, 1, 2]\nL.sort()\nprint(L[0])",
        "levels": {
            "beginner": {
                "fr": "Trier un paquet de cartes à la main change le paquet, il n'en donne pas un autre : sort() fait pareil et ne rend rien. Une chaîne, au contraire, ne se modifie jamais : on obtient une nouvelle version.",
                "en": "Sorting a deck of cards by hand changes the deck, it doesn't hand you another: sort() does the same and returns nothing. A string, by contrast, never changes: you get a new version.",
            },
            "intermediate": {
                "fr": "Convention : une méthode qui modifie un objet mutable renvoie None, pour éviter de croire qu'elle a créé une copie. sorted(L) crée une nouvelle liste ; L.sort() trie en place.",
                "en": "Convention: a method that changes a mutable object returns None, to avoid thinking it made a copy. sorted(L) builds a new list; L.sort() sorts in place.",
            },
            "advanced": {
                "fr": "L'immuabilité rend les chaînes hachables et sûres comme clés de dictionnaire. Pour construire une longue chaîne, utilise ''.join(parts) plutôt que des += répétés.",
                "en": "Immutability makes strings hashable and safe as dict keys. To build a long string, use ''.join(parts) rather than repeated +=.",
            },
        },
    },
]

BY_ID = {c["id"]: c for c in TAXONOMY}
CLASS_IDS = [c["id"] for c in TAXONOMY]


def get(cid: str) -> dict:
    return BY_ID[cid]


def localized(cid: str, lang: str) -> dict:
    """Vue d'une classe dans une langue (fr/en) pour l'API."""
    c = BY_ID[cid]
    lg = "fr" if lang == "fr" else "en"
    return {
        "id": cid,
        "notion": c["notion"],
        "notion_label": NOTIONS[c["notion"]][lg],
        "term": c["term"],
        "name": c["name"][lg],
        "belief": c["belief"][lg],
        "truth": c["truth"][lg],
        "fix": c["fix"][lg],
        "bad": c["bad"],
        "good": c["good"],
        "levels": {k: v[lg] for k, v in c["levels"].items()},
    }
