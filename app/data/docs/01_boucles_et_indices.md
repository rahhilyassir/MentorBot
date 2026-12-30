# Boucles, indices et erreurs off-by-one

## Le piège des indices en Python
En Python, les indices d'une liste vont de `0` à `len(liste) - 1`. Une boucle correcte pour parcourir une liste est donc `for i in range(len(liste))` suivie d'un accès à `liste[i]`, ou plus simplement `for element in liste`.

## Erreur off-by-one
L'erreur « off-by-one » (décalage d'indice) consiste à lire un élément juste avant le début ou juste après la fin de la liste. Exemples typiques :
- `for i in range(len(liste) + 1): print(liste[i])` provoque une `IndexError` au dernier tour car `i` atteint `len(liste)`.
- `for i in range(len(liste)): print(liste[i + 1])` lit `liste[len(liste)]` au dernier tour : index hors limites.
- `while i <= len(liste)` est également fautif ; il faut utiliser `while i < len(liste)`.

## Bonnes pratiques
Préférer l'itération directe `for element in liste`, ou `enumerate(liste)` lorsque l'indice est nécessaire. Vérifier systématiquement les bornes avec des tests sur une liste vide, une liste d'un élément et une liste de plusieurs éléments. En cas d'`IndexError`, le message indique `list index out of range` : c'est le signal typique d'une erreur off-by-one.
