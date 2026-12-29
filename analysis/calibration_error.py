#!/usr/bin/env python3
"""
Calibration & measurement-error analysis (INA219 error budget).

Models the dominant error sources from the INA219 datasheet and the
breakout design, Monte-Carlo over component tolerances, and derives
the calibration procedure + expected accuracy classes:
  - shunt tolerance 1 % (0.1 ohm breakout), tempco 100 ppm/K
  - INA219 gain error typ 0.1 %, offset typ 10 uV (max 100 uV)
  - ADC quantisation: current LSB 0.1 mA at 32V/2A calibration
  - bus voltage accuracy typ 0.05 %
Two-point calibration (offset at 0 A, gain at ~50 % FS vs reference
meter) removes systematic terms; residual = temp drift + noise +
reference-meter uncertainty. All figures are datasheet-based
estimates until hardware validation (test plan TP-02).
"""
from __future__ import annotations
import json
import numpy as np

def monte_carlo(n=20000, seed=7):
    rng = np.random.default_rng(seed)
    shunt_tol = rng.normal(0, 0.01/3, n)        # 1% tol as 3-sigma
    gain_err = rng.normal(0, 0.001/3*3, n)      # ~0.1% typ
    offset_uv = rng.normal(10, 30, n)           # uV across 0.1 ohm shunt
    temp_drift = rng.normal(0, 100e-6*20/3, n)  # 20 K swing
    results = {}
    for true_a in [0.1, 0.5, 1.0, 2.0]:
        offset_a = offset_uv*1e-6/0.1
        rel = shunt_tol + gain_err + temp_drift + offset_a/true_a
        # after 2-point calibration: shunt/gain/offset removed,
        # residual = temp drift + 0.2% reference meter + noise
        resid = temp_drift + rng.normal(0, 0.002/3, n) + rng.normal(0, 0.0005, n)
        results[f"{true_a}_A"] = {
            "uncalibrated_err_pct_p95": round(float(np.percentile(np.abs(rel), 95)*100), 3),
            "calibrated_err_pct_p95": round(float(np.percentile(np.abs(resid), 95)*100), 3)}
    return {"monte_carlo_n": n, "by_current": results,
            "conclusion": "Offset dominates below 0.5 A; 2-point calibration "
                          "brings p95 error under ~0.5% across range "
                          "(datasheet-model estimate, hardware TBD)",
            "simulated": True}

if __name__ == "__main__":
    print(json.dumps(monte_carlo(), indent=2))
