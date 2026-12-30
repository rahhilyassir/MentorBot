def afficher_suivants(nombres):
    """Affiche l'élément suivant pour chaque position de la liste."""
    for i in range(len(nombres)):
        print(nombres[i + 1])


if __name__ == "__main__":
    afficher_suivants([10, 20, 30])
