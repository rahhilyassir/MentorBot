def ajouter_element(element, liste=[]):
    """Ajoute un élément à la liste et retourne la liste."""
    liste.append(element)
    return liste


if __name__ == "__main__":
    print(ajouter_element("a"))
    print(ajouter_element("b"))
