def normaliser_texte(texte):
    """Nettoie un texte en supprimant les espaces et en le mettant en minuscules."""
    return texte.strip().lower()


if __name__ == "__main__":
    print(normaliser_texte(None))
