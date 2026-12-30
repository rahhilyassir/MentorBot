def lire_fichier(chemin):
    """Lit tout le contenu d'un fichier texte et le retourne."""
    fichier = open(chemin, "r", encoding="utf-8")
    contenu = fichier.read()
    return contenu


if __name__ == "__main__":
    print(lire_fichier("donnees.txt"))
