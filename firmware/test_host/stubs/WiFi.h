// Sahte Wi-Fi: sim::wifiAvailable true ise aninda baglanir.
#pragma once
#include "Arduino.h"

#define WIFI_OFF 0
#define WIFI_STA 1
#define WL_CONNECTED 3
#define WL_DISCONNECTED 6

namespace sim {
extern bool wifiAvailable;
}

class WiFiClient {};

class WiFiClass {
  bool started = false;

 public:
  void mode(int) {}
  void begin(const char*, const char*) { started = true; }
  int status() { return (started && sim::wifiAvailable) ? WL_CONNECTED : WL_DISCONNECTED; }
  void disconnect(bool = false) { started = false; }
};
extern WiFiClass WiFi;
