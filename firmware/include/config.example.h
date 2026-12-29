#pragma once
// Copy this file to config.h and fill in your own values.
// config.h is git-ignored so credentials never reach GitHub.

#define WIFI_SSID       "your-wifi-ssid"
#define WIFI_PASSWORD   "your-wifi-password"

#define MQTT_HOST       "192.168.1.10"   // broker IP / hostname
#define MQTT_PORT       1883
#define MQTT_USER       ""               // leave empty if no auth
#define MQTT_PASSWORD   ""
#define MQTT_TOPIC      "energy-monitor/telemetry"
#define MQTT_CLIENT_ID  "esp32-energy-monitor"
