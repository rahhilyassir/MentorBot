# -*- coding: utf-8 -*-
"""Tests automatisés du projet AI Programming Mentor Avatar (Projet H).
Exécution : python -m pytest tests -q
"""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.backend import behavior, classifier, config, static_analysis, test_runner  # noqa: E402


def _samples():
    return {s["id"]: s for s in json.loads(config.SAMPLES_JSON.read_text(encoding="utf-8"))}


# --------------------------------------------------------------------------- #
# Classifieur Deep Learning
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("sid,expected", [
    ("mutable_default", "mutable_default"), ("off_by_one", "off_by_one"), ("resource_leak", "resource_leak"),
    ("infinite_loop", "infinite_loop"), ("missing_return", "missing_return"),
    ("none_dereference", "none_dereference"), ("clean", "clean"),
])
def test_classifier_predicts_expected_class(sid, expected):
    res = classifier.classify(_samples()[sid]["code"])
    assert res["available"] is True
    assert res["label"] == expected
    assert res["confidence"] > 0.8
    assert len(res["probabilities"]) == 7


def test_classifier_ignores_main_block():
    code = _samples()["clean"]["code"] + "\nif __name__ == '__main__':\n    print('ok')\n"
    assert classifier.classify(code)["label"] == "clean"


# --------------------------------------------------------------------------- #
# Analyse statique AST
# --------------------------------------------------------------------------- #
def test_static_mutable_default():
    res = static_analysis.analyze(_samples()["mutable_default"]["code"])
    assert res["syntax_ok"] is True
    rules = {f["rule"] for f in res["findings"]}
    assert "argument-mutable-par-defaut" in rules


def test_static_resource_leak():
    rules = {f["rule"] for f in static_analysis.analyze(_samples()["resource_leak"]["code"])["findings"]}
    assert "fichier-non-ferme" in rules


def test_static_infinite_loop():
    rules = {f["rule"] for f in static_analysis.analyze(_samples()["infinite_loop"]["code"])["findings"]}
    assert "boucle-sans-progression" in rules


def test_static_off_by_one():
    rules = {f["rule"] for f in static_analysis.analyze(_samples()["off_by_one"]["code"])["findings"]}
    assert "risque-off-by-one" in rules


def test_static_missing_return():
    rules = {f["rule"] for f in static_analysis.analyze(_samples()["missing_return"]["code"])["findings"]}
    assert "retour-manquant" in rules


def test_static_bare_except():
    code = "def f():\n    try:\n        return 1\n    except:\n        pass\n"
    rules = {f["rule"] for f in static_analysis.analyze(code)["findings"]}
    assert "except-nu" in rules


def test_static_syntax_error():
    res = static_analysis.analyze("def f(:\n    pass\n")
    assert res["syntax_ok"] is False
    assert res["syntax_error"]["line"] == 1


def test_static_clean_code_has_no_findings():
    res = static_analysis.analyze(_samples()["clean"]["code"])
    assert res["syntax_ok"] is True
    assert res["findings"] == []


# --------------------------------------------------------------------------- #
# Génération et exécution des tests en sandbox
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("sid,expected", [
    ("mutable_default", "failed"), ("off_by_one", "failed"), ("resource_leak", "failed"),
    ("missing_return", "failed"), ("none_dereference", "failed"), ("clean", "passed"),
])
def test_generated_tests_detect_defect(sid, expected):
    code = _samples()[sid]["code"]
    label = classifier.classify(code)["label"]
    res = test_runner.run_tests(code, label, [])
    assert res["ran"] is True
    assert res["status"] == expected
    assert res["generated_test_code"]


def test_generated_tests_timeout_on_infinite_loop():
    code = _samples()["infinite_loop"]["code"]
    res = test_runner.run_tests(code, "infinite_loop", [])
    assert res["status"] == "timeout"
    assert res["timed_out"] is True


# --------------------------------------------------------------------------- #
# Comportement de l'avatar
# --------------------------------------------------------------------------- #
def test_behavior_warning_on_defect():
    code = _samples()["mutable_default"]["code"]
    cl = classifier.classify(code)
    st = static_analysis.analyze(code)
    plan = behavior.build_behavior(code, cl, st, {"status": "failed"}, "")
    assert plan["state"] == "warning"
    assert plan["highlight"] == "error"
    assert 1 in plan["focus_lines"]
    assert "Argument par défaut mutable" in plan["speech"]


def test_behavior_celebrates_clean_code():
    code = _samples()["clean"]["code"]
    cl = classifier.classify(code)
    st = static_analysis.analyze(code)
    plan = behavior.build_behavior(code, cl, st, {"status": "passed"}, "")
    assert plan["state"] == "celebrating"
    assert plan["emotion"] == "happy"
    assert plan["highlight"] == "success"


def test_behavior_infinite_loop_mentions_timeout():
    code = _samples()["infinite_loop"]["code"]
    cl = classifier.classify(code)
    st = static_analysis.analyze(code)
    plan = behavior.build_behavior(code, cl, st, {"status": "timeout"}, "")
    assert plan["state"] == "warning"
    assert "expiré" in plan["speech"]


# --------------------------------------------------------------------------- #
# API FastAPI (endpoints légers)
# --------------------------------------------------------------------------- #
def test_api_health_and_samples():
    from fastapi.testclient import TestClient
    from app.backend.main import app
    client = TestClient(app)
    r = client.get("/api/health")
    assert r.status_code == 200
    data = r.json()
    assert data["status"] == "ok"
    assert "ollama" in data and "classifier" in data
    r2 = client.get("/api/samples")
    assert r2.status_code == 200
    assert len(r2.json()["samples"]) == 7
    r3 = client.get("/api/audio/..%2Fsecret.wav")
    assert r3.status_code in (400, 404)
