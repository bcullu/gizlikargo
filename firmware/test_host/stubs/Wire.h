// Sahte I2C: tek aygit olarak bir DS3231 saat modulunu benzetir.
#pragma once
#include "Arduino.h"

namespace sim {
extern uint8_t rtcReg[0x13];
extern bool rtcPresent;
}

class TwoWire {
  uint8_t reg = 0;
  bool first = true;
  uint8_t remaining = 0;

 public:
  void begin(int, int) {}
  void beginTransmission(uint8_t) { first = true; }
  size_t write(uint8_t v) {
    if (first) { reg = v; first = false; }
    else if (reg < 0x13) sim::rtcReg[reg++] = v;
    return 1;
  }
  uint8_t endTransmission() { return sim::rtcPresent ? 0 : 2; }
  uint8_t requestFrom(uint8_t, uint8_t len) {
    if (!sim::rtcPresent) return 0;
    remaining = len;
    return len;
  }
  int read() {
    if (remaining == 0 || reg >= 0x13) return -1;
    remaining--;
    return sim::rtcReg[reg++];
  }
};
extern TwoWire Wire;
