#!/usr/bin/env python3
"""
Edge anomaly detection: statistical + ML hybrid (numpy only).

Approach (runs on a PC today, sized to port to ESP32-S3 / edge gateway):
  1. Feature windows: 5-min windows -> [mean P, std P, max I, dP/dt max,
     duty ratio, hour sin/cos]
  2. Model: multivariate Gaussian fitted on NORMAL days; anomaly score =
     Mahalanobis distance. This is the same family as isolation /
     one-class methods: learn "normal", flag low-likelihood windows.
  3. Hybrid rule layer: hard overcurrent / voltage-sag thresholds always
     alarm regardless of ML score (safety layer must not depend on ML).
  4. Evaluation: injected fault scenarios on held-out days ->
     precision / recall / F1 / false alarms per day.

All data simulated. Metrics describe detector behaviour on simulated
faults, not field performance.
"""
from __future__ import annotations
import json, math, os, sys
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "simulator"))
from energy_sim import generate  # noqa: E402

WINDOW_S = 300

def windows(samples):
    """5-min feature windows from Sample list."""
    feats, times = [], []
    step = samples[1].t_s - samples[0].t_s
    per = int(WINDOW_S / step)
    for i in range(0, len(samples) - per, per):
        w = samples[i:i + per]
        p = np.array([s.power_w for s in w]); cur = np.array([s.current_a for s in w])
        hour = (w[0].t_s / 3600) % 24
        feats.append([p.mean(), p.std(), cur.max(),
                      np.abs(np.diff(p)).max() if len(p) > 1 else 0,
                      (p > 20).mean(),
                      math.sin(2 * math.pi * hour / 24),
                      math.cos(2 * math.pi * hour / 24)])
        times.append(w[0].t_s)
    return np.array(feats), np.array(times)

class GaussianAnomaly:
    def fit(self, X):
        self.mu = X.mean(axis=0)
        cov = np.cov(X.T) + np.eye(X.shape[1]) * 1e-3  # regularise
        self.inv = np.linalg.inv(cov)
        return self
    def score(self, X):
        d = X - self.mu
        return np.sqrt(np.einsum("ij,jk,ik->i", d, self.inv, d))

def inject_faults(samples, kind, start_h=10.0, dur_h=2.0):
    """Return copy with an injected fault; ground-truth window mask helper."""
    import copy
    out = copy.deepcopy(samples)
    for s in out:
        h = s.t_s / 3600
        if start_h <= h < start_h + dur_h:
            if kind == "stuck_on_heater":      # +180 W continuous
                s.power_w += 180; s.current_a = s.power_w / s.voltage_v
            elif kind == "fridge_short_cycle": # rapid compressor cycling
                s.power_w += 90 if int(s.t_s) % 120 < 60 else -30
                s.current_a = max(0.0, s.power_w / s.voltage_v)
            elif kind == "voltage_sag":        # supply sag to ~9.5 V
                s.voltage_v = 9.5; s.current_a = s.power_w / s.voltage_v
            elif kind == "idle_creep":         # standby load grows +25 W
                s.power_w += 25; s.current_a = s.power_w / s.voltage_v
    return out

def evaluate():
    # Train on 5 normal days (different seeds), test normal + faults
    train = np.vstack([windows(generate(24, 10, seed=s))[0] for s in range(5)])
    model = GaussianAnomaly().fit(train)
    train_scores = model.score(train)
    threshold = float(np.percentile(train_scores, 99.9))
    results = {"threshold_mahalanobis_p99_9": round(threshold, 2),
               "train_windows": int(len(train)), "scenarios": {}}
    tp = fp = fn = tn = 0
    for kind in ["normal", "stuck_on_heater", "fridge_short_cycle",
                 "voltage_sag", "idle_creep"]:
        base = generate(24, 10, seed=100)
        samples = base if kind == "normal" else inject_faults(base, kind)
        X, times = windows(samples)
        scores = model.score(X)
        hard = np.array([max(s.current_a for s in samples[i*30:(i+1)*30]) > 16.0
                         or min(s.voltage_v for s in samples[i*30:(i+1)*30]) < 10.5
                         for i in range(len(X))])
        raw = (scores > threshold) | hard
        # persistence: alarm only after 2 consecutive flagged windows
        pred = raw.copy()
        pred[1:] = raw[1:] & raw[:-1]
        pred = pred | hard
        truth = np.array([(10.0 <= t/3600 < 12.0) and kind != "normal"
                          for t in times])
        tp += int((pred & truth).sum()); fp += int((pred & ~truth).sum())
        fn += int((~pred & truth).sum()); tn += int((~pred & ~truth).sum())
        results["scenarios"][kind] = {
            "windows_flagged": int(pred.sum()),
            "fault_windows": int(truth.sum()),
            "detected_fault_windows": int((pred & truth).sum()),
            "max_score": round(float(scores.max()), 2)}
    prec = tp / (tp + fp) if tp + fp else 0
    rec = tp / (tp + fn) if tp + fn else 0
    results["metrics"] = {"precision": round(prec, 3), "recall": round(rec, 3),
                          "f1": round(2*prec*rec/(prec+rec), 3) if prec+rec else 0,
                          "false_alarms_per_day": round(fp/5, 2),
                          "tp": tp, "fp": fp, "fn": fn, "tn": tn}
    results["simulated"] = True
    return results

if __name__ == "__main__":
    print(json.dumps(evaluate(), indent=2))
