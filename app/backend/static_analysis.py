# -*- coding: utf-8 -*-
"""Analyse statique de code Python par AST — Projet H.
Détecte des défauts structurels : argument mutable par défaut, fichier non fermé,
boucle sans progression, risque off-by-one, retour manquant, except nu, déréférencement de None.
"""
import ast

SEVERITY_ORDER = {"haute": 3, "moyenne": 2, "faible": 1}


def _call_name(node):
    if isinstance(node, ast.Call):
        f = node.func
        if isinstance(f, ast.Name):
            return f.id
        if isinstance(f, ast.Attribute):
            return f.attr
    return None


def _dotted(node):
    try:
        return ast.unparse(node)
    except Exception:
        return "?"


class DefectVisitor(ast.NodeVisitor):
    def __init__(self, source):
        self.source = source
        self.lines = source.splitlines()
        self.findings = []
        self.allowed_open_calls = set()
        self.function_depth = 0
        self.loop_vars = []

    # ---- helpers ---------------------------------------------------------- #
    def snippet(self, line):
        if 1 <= line <= len(self.lines):
            return self.lines[line - 1].strip()[:120]
        return ""

    def add(self, rule, severity, line, message, explanation):
        self.findings.append({
            "rule": rule, "severity": severity, "line": int(line or 0),
            "message": message, "explanation": explanation, "snippet": self.snippet(line or 0),
        })

    # ---- with open(...) : appels autorisés -------------------------------- #
    def visit_With(self, node):
        for item in node.items:
            if isinstance(item.context_expr, ast.Call) and _call_name(item.context_expr) == "open":
                self.allowed_open_calls.add(id(item.context_expr))
        self.generic_visit(node)

    def visit_Call(self, node):
        if _call_name(node) == "open" and id(node) not in self.allowed_open_calls:
            # ne pas signaler si un .close() est appelé sur la variable affectée (détection simple)
            if isinstance(node.parent if hasattr(node, "parent") else None, ast.Assign) or True:
                self.add("fichier-non-ferme", "haute", node.lineno,
                         "Fichier ouvert sans gestionnaire de contexte `with`",
                         "Le fichier ouvert avec open() n'est pas fermé de façon garantie. Utiliser `with open(...) as f:` "
                         "pour libérer automatiquement la ressource, même en cas d'exception.")
        self.generic_visit(node)

    # ---- fonctions : valeurs par défaut mutables et retour manquant ------- #
    def visit_FunctionDef(self, node):
        self._check_function(node)
        self.function_depth += 1
        self.generic_visit(node)
        self.function_depth -= 1

    visit_AsyncFunctionDef = visit_FunctionDef

    def _check_function(self, node):
        args = node.args
        defaults = list(args.defaults)
        positional = args.args[-len(defaults):] if defaults else []
        for arg, default in zip(positional, defaults):
            mutable = isinstance(default, (ast.List, ast.Dict, ast.Set, ast.ListComp, ast.DictComp, ast.SetComp))
            if not mutable and isinstance(default, ast.Call) and _call_name(default) in ("list", "dict", "set"):
                mutable = True
            if mutable:
                self.add("argument-mutable-par-defaut", "haute", node.lineno,
                         f"Argument par défaut mutable `{arg.arg}={_dotted(default)}` dans `{node.name}`",
                         "En Python, la valeur par défaut est évaluée une seule fois, à la définition de la fonction. "
                         "Un objet mutable partagé conserve les modifications d'un appel à l'autre. "
                         "Utiliser `None` par défaut puis créer un nouvel objet dans la fonction.")
        for kwarg, default in zip(args.kwonlyargs, args.kw_defaults):
            if default is not None and isinstance(default, (ast.List, ast.Dict, ast.Set, ast.ListComp, ast.DictComp, ast.SetComp)):
                self.add("argument-mutable-par-defaut", "haute", node.lineno,
                         f"Argument nommé mutable par défaut `{kwarg.arg}` dans `{node.name}`",
                         "Même problème que pour les arguments positionnels : préférer `None` et instancier dans la fonction.")
        # retour manquant (heuristique) : aucune instruction return avec valeur et au moins une affectation
        if not node.name.startswith("__"):
            has_return_value = any(isinstance(n, ast.Return) and n.value is not None for n in ast.walk(node))
            has_assign = any(isinstance(n, (ast.Assign, ast.AnnAssign)) for n in node.body)
            is_generator = any(isinstance(n, (ast.Yield, ast.YieldFrom)) for n in ast.walk(node))
            if not has_return_value and has_assign and not is_generator:
                self.add("retour-manquant", "moyenne", node.lineno,
                         f"La fonction `{node.name}` calcule une valeur mais ne renvoie rien (`return` absent)",
                         "La fonction affecte le résultat à une variable mais ne contient aucune instruction `return` avec valeur : "
                         "elle renvoie implicitement None. Ajouter `return resultat`.")

    # ---- boucles ---------------------------------------------------------- #
    @staticmethod
    def _assigned_names(body):
        names = set()
        for n in ast.walk(ast.Module(body=body, type_ignores=[])):
            if isinstance(n, ast.Name) and isinstance(n.ctx, (ast.Store, ast.AugStore if hasattr(ast, "AugStore") else ast.Store)):
                names.add(n.id)
            elif isinstance(n, ast.AugAssign) and isinstance(n.target, ast.Name):
                names.add(n.target.id)
            elif isinstance(n, ast.Assign):
                for t in n.targets:
                    if isinstance(t, ast.Name):
                        names.add(t.id)
        return names

    @staticmethod
    def _has_break(body):
        return any(isinstance(n, ast.Break) for n in ast.walk(ast.Module(body=body, type_ignores=[])))

    def visit_While(self, node):
        test = node.test
        modified = self._assigned_names(node.body)
        has_break = self._has_break(node.body)
        if isinstance(test, ast.Constant) and test.value is True:
            if not has_break:
                self.add("boucle-infinie", "haute", node.lineno,
                         "Boucle `while True` sans instruction `break`",
                         "La condition est toujours vraie et aucun `break` ne permet de sortir de la boucle : "
                         "le programme ne termine jamais. Ajouter une condition d'arrêt ou un `break`.")
        elif isinstance(test, ast.Compare) and isinstance(test.left, ast.Name):
            var = test.left.id
            if var not in modified and not has_break:
                self.add("boucle-sans-progression", "haute", node.lineno,
                         f"La boucle `while` ne modifie jamais la variable de condition `{var}`",
                         f"La variable `{var}` testée dans la condition n'est jamais mise à jour dans le corps de la boucle "
                         f"et aucun `break` n'existe : la boucle ne peut pas se terminer. Incrémenter/décrémenter `{var}`.")
        self.generic_visit(node)

    def visit_For(self, node):
        # risque off-by-one : range(len(x) + 1) ou x[i + k] avec k >= 1
        it = node.iter
        if isinstance(it, ast.Call) and _call_name(it) == "range":
            plus_one = False
            if it.args and isinstance(it.args[-1], ast.BinOp) and isinstance(it.args[-1].op, ast.Add) \
                    and isinstance(it.args[-1].right, ast.Constant) and it.args[-1].right.value == 1:
                plus_one = True
            if plus_one:
                self.add("risque-off-by-one", "haute", node.lineno,
                         "Boucle `for` avec `range(len(...) + 1)` : dernier indice hors limites",
                         "Les indices d'une liste vont de 0 à len(liste)-1. Avec range(len(liste)+1), le dernier tour "
                         "utilise l'indice len(liste) et lève une IndexError. Utiliser range(len(liste)).")
            if isinstance(node.target, ast.Name):
                self.loop_vars.append(node.target.id)
                for sub in ast.walk(ast.Module(body=node.body, type_ignores=[])):
                    if isinstance(sub, ast.Subscript) and isinstance(sub.slice, ast.BinOp) and isinstance(sub.slice.op, ast.Add):
                        if isinstance(sub.slice.left, ast.Name) and sub.slice.left.id == node.target.id and \
                                isinstance(sub.slice.right, ast.Constant) and isinstance(sub.slice.right.value, int) and sub.slice.right.value >= 1:
                            self.add("risque-off-by-one", "haute", sub.lineno,
                                     f"Accès à `{node.target.id} + {sub.slice.right.value}` dans une boucle `range(len(...))`",
                                     "L'accès dépasse la fin de la liste au dernier tour de boucle et provoque une IndexError.")
                            break
                self.loop_vars.pop()
        self.generic_visit(node)

    # ---- exceptions -------------------------------------------------------- #
    def visit_ExceptHandler(self, node):
        if node.type is None:
            self.add("except-nu", "moyenne", node.lineno,
                     "Clause `except:` nue (attrape toutes les exceptions, y compris SystemExit/KeyboardInterrupt)",
                     "Préférer attraper des exceptions précises (ValueError, FileNotFoundError...) et journaliser l'erreur.")
        self.generic_visit(node)

    # ---- déréférencement de None potentiel --------------------------------- #
    def visit_Attribute(self, node):
        # x.get(...).attr  ou  f().attr
        if isinstance(node.value, ast.Call):
            inner = node.value.func
            if isinstance(inner, ast.Attribute) and inner.attr == "get":
                self.add("dereferencement-none-potentiel", "moyenne", node.lineno,
                         f"Appel de `.{node.attr}` directement sur le résultat de `.get(...)`",
                         "La méthode dict.get() renvoie None si la clé est absente ; appeler une méthode sur ce résultat "
                         "provoque une AttributeError. Tester la valeur ou utiliser une valeur par défaut.")
        self.generic_visit(node)


def analyze(code):
    code = code or ""
    lines = code.splitlines()
    result = {"syntax_ok": True, "syntax_error": None, "findings": [], "n_lines": len(lines), "n_functions": 0}
    try:
        tree = ast.parse(code)
    except SyntaxError as exc:
        result["syntax_ok"] = False
        result["syntax_error"] = {"line": exc.lineno or 0, "offset": exc.offset or 0, "message": exc.msg or str(exc),
                                  "text": (exc.text or "").strip()}
        return result
    # ajoute le lien parent pour les besoins éventuels
    for parent in ast.walk(tree):
        for child in ast.iter_child_nodes(parent):
            child.parent = parent
    visitor = DefectVisitor(code)
    visitor.visit(tree)
    # déduplique par (rule, line)
    seen, findings = set(), []
    for f in sorted(visitor.findings, key=lambda x: (-SEVERITY_ORDER.get(x["severity"], 1), x["line"])):
        key = (f["rule"], f["line"])
        if key not in seen:
            seen.add(key)
            findings.append(f)
    result["findings"] = findings
    result["n_functions"] = sum(isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) for n in ast.walk(tree))
    result["summary"] = (f"{len(findings)} anomalie(s) statique(s) détectée(s)" if findings else
                         "Aucune anomalie statique détectée")
    return result
