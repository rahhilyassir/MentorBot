# -*- coding: utf-8 -*-
"""Entraînement et évaluation du classifieur de défauts Python (Projet H).
Compare un baseline MLP (sac de tokens) et un Transformer encodeur (CodeDefectTransformer).
Sauvegarde le meilleur modèle, le vocabulaire, les métriques et les graphiques.
"""
import csv
import json
import math
import random
import time
from collections import Counter, defaultdict
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import torch
import torch.nn as nn
from torch.utils.data import DataLoader, Dataset

from tokenizer import MAX_LEN, PAD, SPECIALS, tokenize

HERE = Path(__file__).resolve().parent
DATA_DIR = HERE / "data"
MODELS_DIR = HERE / "models"
MODELS_DIR.mkdir(exist_ok=True)

CLASSES = ["mutable_default", "off_by_one", "resource_leak", "infinite_loop",
           "missing_return", "none_dereference", "clean"]
CLASS_FR = {
    "mutable_default": "Argument par défaut mutable",
    "off_by_one": "Erreur de décalage d’indice (off-by-one)",
    "resource_leak": "Ressource non fermée",
    "infinite_loop": "Boucle infinie",
    "missing_return": "Valeur de retour manquante",
    "none_dereference": "Déréférencement de None",
    "clean": "Code correct",
}
LABEL2ID = {c: i for i, c in enumerate(CLASSES)}
ID2LABEL = {i: c for c, i in LABEL2ID.items()}


def set_seed(seed=42):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)


def load_data():
    rows = list(csv.DictReader(open(DATA_DIR / "dataset.csv", encoding="utf-8")))
    return rows


class CodeDataset(Dataset):
    def __init__(self, rows, vocab, max_len=MAX_LEN):
        self.items = []
        for r in rows:
            toks = tokenize(r["code"], max_len=max_len)
            ids = [vocab.get(t, vocab["<UNK>"]) for t in toks] + [vocab["<PAD>"]] * (max_len - len(toks))
            self.items.append((torch.tensor(ids[:max_len], dtype=torch.long), LABEL2ID[r["label"]]))

    def __len__(self):
        return len(self.items)

    def __getitem__(self, idx):
        return self.items[idx]


class BaselineMLP(nn.Module):
    """Baseline : moyenne des embeddings de tokens + MLP."""

    def __init__(self, vocab_size, emb_dim=32, hidden=64, n_classes=7):
        super().__init__()
        self.emb = nn.Embedding(vocab_size, emb_dim, padding_idx=0)
        self.net = nn.Sequential(nn.Linear(emb_dim, hidden), nn.ReLU(), nn.Dropout(0.15), nn.Linear(hidden, n_classes))

    def forward(self, x):
        mask = (x != 0).unsqueeze(-1).float()
        pooled = (self.emb(x) * mask).sum(1) / mask.sum(1).clamp(min=1)
        return self.net(pooled)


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


def metrics_from_preds(y_true, y_pred, n_classes=7):
    y_true = np.asarray(y_true); y_pred = np.asarray(y_pred)
    cm = np.zeros((n_classes, n_classes), dtype=int)
    for t, p in zip(y_true, y_pred):
        cm[t, p] += 1
    per_class = {}
    f1s = []
    for i, cls in enumerate(CLASSES):
        tp = cm[i, i]; fp = cm[:, i].sum() - tp; fn = cm[i, :].sum() - tp
        prec = tp / (tp + fp) if tp + fp else 0.0
        rec = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
        f1s.append(f1)
        per_class[cls] = {"precision": round(float(prec), 4), "recall": round(float(rec), 4), "f1": round(float(f1), 4),
                          "support": int(cm[i, :].sum())}
    acc = float(np.trace(cm) / max(1, cm.sum()))
    return {"accuracy": round(acc, 4), "macro_f1": round(float(np.mean(f1s)), 4), "per_class": per_class,
            "confusion_matrix": cm.tolist()}


@torch.no_grad()
def evaluate(model, loader):
    model.eval()
    loss_fn = nn.CrossEntropyLoss()
    total_loss, ys, preds = 0.0, [], []
    for xb, yb in loader:
        logits = model(xb)
        total_loss += loss_fn(logits, yb).item() * len(yb)
        preds.extend(logits.argmax(1).tolist()); ys.extend(yb.tolist())
    n = len(ys)
    m = metrics_from_preds(ys, preds)
    m["loss"] = round(total_loss / max(1, n), 4)
    return m


def train_model(model, train_loader, val_loader, epochs=16, lr=1.5e-3, name="model"):
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-4)
    loss_fn = nn.CrossEntropyLoss()
    history = {"epoch": [], "train_loss": [], "val_loss": [], "val_acc": [], "val_f1": []}
    best_acc, best_state = -1.0, None
    t0 = time.time()
    for ep in range(1, epochs + 1):
        model.train()
        running, seen, correct = 0.0, 0, 0
        for xb, yb in train_loader:
            opt.zero_grad()
            logits = model(xb)
            loss = loss_fn(logits, yb)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step()
            running += loss.item() * len(yb); seen += len(yb)
            correct += (logits.argmax(1) == yb).sum().item()
        val = evaluate(model, val_loader)
        history["epoch"].append(ep); history["train_loss"].append(round(running / seen, 4))
        history["val_loss"].append(val["loss"]); history["val_acc"].append(val["accuracy"]); history["val_f1"].append(val["macro_f1"])
        print(f"  [{name}] epoch {ep:02d} | train_loss={running / seen:.4f} | val_loss={val['loss']:.4f} | "
              f"val_acc={val['accuracy']:.4f} | val_f1={val['macro_f1']:.4f}")
        if val["accuracy"] > best_acc:
            best_acc = val["accuracy"]
            best_state = {k: v.detach().clone() for k, v in model.state_dict().items()}
    model.load_state_dict(best_state)
    return model, history, round(time.time() - t0, 2)


@torch.no_grad()
def measure_latency(model, sample_tensor, runs=60):
    model.eval()
    # warmup
    for _ in range(5):
        _ = model(sample_tensor)
    t0 = time.perf_counter()
    for _ in range(runs):
        _ = model(sample_tensor)
    return round((time.perf_counter() - t0) / runs * 1000, 3)


def plot_all(history_t, history_b, test_metrics, transformer_model, test_ds, colors):
    # 1) courbes d'apprentissage
    fig, axes = plt.subplots(1, 3, figsize=(11.5, 3.2), dpi=160)
    for ax, key, title in zip(axes, ["train_loss", "val_loss", "val_acc"], ["Perte d'entraînement", "Perte de validation", "Exactitude de validation"]):
        ax.plot(history_t["epoch"], history_t[key], marker="o", ms=3, label="Transformer", color=colors["t"])
        ax.plot(history_b["epoch"], history_b[key], marker="s", ms=3, label="Baseline MLP", color=colors["b"])
        ax.set_title(title, fontsize=9.5, fontweight="bold", color="#002060")
        ax.set_xlabel("Époque"); ax.grid(alpha=0.3, linestyle="--"); ax.legend(fontsize=7.5, frameon=False)
        for sp in ("top", "right"): ax.spines[sp].set_visible(False)
    fig.tight_layout(); fig.savefig(MODELS_DIR / "training_curves.png"); plt.close(fig)

    # 2) matrice de confusion du Transformer
    cm = np.array(test_metrics["transformer"]["confusion_matrix"])
    fig, ax = plt.subplots(figsize=(6.4, 5.4), dpi=160)
    im = ax.imshow(cm, cmap="Blues")
    labels = [c.replace("_", "\n") for c in CLASSES]
    ax.set_xticks(range(len(CLASSES))); ax.set_xticklabels(labels, fontsize=7.2)
    ax.set_yticks(range(len(CLASSES))); ax.set_yticklabels(labels, fontsize=7.2)
    for i in range(len(CLASSES)):
        for j in range(len(CLASSES)):
            ax.text(j, i, str(cm[i, j]), ha="center", va="center", fontsize=8.5,
                    color="white" if cm[i, j] > cm.max() / 2 else "#1A1A1A")
    ax.set_xlabel("Classe prédite"); ax.set_ylabel("Classe réelle")
    ax.set_title("Matrice de confusion — CodeDefectTransformer (test)", fontsize=9.5, fontweight="bold", color="#002060")
    fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
    fig.tight_layout(); fig.savefig(MODELS_DIR / "confusion_matrix.png"); plt.close(fig)

    # 3) F1 par classe : baseline vs transformer
    fig, ax = plt.subplots(figsize=(8.2, 3.5), dpi=160)
    x = np.arange(len(CLASSES)); w = 0.38
    f1b = [test_metrics["baseline"]["per_class"][c]["f1"] for c in CLASSES]
    f1t = [test_metrics["transformer"]["per_class"][c]["f1"] for c in CLASSES]
    ax.bar(x - w / 2, f1b, w, label="Baseline MLP", color=colors["b"])
    ax.bar(x + w / 2, f1t, w, label="CodeDefectTransformer", color=colors["t"])
    for i, (vb, vt) in enumerate(zip(f1b, f1t)):
        ax.text(i - w / 2, vb + 0.01, f"{vb:.2f}", ha="center", fontsize=6.8)
        ax.text(i + w / 2, vt + 0.01, f"{vt:.2f}", ha="center", fontsize=6.8)
    ax.set_xticks(x); ax.set_xticklabels([c.replace("_", "\n") for c in CLASSES], fontsize=7.2)
    ax.set_ylim(0, 1.12); ax.set_ylabel("Score F1"); ax.legend(fontsize=7.5, frameon=False)
    ax.set_title("Score F1 par classe sur le jeu de test", fontsize=9.5, fontweight="bold", color="#002060")
    ax.grid(axis="y", linestyle="--", alpha=0.3); ax.set_axisbelow(True)
    for sp in ("top", "right"): ax.spines[sp].set_visible(False)
    fig.tight_layout(); fig.savefig(MODELS_DIR / "per_class_f1.png"); plt.close(fig)


def main():
    set_seed(42)
    rows = load_data()
    train_rows = [r for r in rows if r["split"] == "train"]
    val_rows = [r for r in rows if r["split"] == "val"]
    test_rows = [r for r in rows if r["split"] == "test"]
    print(f"Dataset : {len(train_rows)} train / {len(val_rows)} val / {len(test_rows)} test")

    # Vocabulaire construit sur le train uniquement
    counter = Counter()
    for r in train_rows:
        counter.update(tokenize(r["code"]))
    vocab_tokens = list(SPECIALS) + sorted([t for t, c in counter.items() if t not in SPECIALS and c >= 1])
    vocab = {t: i for i, t in enumerate(vocab_tokens)}
    print("Taille du vocabulaire :", len(vocab))
    (MODELS_DIR / "vocab.json").write_text(json.dumps(vocab, ensure_ascii=False, indent=1), encoding="utf-8")

    train_ds = CodeDataset(train_rows, vocab)
    val_ds = CodeDataset(val_rows, vocab)
    test_ds = CodeDataset(test_rows, vocab)
    train_loader = DataLoader(train_ds, batch_size=32, shuffle=True, generator=torch.Generator().manual_seed(42))
    val_loader = DataLoader(val_ds, batch_size=64)
    test_loader = DataLoader(test_ds, batch_size=64)

    colors = {"t": "#123B7A", "b": "#2A9D8F"}

    print("--- Baseline MLP (sac de tokens) ---")
    baseline = BaselineMLP(len(vocab))
    baseline, hist_b, time_b = train_model(baseline, train_loader, val_loader, epochs=14, lr=2e-3, name="baseline")
    test_b = evaluate(baseline, test_loader)

    print("--- CodeDefectTransformer ---")
    transformer = CodeDefectTransformer(len(vocab))
    n_params = sum(p.numel() for p in transformer.parameters())
    transformer, hist_t, time_t = train_model(transformer, train_loader, val_loader, epochs=18, lr=1.5e-3, name="transformer")
    test_t = evaluate(transformer, test_loader)
    print(f"Baseline  : acc={test_b['accuracy']} macro_f1={test_b['macro_f1']}")
    print(f"Transformer: acc={test_t['accuracy']} macro_f1={test_t['macro_f1']} ({n_params} paramètres)")

    sample_x = torch.stack([test_ds[i][0] for i in range(min(16, len(test_ds)))])
    latency_t = measure_latency(transformer, sample_x)
    latency_b = measure_latency(baseline, sample_x)

    torch.save(transformer.state_dict(), MODELS_DIR / "classifier.pt")
    torch.save(baseline.state_dict(), MODELS_DIR / "baseline.pt")
    config = {"vocab_size": len(vocab), "d_model": 64, "nhead": 4, "layers": 2, "dim_ff": 128, "max_len": MAX_LEN,
              "classes": CLASSES, "classes_fr": CLASS_FR, "n_params": int(n_params)}
    (MODELS_DIR / "model_config.json").write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")

    metrics = {
        "dataset": {"total": len(rows), "train": len(train_rows), "val": len(val_rows), "test": len(test_rows),
                    "classes": CLASSES, "par_classe": {c: sum(1 for r in rows if r["label"] == c) for c in CLASSES}},
        "baseline": {**test_b, "training_time_s": time_b, "latency_ms": latency_b,
                     "parametres": sum(p.numel() for p in baseline.parameters()), "history": hist_b},
        "transformer": {**test_t, "training_time_s": time_t, "latency_ms": latency_t, "parametres": int(n_params),
                        "history": hist_t},
        "date": time.strftime("%Y-%m-%d %H:%M"),
    }
    (MODELS_DIR / "metrics.json").write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")
    plot_all(hist_t, hist_b, metrics, transformer, test_ds, colors)
    print("Sauvegardé dans", MODELS_DIR)


if __name__ == "__main__":
    main()
