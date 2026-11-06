// Bilgisayar testi icin sahte Arduino katmani. Gercek cihazda kullanilmaz.
#pragma once
#include <stdarg.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

#include <sys/time.h>

#include <deque>
#include <set>
#include <string>
#include <vector>

#define HIGH 1
#define LOW 0
#define OUTPUT 1
#define INPUT_PULLUP 2
#define SERIAL_8N1 0

// ---- benzetim durumu (test surucusu yonetir)
namespace sim {
extern uint32_t nowMs;
extern int pinLevel[64];       // digitalRead'in dondurecegi seviye
extern int pinOut[64];         // digitalWrite ile yazilan son seviye
extern int vibrationPulses;
extern int batteryMv;
extern long epochBase;         // benzetilen saat = epochBase + nowMs / 1000
extern bool ntpAvailable;
inline time_t getTime() { return (time_t)(epochBase + nowMs / 1000); }
inline int setTime(const struct timeval* tv) {
  epochBase = (long)tv->tv_sec - (long)(nowMs / 1000);
  return 0;
}
}

inline uint32_t millis() { return sim::nowMs; }
inline void delay(uint32_t ms) { sim::nowMs += ms; }
inline void pinMode(uint8_t, uint8_t) {}
inline int digitalRead(uint8_t pin) { return sim::pinLevel[pin]; }
void digitalWrite(uint8_t pin, uint8_t level);
inline uint32_t analogReadMilliVolts(uint8_t) { return (uint32_t)sim::batteryMv / 2; }
inline bool setCpuFrequencyMhz(uint32_t) { return true; }
void configTzTime(const char* tz, const char* server);
bool getLocalTime(struct tm* info, uint32_t ms = 5000);

class String : public std::string {
 public:
  String() {}
  String(const char* s) : std::string(s ? s : "") {}
  String(const std::string& s) : std::string(s) {}
  int indexOf(char c) const {
    size_t p = find(c);
    return p == npos ? -1 : (int)p;
  }
  int lastIndexOf(char c) const {
    size_t p = rfind(c);
    return p == npos ? -1 : (int)p;
  }
  String substring(unsigned from, unsigned to) const { return String(substr(from, to - from)); }
  String substring(unsigned from) const { return String(substr(from)); }
  long toInt() const { return atol(c_str()); }
  void trim() {
    while (!empty() && (unsigned char)back() <= ' ') pop_back();
    size_t i = 0;
    while (i < size() && (unsigned char)(*this)[i] <= ' ') i++;
    erase(0, i);
  }
};

class HardwareSerial {
 public:
  std::deque<uint8_t> rx;        // cihazin okuyacagi baytlar
  std::vector<uint8_t> tx;       // cihazin yazdigi baytlar
  void (*onWrite)(HardwareSerial&) = nullptr;
  void begin(unsigned long, int = 0, int = -1, int = -1) {}
  int available() { return (int)rx.size(); }
  int read() {
    if (rx.empty()) return -1;
    uint8_t c = rx.front();
    rx.pop_front();
    return c;
  }
  size_t write(uint8_t c) {
    tx.push_back(c);
    return 1;
  }
  size_t write(const uint8_t* buf, size_t len) {
    tx.insert(tx.end(), buf, buf + len);
    if (onWrite) onWrite(*this);
    return len;
  }
  void flush() {}
  void printf(const char* fmt, ...) {
    va_list ap;
    va_start(ap, fmt);
    vprintf(fmt, ap);
    va_end(ap);
  }
};
extern HardwareSerial Serial;
extern HardwareSerial Serial1;

// Cihaz kodu sistem saatini degistirmesin: saat cagrilarini benzetime yonlendir.
#define settimeofday(tv, tz) sim::setTime(tv)
#define time(p) sim::getTime()
