# -*- coding: utf-8 -*-
"""Agent orchestrateur : sélection et exécution contrôlée des outils — Projet H.
Workflow : validation → analyse statique → classification DL → RAG documentaire → tests sandbox
→ synthèse LLM → comportement avatar → voix TTS. Chaque outil est tracé (durée, statut, résumé).
"""
import time
import uuid
from datetime import datetime

from . import behavior, classifier, config, db, llm_mentor, rag, static_analysis, test_runner, tts

MAX_CODE_CHARS = 20000

LABEL_QUERY_HINTS = {
    "mutable_default": "argument par défaut mutable liste dictionnaire None piège fonction",
    "off_by_one": "boucle range indice hors limites IndexError off-by-one",
    "resource_leak": "fichier open with fermeture ressource close",
    "infinite_loop": "boucle while condition progression incrément",
    "missing_return": "fonction valeur de retour return None",
    "none_dereference": "valeur None déréférencement tester AttributeError",
    "clean": "bonnes pratiques tests lisibilité PEP 8",
}


def build_rag_query(question, classification, static_res):
    parts = []
    if question:
        parts.append(question)
    label = classification.get("label", "clean")
    parts.append(LABEL_QUERY_HINTS.get(label, ""))
    findings = static_res.get("findings") or []
    if findings:
        parts.append(findings[0]["message"])
    if not any(parts):
        parts.append("bonnes pratiques Python")
    return " ".join(p for p in parts if p).strip()


class MentorAgent:
    def analyze(self, code, question=None):
        t_start = time.perf_counter()
        code = (code or "").strip()
        result = {
            "id": uuid.uuid4().hex[:12], "timestamp": datetime.now().isoformat(timespec="seconds"),
            "question": question, "code": code, "trace": [], "decision_log": [],
        }
        if not code:
            raise ValueError("Le code soumis est vide.")
        if len(code) > MAX_CODE_CHARS:
            raise ValueError(f"Le code dépasse la taille maximale autorisée ({MAX_CODE_CHARS} caractères).")

        def trace(tool, label, fn, summarize=None):
            t0 = time.perf_counter()
            entry = {"tool": tool, "label": label, "status": "ok", "duration_s": 0.0, "summary": ""}
            try:
                out = fn()
                entry["duration_s"] = round(time.perf_counter() - t0, 3)
                entry["summary"] = summarize(out) if summarize else ""
                return out
            except Exception as exc:
                entry["duration_s"] = round(time.perf_counter() - t0, 3)
                entry["status"] = "error"
                entry["summary"] = f"Erreur : {exc}"
                return None
            finally:
                result["trace"].append(entry)

        # 1) Analyse statique (AST)
        static_res = trace("analyse_statique", "Analyse statique du code (AST)",
                           lambda: static_analysis.analyze(code),
                           lambda o: ("Erreur de syntaxe ligne %d : %s" % (o["syntax_error"]["line"], o["syntax_error"]["message"]))
                           if o.get("syntax_ok") is False else o.get("summary", ""))
        if static_res is None:
            static_res = {"syntax_ok": False, "syntax_error": {"line": 0, "message": "analyse impossible"},
                          "findings": [], "summary": "Analyse indisponible"}
        result["static_analysis"] = static_res

        # 2) Classification Deep Learning
        classification = trace("classifieur_dl", "Classification du défaut (CodeDefectTransformer)",
                               lambda: classifier.classify(code),
                               lambda o: f"{o.get('label_fr')} (confiance {o.get('confidence', 0):.0%})" if o.get("available")
                               else f"Indisponible : {o.get('error')}")
        if classification is None:
            classification = {"available": False, "label": "clean", "label_fr": "Classifieur indisponible",
                              "confidence": 0.0, "probabilities": []}
        result["classification"] = classification

        # 3) RAG documentaire
        query = build_rag_query(question, classification, static_res)
        docs = trace("recherche_rag", "Recherche documentaire (RAG Python)",
                     lambda: rag.search_docs(query, top_k=3),
                     lambda o: f"{len(o)} extrait(s) — " + " ; ".join(f"{d['title']} › {d['section']}" for d in o))
        if docs is None:
            docs = []
        result["rag"] = {"query": query, "docs": docs, "status": rag.get_rag().status()}

        # 4) Génération de tests + exécution en sandbox
        if static_res.get("syntax_ok") is False:
            tests = {"ran": False, "status": "skipped", "description": "Erreur de syntaxe : impossible de générer et d'exécuter les tests.",
                     "generated_test_code": "", "stdout": "", "stderr": "", "tests": [], "exit_code": None,
                     "duration_s": 0.0, "command": "", "timeout_s": test_runner.TEST_TIMEOUT_S}
            trace("tests_sandbox", "Génération et exécution des tests (sandbox)",
                  lambda: tests, lambda o: "Ignoré : le code ne compile pas (erreur de syntaxe)")
            result["trace"][-1]["status"] = "skipped"
        else:
            tests = trace("tests_sandbox", "Génération et exécution des tests (sandbox pytest)",
                          lambda: test_runner.run_tests(code, classification.get("label", "clean"), static_res.get("findings")),
                          lambda o: f"statut : {o.get('status')} · {o.get('duration_s')} s · {o.get('description', '')[:90]}")
            if tests is None:
                tests = {"ran": False, "status": "error", "description": "Échec interne du lanceur de tests"}
        result["tests"] = tests

        # 5) Synthèse LLM
        llm_res = trace("synthese_llm", "Synthèse pédagogique (LLM local)",
                        lambda: llm_mentor.synthesize(code, question, classification, static_res, docs, tests),
                        lambda o: ("Explication générée par le LLM" if not o.get("used_fallback") else
                                   "Repli déterministe (LLM indisponible)") +
                                  (f", correction proposée" if o.get("correction") else ""))
        if llm_res is None:
            llm_res = {"explanation": llm_mentor.fallback_explanation(code, classification, static_res, docs, tests),
                       "correction": None, "used_fallback": True, "llm_meta": {}}
        result["explanation"] = llm_res["explanation"]
        result["correction"] = llm_res["correction"]
        llm_meta = llm_res.get("llm_meta", {})
        result["llm"] = {"used_fallback": llm_res.get("used_fallback", True), "meta": llm_meta,
                         "provider": llm_meta.get("provider", "deterministic" if llm_res.get("used_fallback", True) else "llm"),
                         "model": llm_meta.get("model", config.LLM_MODEL)}

        # 6) Comportement de l'avatar
        plan = trace("comportement_avatar", "Planification du comportement de l'avatar",
                     lambda: behavior.build_behavior(code, classification, static_res, tests, llm_res["explanation"]),
                     lambda o: f"état « {o['state']} » · émotion « {o['emotion']} » · ligne ciblée {o['primary_line']}")
        if plan is None:
            plan = {"state": "explaining", "emotion": "neutral", "gestures": [], "focus_lines": [],
                    "highlight": "info", "speech": "Je n'ai pas pu planifier mon comportement.", "primary_line": None}

        # 7) Voix TTS
        audio = trace("voix_tts", "Synthèse vocale française (SAPI)",
                      lambda: tts.synthesize(plan["speech"]),
                      lambda o: (f"Audio {o.get('duration_s')} s — voix {o.get('voice')}" if o.get("ok")
                                 else f"Indisponible : {o.get('error')}"))
        if audio is None:
            audio = {"ok": False, "audio_url": None, "duration_s": 0.0, "error": "échec TTS"}
        plan["audio"] = audio
        result["behavior"] = plan

        result["decision_log"] = [
            f"Code reçu : {static_res.get('n_lines', len(code.splitlines()))} lignes, {static_res.get('n_functions', 0)} fonction(s).",
            ("Erreur de syntaxe détectée → tests ignorés, priorité à la correction syntaxique."
             if static_res.get("syntax_ok") is False else
             f"Analyse statique : {len(static_res.get('findings', []))} anomalie(s)."),
            f"Classifieur DL : {classification.get('label_fr')} (confiance {classification.get('confidence', 0):.0%}).",
            f"RAG : {len(docs)} document(s) pertinent(s) récupéré(s) (backend {rag.get_rag().status().get('backend')}).",
            f"Tests sandbox : {tests.get('status')}" + (f" en {tests.get('duration_s')} s" if tests.get('ran') else ""),
            f"Synthèse : {'LLM local' if not llm_res.get('used_fallback') else 'repli déterministe'}.",
            f"Avatar : état {plan['state']} / émotion {plan['emotion']} → ligne {plan['primary_line']}.",
            f"Durée totale du pipeline : {round(time.perf_counter() - t_start, 2)} s.",
        ]
        result["total_duration_s"] = round(time.perf_counter() - t_start, 2)
        try:
            db.save_analysis(result)
        except Exception as exc:
            result["decision_log"].append(f"(Historique non enregistré : {exc})")
        return result

    def ask(self, code, question, classification=None, tests=None):
        code = (code or "").strip()
        question = (question or "").strip()
        if not question:
            raise ValueError("La question est vide.")
        trace = []
        t0 = time.perf_counter()
        docs = rag.search_docs(question, top_k=3)
        trace.append({"tool": "recherche_rag", "label": "Recherche documentaire (RAG Python)", "status": "ok",
                      "duration_s": round(time.perf_counter() - t0, 3),
                      "summary": f"{len(docs)} extrait(s) — " + " ; ".join(f"{d['title']} › {d['section']}" for d in docs)})
        t1 = time.perf_counter()
        llm_res = llm_mentor.answer_question(code, question, docs, classification, tests)
        trace.append({"tool": "synthese_llm", "label": "Réponse pédagogique (LLM local + RAG)", "status": "ok",
                      "duration_s": round(time.perf_counter() - t1, 3),
                      "summary": "Réponse générée" if not llm_res.get("used_fallback") else "Repli sans LLM"})
        plan = behavior.followup_behavior(llm_res["answer"])
        t2 = time.perf_counter()
        audio = tts.synthesize(plan["speech"])
        plan["audio"] = audio
        trace.append({"tool": "voix_tts", "label": "Synthèse vocale française (SAPI)", "status": "ok" if audio.get("ok") else "error",
                      "duration_s": round(time.perf_counter() - t2, 3),
                      "summary": f"Audio {audio.get('duration_s')} s" if audio.get("ok") else f"Indisponible : {audio.get('error')}"})
        return {"question": question, "answer": llm_res["answer"], "sources": docs, "behavior": plan,
                "used_fallback": llm_res.get("used_fallback", True), "llm_meta": llm_res.get("llm_meta", {}),
                "trace": trace, "timestamp": datetime.now().isoformat(timespec="seconds")}


_agent = None


def get_agent():
    global _agent
    if _agent is None:
        db.init_db()
        _agent = MentorAgent()
    return _agent
