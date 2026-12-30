# -*- coding: utf-8 -*-
"""Service de classification des défauts de code (modèle Deep Learning CodeDefectTransformer).
Projet H — AI Programming Mentor Avatar. Composante : NACHIT Taha.
"""
import json
import sys
import time

import torch
import torch.nn as nn

from . import config

if str(config.ML_DIR) not in sys.path:
    sys.path.insert(0, str(config.ML_DIR))
from tokenizer import MAX_LEN, PAD, tokenize  # noqa: E402


class CodeDefectTransformer(nn.Module):
    """Transformer encodeur compact (2 couches, d_model=64, 4 têtes) avec pooling masqué."""

    def __init__(self, vocab_size, d_model=64, nhead=4, layers=2, dim_ff=128, dropout=0.12, n_classes=7, max_len=MAX_LEN):
        super().__init__()
        self.emb = nn.Embedding(vocab_size, d_model, padding_idx=0)
        self.pos = nn.Embedding(max_len, d_model)
        enc_layer = nn.TransformerEncoderLayer(d_model=d_model, nhead=nhead, dim_feedforward=dim_ff,
                                               dropout=dropout, batch_first=True, norm_first=True, activation="gelu")
        self.encoder = nn.TransformerEncoder(enc_layer, num_layers=layers, enable_nested_tensor=False)
        self.norm = nn.LayerNorm(d_model)
        self.head = nn.Linear(d_model, n_classes)

    def forward(self, x):
        b, l = x.shape
        pos = torch.arange(l, device=x.device).unsqueeze(0).expand(b, l)
        h = self.emb(x) + self.pos(pos)
        pad_mask = (x == 0)
        h = self.encoder(h, src_key_padding_mask=pad_mask)
        mask = (~pad_mask).unsqueeze(-1).float()
        pooled = (h * mask).sum(1) / mask.sum(1).clamp(min=1)
        return self.head(self.norm(pooled))


class DefectClassifier:
    def __init__(self):
        self.vocab = json.loads(config.VOCAB_PATH.read_text(encoding="utf-8"))
        self.model_cfg = json.loads(config.MODEL_CONFIG_PATH.read_text(encoding="utf-8"))
        self.classes = self.model_cfg["classes"]
        self.classes_fr = self.model_cfg.get("classes_fr", {c: c for c in self.classes})
        self.model = CodeDefectTransformer(
            vocab_size=self.model_cfg["vocab_size"], d_model=self.model_cfg["d_model"], nhead=self.model_cfg["nhead"],
            layers=self.model_cfg["layers"], dim_ff=self.model_cfg["dim_ff"], n_classes=len(self.classes),
            max_len=self.model_cfg["max_len"])
        state = torch.load(config.MODEL_PATH, map_location="cpu", weights_only=True)
        self.model.load_state_dict(state)
        self.model.eval()
        self.n_params = self.model_cfg.get("n_params")
        self.ready = True

    @torch.no_grad()
    def predict(self, code):
        t0 = time.perf_counter()
        tokens = tokenize(code or "", max_len=self.model_cfg["max_len"])
        ids = [self.vocab.get(t, self.vocab["<UNK>"]) for t in tokens] + [self.vocab[PAD]] * (self.model_cfg["max_len"] - len(tokens))
        x = torch.tensor([ids[: self.model_cfg["max_len"]]], dtype=torch.long)
        logits = self.model(x)[0]
        probs = torch.softmax(logits, dim=-1).tolist()
        order = sorted(range(len(self.classes)), key=lambda i: probs[i], reverse=True)
        top = order[0]
        latency = (time.perf_counter() - t0) * 1000
        return {
            "label": self.classes[top],
            "label_fr": self.classes_fr.get(self.classes[top], self.classes[top]),
            "confidence": round(probs[top], 4),
            "probabilities": [{"label": self.classes[i], "label_fr": self.classes_fr.get(self.classes[i], self.classes[i]),
                               "probability": round(probs[i], 4)} for i in order],
            "model": "CodeDefectTransformer (2 couches, d_model=64, 4 têtes, 79 303 paramètres)",
            "n_tokens": len(tokens),
            "latency_ms": round(latency, 2),
        }


_classifier = None
_error = None


def get_classifier():
    global _classifier, _error
    if _classifier is None and _error is None:
        try:
            _classifier = DefectClassifier()
        except Exception as exc:  # pragma: no cover
            _error = str(exc)
    return _classifier, _error


def classify(code):
    clf, err = get_classifier()
    if clf is None:
        return {"available": False, "error": err, "label": "unknown", "label_fr": "Classifieur indisponible",
                "confidence": 0.0, "probabilities": []}
    out = clf.predict(code)
    out["available"] = True
    return out
