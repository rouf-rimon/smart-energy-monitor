#!/usr/bin/env python3
"""
Smart Energy Monitor - load simulator (NO hardware required).

Generates a realistic 24 h low-voltage DC load profile made of four
sub-loads, integrates energy, computes cost and detects anomalies.

HONESTY NOTE: every number produced here is SIMULATED. It models what
the ESP32 + INA219 hardware will measure once built; it is not a
measurement. See README.md "Limitations".

Loads modelled (12 V DC bus, e.g. a desk / camper / lab bench setup):
  - Fridge (compressor): duty cycle ~35 %, 55 W running, start surge
  - Laptop (USB-C PD via DC-DC): 18-45 W depending on time of day
  - LED lighting: 12 W in the evening, off at night
  - DC motor / fan: mostly off, short runs with inrush current spike

Usage:
    python3 energy_sim.py                 # writes ../data/simulated_day.csv
    python3 energy_sim.py --hours 24 --step-s 10 --price 0.32
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import os
import random
from dataclasses import dataclass, field

BUS_VOLTAGE_V = 12.0          # nominal DC bus
DEFAULT_PRICE_EUR_KWH = 0.32  # approx. German household price 2026


@dataclass
class Sample:
    t_s: float                # seconds since start
    voltage_v: float
    current_a: float
    power_w: float
    fridge_w: float
    laptop_w: float
    led_w: float
    motor_w: float
    energy_wh: float = 0.0    # cumulative, filled by integrate()


@dataclass
class Anomaly:
    t_s: float
    kind: str                 # "overcurrent" | "idle_waste"
    detail: str


# ---------------------------------------------------------------- loads
def fridge_power_w(t_s: float, rng: random.Random) -> float:
    """Compressor duty cycle: 14 min on / 26 min off, 55 W, start surge."""
    cycle = 40 * 60
    phase = t_s % cycle
    on_time = 14 * 60
    if phase < 10:                      # start surge averaged over 10 s sample
        return 55.0 * (1 + (3.2 - 1) * 3 / 10)
    if phase < on_time:
        return 55.0 + rng.uniform(-2.0, 2.0)
    return 1.2                          # controller standby


def laptop_power_w(t_s: float, rng: random.Random) -> float:
    """Work pattern: idle at night, active 08:00-18:00, light evening."""
    hour = (t_s / 3600.0) % 24
    if 8 <= hour < 18:
        base = 32.0 + 10.0 * math.sin(t_s / 900.0)   # compile / idle swings
    elif 18 <= hour < 23:
        base = 22.0
    else:
        base = 4.0                                     # sleep / charging trickle
    return max(2.0, base + rng.uniform(-3.0, 3.0))


def led_power_w(t_s: float, rng: random.Random) -> float:
    hour = (t_s / 3600.0) % 24
    if 17.5 <= hour < 23.5 or 6.5 <= hour < 8:
        return 12.0 + rng.uniform(-0.4, 0.4)
    return 0.0


def motor_power_w(t_s: float, rng: random.Random) -> float:
    """Fan/pump: 6 short runs per day, 38 W running, 6x inrush for 0.4 s.

    With a 10 s sample step the inrush is averaged into its sample,
    which is exactly what a real 10 s logger would show. The firmware
    samples at 1 Hz and can additionally report peak current.
    """
    run_starts_h = [7.0, 9.5, 12.0, 15.0, 19.0, 21.5]
    hour = t_s / 3600.0
    for start in run_starts_h:
        dt = (hour - start) * 3600.0
        if 0 <= dt < 10:                # first sample contains inrush
            return (38.0 * 6 * 0.4 + 38.0 * 9.6) / 10.0   # ~57 W averaged
        if 10 <= dt < 12 * 60:          # 12 min run
            return 38.0 + rng.uniform(-1.5, 1.5)
    return 0.0


# ---------------------------------------------------------------- core
def generate(hours: float = 24.0, step_s: float = 10.0,
             seed: int = 42) -> list[Sample]:
    rng = random.Random(seed)
    samples: list[Sample] = []
    n = int(hours * 3600 / step_s)
    for i in range(n + 1):
        t = i * step_s
        fridge = fridge_power_w(t, rng)
        laptop = laptop_power_w(t, rng)
        led = led_power_w(t, rng)
        motor = motor_power_w(t, rng)
        power = fridge + laptop + led + motor
        # Bus voltage sags slightly under load (source resistance model)
        voltage = BUS_VOLTAGE_V - 0.004 * power + rng.uniform(-0.03, 0.03)
        current = power / voltage
        samples.append(Sample(t, voltage, current, power,
                              fridge, laptop, led, motor))
    integrate_energy(samples)
    return samples


def integrate_energy(samples: list[Sample]) -> float:
    """Trapezoidal integration of power -> cumulative energy in Wh."""
    energy_ws = 0.0
    for i, s in enumerate(samples):
        if i > 0:
            dt = s.t_s - samples[i - 1].t_s
            energy_ws += 0.5 * (s.power_w + samples[i - 1].power_w) * dt
        s.energy_wh = energy_ws / 3600.0
    return samples[-1].energy_wh if samples else 0.0


def energy_cost_eur(energy_wh: float,
                    price_eur_kwh: float = DEFAULT_PRICE_EUR_KWH) -> float:
    return (energy_wh / 1000.0) * price_eur_kwh


def detect_anomalies(samples: list[Sample],
                     overcurrent_a: float = 16.0,
                     idle_power_w: float = 6.0,
                     idle_start_h: float = 0.0,
                     idle_end_h: float = 6.0) -> list[Anomaly]:
    """Overcurrent events + night-time idle waste above a threshold."""
    anomalies: list[Anomaly] = []
    in_over = False
    idle_ws = 0.0
    for i, s in enumerate(samples):
        if s.current_a > overcurrent_a and not in_over:
            anomalies.append(Anomaly(
                s.t_s, "overcurrent",
                f"{s.current_a:.2f} A > {overcurrent_a:.1f} A limit "
                f"({s.power_w:.0f} W)"))
            in_over = True
        elif s.current_a <= overcurrent_a:
            in_over = False
        hour = (s.t_s / 3600.0) % 24
        if idle_start_h <= hour < idle_end_h and s.power_w > idle_power_w \
                and i > 0:
            idle_ws += s.power_w * (s.t_s - samples[i - 1].t_s)
    if idle_ws > 0:
        anomalies.append(Anomaly(
            idle_start_h * 3600, "idle_waste",
            f"Night load above {idle_power_w:.0f} W used "
            f"{idle_ws/3600.0:.1f} Wh between "
            f"{idle_start_h:02.0f}:00-{idle_end_h:02.0f}:00"))
    return anomalies


def summarise(samples: list[Sample],
              price_eur_kwh: float = DEFAULT_PRICE_EUR_KWH) -> dict:
    total_wh = samples[-1].energy_wh
    hours = samples[-1].t_s / 3600.0
    per_load = {}
    for name in ("fridge_w", "laptop_w", "led_w", "motor_w"):
        ws = sum(0.5 * (getattr(samples[i], name) +
                        getattr(samples[i - 1], name)) *
                 (samples[i].t_s - samples[i - 1].t_s)
                 for i in range(1, len(samples)))
        per_load[name.replace("_w", "")] = round(ws / 3600.0, 1)
    return {
        "duration_h": hours,
        "energy_wh": round(total_wh, 1),
        "energy_kwh": round(total_wh / 1000.0, 3),
        "cost_eur": round(energy_cost_eur(total_wh, price_eur_kwh), 3),
        "cost_eur_per_month_est": round(
            energy_cost_eur(total_wh, price_eur_kwh) * 30, 2),
        "avg_power_w": round(total_wh / hours, 1) if hours else 0,
        "peak_power_w": round(max(s.power_w for s in samples), 1),
        "peak_current_a": round(max(s.current_a for s in samples), 2),
        "per_load_wh": per_load,
        "price_eur_kwh": price_eur_kwh,
        "simulated": True,
    }


def write_csv(samples: list[Sample], path: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["t_s", "time_h", "voltage_v", "current_a", "power_w",
                    "fridge_w", "laptop_w", "led_w", "motor_w",
                    "energy_wh"])
        for s in samples:
            w.writerow([f"{s.t_s:.0f}", f"{s.t_s/3600:.4f}",
                        f"{s.voltage_v:.3f}", f"{s.current_a:.3f}",
                        f"{s.power_w:.2f}", f"{s.fridge_w:.2f}",
                        f"{s.laptop_w:.2f}", f"{s.led_w:.2f}",
                        f"{s.motor_w:.2f}", f"{s.energy_wh:.3f}"])


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--hours", type=float, default=24.0)
    ap.add_argument("--step-s", type=float, default=10.0)
    ap.add_argument("--price", type=float, default=DEFAULT_PRICE_EUR_KWH)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out", default=os.path.join(
        os.path.dirname(__file__), "..", "data", "simulated_day.csv"))
    args = ap.parse_args()

    samples = generate(args.hours, args.step_s, args.seed)
    write_csv(samples, args.out)
    summary = summarise(samples, args.price)
    anomalies = detect_anomalies(samples)
    summary["anomalies"] = [
        {"t_h": round(a.t_s / 3600, 2), "kind": a.kind, "detail": a.detail}
        for a in anomalies]
    print(json.dumps(summary, indent=2))
    print(f"\nCSV written: {os.path.abspath(args.out)} "
          f"({len(samples)} samples)")


if __name__ == "__main__":
    main()
