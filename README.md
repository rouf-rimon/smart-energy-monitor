# Smart Energy Monitor — Multi-Channel DC Monitoring with Edge ML & Modbus

[![CI](https://github.com/rouf-rimon/smart-energy-monitor/actions/workflows/ci.yml/badge.svg)](https://github.com/rouf-rimon/smart-energy-monitor/actions/workflows/ci.yml) [![Release](https://img.shields.io/github/v/release/rouf-rimon/smart-energy-monitor)](https://github.com/rouf-rimon/smart-energy-monitor/releases) [![Licence: MIT](https://img.shields.io/badge/Licence-MIT-blue.svg)](LICENSE)

Industrial-style energy monitoring system: 4-channel DC measurement (ESP32 + INA219), MQTT telemetry, Modbus RTU/TCP for PLC/SCADA, SQLite time-series pipeline, ML anomaly detection and load disaggregation.

> **Status: simulation + hardware-ready design phase.** Firmware, simulator, ML, Modbus layer, pipeline, dashboard, PCB spec and test plan are complete and tested in simulation. Physical hardware bring-up is the next phase — no measurement claims are made until then. Every number below is labelled simulated.

![Simulated demo](docs/assets/demo.gif)

*Simulated demo — animation of simulated data, not hardware footage.*

![Simulated day](data/simulated_day.png)

## Simulated results (24 h, 12 V DC bus)

![Simulated results](docs/assets/results.png)

*Simulated results plot — generated from the simulator, not measured on hardware.*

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
  B --> D[Modbus RTU/TCP registers]
  D --> E[PLC / SCADA]
  C --> F[SQLite time-series pipeline]
  F --> G[ML anomaly detection + disaggregation]
  F --> H[Streamlit dashboard]
```

## What's in the repo

- `firmware/` — ESP32 (Arduino/PlatformIO): INA219 over I2C (TDD 0x40–0x43), MQTT publish, Modbus register map (`docs/modbus_register_map.md`)
- `simulator/` — physics-based load profiles (fridge duty cycle, laptop, LED, motor) with mains-sag and overcurrent fault injection
- `ml/` — feature extraction, IsolationForest + Z-score anomaly detection, load disaggregation classifier
- `pipeline/` — MQTT → SQLite ingestion, data validation, aggregation
- `dashboard/` — Streamlit live monitoring
- `docs/` — system spec, hardware spec (BOM, wiring), PCB spec, test plan, simulated results, Modbus map, architecture notes
- `tests/` — Python unit tests (run in CI)

## Quick start

```bash
pip install paho-mqtt pandas numpy scikit-learn streamlit
python -m unittest discover -s tests -v
python simulator/simulate_day.py
python ml/train.py
streamlit run dashboard/app.py
```

Firmware build (requires PlatformIO):

```bash
pio run -d firmware
```

## Hardware (planned, not yet built)

ESP32-WROOM-32, 4× INA219, 4× shunt 0.1 Ω, OLED SSD1306, rotary encoder, status LEDs, 12 V → 5 V buck (LM2596 module). Full BOM and wiring in `docs/hardware_spec.md`.

Flash steps: 1) wire one channel first, 2) `pio run -d firmware -t upload`, 3) open serial monitor at 115200 baud, 4) calibrate shunt/offset per `docs/test_plan.md` (TP-02), 5) set MQTT broker IP in `firmware/src/config.h`.

## Hardware bring-up roadmap

1. **Single-channel bench test** — one INA219 + known DC load; verify I2C address, bus voltage and current against a multimeter; record error in the test plan (TP-01/TP-02).
2. **Calibration** — shunt/offset calibration per channel against at least two known loads; only then quote measurement accuracy.
3. **Four-channel + comms** — all channels, MQTT publish and Modbus register reads from a PLC/SCADA client; log dropouts over 24 h.
4. **PCB rev A** — fabricate from `docs/pcb_spec.md`, continuity and power-rail checks before first power-up, then repeat steps 1–3.
5. **Seven-day validation** — continuous logging, compare energy totals with a reference meter, publish measured (not simulated) results with dates and setup photos.

## Roadmap

- [ ] Hardware bring-up (TP-01…TP-10) and publish measured accuracy
- [ ] PCB rev A fabrication and validation
- [ ] Live Modbus poll from the Siemens PLC project
- [ ] OTA updates + SD-card fallback logging

## Licence and contributing

MIT — see [LICENSE](LICENSE). Contributions welcome; see [CONTRIBUTING.md](CONTRIBUTING.md).
