# Bonnes pratiques de sécurité du code Python

## Validation des entrées
Toute donnée venant de l'utilisateur, d'un fichier ou d'un réseau doit être validée avant d'être utilisée : type, longueur, plage de valeurs, format. Ne jamais faire confiance à une entrée sans contrôle.

## Dangers de eval et exec
Les fonctions `eval()` et `exec()` exécutent du code arbitraire. Elles sont à proscrire pour traiter des entrées utilisateur. Pour convertir une chaîne en nombre, utiliser `int()` ou `float()` dans un bloc `try/except ValueError`.

## Gestion des secrets et des chemins
Ne jamais écrire de mot de passe ou de clé d'API en dur dans le code source ; utiliser des variables d'environnement ou un coffre-fort de secrets. Pour les chemins de fichiers, éviter la concaténation naïve et utiliser `pathlib.Path` ; se méfier du « path traversal » (`../`) lorsque le nom du fichier vient de l'utilisateur. Enfin, ne jamais afficher de trace complète contenant des données sensibles dans une réponse à l'utilisateur.
