# -*- coding: utf-8 -*-
"""Génération du comportement de l'avatar (parole, expression, gestes, lignes ciblées) — Projet H."""
import re

# États comportementaux : idle, listening, thinking, explaining, pointing, warning, celebrating
STATE_BY_LABEL = {
    "mutable_default": ("warning", "concerned"),
    "off_by_one": ("warning", "concerned"),
    "resource_leak": ("warning", "concerned"),
    "infinite_loop": ("warning", "serious"),
    "missing_return": ("pointing", "concerned"),
    "none_dereference": ("warning", "concerned"),
    "clean": ("celebrating", "happy"),
}


def _line_for_label(code, label, findings):
    """Détermine la ligne à pointer si l'analyse statique ne l'a pas déjà fournie."""
    if findings:
        return int(findings[0]["line"])
    lines = code.splitlines()
    patterns = {
        "none_dereference": r"\.(strip|lower|upper|split|get)\s*\(",
        "missing_return": r"^\s*def\s+",
        "mutable_default": r"^\s*def\s+.*(=\s*\[|=\s*\{|=\s*set\(|=\s*list\(|=\s*dict\()",
        "off_by_one": r"\[\s*\w+\s*\+\s*\d+\s*\]|range\([^)]*\+\s*1",
        "resource_leak": r"\bopen\s*\(",
        "infinite_loop": r"^\s*while\s+",
    }
    pat = patterns.get(label)
    if pat:
        for i, line in enumerate(lines, start=1):
            if re.search(pat, line):
                return i
    for i, line in enumerate(lines, start=1):
        if line.strip() and not line.strip().startswith(("#", '"""', "'''")):
            return i
    return 1


def _short_speech(label, label_fr, line, tests, classification, static_res):
    st = tests.get("status") if tests else "skipped"
    if static_res.get("syntax_ok") is False:
        se = static_res["syntax_error"]
        return (f"J'ai trouvé une erreur de syntaxe à la ligne {se['line']}. Python ne peut pas compiler le programme. "
                "Corrigeons-la ensemble avant de lancer les tests.")
    if label == "clean" and st == "passed" and not (static_res.get("findings") or []):
        return ("Bravo ! Ton code est correct : le classifieur ne détecte aucun défaut, l'analyse statique est propre "
                "et les tests passent avec succès. Continue comme ça !")
    if label == "clean" and st != "passed":
        return (f"Le classifieur pense que le code est correct, mais le test généré a échoué à la ligne {line}. "
                "Regardons ensemble ce comportement inattendu.")
    outcome = {"failed": "a échoué", "timeout": "a expiré : la fonction ne se termine pas", "passed": "a réussi",
               "error": "n'a pas pu s'exécuter", "skipped": "n'a pas été exécuté"}.get(st, "n'a pas abouti")
    return (f"J'ai repéré un défaut de type « {label_fr} » à la ligne {line}. Le test généré {outcome}. "
            "Je t'explique la cause et je te propose une correction.")


def build_behavior(code, classification, static_res, tests, explanation=None):
    label = classification.get("label", "clean")
    label_fr = classification.get("label_fr", label)
    findings = static_res.get("findings") or []
    state, emotion = STATE_BY_LABEL.get(label, ("explaining", "neutral"))
    st = tests.get("status") if tests else "skipped"
    if static_res.get("syntax_ok") is False:
        state, emotion = "warning", "concerned"
    if label == "clean" and st in ("failed", "timeout", "error"):
        state, emotion = "pointing", "surprised"
    if label == "clean" and findings:
        state, emotion = "explaining", "neutral"
    line = _line_for_label(code, label, findings)
    focus_lines = sorted({int(f["line"]) for f in findings if f.get("line")} | {line})[:4]
    speech = _short_speech(label, label_fr, line, tests, classification, static_res)

    if state == "warning":
        gestures = [{"type": "warn_shake", "duration": 1.3}, {"type": "point", "line": line, "duration": 3.2},
                    {"type": "nod", "duration": 1.0}]
        highlight = "error"
    elif state == "celebrating":
        gestures = [{"type": "celebrate", "duration": 2.4}, {"type": "nod", "duration": 1.0}]
        highlight = "success"
    elif state == "pointing":
        gestures = [{"type": "point", "line": line, "duration": 3.4}, {"type": "explain", "duration": 1.8}]
        highlight = "error"
    else:
        gestures = [{"type": "explain", "duration": 3.0}, {"type": "point", "line": line, "duration": 2.2}]
        highlight = "info"
    return {
        "state": state, "emotion": emotion, "gestures": gestures, "focus_lines": focus_lines,
        "highlight": highlight, "speech": speech, "primary_line": line,
    }


def followup_behavior(answer):
    speech = answer.strip().replace("\n", " ")
    if len(speech) > 300:
        speech = speech[:297].rsplit(" ", 1)[0] + "…"
    return {"state": "explaining", "emotion": "encouraging",
            "gestures": [{"type": "explain", "duration": 2.6}, {"type": "nod", "duration": 1.0}],
            "focus_lines": [], "highlight": "info", "speech": speech, "primary_line": None}
