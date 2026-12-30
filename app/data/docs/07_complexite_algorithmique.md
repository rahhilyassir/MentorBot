# Complexité algorithmique et choix des structures

## Notion de complexité
La complexité en temps décrit comment le nombre d'opérations évolue avec la taille `n` des données : O(1) pour un accès direct, O(log n) pour une recherche dichotomique, O(n) pour un parcours linéaire, O(n log n) pour un tri efficace, O(n²) pour deux boucles imbriquées.

## Pièges fréquents
Rechercher un élément avec `if x in liste` à l'intérieur d'une boucle parcourant une autre liste conduit à une complexité O(n²). Il est souvent préférable de convertir la première collection en `set` ou en `dict` pour obtenir une recherche en O(1) : `if x in ensemble`.

## Structures adaptées
`list` : accès par indice O(1), insertion en fin amortie O(1), recherche O(n). `dict` et `set` : recherche et insertion en moyenne O(1). `collections.deque` : ajout et retrait efficaces aux deux extrémités. Pour les grandes données, mesurer avec `time.perf_counter()` et éviter les optimisations prématurées : d'abord écrire un code correct, puis profiler.
