# Bibliothèques standard utiles

## Fichiers et données
Le module `csv` lit et écrit des fichiers CSV avec `csv.DictReader` et `csv.DictWriter`. Le module `json` sérialise les dictionnaires avec `json.dumps` et `json.loads`. `pathlib.Path` simplifie la manipulation des chemins de fichiers de façon portable.

## Collections
`collections.Counter` compte les occurrences, `collections.defaultdict` fournit une valeur par défaut à la lecture d'une clé absente, `collections.deque` implémente une file efficace. `itertools` propose `chain`, `groupby`, `combinations` pour composer des itérateurs.

## Dates et mesures
`datetime` manipule dates et durées ; `time.perf_counter()` fournit une mesure de temps monotone adaptée aux mesures de performance. Pour la variance et la moyenne, le module `statistics` propose `mean`, `variance` (variance d'échantillon, ddof=1) et `pvariance` (variance de population, ddof=0). Préférer ces fonctions de la bibliothèque standard évite les erreurs d'arrondi et les dépendances inutiles.
