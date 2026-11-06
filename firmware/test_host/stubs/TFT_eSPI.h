// Sahte ekran: cizilen yazilari kaydeder, test bunlara bakar.
#pragma once
#include "Arduino.h"

#define TFT_BLACK 0x0000
#define TFT_NAVY 0x000F
#define TFT_DARKGREEN 0x03E0
#define TFT_CYAN 0x07FF
#define TFT_RED 0xF800
#define TFT_YELLOW 0xFFE0
#define TFT_WHITE 0xFFFF
#define TFT_GREEN 0x07E0
#define TL_DATUM 0
#define TC_DATUM 1
#define TR_DATUM 2

namespace sim {
extern std::vector<std::string> screenLines;   // son govde cizimindeki yazilar
extern std::string statusBar;
}

class TFT_eSPI {
  uint8_t textSize = 1;
  bool inBar = false;

 public:
  void init() {}
  void setRotation(uint8_t) {}
  void fillScreen(uint16_t) { sim::screenLines.clear(); }
  void fillRect(int x, int y, int w, int h, uint16_t) {
    (void)x; (void)w; (void)h;
    if (y == 0) { inBar = true; sim::statusBar.clear(); }
    else { inBar = false; sim::screenLines.clear(); }
  }
  void setTextColor(uint16_t, uint16_t) {}
  void setTextDatum(uint8_t) {}
  void setTextSize(uint8_t s) { textSize = s; }
  int16_t textWidth(const char* s, uint8_t font) {
    return (int16_t)(strlen(s) * (font == 4 ? 14 : 8) * textSize);
  }
  int16_t drawString(const char* s, int32_t x, int32_t y, uint8_t font) {
    (void)x; (void)font;
    if (y < 22 && inBar) sim::statusBar += std::string(s) + "  ";
    else sim::screenLines.push_back(s);
    return 0;
  }
};
