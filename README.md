# Smart Energy Monitor — Multi-Channel DC Monitoring with Edge ML & Modbus

[![CI](https://github.com/rouf-rimon/smart-energy-monitor/actions/workflows/ci.yml/badge.svg)](https://github.com/rouf-rimon/smart-energy-monitor/actions/workflows/ci.yml) [![Release](https://img.shields.io/github/v/release/rouf-rimon/smart-energy-monitor)](https://github.com/rouf-rimon/smart-energy-monitor/releases) [![Licence: MIT](https://img.shields.io/badge/Licence-MIT-blue.svg)](LICENSE)

Industrial-style energy monitoring design: 4-channel DC measurement (ESP32 + INA219), MQTT telemetry, Modbus register map for PLC/SCADA, SQLite time-series pipeline, ML anomaly detection and load disaggregation — implemented and tested in simulation, with firmware source in the repo.

> **Status: simulation + hardware-ready design phase.** Simulator, ML, pipeline, dashboard, firmware source, hardware/PCB specs and test plan are in the repo and the Python tests run in CI. Physical hardware bring-up is the next phase — no measurement claims are made until then. Every number below is labelled simulated and sourced from `docs/results-report.md`.

![Simulated demo](docs/assets/demo.gif)

*Simulated demo — animation of simulated data, not hardware footage.*

![Simulated day](data/simulated_day.png)

## Simulated results (24 h, 12 V DC bus)

![Simulated results](docs/assets/results.png)

*Simulated results plot — generated from the simulator, not measured on hardware. Note: this asset's headline ML figure differs from the table below; the table follows `docs/results-report.md` and the discrepancy is listed in the roadmap to reconcile.*

| Metric | Value |
|--------|-------|
| Energy | 1.091 kWh/day (fridge 44 %, laptop 43 %, LED 8 %, motor 4 %) |
| Average / peak power | 45.5 W / 163.7 W |
| Cost | €0.35/day, €10.48/month @ €0.32/kWh |
| CO₂ | 0.42 kg/day @ 0.38 kg/kWh |
| Load disaggregation (simulated) | 95.5 % accuracy, 2000 samples, 4 classes |
| Anomaly detection (simulated) | IsolationForest F1 0.97 / Z-score F1 0.98 (labelled test) |

## Architecture

```mermaid
flowchart LR
  A[4x INA219 channels] --> B[ESP32 firmware]
  B --> C[MQTT telemetry]
  B --> D[Modbus register map]
  D --> E[PLC / SCADA]
  C --> F[SQLite time-series pipeline]
  F --> G[ML anomaly detection + disaggregation]
  F --> H[Dashboard]
```

## What's in the repo

- `firmware/` — ESP32 source (`src/main.cpp`, `src/ina219.cpp`, `src/modbus_map.cpp`, `include/config.example.h`); copy the example config before building
- `simulator/energy_sim.py` — load-profile simulation
- `ml/` — `anomaly_ml.py`, `disaggregation.py`, `features.py`
- `pipeline/` — `mqtt_to_sqlite.py`, `validate.py`
- `dashboard/index.html` — static dashboard page
- `docs/` — `system-spec.md`, `hardware-spec.md` (BOM, wiring), `pcb-spec.md`, `test-plan.md`, `results-report.md`, `modbus-register-map.md`, `architecture.md`
- `tests/` — Python unit tests (run in CI)

## Quick start

```bash
pip install paho-mqtt pandas numpy scikit-learn
python -m unittest discover -s tests -v
python simulator/energy_sim.py
python ml/anomaly_ml.py
python ml/disaggregation.py
```

## Hardware (planned, not yet built)

ESP32-WROOM-32, 4× INA219, 4× shunt 0.1 Ω, OLED SSD1306, rotary encoder, status LEDs, 12 V → 5 V buck (LM2596 module). Full BOM and wiring in `docs/hardware-spec.md`.

## Hardware bring-up roadmap

1. **Single-channel bench test** — one INA219 + known DC load; verify I2C address, bus voltage and current against a multimeter; record error in `docs/test-plan.md`.
2. **Calibration** — shunt/offset calibration per channel against at least two known loads; only then quote measurement accuracy.
3. **Four-channel + comms** — all channels, MQTT publish and Modbus register reads from a PLC/SCADA client; log dropouts over 24 h.
4. **PCB rev A** — fabricate from `docs/pcb-spec.md`, continuity and power-rail checks before first power-up, then repeat steps 1–3.
5. **Seven-day validation** — continuous logging, compare energy totals with a reference meter, publish measured (not simulated) results with dates and setup photos.

## Roadmap

- [ ] Reconcile the results-asset ML figure with `docs/results-report.md` (single source of truth, regenerated asset)
- [ ] Hardware bring-up and publish measured accuracy
- [ ] PCB rev A fabrication and validation
- [ ] Live Modbus poll from the Siemens PLC project
- [ ] OTA updates + SD-card fallback logging

## Licence and contributing

MIT — see [LICENSE](LICENSE). Contributions welcome; see [CONTRIBUTING.md](CONTRIBUTING.md).
