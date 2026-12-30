# -*- coding: utf-8 -*-
"""Interaction avec le LLM : prompts pédagogiques, API (DeepSeek) et replis — Projet H.
Chaîne de génération : API compatible OpenAI (clé dans .env) → Ollama local → explication déterministe.
Composante : YASSIR Rahhil (avec l'orchestration de l'agent).
"""
import json
import re
import time

import requests

from . import config

SYSTEM_PROMPT = (
    "Tu es MentorBot, un tuteur pédagogique de programmation Python, bienveillant, clair et précis. "
    "Tu réponds en français, en 5 à 7 phrases maximum. Tu t'appuies UNIQUEMENT sur les preuves fournies "
    "(classification, analyse statique, documentation, résultat des tests). Tu ne prétends jamais avoir exécuté "
    "un test sans preuve : si le journal dit que le test a échoué ou a expiré, tu le dis. Tu cites la ou les lignes "
    "en cause lorsqu'il y a un défaut. S'il n'y a AUCUN défaut (code correct, aucune anomalie statique, tests réussis), "
    "tu le dis clairement sans inventer de problème et tu peux proposer une amélioration facultative. "
    "Sinon, termine par une correction proposée dans un unique bloc ```python ...```."
)


def ollama_status():
    """État du serveur Ollama local (utile pour le repli LLM et les embeddings RAG)."""
    try:
        r = requests.get(f"{config.OLLAMA_URL}/api/tags", timeout=8)
        r.raise_for_status()
        models = [m.get("name") for m in r.json().get("models", [])]
        return True, models, ""
    except Exception as exc:
        return False, [], f"{type(exc).__name__}: {str(exc)[:180]}"


_api_status_cache = {"t": 0.0, "result": None}


def api_status(force=False):
    """Vérifie la clé API du LLM (endpoint /models, compatible OpenAI). Résultat mis en cache 30 s."""
    if not config.LLM_API_KEY:
        return False, [], "Clé API LLM absente (MENTOR_LLM_API_KEY)"
    now = time.perf_counter()
    cached = _api_status_cache["result"]
    if not force and cached is not None and now - _api_status_cache["t"] < 30:
        return cached
    try:
        r = requests.get(f"{config.LLM_API_URL}/models",
                         headers={"Authorization": f"Bearer {config.LLM_API_KEY}"}, timeout=10)
        r.raise_for_status()
        models = [m.get("id", "") for m in r.json().get("data", []) if m.get("id")]
        res = (True, models, "")
    except Exception as exc:
        res = (False, [], f"{type(exc).__name__}: {str(exc)[:180]}")
    _api_status_cache["t"] = now
    _api_status_cache["result"] = res
    return res


def llm_status():
    """État du fournisseur LLM actif : API prioritaire (défaut), sinon Ollama local."""
    api_ok, api_models, api_err = api_status()
    ok_ol, models_ol, err_ol = ollama_status()
    chat_ol = [m for m in models_ol if not any(k in m.lower() for k in ("embed", "nomic-embed", "bge-"))]

    def _api():
        return {"available": True, "provider": "api", "model": config.LLM_MODEL, "models": api_models,
                "url": config.LLM_API_URL, "error": ""}

    def _ollama():
        return {"available": True, "provider": "ollama", "model": config.OLLAMA_LLM_MODEL, "models": chat_ol,
                "url": config.OLLAMA_URL, "error": ""}

    order = ["api", "ollama"] if config.LLM_PROVIDER != "ollama" else ["ollama", "api"]
    for prov in order:
        if prov == "api" and api_ok:
            return _api()
        if prov == "ollama" and ok_ol:
            return _ollama()
    return {"available": False, "provider": order[0], "model": config.LLM_MODEL if order[0] == "api" else config.OLLAMA_LLM_MODEL,
            "models": [], "url": config.LLM_API_URL if order[0] == "api" else config.OLLAMA_URL,
            "error": api_err or err_ol}


def _api_chat(messages, num_predict=480, temperature=0.2, timeout=90):
    """Appel /chat/completions compatible OpenAI (DeepSeek par défaut)."""
    payload = {"model": config.LLM_MODEL, "messages": messages, "stream": False,
               "max_tokens": num_predict, "temperature": temperature, "top_p": 0.9}
    headers = {"Authorization": f"Bearer {config.LLM_API_KEY}", "Content-Type": "application/json"}
    t0 = time.perf_counter()
    r = requests.post(f"{config.LLM_API_URL}/chat/completions", headers=headers, json=payload, timeout=timeout)
    r.raise_for_status()
    data = r.json()
    choice = (data.get("choices") or [{}])[0]
    text = ((choice.get("message") or {}).get("content") or "").strip()
    if not text:
        raise RuntimeError("réponse vide de l'API LLM")
    elapsed = time.perf_counter() - t0
    usage = data.get("usage") or {}
    meta = {"provider": "api", "api_url": config.LLM_API_URL, "elapsed_s": round(elapsed, 2),
            "model": data.get("model") or config.LLM_MODEL, "eval_count": usage.get("completion_tokens"),
            "tokens_per_s": round((usage.get("completion_tokens") or 0) / max(elapsed, 1e-9), 1)}
    return text, meta


def _ollama_chat(messages, num_predict=480, temperature=0.2, timeout=120):
    """Appel /api/chat d'Ollama local (repli hors-ligne)."""
    payload = {"model": config.OLLAMA_LLM_MODEL, "messages": messages, "stream": False,
               "options": {"temperature": temperature, "top_p": 0.9, "seed": 7, "num_predict": num_predict}}
    t0 = time.perf_counter()
    r = requests.post(f"{config.OLLAMA_URL}/api/chat", json=payload, timeout=timeout)
    r.raise_for_status()
    data = r.json()
    text = ((data.get("message") or {}).get("content") or "").strip()
    if not text:
        raise RuntimeError("réponse vide d'Ollama")
    meta = {"provider": "ollama", "elapsed_s": round(time.perf_counter() - t0, 2), "model": config.OLLAMA_LLM_MODEL,
            "eval_count": data.get("eval_count"),
            "tokens_per_s": round((data.get("eval_count") or 0) / max((data.get("eval_duration") or 1) / 1e9, 1e-9), 1)}
    return text, meta


def _chat(messages, num_predict=480, temperature=0.2):
    """Chaîne LLM : API (clé API) → Ollama local → erreur (repli déterministe géré par l'appelant)."""
    order = ["api", "ollama"] if config.LLM_PROVIDER != "ollama" else ["ollama", "api"]
    errors = []
    for prov in order:
        try:
            if prov == "api":
                if not config.LLM_API_KEY:
                    raise RuntimeError("clé API absente (MENTOR_LLM_API_KEY)")
                return _api_chat(messages, num_predict=num_predict, temperature=temperature)
            return _ollama_chat(messages, num_predict=num_predict, temperature=temperature)
        except Exception as exc:
            errors.append(f"{prov} : {str(exc)[:220]}")
    raise RuntimeError("Aucun LLM disponible (" + " | ".join(errors) + ")")


def _extract_code_block(text):
    blocks = re.findall(r"```(?:python|py)?\s*\n(.*?)```", text, flags=re.S)
    if blocks:
        return blocks[-1].strip()
    return None


def _strip_code_block(text):
    return re.sub(r"```(?:python|py)?\s*\n.*?```", "", text, flags=re.S).strip()


def _format_evidence(code, classification, static_res, docs, tests):
    """Construit un résumé compact des preuves pour le prompt."""
    lines = [f"Code soumis :\n```python\n{code.strip()[:2500]}\n```"]
    lines.append(f"\nClassification Deep Learning : {classification.get('label_fr')} "
                 f"(classe {classification.get('label')}, confiance {classification.get('confidence')}).")
    if static_res.get("syntax_ok") is False:
        se = static_res["syntax_error"]
        lines.append(f"Analyse statique : ERREUR DE SYNTAXE ligne {se['line']} : {se['message']}.")
    findings = static_res.get("findings") or []
    if findings:
        lines.append("Analyse statique : " + " ; ".join(
            f"[ligne {f['line']}] {f['message']} ({f['rule']}, sévérité {f['severity']})" for f in findings[:5]))
    else:
        lines.append("Analyse statique : aucune anomalie structurelle détectée.")
    if docs:
        lines.append("\nDocumentation pertinente (RAG) :")
        for i, d in enumerate(docs, start=1):
            lines.append(f"[Doc {i}] {d['title']} — {d['section']} : {d['text'][:420]}")
    lines.append("\nRésultat des tests générés (exécution réelle en sandbox) :")
    if not tests.get("ran"):
        lines.append(f"Tests non exécutés ({tests.get('status')}) : {tests.get('description')}")
    else:
        lines.append(f"Statut : {tests.get('status')} (code de sortie {tests.get('exit_code')}, durée {tests.get('duration_s')} s).")
        lines.append(f"Description : {tests.get('description')}")
        out = (tests.get("stdout") or "")
        # extrait court du journal
        lines.append("Journal (extrait) : " + out[-900:].replace("\n", " | "))
    return "\n".join(lines)


def fallback_explanation(code, classification, static_res, docs, tests):
    """Explication déterministe si le LLM local est indisponible ou échoue."""
    label = classification.get("label", "unknown")
    label_fr = classification.get("label_fr", label)
    findings = static_res.get("findings") or []
    lines = []
    if static_res.get("syntax_ok") is False:
        se = static_res["syntax_error"]
        lines.append(f"Le code contient une erreur de syntaxe à la ligne {se['line']} : {se['message']}. "
                     "Python ne peut pas compiler le programme tant que cette erreur n'est pas corrigée.")
    elif label == "clean" and not findings and tests.get("status") == "passed":
        lines.append("Le code ne présente aucun défaut détecté : le classifieur le juge correct, l'analyse statique "
                     "ne relève aucune anomalie et les tests générés passent avec succès.")
    else:
        lines.append(f"Le classifieur Deep Learning identifie un défaut de type « {label_fr} » "
                     f"(confiance {classification.get('confidence', 0):.0%}).")
        if findings:
            f = findings[0]
            lines.append(f"L'analyse statique confirme à la ligne {f['line']} : {f['message']}. {f['explanation']}")
        if tests.get("ran"):
            st = tests.get("status")
            if st == "passed":
                lines.append("Les tests générés passent : le comportement observé est conforme aux attentes.")
            elif st == "timeout":
                lines.append(f"Le test généré a expiré après {tests.get('timeout_s')} secondes : la fonction ne se termine pas.")
            else:
                lines.append(f"Le test généré a échoué ({st}) : le journal d'exécution montre le comportement fautif.")
    if docs:
        lines.append(f"Documentation associée : « {docs[0]['title']} — {docs[0]['section']} ».")
    lines.append("Correction : appliquez les bonnes pratiques décrites dans la documentation ci-dessus.")
    return "\n".join(lines)


def synthesize(code, question, classification, static_res, docs, tests):
    """Demande au LLM une explication pédagogique + correction. Retourne un dictionnaire."""
    evidence = _format_evidence(code, classification, static_res, docs, tests)
    is_clean = (classification.get("label") == "clean" and not (static_res.get("findings") or [])
                and static_res.get("syntax_ok") is not False and tests.get("status") == "passed")
    if is_clean:
        instruction = (
            "\n\nLe code est CORRECT : le classifieur ne détecte aucun défaut, l'analyse statique ne relève aucune anomalie "
            "et les tests générés passent avec succès. Rédige une réponse pédagogique structurée : (1) Félicitations et "
            "diagnostic (code correct), (2) Pourquoi ce code est correct au regard des bonnes pratiques et de la documentation, "
            "(3) éventuellement une petite amélioration facultative (sans inventer de défaut). N'affirme pas qu'il y a un bug."
        )
    else:
        instruction = (
            "\n\nRédige maintenant ta réponse pédagogique structurée : (1) Diagnostic, (2) Explication du problème "
            "et de la ligne concernée, (3) Comment corriger, puis termine par le bloc ```python``` de correction."
        )
    user_msg = (("Question de l'utilisateur : " + question + "\n\n") if question else "") + evidence + instruction
    try:
        raw, meta = _chat([{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": user_msg}],
                          num_predict=520, temperature=0.2)
        correction = _extract_code_block(raw)
        explanation = _strip_code_block(raw)
        if not explanation:
            explanation = fallback_explanation(code, classification, static_res, docs, tests)
        return {"explanation": explanation, "correction": correction, "used_fallback": False,
                "llm_meta": meta, "raw": raw}
    except Exception as exc:
        exp = fallback_explanation(code, classification, static_res, docs, tests)
        return {"explanation": exp, "correction": None, "used_fallback": True,
                "llm_meta": {"error": str(exc)}, "raw": exp}


def answer_question(code, question, docs, classification=None, tests=None):
    """Réponse à une question libre de l'utilisateur (RAG + LLM)."""
    doc_txt = "\n".join(f"[Doc {i}] {d['title']} — {d['section']} : {d['text'][:500]}"
                        for i, d in enumerate(docs, start=1)) or "(aucune documentation pertinente trouvée)"
    user_msg = (
        f"Question de l'utilisateur : {question}\n\n"
        f"Code courant :\n```python\n{code.strip()[:1800]}\n```\n\n"
        + (f"Contexte du diagnostic précédent : classe {classification.get('label_fr')}, tests {tests.get('status') if tests else 'non lancés'}.\n\n" if classification else "")
        + f"Documentation pertinente :\n{doc_txt}\n\n"
        "Réponds en 3 à 5 phrases claires et pédagogiques, en t'appuyant sur le code et la documentation. "
        "Cite les documents utilisés sous la forme [Doc k]."
    )
    system = ("Tu es MentorBot, tuteur Python bienveillant et précis. Tu réponds en français, de façon concise et "
              "pédagogique, sans inventer de faits absents du code ou de la documentation fournis.")
    try:
        raw, meta = _chat([{"role": "system", "content": system}, {"role": "user", "content": user_msg}],
                          num_predict=300, temperature=0.2)
        return {"answer": raw, "used_fallback": False, "llm_meta": meta}
    except Exception as exc:
        return {"answer": "Le service LLM est momentanément indisponible ; voici la documentation pertinente :\n\n" +
                          "\n\n".join(f"- {d['title']} — {d['section']} : {d['text'][:400]}" for d in docs),
                "used_fallback": True, "llm_meta": {"error": str(exc)}}
