# PCB Design Specification (hardware phase, not yet fabricated)

## Board concept
4-channel monitor carrier board, 100 x 80 mm, 2-layer, 1.6 mm FR4,
ENIG or HASL, JLCPCB/PCBWay class. ESP32-WROOM-32 module (not devkit)
for a product-like result; USB-C for power/programming.

## Schematic blocks
1. **Power**: USB-C 5 V -> AP2112K-3.3 LDO for ESP32 + sensors;
   optional 7-24 V DC input -> MP1584 buck to 5 V (bench/camper use).
   TVS diode (SMBJ24A) + polyfuse on DC input.
2. **Sensing x4**: INA219AID (SOIC-8), shunt 0.1 Ω 1 % 2512
   (WSL2512, low tempco) for 3.2 A channels; footprint option 0.01 Ω
   for 10 A channel. Kelvin sensing: shunt pads routed as differential
   pair to IN+/IN-, away from high-current pour. 100 nF decoupling at
   each INA219. A0/A1 straps set 0x40/0x41/0x44/0x45.
3. **Channel protection**: blade/polyfuse per channel (rated 125 % of
   channel max), reverse-polarity P-MOSFET on common input, TVS per
   channel for inductive load spikes (motor channel).
4. **RS-485**: MAX3485 transceiver, 120 Ω termination jumper,
   fail-safe bias resistors, ESD diodes (SM712) on A/B, DE/RE from
   ESP32 GPIO with hardware auto-direction option.
5. **Interfaces**: screw terminals (5.08 mm) per channel IN/OUT,
   I2C expansion header, status LEDs per channel + alarm LED,
   boot/reset buttons, UART header for flashing.
6. **AC power-quality roadmap footprint** (not populated v1):
   ATM90E32/ADE7953 metering IC + CT clamp inputs for PF/THD -
   requires isolation design review before any mains connection.

## Component selection rationale
| Part | Why | Alternative rejected |
|------|-----|---------------------|
| INA219 | I2C, integrated shunt amp + ADC, calibration registers, cheap | INA226 (better accuracy, 2x cost - v2), ACS712 (Hall, offset drift, noisy) |
| ESP32-WROOM-32 | WiFi+BT, dual core, PlatformIO ecosystem | STM32+ESP8266 (two-chip complexity); ESP32-S3 for ML port later |
| MAX3485 | 3.3 V RS-485, slew-limited (EMI), PLC-standard | SN75176 (5 V, no slew limit) |
| 0.1 Ω 2512 shunt | 0.32 W at 3.2 A... derate: use 2 W part, 4x margin | 0805 shunt (thermal drift) |

## Layout rules
- High-current paths: >=2 mm traces / pours for 3.2 A, thermal relief
  off on shunt pads.
- Kelvin sense traces from shunt inner pads, matched length, ground
  guard, no digital routing underneath.
- Star ground: analogue returns to LDO ground point; RS-485 ground
  separate pour joined at one point.
- Antenna keep-out for ESP32 module per datasheet; no copper under
  antenna, board edge placement.
- Creepage: low-voltage board, still keep >=1 mm between channel
  terminals; NO mains anywhere on this PCB.

## Bring-up (with test plan)
Continuity/short check -> current-limited bench PSU first power ->
I2C scan finds 0x40/41/44/45 -> per-channel calibration TP-02 ->
thermal check at max load 30 min (shunt <60 °C rise target).
