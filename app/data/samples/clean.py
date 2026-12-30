def calculer_moyenne(notes):
    """Retourne la moyenne des notes, ou 0.0 si la liste est vide."""
    if not notes:
        return 0.0
    return sum(notes) / len(notes)


if __name__ == "__main__":
    print(calculer_moyenne([12, 15, 9]))
    print(calculer_moyenne([]))
