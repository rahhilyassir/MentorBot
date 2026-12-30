# AI Programming Mentor Avatar — MentorBot

**Projet de Fin de Semestre — Agentic AI Avatars (Projet H : AI Programming Mentor Avatar)**
École Normale Supérieure de l'Enseignement Technique (ENSET) — Département Mathématiques et Informatique
Encadrante : **Asmae Ouhmida**

**Réalisé par le groupe :**
- **NACHIT Taha** — Deep Learning : classifieur de défauts `CodeDefectTransformer`, dataset, entraînement, évaluation, avatar 3D/voix (co-conception)
- **YASSIR Rahhil** — Corpus documentaire Python, RAG local (Chroma + embeddings Ollama), prompts pédagogiques, synthèse LLM et repli hors-ligne
- **MOHAMMED REDA EL ANSSARI** — Outils d'analyse statique AST, génération/exécution contrôlée de tests en sandbox, API FastAPI, orchestrateur agentique, persistance SQLite et intégration frontend

## 1. Présentation

**MentorBot** est un avatar numérique 3D interactif, animé et agentique qui aide un étudiant à comprendre et corriger un programme Python :

1. L'utilisateur soumet une fonction Python (ou choisit un exemple).
2. Un **classifieur Deep Learning** (`CodeDefectTransformer`, Transformer encodeur PyTorch entraîné sur un jeu de données étiqueté de 840 extraits, 7 classes) prédit le type de défaut.
3. Un **analyseur statique AST** confirme les défauts structurels (argument mutable par défaut, fichier non fermé, boucle sans progression, off-by-one, retour manquant, `except` nu…).
4. Un **RAG local** (Chroma + `nomic-embed-text` si Ollama est disponible, sinon recherche lexicale) retrouve la documentation Python pertinente (10 fiches, 39 chunks).
5. L'agent **génère des tests**, les exécute dans un **bac à sable isolé** (sous-processus `python -I`, timeout 8 s, preuve = journal + code de sortie) et commente les résultats.
6. Le **LLM** — **API DeepSeek** (`deepseek-chat`, clé dans `.env`) par défaut, avec **repli Ollama local** (`llama3.2`), puis **repli déterministe** hors-ligne — rédige une explication pédagogique et une correction proposée.
7. L'**avatar 3D Three.js** (MentorBot) réagit : expressions, gestes (pointer la ligne, avertir, expliquer, célébrer), états comportementaux et **lip-sync** piloté par l'amplitude de la voix de synthèse française (SAPI Hortense).
8. L'utilisateur peut **poser des questions orales ou écrites** au mentor ; chaque analyse est tracée (outils, durées, décisions) et historisée en SQLite.

## 2. Démarrage rapide

Prérequis : Windows 10/11, Python 3.12, une clé API LLM compatible OpenAI (DeepSeek par défaut ; le fichier `.env` est déjà fourni localement, sinon copier `.env.example`) ; [Ollama](https://ollama.com) est **optionnel** (repli LLM local et embeddings RAG). GPU conseillé (testé sur RTX 2050 4 Go) mais fonctionne aussi en CPU.

```bash
# 1) Dépendances Python
pip install -r requirements.txt

# 2) Configuration LLM : copier .env.example en .env puis renseigner la clé
#    MENTOR_LLM_PROVIDER=api | ollama
#    MENTOR_LLM_API_URL=https://api.deepseek.com
#    MENTOR_LLM_API_KEY=sk-...
#    MENTOR_LLM_MODEL=deepseek-chat
#    (le fichier .env est ignoré par Git — ne jamais committer la clé)
#    Chaîne de génération : API (clé) -> Ollama local (llama3.2) -> explication déterministe.

# 3) (optionnel) Ollama local pour les embeddings RAG et le repli LLM hors-ligne
ollama serve
ollama pull nomic-embed-text  # embeddings pour le RAG (sinon repli lexical)
ollama pull llama3.2          # repli LLM local si l'API est indisponible

# 4) (optionnel) Régénérer le dataset et ré-entraîner le classifieur
python ml/generate_dataset.py
python ml/train_classifier.py

# 5) Lancer l'application (backend FastAPI + frontend + avatar 3D)
uvicorn app.backend.main:app --host 127.0.0.1 --port 8000
# Ouvrir http://127.0.0.1:8000
```

Tests automatisés :

```bash
python -m pytest tests -q      # 27 tests (classifieur, AST, sandbox, avatar, API)
```

## 3. Arborescence

```
PROJET_FIN_SEMESTRE/
├── app/
│   ├── backend/               # API FastAPI et modules métier
│   │   ├── main.py            # routes REST + fichiers statiques
│   │   ├── agent.py           # orchestrateur agentique (trace des outils)
│   │   ├── classifier.py      # inférence CodeDefectTransformer (PyTorch)
│   │   ├── static_analysis.py # règles AST
│   │   ├── test_runner.py     # génération de tests + sandbox isolé
│   │   ├── rag.py             # Chroma + embeddings Ollama (+ repli lexical)
│   │   ├── llm_mentor.py      # prompts, LLM API (DeepSeek) + repli Ollama + repli déterministe
│   │   ├── behavior.py        # plan comportemental de l'avatar
│   │   ├── tts.py             # synthèse vocale SAPI (WAV)
│   │   ├── db.py              # historique SQLite
│   │   └── config.py
│   ├── frontend/              # interface 3 panneaux + avatar Three.js
│   │   ├── index.html  styles.css  app.js  avatar.js
│   │   └── vendor/three.module.js
│   └── data/
│       ├── docs/              # corpus RAG (10 fiches Markdown)
│       ├── samples/ + samples.json  # 7 exemples de code (6 défauts + code correct)
│       ├── audio/             # WAV générés (cache TTS)
│       └── mentor_history.db  # SQLite (créé à l'exécution)
├── ml/
│   ├── generate_dataset.py    # dataset synthétique étiqueté (840 extraits, seed 42)
│   ├── tokenizer.py           # tokenisation structurelle du code
│   ├── train_classifier.py    # entraînement baseline MLP + Transformer, métriques, graphiques
│   ├── data/dataset.csv|json
│   └── models/classifier.pt, vocab.json, metrics.json, *.png
├── tests/test_backend.py      # 27 tests pytest
├── docs/
│   ├── ARCHITECTURE.md  API.md
│   ├── Rapport_Projet_Agentic_AI_Avatars.docx / .pdf
│   ├── resultats_scenarios.json / .csv
│   └── captures/              # captures d'écran de l'application
├── presentation/Presentation_Projet_Agentic_AI_Avatars.pptx
├── demo/script_video_demo.md + demo_video.mp4
├── .env.example               # modèle de configuration (clé API LLM)
└── requirements.txt  README.md  .gitignore
```

## 4. Résultats clés (mesurés sur la machine du projet)

| Composant | Résultat |
|---|---|
| Dataset | 840 extraits (7 classes × 120), split 70/15/15 stratifié (588/126/126) |
| Baseline MLP (sac de tokens, 4 359 param.) | Exactitude test 91,27 % · F1 macro 0,911 · latence 1,3 ms (batch de 16) |
| **CodeDefectTransformer** (79 303 param.) | **Exactitude test 99,21 % · F1 macro 0,992** · latence 43,8 ms (batch de 16) / ≈ 2 ms par extrait |
| Scénarios de bout en bout (7 exemples, LLM API) | Classifications 7/7 correctes ; tests conformes (5 échecs attendus, 1 timeout, 1 succès) ; états avatar cohérents ; 7/7 explications générées par le LLM API (0 repli) |
| Durée du pipeline complet | ≈ 2,0 à 3,0 s avec le LLM API (≈ 10,5 s pour la boucle infinie, dont timeout sandbox de 8 s) ; ≈ 3,6 s en moyenne ; question libre ≈ 2 s |
| RAG | 10 fiches, 39 chunks, backend Chroma + `nomic-embed-text` (repli lexical automatique) |
| Tests automatisés | 27/27 réussis |

## 5. Limites et perspectives

- Dataset synthétique (motifs structurés) : le classifieur est très performant sur ce jeu mais devra être enrichi de code réel (CodeXGLUE, dépôts open-source) pour une généralisation large.
- LLM : API DeepSeek (`deepseek-chat`) par défaut → dépendance à la clé API et au réseau ; la chaîne de repli Ollama local (`llama3.2`, 3,2 B) puis explication déterministe garantit l'application hors-ligne.
- TTS via SAPI Windows (voix Hortense) : spécifique à Windows ; une alternative Piper/Coqui est envisageable.
- Sandbox par sous-processus isolé et timeout : suffisant pour un cadre pédagogique, à renforcer (conteneur, limites mémoire) pour un usage multi-utilisateurs.
- Évaluation qualitative des explications : à compléter par un protocole humain ou un juge LLM.

## 6. Livrables du projet

- Application exécutable (`uvicorn app.backend.main:app`) avec avatar 3D et démonstration live ;
- Dépôt Git initialisé (`.gitignore`, historique de commits) ;
- Documentation d'architecture et d'API : `docs/ARCHITECTURE.md`, `docs/API.md` ;
- Rapport technique : `docs/Rapport_Projet_Agentic_AI_Avatars.docx` / `.pdf` (page de garde ENSET, encadrante Asmae Ouhmida) ;
- Présentation : `presentation/Presentation_Projet_Agentic_AI_Avatars.pptx` (12 diapositives, ≈ 5 min, script dans les notes) ;
- Vidéo de démonstration : `demo/demo_video.mp4` (≈ 4 min) et script `demo/script_video_demo.md`.
