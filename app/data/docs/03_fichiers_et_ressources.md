# Fichiers, ressources et fermeture

## Ouvrir un fichier proprement
Lorsqu'un fichier est ouvert avec `open(...)`, il faut garantir sa fermeture, même si une exception survient pendant la lecture. En Python, le geste recommandé est le gestionnaire de contexte `with` :
```python
with open("donnees.txt", "r", encoding="utf-8") as fichier:
    contenu = fichier.read()
```
À la sortie du bloc `with`, le fichier est automatiquement fermé.

## Fuite de ressource
Écrire `f = open("donnees.txt"); contenu = f.read(); return contenu` sans `f.close()` ni `with` constitue une fuite de ressource : le descripteur de fichier reste occupé plus longtemps que nécessaire, ce qui peut conduire à l'épuisement des descripteurs disponibles ou à une erreur « Too many open files » dans un programme longue durée.

## Bonnes pratiques
Toujours préciser l'encodage (`encoding="utf-8"`) pour les fichiers texte. Utiliser `pathlib.Path` pour manipuler les chemins. Pour les ressources réseau, les connexions à une base de données ou les verrous, appliquer le même principe : contexte `with` ou bloc `try/finally` avec libération explicite. Un test structurel peut vérifier la présence de `with open` ou d'un appel `.close()`.
