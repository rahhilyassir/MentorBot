# Valeurs None et déréférencement

## None en Python
`None` est un objet spécial qui représente l'absence de valeur. Des fonctions comme `re.search`, `dict.get` ou une fonction personnalisée peuvent renvoyer `None` lorsqu'aucun résultat n'est trouvé. Tenter d'appeler une méthode sur `None`, par exemple `texte.strip()` alors que `texte` vaut `None`, provoque une exception `AttributeError: 'NoneType' object has no attribute 'strip'`.

## Prévenir le déréférencement de None
Avant d'utiliser une valeur potentiellement nulle, il faut la tester explicitement :
```python
def normaliser_texte(texte):
    if texte is None:
        return ""
    return texte.strip().lower()
```
On peut aussi utiliser le type `Optional[str]` et le vérificateur de types `mypy` pour repérer ces risques à la compilation statique. Pour les chaînes vides, ne pas confondre `None` et `""` : `if texte:` est faux dans les deux cas, alors que `if texte is None:` ne teste que l'absence de valeur.

## Bonnes pratiques
Retourner `None` explicitement quand une ressource est absente, documenter ce comportement dans la docstring, et générer un test avec une entrée `None` pour vérifier que la fonction ne plante pas. Éviter les `except Exception` trop larges qui masquent l'erreur au lieu de la traiter.
