# Smart Energy Monitor — Multi-Channel DC Monitoring with Edge ML & Modbus

Industrial-style energy monitoring system: 4-channel DC measurement
(ESP32 + INA219), MQTT telemetry, Modbus RTU/TCP for PLC/SCADA,
SQLite time-series pipeline, ML anomaly detection and load
disaggregation.

> **Status: simulation + hardware-ready design phase.**
> Firmware, simulator, ML, Modbus layer, pipeline, dashboard, PCB spec
> and test plan are complete and tested in simulation. Physical
> hardware bring-up is the next phase — no measurement claims are
> made until then. Every number below is labelled simulated.

![Simulated day](data/simulated_day.png)

## Simulated results (24 h, 12 V DC bus)
| Metric | Value |
|--------|-------|
| Energy | 1.091 kWh/day (fridge 44 %, laptop 43 %, LED 8 %, motor 4 %) |
| Average / peak power | 45.5 W / 163.7 W |
| Cost | €0.35/day, €10.48/month @ €0.32/kWh |
| Night idle waste found | 134.9 Wh/day (12 % of total) |
| ML anomaly detection | Precision 1.00, recall 0.58, 0 false alarms/day (injected faults) |
| Load disaggregation | 95.5 % event accuracy (k-NN on step signatures) |
| Calibration model | p95 error 0.21 % after 2-point cal (Monte Carlo) |

Full analysis: [docs/results-report.md](docs/results-report.md)

## Architecture
```mermaid
flowchart LR
  S[4x INA219<br/>I2C] --> ESP[ESP32 firmware<br/>1 Hz, Wh integration,<br/>hard alarms]
  ESP -- MQTT JSON --> PIPE[SQLite pipeline]
  PIPE --> DASH[Dashboard]
  PIPE --> ML[ML anomaly +<br/>disaggregation]
  ESP -- Modbus RTU/TCP --> PLC[PLC / SCADA]
```
Requirements, fault scenarios, design decisions:
[docs/requirements-architecture.md](docs/requirements-architecture.md) ·
PCB spec: [docs/pcb-spec.md](docs/pcb-spec.md) ·
Test plan: [docs/test-plan.md](docs/test-plan.md)

## Repository layout
```
firmware/    ESP32 PlatformIO firmware (INA219, MQTT, calibration)
simulator/   load simulator + power-quality (PF/THD) simulation
ml/          anomaly detection (Mahalanobis hybrid), disaggregation (k-NN)
modbus/      register map + RTU/TCP frame simulator (CRC verified)
pipeline/    MQTT payload -> SQLite -> hourly aggregates
dashboard/   single-file HTML dashboard (embedded simulated data, CSV load)
analysis/    calibration & error-budget Monte Carlo
tests/       11 unit tests (all passing)
docs/        requirements, architecture, PCB spec, test plan, results
data/        simulated_day.csv / .png, telemetry.db
```

## Run the simulation (no hardware)
```bash
python3 simulator/energy_sim.py        # 24 h profile -> data/simulated_day.csv
python3 ml/anomaly_ml.py               # fault-injection evaluation
python3 ml/disaggregation.py           # appliance classification
python3 simulator/power_quality.py     # PF / THD per load type
python3 analysis/calibration_error.py  # error budget Monte Carlo
python3 modbus/modbus_sim.py           # RTU/TCP frames
python3 pipeline/pipeline.py           # ingest -> SQLite aggregates
python3 -m unittest discover -s tests -v
open dashboard/index.html
```
Requires Python 3.10+ and numpy (matplotlib only for the chart).

## Flash the firmware (hardware phase)
1. Wire INA219: SDA=GPIO21, SCL=GPIO22, VIN+ = supply, VIN- = load,
   common ground, fuse in series. **Low-voltage DC only — never mains.**
2. `cp firmware/include/config.example.h firmware/include/config.h`
   and fill in WiFi/MQTT.
3. `cd firmware && pio run -t upload && pio device monitor`
4. Calibrate: trim `CAL_CURRENT`/`CAL_VOLTAGE` against a reference
   multimeter (procedure in docs/test-plan.md TP-02).

## BOM (4-channel prototype, approx.)
| Item | Qty | € |
|------|-----|---|
| ESP32 DevKit / WROOM module | 1 | 8 |
| INA219 breakout / IC + shunt | 4 | 16 |
| MAX3485 RS-485 module | 1 | 3 |
| Fuses, terminals, TVS, passives | — | 8 |
| PCB 100x80 mm (5 pcs) | 1 | 10 |
| PSU / cables / enclosure | — | 12 |
| **Total** | | **~57** |

## Limitations (honest)
- Simulated loads are models, not measurements; ML metrics describe
  behaviour on injected simulated faults.
- INA219 = DC only, no isolation; AC PF/THD needs a metering IC
  (roadmap in PCB spec) and an isolation design review.
- Idle-creep fault currently missed by ML threshold; laptop
  disaggregation weak — both analysed in the results report.
- Energy counter persistence across power loss: design item H-05.

## Roadmap
Hardware bring-up (TP-01..TP-10) → 4-channel PCB → Modbus vs Siemens
PLC (TIA Portal) → 7-day real-data ML validation → AC metering variant.
