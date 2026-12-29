# System Requirements & Architecture

Status: design + simulation phase. No hardware built yet; every
performance figure is simulated or datasheet-derived and labelled.

## 1. Purpose
Industrial-style multi-channel DC energy monitor for low-voltage
systems (lab benches, camper/van electrics, small solar, test rigs):
measure per-channel V/I/P/E, detect faults at the edge, integrate
with IoT (MQTT) and industrial control (Modbus RTU/TCP -> PLC/SCADA).

## 2. Requirements (extract, IDs used in test plan)
| ID | Requirement | Target |
|----|-------------|--------|
| R-01 | Channels | 4 DC channels, expandable to 8 (I2C addr. 0x40-0x4F) |
| R-02 | Voltage range | 0-32 V DC per channel (INA219 bus limit) |
| R-03 | Current range | 0-3.2 A (0.1 Ω shunt) / 0-10 A (0.01 Ω option) |
| R-04 | Accuracy after 2-pt cal | ≤ ±0.5 % of reading, 0.1-3 A (model: p95 0.21 %) |
| R-05 | Sampling | 1 Hz telemetry, peak-current capture for inrush |
| R-06 | Energy integration | Trapezoidal, ≤0.1 % integration error at 1 Hz for loads with <1 Hz dynamics |
| R-07 | Interfaces | MQTT JSON 1 Hz; Modbus RTU RS-485; Modbus TCP |
| R-08 | Edge analytics | Overcurrent/sag hard alarms <2 s; ML anomaly score per 5-min window |
| R-09 | Availability | Measurement continues during WiFi/MQTT outage (non-blocking reconnect); energy counter never resets except power loss |
| R-10 | Safety | Low-voltage DC only, fused channels, no mains, no isolation claim |
| R-11 | Data pipeline | SQLite time-series, hourly aggregates, CSV export |
| R-12 | Cost | BOM ≤ €60 for 4-channel prototype |

## 3. Architecture
```mermaid
flowchart LR
  subgraph Field
    L1[Load ch1] --> S1[INA219 ch1]
    L2[Load ch2] --> S2[INA219 ch2]
    L3[Load ch3] --> S3[INA219 ch3]
    L4[Load ch4] --> S4[INA219 ch4]
  end
  S1 & S2 & S3 & S4 -- I2C --> ESP[ESP32 firmware<br/>sampling, integration,<br/>hard alarms]
  ESP -- MQTT JSON --> BR[Broker]
  BR --> PIPE[Pipeline<br/>SQLite time-series]
  PIPE --> DASH[Dashboard]
  PIPE --> ML[ML anomaly +<br/>disaggregation]
  ESP -- RS-485 Modbus RTU --> PLC[PLC / SCADA<br/>TIA Portal]
  ESP -- Modbus TCP --> PLC
```
Design decisions:
- **INA219 per channel** (not one muxed sensor): simultaneous-ish
  sampling, per-channel shunt sizing, fault isolation. I2C addresses
  0x40/0x41/0x44/0x45 via A0/A1 straps.
- **Edge vs cloud split**: hard safety alarms on-device (deterministic,
  <2 s); ML scoring on gateway/PC today, model sized for ESP32-S3
  port (7-feature Gaussian = 7x7 matrix, trivial compute).
- **Scaled-integer Modbus map**: PLC-friendly, no float word-order
  ambiguity (see modbus/modbus_sim.py header for full map).
- **SQLite first**: zero-ops; schema is time-series-shaped so
  migration to InfluxDB/TimescaleDB is a sink swap, not a redesign.

## 4. Fault scenarios (injected in simulation, ml/anomaly_ml.py)
| Scenario | Signature | Detector |
|----------|-----------|----------|
| Stuck-on heater +180 W | mean P step | ML + threshold |
| Fridge short-cycling | high dP/dt, std | ML |
| Voltage sag to 9.5 V | V below limit | hard rule |
| Idle creep +25 W night | small mean shift | ML (currently missed - see results) |
| Overcurrent | I > limit | hard rule <2 s |
| Sensor disconnect | I2C NACK | firmware fault bit (Modbus status) |
| WiFi/MQTT outage | no publish | non-blocking reconnect, local log |

## 5. Multi-channel firmware note
Current firmware implements channel 1 end-to-end. Extension is
mechanical: array of Adafruit_INA219 objects at the four addresses,
per-channel Telemetry structs, register blocks at 40009+8n (already
reserved in the map), MQTT payload gains a "channels" array.
Deliberately not faked as done: it is hardware-phase work item H-03.
