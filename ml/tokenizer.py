# -*- coding: utf-8 -*-
"""Tokenisation structurelle du code Python pour le classifieur de défauts (Projet H)."""
import keyword
import re

KEYWORDS = set(keyword.kwlist) | {
    "print", "len", "range", "open", "list", "dict", "set", "tuple", "sum", "min", "max", "abs", "enumerate",
    "zip", "sorted", "str", "int", "float", "bool", "None", "True", "False", "self", "isinstance", "append",
    "extend", "add", "read", "readlines", "write", "close", "strip", "lower", "upper", "split", "join", "get",
    "items", "keys", "values", "pop", "remove", "insert", "update",
}
# les noms de méthodes après un point sont conservés (append, strip, read...) pour distinguer les motifs
PAD, UNK, IND, NL, ID, NUM, STR = "<PAD>", "<UNK>", "<IND>", "<NL>", "<ID>", "<NUM>", "<STR>"
SPECIALS = [PAD, UNK, IND, NL, ID, NUM, STR]
MAX_LEN = 128

TOKEN_RE = re.compile(r'[A-Za-z_][A-Za-z0-9_]*|\d+(?:\.\d+)?|"[^"]*"|\'[^\']*\'|[^\s]')


def tokenize(code, max_len=MAX_LEN):
    tokens = []
    for line in (code or "").splitlines():
        # Le bloc d'exécution principal (if __name__ == "__main__": ...) est ignoré :
        # le classifieur se concentre sur les définitions de fonctions et leur logique.
        if line.lstrip().startswith("if __name__"):
            break
        if not line.strip():
            tokens.append(NL)
            continue
        stripped = line.lstrip(" \t")
        if len(stripped) != len(line):
            tokens.append(IND)
        prev = None
        for m in TOKEN_RE.finditer(stripped):
            tok = m.group(0)
            if prev == "." and (tok[0].isalpha() or tok[0] == "_"):
                tokens.append(tok.lower())
            elif tok[0].isalpha() or tok[0] == "_":
                low = tok.lower()
                tokens.append(low if (tok in KEYWORDS or low in KEYWORDS) else ID)
            elif tok[0].isdigit():
                tokens.append(NUM)
            elif tok[0] in "\"'":
                tokens.append(STR)
            else:
                tokens.append(tok)
            prev = tok
        tokens.append(NL)
    return tokens[:max_len]
