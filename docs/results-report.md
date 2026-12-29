# Results Analysis Report (simulation phase)

All results simulated 2026-12-29; seeds fixed for reproducibility.

## 1. Simulated day (12 V DC bus, 4 sub-loads, 10 s step)
- Energy **1.091 kWh/day**, avg 45.5 W, peak 163.7 W / 14.4 A
  (compressor start surge coincident with laptop + motor).
- Per load: fridge 484.5 Wh (44 %), laptop 470.5 Wh (43 %),
  LED 90.0 Wh, motor 46.3 Wh.
- Cost €0.35/day, €10.48/month @ €0.32/kWh.
- Night idle waste 134.9 Wh (00:00-06:00 above 6 W) = 12 % of daily
  energy - the single biggest saving lever found by the analysis.
- Interpretation: fridge duty cycle and laptop work pattern dominate;
  LED/motor are noise in energy terms but matter for peak sizing.

## 2. ML anomaly detection (Gaussian/Mahalanobis + hard rules)
Train 5 normal days (1,440 windows), test normal + 4 injected faults.
- **Precision 1.00, recall 0.583, F1 0.737, 0 false alarms/day.**
- Detected fully: stuck-on heater (24/24 windows), voltage sag (24/24,
  hard rule). Partially: fridge short-cycling (8/24). Missed: idle
  creep +25 W (0/24) - below p99.9 threshold.
- Analysis: threshold chosen for zero false alarms trades recall.
  Industrial tuning would use per-hour-of-day models + CUSUM for
  small persistent shifts; documented as hardware-phase improvement,
  not hidden.

## 3. Load disaggregation (step detection + k-NN)
264 train / 132 test events. **Accuracy 95.5 %.**
Per class recall: LED 100 %, fridge 97.1 %, motor 94.4 %, laptop 33 %
(3 events, variable signature overlaps fridge). Conclusion: distinct
fixed loads disaggregate well from aggregate alone; variable
electronics need richer features (duration, PF, harmonic signature).

## 4. Power quality (AC concept simulation, FFT-based)
| Load | P | PF | THD-I | Crest |
|------|---|----|-------|-------|
| Resistive | 1000 W | 1.000 | 0 % | 1.41 |
| SMPS no PFC | 182 W | 0.764 | 84.4 % | 2.52 |
| SMPS with PFC | 66 W | 0.993 | ~0 % | 1.41 |
| Motor | 403 W | 0.796 | 0 % | 1.41 |
Shows why PF/THD matter for industrial billing/compliance and why the
AC variant needs a metering IC (ATM90E32 class), not an INA219.

## 5. Calibration / error budget (Monte Carlo, n=20,000)
Uncalibrated p95 error ~0.70-0.93 % (offset dominates <0.5 A);
after 2-point calibration p95 ~0.21 % across 0.1-2 A. Supports
requirement R-04 (≤±0.5 %) with margin - to be proven in TP-02.

## 6. Interfaces & pipeline
- Modbus RTU frame generated, CRC residue 0; TCP MBAP framing
  verified in unit tests. Register map covers 4 channels + status.
- Pipeline ingested 8,641 samples -> SQLite, hourly aggregates match
  simulator totals (1,091.3 Wh both paths - cross-check).

## 7. Honest limitations
Simulation validates software, algorithms, interfaces and design -
not measurement accuracy, EMI behaviour, thermal performance or ML
performance on real loads. Those are exactly TP-01..TP-10.
