# -*- coding: utf-8 -*-
"""Génération du jeu de données étiqueté de défauts Python (Projet H – AI Programming Mentor Avatar).
7 classes : mutable_default, off_by_one, resource_leak, infinite_loop, missing_return,
none_dereference, clean.  Jeu synthétique reproductible (seed=42), ~840 extraits.
"""
import csv
import json
import random
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT_DIR = HERE / "data"
OUT_DIR.mkdir(exist_ok=True)

CLASSES = ["mutable_default", "off_by_one", "resource_leak", "infinite_loop",
           "missing_return", "none_dereference", "clean"]

CLASS_FR = {
    "mutable_default": "Argument par défaut mutable",
    "off_by_one": "Erreur de décalage d’indice (off-by-one)",
    "resource_leak": "Ressource non fermée (fuite de fichier)",
    "infinite_loop": "Boucle sans condition de sortie (boucle infinie)",
    "missing_return": "Valeur de retour manquante",
    "none_dereference": "Déréférencement d’une valeur None potentielle",
    "clean": "Code correct (aucun défaut détecté)",
}

FUNCS = ["ajouter_element", "enregistrer_score", "ajouter_tache", "mettre_a_jour", "collecter", "memoriser",
         "inserer", "suivre_activite", "ajouter_cle", "enregistrer_option", "compter", "afficher_suivants",
         "parcourir", "lire_liste", "extraire", "sommer", "lire_fichier", "charger_texte", "sauvegarder",
         "compter_jusqua", "decompter", "repeter", "calculer_carre", "calculer_moyenne", "normaliser",
         "nettoyer_texte", "initiales", "formater_nom", "verifier_acces", "traiter_donnees", "mettre_en_forme"]
VARS = ["element", "valeur", "item", "tache", "score", "cle", "option", "donnee", "nombre", "x", "n", "texte",
        "nom", "message", "contenu", "fichier", "chemin", "liste", "nombres", "notes", "resultat", "total", "i",
        "compteur", "data", "config", "cache", "panier", "journal", "mots", "morceaux", "index"]
LISTS = ["liste", "elements", "items", "panier", "journal", "resultats", "taches", "notes", "valeurs", "cache"]
DICTS = ["cache", "config", "options", "donnees", "stock", "registre", "dictionnaire", "parametres"]
TEXTS = ["texte", "nom", "message", "chaine", "phrase", "mot", "contenu", "titre", "identifiant"]
FILES = ["donnees.txt", "notes.txt", "journal.log", "config.txt", "resultats.csv", "rapport.txt", "scores.csv"]
SEQS = ["nombres", "notes", "valeurs", "elements", "scores", "donnees", "liste", "tableau"]

rng = random.Random(42)


def doc(comment=None, docstring=None):
    parts = []
    if comment and rng.random() < 0.35:
        parts.append(f"    # {comment}")
    if docstring and rng.random() < 0.45:
        parts.append(f'    """{docstring}"""')
    return ("\n" + "\n".join(parts)) if parts else ""


def add_noise(fn, fn_name, params, body):
    """Ajoute parfois une ligne inoffensive ou un commentaire pour varier la forme."""
    lines = [f"def {fn_name}{('(' + params + ')') if params else ''}:"]
    if rng.random() < 0.5:
        lines.append(f'    """{rng.choice(["Traite les données fournies.", "Fonction utilitaire.", "Retourne un résultat.", "Calcule une valeur."])}"""')
    if rng.random() < 0.3:
        lines.append(f"    # {rng.choice(['étape principale', 'traitement', 'à compléter', 'logique métier'])}")
    lines.extend(body)
    code = "\n".join(lines)
    if rng.random() < 0.15:
        code = code + "\n\n"
    return code


# --------------------------------------------------------------------------- #
# Générateurs par classe
# --------------------------------------------------------------------------- #
def gen_mutable_default():
    fn = rng.choice(["ajouter_element", "enregistrer_score", "ajouter_tache", "memoriser", "ajouter_cle",
                     "enregistrer_option", "collecter", "inserer"])
    x = rng.choice(["element", "valeur", "item", "tache", "score", "cle", "option"])
    acc = rng.choice(LISTS)
    variant = rng.choice(["list", "dict", "set", "list_extend"])
    if variant == "list":
        default = rng.choice(["[]", "list()"])
        body = [f"    {acc}.append({x})", f"    return {acc}"]
        return add_noise(fn, f"{fn}({x}, {acc}={default})", "", body)
    if variant == "dict":
        default = rng.choice(["{}", "dict()"])
        v = rng.choice(["valeur", "item", "score", "donnee"])
        body = [f"    {acc}[{x}] = {v}", f"    return {acc}"]
        return add_noise(fn, f"{fn}({x}, {v}, {acc}={default})", "", body)
    if variant == "set":
        default = "set()"
        body = [f"    {acc}.add({x})", f"    return {acc}"]
        return add_noise(fn, f"{fn}({x}, {acc}={default})", "", body)
    default = "[]"
    items = rng.choice(["elements", "items", "valeurs"])
    body = [f"    {acc}.extend({items})", f"    return {acc}"]
    return add_noise(fn, f"{fn}({items}, {acc}={default})", "", body)


def gen_off_by_one():
    fn = rng.choice(["compter", "afficher_suivants", "parcourir", "lire_liste", "extraire", "sommer", "traiter_donnees"])
    seq = rng.choice(SEQS)
    variant = rng.choice(["i+1", "range_plus1", "i+2", "while_le"])
    if variant == "i+1":
        body = [f"    for i in range(len({seq})):", f"        print({seq}[i + 1])"]
        return add_noise(fn, f"{fn}({seq})", "", body)
    if variant == "range_plus1":
        body = [f"    for i in range(len({seq}) + 1):", f"        print({seq}[i])"]
        return add_noise(fn, f"{fn}({seq})", "", body)
    if variant == "i+2":
        body = [f"    for i in range(len({seq})):", f"        print({seq}[i + 2])"]
        return add_noise(fn, f"{fn}({seq})", "", body)
    body = ["    i = 0", f"    while i <= len({seq}):", f"        print({seq}[i])", "        i += 1"]
    return add_noise(fn, f"{fn}({seq})", "", body)


def gen_resource_leak():
    fn = rng.choice(["lire_fichier", "charger_texte", "extraire", "lire_liste", "traiter_donnees"])
    f = rng.choice(["f", "fichier", "flux", "fp"])
    path = rng.choice(["chemin", "fichier", "nom_fichier"])
    mode = rng.choice(['"r"', '"w"', '"a"'])
    data = rng.choice(FILES)
    variant = rng.choice(["read", "readlines", "write", "no_encoding"])
    call = f"open({rng.choice([path, repr(data)])}, {mode}" + (', encoding="utf-8"' if variant != "no_encoding" else "") + ")"
    if variant == "read":
        body = [f"    {f} = {call}", f"    contenu = {f}.read()", "    return contenu"]
    elif variant == "readlines":
        body = [f"    {f} = {call}", f"    lignes = {f}.readlines()", "    return lignes"]
    elif variant == "write":
        body = [f"    {f} = {call}", f"    {f}.write({path})"]
    else:
        f2 = rng.choice(["lignes", "resultat", "donnees"])
        body = [f"    {f} = {call}", f"    {f2} = {f}.read()", f"    return {f2}"]
    return add_noise(fn, f"{fn}({path})", "", body)


def gen_infinite_loop():
    fn = rng.choice(["compter_jusqua", "parcourir", "repeter", "traiter_donnees", "decompter", "afficher_suivants"])
    n = rng.choice(["n", "limite", "total", "nombre"])
    i = rng.choice(["i", "compteur", "indice", "k"])
    variant = rng.choice(["missing_incr", "while_true", "wrong_dir", "missing_update_cond"])
    if variant == "missing_incr":
        body = [f"    {i} = 0", f"    while {i} < {n}:", f"        print({i})"]
    elif variant == "while_true":
        body = ["    while True:", f"        print({rng.choice(['x', 'valeur', 'encore'])})"]
    elif variant == "wrong_dir":
        body = [f"    {i} = 0", f"    while {i} > {n}:", f"        print({i})", f"        {i} -= 1"]
    else:
        body = [f"    {i} = 0", f"    while {i} < {n}:", f"        print({i})", f"        if {i} < 0:",
                f"            {i} += 1"]
    return add_noise(fn, f"{fn}({n})", "", body)


def gen_missing_return():
    fn = rng.choice(["calculer_carre", "calculer_moyenne", "compter", "sommer", "extraire", "normaliser", "verifier_acces"])
    x = rng.choice(["x", "n", "nombre", "valeur"])
    res = rng.choice(["resultat", "total", "carre", "sortie", "valeur_finale"])
    variant = rng.choice(["no_return", "branch_return", "print_only", "doc_only"])
    if variant == "no_return":
        body = [f"    {res} = {x} * {x}"]
        return add_noise(fn, f"{fn}({x})", "", body)
    if variant == "branch_return":
        body = [f"    if {x} > 0:", f"        {res} = {x} * 2", f"        return {res}"]
        return add_noise(fn, f"{fn}({x})", "", body)
    if variant == "print_only":
        body = [f"    {res} = {x} + 10", f"    print({res})"]
        return add_noise(fn, f"{fn}({x})", "", body)
    body = [f"    {res} = {x} / 2", f"    {res} = {res} + 1"]
    return add_noise(fn, f"{fn}({x})", "", body)


def gen_none_dereference():
    fn = rng.choice(["normaliser_texte", "nettoyer_texte", "initiales", "formater_nom", "extraire", "mettre_en_forme"])
    t = rng.choice(TEXTS)
    variant = rng.choice(["strip_lower", "split", "index0", "upper", "len_strip", "dict_key"])
    if variant == "strip_lower":
        body = [f"    return {t}.strip().lower()"]
    elif variant == "split":
        body = [f"    mots = {t}.split()", "    return len(mots)"]
    elif variant == "index0":
        body = [f"    return {t}[0]"]
    elif variant == "upper":
        body = [f"    return {t}.upper()"]
    elif variant == "len_strip":
        body = [f"    return len({t}.strip())"]
    else:
        body = [f"    return {t}.get(\"nom\").upper()"]
    return add_noise(fn, f"{fn}({t})", "", body)


def gen_clean():
    kind = rng.choice(["mutable_default", "off_by_one", "resource_leak", "infinite_loop",
                       "missing_return", "none_dereference", "moyenne"])
    fn = rng.choice(["ajouter_element", "enregistrer_score", "compter", "parcourir", "lire_fichier", "charger_texte",
                     "normaliser_texte", "calculer_carre", "calculer_moyenne", "traiter_donnees"])
    if kind == "mutable_default":
        x = rng.choice(["element", "valeur", "item", "tache"])
        acc = rng.choice(LISTS)
        body = ["    if " + acc + " is None:", f"        {acc} = []", f"    {acc}.append({x})", f"    return {acc}"]
        return add_noise(fn, f"{fn}({x}, {acc}=None)", "", body)
    if kind == "off_by_one":
        seq = rng.choice(SEQS)
        body = [f"    for i in range(len({seq})):", f"        print({seq}[i])"]
        return add_noise(fn, f"{fn}({seq})", "", body)
    if kind == "resource_leak":
        path = rng.choice(["chemin", "nom_fichier"])
        body = [f'    with open({path}, "r", encoding="utf-8") as fichier:', "        contenu = fichier.read()", "    return contenu"]
        return add_noise(fn, f"{fn}({path})", "", body)
    if kind == "infinite_loop":
        n = rng.choice(["n", "limite"])
        i = rng.choice(["i", "compteur"])
        body = [f"    {i} = 0", f"    while {i} < {n}:", f"        print({i})", f"        {i} += 1"]
        return add_noise(fn, f"{fn}({n})", "", body)
    if kind == "missing_return":
        x = rng.choice(["x", "n", "valeur"])
        body = [f"    resultat = {x} * {x}", "    return resultat"]
        return add_noise(fn, f"{fn}({x})", "", body)
    if kind == "none_dereference":
        t = rng.choice(TEXTS)
        body = [f"    if {t} is None:", '        return ""', f"    return {t}.strip().lower()"]
        return add_noise(fn, f"{fn}({t})", "", body)
    notes = rng.choice(["notes", "valeurs", "scores"])
    body = [f"    if not {notes}:", "        return 0.0", f"    return sum({notes}) / len({notes})"]
    return add_noise(fn, f"{fn}({notes})", "", body)


GENERATORS = {
    "mutable_default": gen_mutable_default,
    "off_by_one": gen_off_by_one,
    "resource_leak": gen_resource_leak,
    "infinite_loop": gen_infinite_loop,
    "missing_return": gen_missing_return,
    "none_dereference": gen_none_dereference,
    "clean": gen_clean,
}


def generate(n_per_class=120):
    rows = []
    for cls in CLASSES:
        seen = set()
        tries = 0
        while len([r for r in rows if r["label"] == cls]) < n_per_class and tries < n_per_class * 40:
            tries += 1
            code = GENERATORS[cls]().strip("\n") + "\n"
            # vérifie que le code est syntaxiquement valide
            try:
                compile(code, "<dataset>", "exec")
            except SyntaxError:
                continue
            key = (cls, code)
            if key in seen:
                continue
            seen.add(key)
            rows.append({"code": code, "label": cls, "label_fr": CLASS_FR[cls]})
    rng.shuffle(rows)
    # découpage stratifié 70/15/15
    from collections import defaultdict
    by_class = defaultdict(list)
    for r in rows:
        by_class[r["label"]].append(r)
    final = []
    for cls, items in by_class.items():
        rng.shuffle(items)
        n = len(items)
        n_train, n_val = int(0.70 * n), int(0.15 * n)
        for idx, r in enumerate(items):
            r["split"] = "train" if idx < n_train else ("val" if idx < n_train + n_val else "test")
            final.append(r)
    rng.shuffle(final)
    return final


def main():
    rows = generate(120)
    with open(OUT_DIR / "dataset.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["code", "label", "label_fr", "split"])
        w.writeheader()
        w.writerows(rows)
    (OUT_DIR / "dataset.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    from collections import Counter
    print("Total exemples :", len(rows))
    print("Par classe :", dict(Counter(r["label"] for r in rows)))
    print("Par split :", dict(Counter(r["split"] for r in rows)))
    print("Par classe/split :", {c: dict(Counter(r["split"] for r in rows if r["label"] == c)) for c in CLASSES})


if __name__ == "__main__":
    main()
