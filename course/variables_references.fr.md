# Cours Python — Chapitre 1 : Variables et références

## Une variable est une étiquette
<!-- concepts: REF_COPY -->
En Python, une variable n'est pas une boîte qui contient une valeur : c'est une étiquette collée sur un objet en mémoire. Quand on écrit `b = a`, on colle une deuxième étiquette sur le même objet. Pour les listes, les dictionnaires et les ensembles (objets mutables), modifier l'objet via `b` le modifie aussi pour `a`.

## Copier une liste
<!-- concepts: REF_COPY -->
Pour obtenir un objet indépendant, on copie : `b = a.copy()`, `b = list(a)` ou `b = a[:]`. Ces copies sont superficielles : les sous-listes restent partagées. Pour une liste de listes, on utilise `copy.deepcopy(a)`. Attention aux grilles : `[[0] * 3] * 3` répète la même ligne trois fois ; on écrit `[[0] * 3 for _ in range(3)]`.

## Affectation et égalité
<!-- concepts: ASSIGN_EQ -->
Le signe `=` range une valeur dans un nom (affectation). L'opérateur `==` pose une question et renvoie `True` ou `False`. Dans un `if` ou un `while`, on écrit toujours `==`. Une ligne `x == 5` seule compare mais ne change rien.

## Le clavier ne donne que du texte
<!-- concepts: TYPE_INPUT -->
`input()` renvoie toujours une chaîne de caractères. Pour calculer ou comparer des nombres, on convertit : `n = int(input("n ? "))`. Sans conversion, `'2' + '3'` vaut `'23'` et `'5' + 1` provoque une `TypeError`.

## is ou == ?
<!-- concepts: IS_EQ -->
`==` compare les valeurs, `is` compare les identités (le même objet en mémoire). On écrit `if mot == "oui"`. On réserve `is` aux comparaisons avec `None` : `if x is None`. Deux listes égales peuvent être deux objets distincts.

## Méthodes en place et chaînes immuables
<!-- concepts: INPLACE -->
Les méthodes de liste `sort`, `append`, `reverse` modifient la liste et renvoient `None` : `L = L.sort()` détruit la liste. Pour obtenir une nouvelle liste triée, on écrit `sorted(L)`. Les chaînes sont immuables : `s.upper()` renvoie une nouvelle chaîne, il faut l'affecter : `s = s.upper()`.
