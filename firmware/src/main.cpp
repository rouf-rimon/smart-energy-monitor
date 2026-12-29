/*
 * Smart Energy Monitor - ESP32 + INA219 firmware
 * ------------------------------------------------
 * Reads bus voltage / current / power from an INA219 over I2C,
 * integrates energy (Wh) with the trapezoidal rule, and publishes
 * JSON telemetry over MQTT once per second.
 *
 * SAFETY - READ BEFORE WIRING:
 *   - LOW-VOLTAGE DC ONLY (design target: 5-24 V DC, max ~3.2 A with
 *     the standard 0.1 ohm INA219 breakout shunt).
 *   - NEVER connect this circuit to mains (230 V AC). The INA219 and
 *     the ESP32 provide NO galvanic isolation. Measuring mains needs
 *     a certified, isolated metering IC / CT clamp design, which is
 *     explicitly out of scope for this project.
 *   - The load current flows through the INA219 shunt resistor:
 *     VIN+ = supply side, VIN- = load side. Common ground required.
 *   - Add a fuse in series with the load. Check polarity before
 *     powering up.
 *
 * STATUS: hardware-ready code, written and reviewed against the
 * INA219 datasheet + Adafruit library API, but NOT yet run on real
 * hardware. First bring-up checklist is in the README.
 */

#include <Arduino.h>
#include <Wire.h>
#include <WiFi.h>
#include <Adafruit_INA219.h>
#include <PubSubClient.h>

#include "config.h"   // copy config.example.h -> config.h first

// ------------------------- calibration ------------------------------
// INA219 breakout: 0.1 ohm shunt, setCalibration_32V_2A() by default.
// CAL_CURRENT / CAL_VOLTAGE let you trim against a reference multimeter:
//   factor = reference_reading / ina219_reading   (measure at ~50% load)
static constexpr float CAL_CURRENT = 1.000f;  // TODO: trim on hardware
static constexpr float CAL_VOLTAGE = 1.000f;  // TODO: trim on hardware

// ------------------------- timing -----------------------------------
static constexpr uint32_t SAMPLE_PERIOD_MS  = 1000;  // 1 Hz sampling
static constexpr uint32_t PUBLISH_PERIOD_MS = 1000;  // 1 Hz MQTT
static constexpr uint32_t WIFI_RETRY_MS     = 5000;
static constexpr uint32_t MQTT_RETRY_MS     = 5000;
static constexpr float    OVERCURRENT_A     = 3.0f;  // alert threshold

Adafruit_INA219 ina219;                 // default I2C address 0x40
WiFiClient      wifiClient;
PubSubClient    mqtt(wifiClient);

// ------------------------- state ------------------------------------
struct Telemetry {
  float voltage_v   = 0.0f;
  float current_a   = 0.0f;
  float power_w     = 0.0f;
  float energy_wh   = 0.0f;   // cumulative since boot
  float peak_a      = 0.0f;   // peak current since boot (inrush capture)
  bool  overcurrent = false;
} telemetry;

static uint32_t lastSampleMs   = 0;
static uint32_t lastPublishMs  = 0;
static uint32_t lastWifiTryMs  = 0;
static uint32_t lastMqttTryMs  = 0;
static float    prevPowerW     = 0.0f;
static bool     havePrevSample = false;

// ------------------------- connectivity -----------------------------
// Non-blocking reconnect: the measurement loop must never stall on
// WiFi/MQTT, otherwise energy integration develops gaps.
void ensureWifi() {
  if (WiFi.status() == WL_CONNECTED) return;
  uint32_t now = millis();
  if (now - lastWifiTryMs < WIFI_RETRY_MS) return;
  lastWifiTryMs = now;
  Serial.println("[wifi] connecting...");
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
}

void ensureMqtt() {
  if (WiFi.status() != WL_CONNECTED || mqtt.connected()) return;
  uint32_t now = millis();
  if (now - lastMqttTryMs < MQTT_RETRY_MS) return;
  lastMqttTryMs = now;
  Serial.println("[mqtt] connecting...");
  bool ok = (strlen(MQTT_USER) > 0)
      ? mqtt.connect(MQTT_CLIENT_ID, MQTT_USER, MQTT_PASSWORD)
      : mqtt.connect(MQTT_CLIENT_ID);
  Serial.println(ok ? "[mqtt] connected" : "[mqtt] failed, will retry");
}

// ------------------------- measurement ------------------------------
void sampleIna219(uint32_t nowMs) {
  float busV    = ina219.getBusVoltage_V() * CAL_VOLTAGE;
  float shuntMv = ina219.getShuntVoltage_mV();
  float current = (ina219.getCurrent_mA() / 1000.0f) * CAL_CURRENT;
  // Load voltage = bus voltage + shunt drop (datasheet convention).
  float loadV   = busV + shuntMv / 1000.0f;
  float power   = loadV * current;   // W, consistent with V and I shown

  telemetry.voltage_v   = loadV;
  telemetry.current_a   = current;
  telemetry.power_w     = power;
  telemetry.overcurrent = current > OVERCURRENT_A;
  if (current > telemetry.peak_a) telemetry.peak_a = current;

  // Trapezoidal energy integration: E += (P + P_prev)/2 * dt
  if (havePrevSample) {
    float dt_s = (nowMs - lastSampleMs) / 1000.0f;
    telemetry.energy_wh += 0.5f * (power + prevPowerW) * dt_s / 3600.0f;
  }
  prevPowerW     = power;
  havePrevSample = true;
  lastSampleMs   = nowMs;
}

void publishTelemetry() {
  char payload[256];
  snprintf(payload, sizeof(payload),
           "{\"voltage_v\":%.3f,\"current_a\":%.3f,\"power_w\":%.2f,"
           "\"energy_wh\":%.3f,\"peak_a\":%.3f,\"overcurrent\":%s,"
           "\"uptime_s\":%lu}",
           telemetry.voltage_v, telemetry.current_a, telemetry.power_w,
           telemetry.energy_wh, telemetry.peak_a,
           telemetry.overcurrent ? "true" : "false",
           (unsigned long)(millis() / 1000));
  if (mqtt.connected()) {
    mqtt.publish(MQTT_TOPIC, payload);
  }
  Serial.println(payload);   // serial log works even without a broker
}

// ------------------------- arduino entry ----------------------------
void setup() {
  Serial.begin(115200);
  Wire.begin();                       // ESP32 default SDA=21, SCL=22
  if (!ina219.begin()) {
    Serial.println("[ina219] NOT FOUND - check wiring/address 0x40");
    // Keep running: WiFi/MQTT still come up so the fault is visible
    // remotely; readings will be 0 until the sensor is fixed.
  } else {
    ina219.setCalibration_32V_2A();   // 32 V bus, 2 A max, 0.1 ohm shunt
    Serial.println("[ina219] OK");
  }
  mqtt.setServer(MQTT_HOST, MQTT_PORT);
  ensureWifi();
}

void loop() {
  ensureWifi();
  ensureMqtt();
  mqtt.loop();

  uint32_t now = millis();
  if (now - lastSampleMs >= SAMPLE_PERIOD_MS || !havePrevSample) {
    sampleIna219(now);
  }
  if (now - lastPublishMs >= PUBLISH_PERIOD_MS) {
    lastPublishMs = now;
    publishTelemetry();
  }
}
