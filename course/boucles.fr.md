# Cours Python — Chapitre 2 : Les boucles

## range et les indices
<!-- concepts: OFF_BY_ONE -->
Les indices d'une liste de n éléments vont de 0 à n-1. `range(n)` produit 0, 1, …, n-1 : la borne de fin est exclue. `range(1, n + 1)` produit 1, …, n. Pour parcourir une liste, préfère `for x in liste:` qui évite toute erreur de borne.

## Boucle while et bornes
<!-- concepts: OFF_BY_ONE -->
Avec `while i < len(liste):`, la dernière valeur de `i` est `len(liste) - 1`. Avec `<=`, `i` atteint `len(liste)` et `liste[i]` lève une `IndexError`. Le dernier élément s'écrit `liste[-1]`, jamais `liste[len(liste)]`. Teste toujours la liste vide.

## Ne pas modifier une liste qu'on parcourt
<!-- concepts: MOD_ITER -->
La boucle `for` avance avec un compteur interne. Si on retire un élément pendant le parcours, les suivants glissent d'un cran et l'un d'eux est sauté. Solutions : parcourir une copie (`for x in liste[:]`) ou construire une nouvelle liste avec une compréhension : `[x for x in liste if x != 2]`.
