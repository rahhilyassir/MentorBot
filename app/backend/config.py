# -*- coding: utf-8 -*-
"""Configuration du backend — AI Programming Mentor Avatar (Projet H)."""
import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
APP_DIR = PROJECT_ROOT / "app"
BACKEND_DIR = APP_DIR / "backend"
FRONTEND_DIR = APP_DIR / "frontend"
DATA_DIR = APP_DIR / "data"
DOCS_DIR = DATA_DIR / "docs"
SAMPLES_JSON = DATA_DIR / "samples.json"
AUDIO_DIR = DATA_DIR / "audio"
SANDBOX_DIR = DATA_DIR / "sandbox"
DB_PATH = DATA_DIR / "mentor_history.db"
ML_DIR = PROJECT_ROOT / "ml"
MODELS_DIR = ML_DIR / "models"
MODEL_PATH = MODELS_DIR / "classifier.pt"
VOCAB_PATH = MODELS_DIR / "vocab.json"
MODEL_CONFIG_PATH = MODELS_DIR / "model_config.json"
METRICS_PATH = MODELS_DIR / "metrics.json"


def _load_dotenv(path):
    """Charge un fichier .env simple (KEY=VALUE) sans écraser l'environnement existant."""
    if not path.exists():
        return
    try:
        for raw in path.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, val = line.split("=", 1)
            key, val = key.strip(), val.strip().strip('"').strip("'")
            if key:
                os.environ.setdefault(key, val)
    except Exception:
        pass


_load_dotenv(PROJECT_ROOT / ".env")

# Embeddings RAG locaux (Ollama) — repli lexical automatique s'ils sont indisponibles
OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")
EMBED_MODEL = os.environ.get("MENTOR_EMBED_MODEL", "nomic-embed-text")

# LLM de génération : API compatible OpenAI (DeepSeek) prioritaire, repli Ollama local, puis repli déterministe
LLM_PROVIDER = os.environ.get("MENTOR_LLM_PROVIDER", "api").strip().lower()  # "api" (défaut) ou "ollama"
LLM_API_URL = os.environ.get("MENTOR_LLM_API_URL", "https://api.deepseek.com").rstrip("/")
LLM_API_KEY = os.environ.get("MENTOR_LLM_API_KEY", "").strip()
LLM_MODEL = os.environ.get("MENTOR_LLM_MODEL", "deepseek-chat")
OLLAMA_LLM_MODEL = os.environ.get("MENTOR_OLLAMA_LLM_MODEL", "llama3.2:latest")

for d in (AUDIO_DIR, SANDBOX_DIR, DATA_DIR):
    d.mkdir(parents=True, exist_ok=True)
