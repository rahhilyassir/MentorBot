# -*- coding: utf-8 -*-
"""API FastAPI du projet AI Programming Mentor Avatar (Projet H).
Lancement : uvicorn app.backend.main:app --host 127.0.0.1 --port 8000
"""
import json
import re
import time
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import agent, classifier, config, db, llm_mentor, rag, tts

app = FastAPI(title="AI Programming Mentor Avatar — API", version="1.0.0",
              description="Backend de l'avatar mentor agentique (Projet H — ENSET, encadrante Asmae Ouhmida)")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

# fichiers statiques du frontend (Three.js vendorisé localement)
if config.FRONTEND_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(config.FRONTEND_DIR)), name="static")


class AnalyzeRequest(BaseModel):
    code: str
    question: Optional[str] = None


class AskRequest(BaseModel):
    code: str = ""
    question: str


def _samples():
    try:
        return json.loads(config.SAMPLES_JSON.read_text(encoding="utf-8"))
    except Exception:
        return []


@app.get("/", include_in_schema=False)
def index():
    idx = config.FRONTEND_DIR / "index.html"
    if not idx.exists():
        return JSONResponse({"message": "Frontend non trouvé. Vérifiez app/frontend/index.html."}, status_code=404)
    return FileResponse(str(idx))


@app.get("/api/health")
def health():
    st = llm_mentor.llm_status()
    clf, clf_err = classifier.get_classifier()
    rag_status = rag.get_rag().status()
    return {
        "status": "ok",
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "llm": {"available": st["available"], "provider": st["provider"], "model": st["model"],
                "url": st["url"], "models": st["models"], "error": st["error"]},
        # alias rétro-compatible (anciens clients frontend)
        "ollama": {"available": st["available"], "url": st["url"], "models": st["models"],
                   "llm_model": st["model"], "error": st["error"]},
        "classifier": {"ready": clf is not None, "model": "CodeDefectTransformer", "error": clf_err},
        "rag": rag_status,
        "tts": {"engine": "SAPI Windows (voix française Hortense)", "available": True},
        "version": "1.0.0",
    }


@app.get("/api/models")
def models():
    st = llm_mentor.llm_status()
    chat = [n for n in st["models"] if not any(k in n.lower() for k in ("embed", "nomic-embed", "bge-"))]
    return {"llm_available": st["available"], "ollama_available": st["available"], "provider": st["provider"],
            "models": chat, "selected": st["model"], "error": st["error"]}


@app.get("/api/samples")
def samples():
    return {"samples": _samples()}


@app.get("/api/stats")
def stats():
    out = {"classifier": None, "rag": rag.get_rag().status(), "history_count": len(db.list_history(100))}
    try:
        out["classifier"] = json.loads(config.METRICS_PATH.read_text(encoding="utf-8"))
    except Exception as exc:
        out["classifier_error"] = str(exc)
    return out


@app.post("/api/analyze")
def analyze(req: AnalyzeRequest):
    try:
        result = agent.get_agent().analyze(req.code, req.question)
        return result
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Erreur interne lors de l'analyse : {exc}")


@app.post("/api/ask")
def ask(req: AskRequest):
    try:
        return agent.get_agent().ask(req.code, req.question)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Erreur interne : {exc}")


@app.get("/api/history")
def history(limit: int = 12):
    try:
        return {"history": db.list_history(min(max(limit, 1), 50))}
    except Exception as exc:
        return {"history": [], "error": str(exc)}


@app.get("/api/history/{aid}")
def history_item(aid: str):
    item = db.get_analysis(aid)
    if not item:
        raise HTTPException(status_code=404, detail="Analyse introuvable")
    return item


@app.get("/api/audio/{filename}")
def audio(filename: str):
    if not re.fullmatch(r"speech_[0-9a-f]{12}\.wav", filename):
        raise HTTPException(status_code=400, detail="Nom de fichier invalide")
    path = config.AUDIO_DIR / filename
    if not path.exists():
        raise HTTPException(status_code=404, detail="Audio introuvable")
    return FileResponse(str(path), media_type="audio/wav", filename=filename)
