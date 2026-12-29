# Learning Notes — Smart Energy Monitor (advanced concepts)

Read this when free; each section = one concept + where it lives in
the project + one interview-style question to be able to answer.

## 1. INA219 & shunt measurement
Current through a known shunt resistor creates a voltage drop
(V = I·R). INA219 amplifies that mV signal, digitises it, and also
measures bus voltage. Calibration register sets current LSB.
Error sources: shunt tolerance/tempco, amplifier offset/gain error,
quantisation. Offset dominates at low current (fixed µV error =
fixed mA error, huge % at 0.1 A, tiny % at 2 A) — see
analysis/calibration_error.py.
Q: Why Kelvin sensing on the shunt? (Sense traces must not include
voltage drop of the high-current path.)

## 2. I2C multi-device
Two wires (SDA/SCL), each device an address (INA219: 0x40-0x4F via
A0/A1 pins). 4 channels = 4 addresses on one bus. Watch: bus
capacitance, pull-up sizing, clock speed vs cable length.
Q: What happens if two devices share an address? (Both ACK, data
corruption — hence straps.)

## 3. Energy integration & sampling
E = ∫P dt. Trapezoidal rule beats rectangle rule for ramping loads.
Sampling theorem in practice: 1 Hz is fine for fridge/laptop, misses
ms inrush — hence peak-current capture separately. Aliasing: a load
switching faster than your sample rate gives wrong average energy.
Q: When does 1 Hz integration under-report energy?

## 4. MQTT vs Modbus (IoT vs industrial)
MQTT: publish/subscribe, broker, JSON, cloud-friendly, no timing
guarantees. Modbus: master/slave polling, register map, scaled
integers, CRC, deterministic, PLC-native (RS-485 differential =
noise-immune over long cables). Real industrial products speak both.
Q: Why scaled integers (1205 = 12.05 V) instead of floats in Modbus?
(Word order / float support varies across PLCs.)

## 5. ML anomaly detection (one-class learning)
You rarely have labelled fault data, so learn "normal": fit a
Gaussian to feature windows, Mahalanobis distance = how many
"standard deviations" away, accounting for feature correlation.
Threshold = precision/recall trade-off. Safety alarms stay rule-based
(ML must never be the only protection). Persistence filter (2
consecutive windows) kills single-window false alarms.
Q: Our recall is 0.58 at precision 1.0 — when is that the right
trade, and when not?

## 6. Load disaggregation (NILM)
One aggregate meter, many appliances: detect step changes, classify
by signature (ΔP, steady level, time). Works for fixed distinct
loads, struggles with variable electronics (laptop). Industrial
version adds PF/harmonic signatures.
Q: Why did laptop recall fail while LED was 100 %?

## 7. Power quality: PF, THD, crest factor
P = real power (W), S = V_rms·I_rms (VA), PF = P/S. Non-linear loads
(SMPS) draw pulsed current: high THD, PF <1 even with no phase shift
(distortion PF vs displacement PF). Utilities/industry care because
harmonics heat transformers and PF penalties apply.
Q: A charger draws 182 W but 238 VA — where is the difference?

## 8. Data pipeline design
1 Hz × 4 ch = 350k rows/day. SQLite + index is enough; schema shaped
(ts, channel, values) so InfluxDB/Timescale migration is a sink swap.
Hourly aggregates pre-computed for dashboard speed.
Q: When does SQLite stop being enough? (Concurrent writers, retention,
multi-site.)

## 9. PCB / EMC basics in this design
Kelvin routing, star ground, antenna keep-out, TVS + fuses,
termination on RS-485, decoupling at every IC. Protection is designed,
not added after the first burnt board.
Q: Why 120 Ω termination only at bus ends?

## 10. Engineering process (the final-semester part)
Requirements with IDs → architecture → implementation → test plan
with acceptance criteria fixed BEFORE hardware → results report that
reports misses (idle creep, laptop recall) instead of hiding them.
That chain is what separates a project from a tutorial copy.
