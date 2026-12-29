# Test Plan & Acceptance Criteria

## Simulation-phase tests (done, automated)
`python3 -m unittest discover -s tests -v` -> 11 tests, all passing.
| ID | Test | Acceptance | Result |
|----|------|-----------|--------|
| TP-S1 | Energy integration, constant + ramp | exact analytic Wh | PASS |
| TP-S2 | Cost calculation | €0.32 per kWh @ default tariff | PASS |
| TP-S3 | Simulated day plausibility | 0.5-2 kWh, peak > avg | PASS (1.091 kWh) |
| TP-S4 | Overcurrent detection / no false alarm on normal day | both | PASS |
| TP-S5 | Modbus CRC + register scaling | CRC residue 0, exact scaling | PASS |
| TP-S6 | Pipeline ingest + hourly aggregate | row counts exact | PASS |
| TP-S7 | ML anomaly evaluation | precision >=0.9, 0 false alarms normal day | PASS (P=1.0) |
| TP-S8 | Disaggregation accuracy | >85 % event accuracy | PASS (95.5 %) |

## Hardware-phase tests (planned, acceptance criteria fixed now)
| ID | Test | Method | Acceptance |
|----|------|--------|-----------|
| TP-01 | I2C scan, 4 channels | firmware scan vs straps | 0x40/41/44/45 found |
| TP-02 | Accuracy vs reference meter | bench PSU + electronic load / power resistors, 0.1/0.5/1/2/3 A, 2-pt cal | error ≤±0.5 % reading (R-04) |
| TP-03 | Energy accuracy | 50 W load, 2 h, vs reference energy meter | ≤±1 % Wh |
| TP-04 | Inrush capture | motor start, compare peak_a vs oscilloscope shunt measurement | peak within ±15 % |
| TP-05 | MQTT resilience | kill broker/WiFi 10 min | measurement continues, reconnect <30 s, no counter reset |
| TP-06 | Modbus RTU vs PLC | TIA Portal / Modbus Poll, FC03 read map | values match dashboard ±scaling |
| TP-07 | Overcurrent alarm latency | step load over limit | alarm bit + MQTT flag <2 s |
| TP-08 | Thermal | max load 30 min, IR thermometer | shunt rise <60 K, no discolouration |
| TP-09 | ML on real data | 7 days logging, inject heater fault | recall >=80 % at <=1 false alarm/day |
| TP-10 | Disaggregation on real loads | labelled switching events x50 | accuracy >=80 % |

## Risks / open items
- Idle-creep fault missed by current ML threshold (recall 0.583
  overall) - tune per-hour models or CUSUM detector in hardware phase.
- Laptop class recall 33 % (few, variable events) - needs duration /
  waveform features, not just step size.
- Energy counter persistence across power loss (NVS/FRAM) - design
  item H-05, requirement R-09 covers outage, not power loss.
