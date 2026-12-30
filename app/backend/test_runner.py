# -*- coding: utf-8 -*-
"""Génération et exécution contrôlée de tests pytest en bac à sable — Projet H.
Les tests sont générés à partir du défaut détecté, exécutés dans un dossier temporaire isolé
avec timeout et sans accès aux variables d'environnement sensibles. Chaque résultat est prouvé
par le journal d'exécution (code de sortie, stdout/stderr, durée).
"""
import ast
import os
import re
import shutil
import subprocess
import sys
import time
import uuid

from . import config

TEST_TIMEOUT_S = 8

HARNESS_CODE = """# -*- coding: utf-8 -*-
# Harnais d'exécution léger pour tests générés au format pytest (fonctions test_* avec assert).
import importlib, os, sys, time, traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def main():
    mod = importlib.import_module("test_solution")
    names = sorted(n for n in dir(mod) if n.startswith("test_") and callable(getattr(mod, n)))
    passed = failed = 0
    for name in names:
        try:
            getattr(mod, name)()
            print(f"TEST {name} PASSED")
            passed += 1
        except Exception as exc:
            print(f"TEST {name} FAILED")
            print(f"  -> {type(exc).__name__}: {exc}")
            traceback.print_exc(limit=3)
            failed += 1
    print(f"RESULT {passed} passed, {failed} failed")
    sys.exit(1 if failed else 0)

if __name__ == "__main__":
    main()
"""

SAMPLE_VALUES = {
    "list": "[10, 20, 30]",
    "number": "4",
    "str": '"exemple"',
    "text": '"  Bonjour le Monde  "',
}


def _functions(code):
    tree = ast.parse(code)
    funcs = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            args = [a.arg for a in node.args.args]
            defaults = len(node.args.defaults)
            required = args[: len(args) - defaults] if defaults else args
            mutable_params = []
            for a, d in zip(node.args.args[len(node.args.args) - defaults:], node.args.defaults):
                if isinstance(d, (ast.List, ast.Dict, ast.Set, ast.ListComp, ast.DictComp, ast.SetComp)) or (
                        isinstance(d, ast.Call) and isinstance(d.func, ast.Name) and d.func.id in ("list", "dict", "set")):
                    mutable_params.append(a.arg)
            funcs.append({"name": node.name, "args": args, "required": required, "mutable_params": mutable_params,
                          "lineno": node.lineno})
    return funcs


def _sample_arg(argname, index=0):
    n = (argname or "").lower()
    if any(k in n for k in ("liste", "notes", "nombres", "valeurs", "elements", "items", "scores", "donnees", "seq", "tableau")):
        return "[10, 20, 30]"
    if any(k in n for k in ("texte", "nom", "message", "chaine", "phrase", "titre", "identifiant")):
        return '"exemple"'
    if any(k in n for k in ("x", "n", "nombre", "age", "valeur", "score", "element", "item", "tache", "cle", "seuil")):
        return str(3 + index)
    return "1"


def generate_tests(code, label, findings=None):
    """Retourne (test_code, description) adaptés au défaut détecté."""
    try:
        funcs = _functions(code)
    except SyntaxError:
        return None, "Code non compilable : impossible de générer des tests."
    if not funcs:
        return None, "Aucune fonction détectée dans le code : aucun test généré."
    fn = funcs[0]
    name = fn["name"]
    header = ("import sys, pathlib, inspect\n"
              "sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))\n"
              "import solution\n\n")
    tests = []

    if label == "mutable_default":
        req = fn["required"] or (fn["args"][:1])
        arg1 = _sample_arg(req[0] if req else "element", 0) if req else '"a"'
        second = '"b"' if arg1.startswith('"') else "99"
        extra = ""
        if len(fn["required"]) >= 2:
            v1 = _sample_arg(fn["required"][1], 1)
            v2 = '"y"' if v1.startswith('"') else "42"
            call1 = f"solution.{name}({arg1}, {v1})"
            call2 = f"solution.{name}({second}, {v2})"
        else:
            call1 = f"solution.{name}({arg1})"
            call2 = f"solution.{name}({second})"
        tests.append(("test_valeur_par_defaut_non_partagee",
                      f"    r1 = {call1}\n    r2 = {call2}\n"
                      "    assert r2 is not r1\n"
                      "    assert len(r2) == 1, 'La valeur par defaut mutable est partagee entre deux appels'\n"))
        desc = "Test d'indépendance : deux appels successifs ne doivent pas partager la même valeur par défaut."
    elif label == "off_by_one":
        arg = "[10, 20, 30]"
        tests.append(("test_pas_de_depassement_indice",
                      f"    {call_safe(name, arg)}\n"))
        desc = "Test d'exécution sur une liste de 3 éléments : aucun dépassement d'indice ne doit survenir."
    elif label == "infinite_loop":
        req = fn["required"] or fn["args"][:1] or ["n"]
        tests.append(("test_boucle_se_termine",
                      f"    solution.{name}({_sample_arg(req[0], 0)})\n"))
        desc = "Test d'exécution : la fonction doit se terminer (délai maximal de 7 s, sinon timeout = boucle non terminée)."
    elif label == "missing_return":
        req = fn["required"] or fn["args"][:1] or ["x"]
        tests.append(("test_valeur_de_retour_presente",
                      f"    resultat = solution.{name}({_sample_arg(req[0], 0)})\n"
                      "    assert resultat is not None, 'La fonction ne retourne aucune valeur (None)'\n"))
        desc = "Test de valeur de retour : la fonction doit renvoyer un résultat différent de None."
    elif label == "resource_leak":
        tests.append(("test_ressource_fermee",
                      f"    import inspect\n    source = inspect.getsource(solution.{name})\n"
                      "    assert ('with open' in source) or ('.close()' in source), 'Le fichier n est pas ferme (with/close absent)'\n"))
        desc = "Test structurel : la fonction doit utiliser `with open(...)` ou appeler `.close()` pour libérer le fichier."
    elif label == "none_dereference":
        req = fn["required"] or fn["args"][:1] or ["texte"]
        call = f"solution.{name}(None)" if len(fn["args"]) == 1 else f"solution.{name}(None, 1)"
        tests.append(("test_entree_none_geree",
                      f"    resultat = {call}\n"
                      "    assert resultat is None or resultat == '' or resultat == [] or resultat == 0\n"))
        desc = "Test avec l'entrée None : la fonction ne doit pas planter (AttributeError / TypeError)."
    else:  # clean ou autre
        req = fn["required"] or fn["args"]
        args = ", ".join(_sample_arg(a, i) for i, a in enumerate(req))
        if "moyenne" in name and req:
            tests.append(("test_moyenne_correcte",
                          f"    resultat = solution.{name}([12, 15, 9])\n"
                          "    assert abs(resultat - 12.0) < 1e-6\n"
                          f"    assert solution.{name}([]) == 0.0\n"))
            desc = "Tests fonctionnels : moyenne de [12, 15, 9] = 12.0 et liste vide = 0.0."
        else:
            tests.append(("test_execution_sans_erreur",
                          f"    solution.{name}({args})\n"))
            desc = "Test de fumée : appel de la fonction avec des arguments types, sans exception attendue."

    body = header
    for tname, tbody in tests:
        body += f"def {tname}():\n{tbody}\n"
    return body, desc


def call_safe(name, arg):
    return f"solution.{name}({arg})"


def _parse_tests(stdout):
    tests = []
    for m in re.finditer(r"^TEST\s+([\w]+)\s+(PASSED|FAILED)\s*$", stdout, flags=re.M):
        tests.append({"name": m.group(1), "status": m.group(2).lower()})
    return tests


def run_tests(code, label, findings=None):
    """Génère les tests, les exécute dans un dossier sandbox isolé avec timeout, retourne un résultat prouvé."""
    t0 = time.perf_counter()
    test_code, desc = generate_tests(code, label, findings)
    base = {
        "ran": False, "status": "skipped", "description": desc, "generated_test_code": test_code or "",
        "exit_code": None, "stdout": "", "stderr": "", "duration_s": 0.0, "tests": [], "command": "",
        "proof_id": uuid.uuid4().hex[:10], "timeout_s": TEST_TIMEOUT_S,
    }
    if not test_code:
        return base
    sandbox = config.SANDBOX_DIR / f"run_{uuid.uuid4().hex[:10]}"
    sandbox.mkdir(parents=True, exist_ok=True)
    try:
        (sandbox / "solution.py").write_text(code, encoding="utf-8")
        (sandbox / "test_solution.py").write_text(test_code, encoding="utf-8")
        (sandbox / "_run_tests.py").write_text(HARNESS_CODE, encoding="utf-8")
        cmd = [sys.executable, "-I", "-X", "utf8", "_run_tests.py"]
        env = {"PATH": os.environ.get("PATH", ""), "SYSTEMROOT": os.environ.get("SYSTEMROOT", "C:\\Windows"),
               "TEMP": str(sandbox), "TMP": str(sandbox), "PYTHONIOENCODING": "utf-8"}
        proc = subprocess.Popen(cmd, cwd=str(sandbox), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                                encoding="utf-8", errors="replace", env=env,
                                creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0))
        timed_out = False
        try:
            stdout, stderr = proc.communicate(timeout=TEST_TIMEOUT_S)
            exit_code = proc.returncode
        except subprocess.TimeoutExpired:
            timed_out = True
            try:
                subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True, timeout=10)
            except Exception:
                proc.kill()
            try:
                stdout, stderr = proc.communicate(timeout=3)
            except Exception:
                stdout, stderr = "", ""
            exit_code = -9
        duration = round(time.perf_counter() - t0, 2)
        stdout = (stdout or "")[:6000]
        stderr = (stderr or "")[:3000]
        tests = _parse_tests(stdout)
        if timed_out:
            status = "timeout"
            stdout += f"\n[TIMEOUT] Processus interrompu après {TEST_TIMEOUT_S} s : la fonction ne termine pas (boucle infinie probable)."
        elif exit_code == 0:
            status = "passed"
        elif any(t["status"] == "failed" for t in tests):
            status = "failed"
        else:
            status = "error"
        return {**base, "ran": True, "status": status, "exit_code": exit_code, "stdout": stdout, "stderr": stderr,
                "duration_s": duration, "tests": tests,
                "command": "python -I -X utf8 _run_tests.py",
                "sandbox": f"run_{sandbox.name.split('_')[-1]}", "timed_out": timed_out}
    finally:
        shutil.rmtree(sandbox, ignore_errors=True)
