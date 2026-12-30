# Fonctions et arguments par défaut mutables

## Le danger des valeurs par défaut mutables
En Python, la valeur par défaut d'un paramètre est évaluée une seule fois, à la définition de la fonction. Si cette valeur est un objet mutable (`[]`, `{}`, `set()`), toutes les modifications faites dans un appel sont conservées d'un appel à l'autre.

Exemple fautif :
```python
def ajouter_element(element, liste=[]):
    liste.append(element)
    return liste
```
Le premier appel `ajouter_element("a")` renvoie `["a"]`, mais le deuxième `ajouter_element("b")` renvoie `["a", "b"]` : la liste par défaut a été mutée.

## Correction recommandée
Utiliser `None` comme valeur par défaut et créer un nouvel objet à l'intérieur de la fonction :
```python
def ajouter_element(element, liste=None):
    if liste is None:
        liste = []
    liste.append(element)
    return liste
```
La même règle s'applique aux dictionnaires (`cache={}`) et aux ensembles (`vus=set()`). Une bonne pratique complémentaire consiste à écrire un test qui appelle la fonction deux fois et vérifie que les deux résultats sont indépendants. Les outils d'analyse statique comme `flake8-bugbear` (règle B006) signalent ce type de défaut.
