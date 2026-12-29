#!/usr/bin/env python3
"""
Power-quality simulation: PF, THD, crest factor (concept layer).

The INA219 measures DC; true AC power quality needs simultaneous V/I
sampling (e.g. ADE7953 / ATM90E32 class metering ICs - see PCB spec).
This module simulates AC waveforms for representative loads and
computes the metrics the industrial version will report, so the
definitions, FFT pipeline and dashboard fields are correct now.

Loads: resistive heater (PF~1, THD~0), SMPS laptop charger (PF 0.65
without PFC, high THD), PFC charger (PF 0.98), motor (lagging PF).
"""
from __future__ import annotations
import json
import numpy as np

F0, FS, DUR = 50.0, 10000.0, 0.2   # 50 Hz mains concept, 10 kS/s, 10 cycles

def waveform(kind: str):
    t = np.arange(0, DUR, 1/FS)
    v = 230*np.sqrt(2)*np.sin(2*np.pi*F0*t)
    if kind == "resistive":
        i = 4.35*np.sqrt(2)*np.sin(2*np.pi*F0*t)          # ~1000 W
    elif kind == "smps_no_pfc":
        # narrow current pulses near voltage peaks (capacitor-input)
        phase = (2*np.pi*F0*t) % (2*np.pi)
        pulse = np.exp(-((np.minimum(np.abs(phase-np.pi/2),
                        np.abs(phase-3*np.pi/2)))**2)/(2*0.28**2))
        i = 2.6*pulse*np.sign(np.sin(2*np.pi*F0*t))
    elif kind == "smps_pfc":
        i = 0.29*np.sqrt(2)*np.sin(2*np.pi*F0*t - 0.12)   # ~65 W, PF .98
    elif kind == "motor":
        i = 2.2*np.sqrt(2)*np.sin(2*np.pi*F0*t - 0.65)    # lagging
    else:
        raise ValueError(kind)
    return t, v, i

def metrics(v, i):
    p = float(np.mean(v*i)); vrms = float(np.sqrt(np.mean(v**2)))
    irms = float(np.sqrt(np.mean(i**2))); s = vrms*irms
    pf = p/s if s else 0
    # THD of current via FFT, harmonics 2..40 of 50 Hz
    spec = np.abs(np.fft.rfft(i*np.hanning(len(i))))
    freqs = np.fft.rfftfreq(len(i), 1/FS)
    def mag(f): return spec[np.argmin(np.abs(freqs-f))]
    fund = mag(F0)
    harm = np.sqrt(sum(mag(F0*k)**2 for k in range(2, 41)))
    thd = float(harm/fund*100) if fund else 0
    crest = float(np.max(np.abs(i))/irms) if irms else 0
    return {"P_w": round(p, 1), "S_va": round(s, 1), "Vrms": round(vrms, 1),
            "Irms_a": round(irms, 3), "PF": round(pf, 3),
            "THD_I_pct": round(thd, 1), "crest_factor": round(crest, 2)}

if __name__ == "__main__":
    print(json.dumps({k: metrics(*waveform(k)[1:]) for k in
                      ["resistive", "smps_no_pfc", "smps_pfc", "motor"]},
                     indent=2))
    print("NOTE: simulated AC concept metrics; DC hardware reports PF=1, THD n/a")
