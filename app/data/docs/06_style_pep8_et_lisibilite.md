# Style, PEP 8 et lisibilité

## PEP 8 en bref
La PEP 8 recommande 4 espaces d'indentation, des lignes de 79 caractères maximum, des noms de fonctions et variables en `snake_case`, des noms de classes en `CamelCase` et des constantes en `MAJUSCULES`. Les imports sont placés en haut du fichier, séparés en groupes (bibliothèque standard, bibliothèques tierces, modules locaux).

## Docstrings et commentaires
Chaque fonction publique mérite une docstring décrivant son rôle, ses paramètres et sa valeur de retour. Les commentaires expliquent le « pourquoi » (une décision, une contrainte) plutôt que le « comment » évident. Les annotations de type (`int`, `str`, `list[int]`, `Optional[str]`) améliorent la lisibilité et permettent la vérification statique.

## Outils
`ruff` et `flake8` vérifient le style et détectent de nombreux défauts ; `black` formate automatiquement le code ; `mypy` contrôle les types. Un code lisible, court et bien nommé réduit le nombre de bugs et facilite la revue par les pairs.
