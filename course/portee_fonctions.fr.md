# Cours Python — Chapitre 3 : Fonctions et portée des variables

## Variables locales et globales
<!-- concepts: SCOPE -->
Une variable créée dans une fonction est locale : elle disparaît à la fin de l'appel. Dès qu'une fonction affecte un nom (`x = ...` ou `x += ...`), Python le traite comme local dans toute la fonction ; lire le global avant cela provoque `UnboundLocalError`. Bonne pratique : passer les valeurs en paramètres et retourner le résultat. Le mot-clé `global` existe mais complique les programmes.

## return et print
<!-- concepts: RET_PRINT -->
`print` affiche à l'écran, pour un humain. `return` renvoie une valeur au code qui a appelé la fonction. Une fonction sans `return` renvoie `None` : `carre(4) + 1` échoue si `carre` ne fait qu'afficher. Sépare le calcul (return) de l'affichage (print à l'extérieur).

## Arguments par défaut
<!-- concepts: MUT_DEFAULT -->
La valeur par défaut d'un paramètre est évaluée une seule fois, quand la fonction est définie. Avec `def f(x, l=[])`, la même liste est partagée entre tous les appels. On écrit `def f(x, l=None):` puis `if l is None: l = []` dans le corps de la fonction.
