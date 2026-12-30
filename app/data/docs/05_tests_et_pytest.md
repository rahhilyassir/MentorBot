# Tests unitaires et pytest

## Pourquoi tester ?
Un test unitaire vérifie automatiquement le comportement attendu d'une fonction sur des cas précis. Il permet de détecter les régressions et de documenter les hypothèses du code. Le framework `pytest` est le standard de fait en Python : il découvre les fichiers `test_*.py` et les fonctions `test_*`, et exécute les instructions `assert`.

## Exemple de test
```python
from solution import ajouter_element

def test_liste_independante():
    premier = ajouter_element("a")
    second = ajouter_element("b")
    assert second == ["b"]
```
Ce test échoue si la fonction utilise une liste mutable par défaut, car `second` vaudrait `["a", "b"]`.

## Bonnes pratiques de test
Tester les cas normaux, les cas limites (liste vide, valeur `None`, zéro élément) et les cas d'erreur attendus (`pytest.raises`). Chaque test doit être indépendant, rapide et déterministe. Exécuter les tests dans un environnement isolé, avec un délai maximal : une boucle infinie fait échouer le test par dépassement de délai (timeout). Ne jamais déclarer un test réussi sans disposer du journal d'exécution (code de sortie, sortie standard, durée).
