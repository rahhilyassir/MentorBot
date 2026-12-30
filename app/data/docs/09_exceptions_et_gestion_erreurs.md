# Exceptions et gestion des erreurs

## Attraper des exceptions précises
Un bloc `try/except` doit cibler des exceptions précises (`FileNotFoundError`, `ValueError`, `KeyError`) plutôt que `except Exception` qui masque les véritables bugs. Un `except` nu (`except:`) est une mauvaise pratique signalée par les analyseurs statiques (règle E722 de flake8).

## finally et contexte
Le bloc `finally` s'exécute dans tous les cas et convient pour libérer une ressource. Le gestionnaire de contexte `with` est encore plus sûr car il garantit la libération même en cas d'exception.

## Messages et journalisation
Lever une exception avec un message clair (`raise ValueError("le score doit être un entier")`) facilite le diagnostic. Utiliser le module `logging` plutôt que des `print` pour tracer les événements importants. Ne pas ignorer silencieusement une exception avec un `pass` : au minimum, journaliser l'erreur ou la convertir en valeur de retour documentée.
