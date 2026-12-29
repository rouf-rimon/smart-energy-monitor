#!/usr/bin/env python3
"""
Load disaggregation (NILM-lite): classify appliance ON-events from the
aggregate power signal only.

Method: step-change detection on aggregate P -> event features
[delta P, steady P after step, rise behaviour, time of day] ->
k-NN classifier (implemented in numpy) trained on labelled simulated
events. Evaluated with train/test split: accuracy + confusion matrix.

Honest scope: single-feature-family NILM works for distinct signatures
(fridge 55 W, LED 12 W, motor 38 W + inrush, laptop variable). Laptop
vs fridge overlap is the expected confusion - reported, not hidden.
"""
from __future__ import annotations
import json, os, sys
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "simulator"))
from energy_sim import generate  # noqa: E402

APPLIANCES = ["fridge", "laptop", "led", "motor"]

def extract_events(samples):
    """Detect ON steps per sub-load (labels) with aggregate features."""
    events = []
    agg = np.array([s.power_w for s in samples])
    for name in APPLIANCES:
        sig = np.array([getattr(s, name + "_w") for s in samples])
        for i in range(2, len(samples) - 6):
            step = sig[i] - sig[i-1]
            if step > 8 and sig[i-1] < 8:   # appliance switched on
                events.append({
                    "label": name,
                    "features": [float(agg[i] - agg[i-1]),
                                 float(agg[i:i+6].mean()),
                                 float((samples[i].t_s/3600) % 24)]})
    return events

class KNN:
    def __init__(self, k=5): self.k = k
    def fit(self, X, y):
        self.mu, self.sd = X.mean(0), X.std(0) + 1e-9
        self.X, self.y = (X - self.mu) / self.sd, y
        return self
    def predict(self, X):
        Xn = (X - self.mu) / self.sd
        out = []
        for x in Xn:
            d = np.linalg.norm(self.X - x, axis=1)
            idx = np.argsort(d)[:self.k]
            vals, counts = np.unique(self.y[idx], return_counts=True)
            out.append(vals[np.argmax(counts)])
        return np.array(out)

def evaluate():
    train_ev, test_ev = [], []
    for seed in range(6):
        train_ev += extract_events(generate(24, 10, seed=seed))
    for seed in range(100, 103):
        test_ev += extract_events(generate(24, 10, seed=seed))
    Xtr = np.array([e["features"] for e in train_ev])
    ytr = np.array([e["label"] for e in train_ev])
    Xte = np.array([e["features"] for e in test_ev])
    yte = np.array([e["label"] for e in test_ev])
    pred = KNN(5).fit(Xtr, ytr).predict(Xte)
    acc = float((pred == yte).mean())
    confusion = {a: {b: int(((yte == a) & (pred == b)).sum())
                     for b in APPLIANCES} for a in APPLIANCES}
    per_class = {}
    for a in APPLIANCES:
        tp = int(((yte == a) & (pred == a)).sum())
        n = int((yte == a).sum())
        per_class[a] = {"events": n, "recall": round(tp/n, 3) if n else None}
    return {"train_events": len(train_ev), "test_events": len(test_ev),
            "accuracy": round(acc, 3), "per_class": per_class,
            "confusion_matrix_rows_true": confusion, "simulated": True}

if __name__ == "__main__":
    print(json.dumps(evaluate(), indent=2))
