// Kurye QR okuyucu PoC
// Donanim: LilyGO T-Display-S3 + GM67 QR okuyucu + DS3231 saat + tetik butonu + titresim motoru
//
// Akis: tetik -> GM67 okur -> metin UART ile gelir -> AES-256-GCM ile cozulur ->
//       ekranda gosterilir -> dahili flash'a yazilir -> Wi-Fi bulununca sunucuya gonderilir.
// Telefon ve internet gerekmez; Wi-Fi yalnizca kayitlari bosaltmak ve saati ayarlamak icindir.

#ifndef GM67_TEST   // gm67test ortaminda bu dosya derlenmez

#include <Arduino.h>
#include <HTTPClient.h>
#include <LittleFS.h>
#include <TFT_eSPI.h>
#include <WiFi.h>
#include <Wire.h>

#include <set>
#include <string>
#include <sys/time.h>
#include <time.h>

#include "config.h"
#include "payload.h"
#include "secrets.h"

#if DEBUG_LOG
#define LOGF(...) Serial.printf(__VA_ARGS__)
#else
#define LOGF(...) do { } while (0)
#endif

// Olcum kaydi (yalnizca "olcum" ortaminda acik). Her tetik denemesi icin seri porta tek satir:
//   OLCUM;sonuc;kod_bayt;tetik_kod_ms;tetik_ekran_ms;cozme_us
// sonuc: GECERLI | GECERSIZ | OKUNAMADI | IPTAL.  -1 = olculemedi. tools/olcum_cihaz.py okur.
#ifndef OLCUM_LOG
#define OLCUM_LOG 0
#endif
// Teshis surumu (env:olcum_tani): her ham cerceveyi HAM; satiri olarak da yazar. Olcumde KULLANILMAZ.
#ifndef HAM_LOG
#define HAM_LOG 0
#endif
#if OLCUM_LOG
static uint32_t olcTetikUs = 0;     // tetige basildigi an
static uint32_t olcIlkBaytUs = 0;   // kodu tasiyan cercevenin ilk baytinin geldigi an
// kodVar = false: okuma olmadi (OKUNAMADI/IPTAL); son cerceve yalnizca komut onayi olabilir.
static void olcumYaz(const char* sonuc, size_t bayt, int32_t cozmeUs, bool kodVar) {
  uint32_t simdi = micros();
  float ilk = (kodVar && olcTetikUs && olcIlkBaytUs) ? (olcIlkBaytUs - olcTetikUs) / 1000.0f : -1.0f;
  float ekran = olcTetikUs ? (simdi - olcTetikUs) / 1000.0f : -1.0f;
  Serial.printf("OLCUM;%s;%u;%.1f;%.1f;%ld\n", sonuc, (unsigned)bayt, ilk, ekran, (long)cozmeUs);
  olcTetikUs = 0;
  olcIlkBaytUs = 0;
}
#define OLCUM_YAZ(sonuc, bayt, cozmeUs) olcumYaz(sonuc, bayt, cozmeUs, (bayt) > 0)
#else
#define OLCUM_YAZ(sonuc, bayt, cozmeUs) do { } while (0)
#endif

#define ScannerPort Serial1
#define SCREEN_W 320
#define SCREEN_H 170
#define BAR_H    22

// ---------------------------------------------------------------- durum
enum Screen { SCR_IDLE, SCR_SCANNING, SCR_RESULT };

static TFT_eSPI tft = TFT_eSPI();
static Screen screen = SCR_IDLE;
static uint32_t screenAt = 0;        // mevcut ekranin cizildigi an
static uint32_t lastActivity = 0;    // son tus ya da okuma
static uint32_t lastBarAt = 0;
static bool backlightOn = true;

static bool scanning = false;
static uint32_t scanStartedAt = 0;
static bool scannerReady = false;    // GM67 acilista komuta yanit verdi mi

static bool fsReady = false;
static bool timeValid = false;       // saat guvenilir mi (DS3231 ya da NTP)
static std::set<std::string> seenIds;
static size_t syncPos = 0;           // FILE_LOG icinde sunucuya gonderilmis son bayt
static uint32_t pending = 0;         // gonderilmeyi bekleyen kayit sayisi
static uint32_t sessionOk = 0;       // cihaz acildigindan beri gecerli okuma
static uint32_t lastSyncTry = 0;

struct Button {
  uint8_t pin;
  bool stable;
  bool lastRead;
  uint32_t changedAt;
};
static Button btnTrigger = {PIN_TRIGGER, false, false, 0};
static Button btnUser = {PIN_BTN_USER, false, false, 0};

// +1: basildi, -1: birakildi, 0: degisiklik yok
static int buttonUpdate(Button& b) {
  bool r = digitalRead(b.pin) == LOW;
  uint32_t now = millis();
  if (r != b.lastRead) {
    b.lastRead = r;
    b.changedAt = now;
  }
  if (r != b.stable && now - b.changedAt >= 25) {
    b.stable = r;
    return r ? 1 : -1;
  }
  return 0;
}

// ---------------------------------------------------------------- yardimcilar
static void vibrate(int pulses, int ms) {
  for (int i = 0; i < pulses; i++) {
    digitalWrite(PIN_VIBRATION, HIGH);
    delay(ms);
    digitalWrite(PIN_VIBRATION, LOW);
    if (i + 1 < pulses) delay(90);
  }
}

static void setBacklight(bool on) {
  digitalWrite(PIN_BACKLIGHT, on ? HIGH : LOW);
  backlightOn = on;
}

static void touchActivity() {
  lastActivity = millis();
  if (!backlightOn) setBacklight(true);
}

// Ekrandaki hazir yazi tipleri yalnizca ASCII icerir; Turkce harfleri sadelestirir.
static void plainAscii(const char* in, char* out, size_t cap) {
  size_t n = 0;
  const unsigned char* p = (const unsigned char*)in;
  while (*p && n + 1 < cap) {
    unsigned char c = *p;
    if (c < 0x80) {
      out[n++] = (char)c;
      p++;
      continue;
    }
    char r = '?';
    unsigned char d = p[1];
    if (c == 0xC3) {
      if (d == 0x87) r = 'C'; else if (d == 0xA7) r = 'c';
      else if (d == 0x96) r = 'O'; else if (d == 0xB6) r = 'o';
      else if (d == 0x9C) r = 'U'; else if (d == 0xBC) r = 'u';
    } else if (c == 0xC4) {
      if (d == 0x9E) r = 'G'; else if (d == 0x9F) r = 'g';
      else if (d == 0xB0) r = 'I'; else if (d == 0xB1) r = 'i';
    } else if (c == 0xC5) {
      if (d == 0x9E) r = 'S'; else if (d == 0x9F) r = 's';
    }
    out[n++] = r;
    p++;
    while ((*p & 0xC0) == 0x80) p++;   // devam baytlarini atla
  }
  out[n] = 0;
}

static int batteryMillivolts() {
  return (int)analogReadMilliVolts(PIN_BAT_ADC) * 2;
}

static int batteryPercent(int mv) {
  int pct = (mv - BAT_EMPTY_MV) * 100 / (BAT_FULL_MV - BAT_EMPTY_MV);
  if (pct < 0) pct = 0;
  if (pct > 100) pct = 100;
  return pct;
}

// ---------------------------------------------------------------- DS3231 (UTC tutar)
#define DS3231_ADDR 0x68

static uint8_t bcdToBin(uint8_t v) { return (uint8_t)((v >> 4) * 10 + (v & 0x0F)); }
static uint8_t binToBcd(uint8_t v) { return (uint8_t)(((v / 10) << 4) | (v % 10)); }

static uint32_t daysFromCivil(int y, unsigned m, unsigned d) {
  if (m <= 2) y -= 1;
  const int era = y / 400;
  const unsigned yoe = (unsigned)(y - era * 400);
  const unsigned mp = (m > 2) ? m - 3 : m + 9;
  const unsigned doy = (153 * mp + 2) / 5 + d - 1;
  const unsigned doe = yoe * 365 + yoe / 4 - yoe / 100 + doy;
  return (uint32_t)(era * 146097 + (int)doe - 719468);
}

static bool rtcReadReg(uint8_t reg, uint8_t* buf, uint8_t len) {
  Wire.beginTransmission(DS3231_ADDR);
  Wire.write(reg);
  if (Wire.endTransmission() != 0) return false;
  if (Wire.requestFrom((uint8_t)DS3231_ADDR, len) != len) return false;
  for (uint8_t i = 0; i < len; i++) buf[i] = (uint8_t)Wire.read();
  return true;
}

// Saat okunamiyorsa ya da modulun pili bitmisse false doner.
static bool rtcRead(time_t* out) {
  uint8_t status = 0;
  if (!rtcReadReg(0x0F, &status, 1)) return false;
  if (status & 0x80) return false;   // osilator durmus: saat guvenilmez
  uint8_t r[7];
  if (!rtcReadReg(0x00, r, 7)) return false;
  int ss = bcdToBin(r[0] & 0x7F);
  int mm = bcdToBin(r[1] & 0x7F);
  int hh = bcdToBin(r[2] & 0x3F);
  int dd = bcdToBin(r[4] & 0x3F);
  int mo = bcdToBin(r[5] & 0x1F);
  int yy = 2000 + bcdToBin(r[6]);
  if (mo < 1 || mo > 12 || dd < 1 || dd > 31) return false;
  *out = (time_t)daysFromCivil(yy, (unsigned)mo, (unsigned)dd) * 86400 + hh * 3600 + mm * 60 + ss;
  return true;
}

static void rtcWrite(time_t t) {
  struct tm tmv;
  gmtime_r(&t, &tmv);
  Wire.beginTransmission(DS3231_ADDR);
  Wire.write((uint8_t)0x00);
  Wire.write(binToBcd((uint8_t)tmv.tm_sec));
  Wire.write(binToBcd((uint8_t)tmv.tm_min));
  Wire.write(binToBcd((uint8_t)tmv.tm_hour));
  Wire.write((uint8_t)(tmv.tm_wday + 1));
  Wire.write(binToBcd((uint8_t)tmv.tm_mday));
  Wire.write(binToBcd((uint8_t)(tmv.tm_mon + 1)));
  Wire.write(binToBcd((uint8_t)(tmv.tm_year % 100)));
  Wire.endTransmission();
  // "osilator durdu" bayragini temizle
  uint8_t status = 0;
  if (rtcReadReg(0x0F, &status, 1)) {
    Wire.beginTransmission(DS3231_ADDR);
    Wire.write((uint8_t)0x0F);
    Wire.write((uint8_t)(status & 0x7F));
    Wire.endTransmission();
  }
}

static void loadTimeFromRtc() {
  time_t t = 0;
  if (rtcRead(&t) && t > 1767225600) {   // 2026-01-01'den sonrasi makul
    struct timeval tv;
    tv.tv_sec = t;
    tv.tv_usec = 0;
    settimeofday(&tv, nullptr);
    timeValid = true;
  }
  LOGF("RTC: %s\n", timeValid ? "tamam" : "saat yok");
}

// ---------------------------------------------------------------- ekran
static void drawFit(const char* text, int x, int y, uint8_t font, int maxWidth) {
  char buf[72];
  plainAscii(text, buf, sizeof(buf));
  size_t len = strlen(buf);
  while (len > 0 && tft.textWidth(buf, font) > maxWidth) buf[--len] = 0;
  tft.drawString(buf, x, y, font);
}

// Metni kelime sinirlarindan satirlara boler; en fazla maxLines satir yazar.
// Sigmayan metin kalirsa son satirin sonuna ".." koyar.
static void drawWrap(const char* text, int x, int y, uint8_t font, int maxWidth, int lineH,
                     int maxLines) {
  char buf[128];
  plainAscii(text, buf, sizeof(buf));
  const char* p = buf;
  for (int row = 0; row < maxLines && *p; row++) {
    while (*p == ' ') p++;
    if (!*p) break;
    char line[132];
    size_t n = 0, breakN = 0;
    const char* q = p;
    const char* breakAt = nullptr;
    while (*q) {
      line[n] = *q;
      line[n + 1] = 0;
      if (tft.textWidth(line, font) > maxWidth) break;
      if (*q == ' ') { breakAt = q; breakN = n; }
      n++;
      q++;
    }
    if (*q && breakAt) { n = breakN; q = breakAt; }   // son bosluktan bol
    if (n == 0) { n = 1; q = p + 1; }                  // tek harf bile sigmiyorsa ilerle
    line[n] = 0;
    if (row == maxLines - 1 && *q) {                   // yer kalmadi: kisalt
      while (n > 0 && (tft.textWidth(line, font) + tft.textWidth("..", font)) > maxWidth) line[--n] = 0;
      strcat(line, "..");
    }
    tft.drawString(line, x, y + row * lineH, font);
    p = q;
  }
}

static void drawStatusBar() {
  char buf[32];
  tft.fillRect(0, 0, SCREEN_W, BAR_H, TFT_NAVY);
  tft.setTextColor(TFT_WHITE, TFT_NAVY);
  tft.setTextSize(1);

  tft.setTextDatum(TL_DATUM);
  if (timeValid) {
    time_t t = time(nullptr);
    struct tm tmv;
    localtime_r(&t, &tmv);
    snprintf(buf, sizeof(buf), "%02d:%02d", tmv.tm_hour, tmv.tm_min);
  } else {
    snprintf(buf, sizeof(buf), "--:--");
  }
  tft.drawString(buf, 6, 3, 2);

  tft.setTextDatum(TC_DATUM);
  snprintf(buf, sizeof(buf), "Bekleyen: %lu", (unsigned long)pending);
  tft.drawString(buf, SCREEN_W / 2, 3, 2);

  tft.setTextDatum(TR_DATUM);
  int mv = batteryMillivolts();
  if (mv > 4300) snprintf(buf, sizeof(buf), "USB");
  else snprintf(buf, sizeof(buf), "Pil %%%d", batteryPercent(mv));
  tft.drawString(buf, SCREEN_W - 6, 3, 2);

  tft.setTextDatum(TL_DATUM);
  lastBarAt = millis();
}

static void drawBody(uint16_t bg, uint16_t fg, const char* title, const char* l1, const char* l2,
                     const char* l3) {
  tft.fillRect(0, BAR_H, SCREEN_W, SCREEN_H - BAR_H, bg);
  tft.setTextColor(fg, bg);
  tft.setTextDatum(TL_DATUM);
  tft.setTextSize(2);
  drawFit(title, 8, 28, 4, SCREEN_W - 16);   // 52 piksel yuksekliginde baslik
  tft.setTextSize(1);
  if (l1) drawFit(l1, 8, 86, 4, SCREEN_W - 16);
  if (l2) drawFit(l2, 8, 114, 4, SCREEN_W - 16);
  if (l3) drawFit(l3, 8, 144, 2, SCREEN_W - 16);
}

static void showIdle() {
  char line[48];
  snprintf(line, sizeof(line), "Bu oturum: %lu okuma", (unsigned long)sessionOk);
  const char* warn = nullptr;
  if (!fsReady) warn = "UYARI: hafiza acilamadi, kayit tutulmuyor";
  else if (SCANNER_HOST_MODE && !scannerReady) warn = "UYARI: okuyucu yanit vermedi (kablo?)";
  else if (!timeValid) warn = "UYARI: saat ayarli degil, senkronize edin";
  drawStatusBar();
  drawBody(TFT_BLACK, TFT_WHITE, "Hazir", "Tetige basip QR'a tutun", line, warn);
  screen = SCR_IDLE;
  screenAt = millis();
}

static void showScanning() {
  drawBody(TFT_BLACK, TFT_CYAN, "Okunuyor", "QR kodu isiga tutun", nullptr, nullptr);
  screen = SCR_SCANNING;
  screenAt = millis();
}

static void showResult(uint16_t bg, uint16_t fg, const char* title, const char* l1, const char* l2,
                       const char* l3) {
  drawStatusBar();
  drawBody(bg, fg, title, l1, l2, l3);
  screen = SCR_RESULT;
  screenAt = millis();
}

// Gecerli kargo: ustte ince yesil serit (kargo no), altinda alici adi, adres, telefon.
static void showParcel(const KqParcel& p, bool saved) {
  drawStatusBar();
  tft.fillRect(0, BAR_H, SCREEN_W, SCREEN_H - BAR_H, TFT_BLACK);
  tft.fillRect(0, BAR_H, SCREEN_W, 20, TFT_DARKGREEN);
  tft.setTextDatum(TL_DATUM);
  tft.setTextSize(1);

  // Ust serit: kargo no + gonderici (sigmazsa sagdan kirpilir)
  char band[128];
  if (!saved)
    snprintf(band, sizeof(band), "Kargo %s - KAYIT YAZILAMADI", p.id);
  else if (p.sender[0])
    snprintf(band, sizeof(band), "%s | Gonderen: %s", p.id, p.sender);
  else
    snprintf(band, sizeof(band), "Kargo %s", p.id);
  tft.setTextColor(TFT_WHITE, TFT_DARKGREEN);
  drawFit(band, 8, BAR_H + 2, 2, SCREEN_W - 16);

  tft.setTextColor(TFT_WHITE, TFT_BLACK);
  drawFit(p.name[0] ? p.name : "(ad yok)", 8, 48, 4, SCREEN_W - 16);
  drawWrap(p.address, 8, 78, 2, SCREEN_W - 16, 18, 3);
  tft.setTextColor(TFT_YELLOW, TFT_BLACK);
  if (p.phone[0]) drawFit(p.phone, 8, 136, 4, SCREEN_W - 16);

  screen = SCR_RESULT;
  screenAt = millis();
}

// ---------------------------------------------------------------- kayit dosyasi
static void saveSyncPos() {
  File f = LittleFS.open(FILE_SYNC_POS, FILE_WRITE);
  if (!f) return;
  f.printf("%lu\n", (unsigned long)syncPos);
  f.close();
}

// Acilista: daha once okunan kargolari bellege al, bekleyen kayitlari say.
static void loadLog() {
  seenIds.clear();
  pending = 0;
  syncPos = 0;
  if (!fsReady) return;

  if (LittleFS.exists(FILE_SYNC_POS)) {
    File s = LittleFS.open(FILE_SYNC_POS, FILE_READ);
    if (s) {
      syncPos = (size_t)s.readStringUntil('\n').toInt();
      s.close();
    }
  }
  if (!LittleFS.exists(FILE_LOG)) {
    syncPos = 0;
    return;
  }
  File f = LittleFS.open(FILE_LOG, FILE_READ);
  if (!f) return;
  if (syncPos > f.size()) syncPos = f.size();
  while (f.available()) {
    size_t lineStart = f.position();
    String line = f.readStringUntil('\n');
    int c1 = line.indexOf(',');
    int c2 = line.lastIndexOf(',');
    if (c1 < 0 || c2 <= c1) continue;
    String id = line.substring(c1 + 1, c2);
    seenIds.insert(std::string(id.c_str()));
    if (lineStart >= syncPos) pending++;
  }
  f.close();
  LOGF("Kayit: %u kargo, %lu bekleyen\n", (unsigned)seenIds.size(), (unsigned long)pending);
}

// durum: 1 = ilk okuma, 2 = tekrar okuma
static bool appendLog(time_t ts, const char* id, int status) {
  if (!fsReady) return false;
  File f = LittleFS.open(FILE_LOG, FILE_APPEND);
  if (!f) return false;
  f.printf("%lu,%s,%d\n", (unsigned long)ts, id, status);
  f.close();
  pending++;
  return true;
}

// ---------------------------------------------------------------- GM67 okuyucu
// Komutlar GM67 kilavuzu Ek 6'dan (Zebra SSI bicimi; son iki bayt saglama toplami).
static const uint8_t CMD_START_DECODE[] = {0x04, 0xE4, 0x04, 0x00, 0xFF, 0x14};
static const uint8_t CMD_STOP_DECODE[] = {0x04, 0xE5, 0x04, 0x00, 0xFF, 0x13};
static const uint8_t CMD_HOST_MODE[] = {0x07, 0xC6, 0x04, 0x08, 0x00, 0x8A, 0x08, 0xFE, 0x95};
// Okuyucunun kisa yanitlari: ACK = 04 D0 kaynak 00 ck ck, NAK = 05 D1 kaynak 00 neden ck ck.
// GM67 kaynak baytini 0x00 (okuyucu) gonderiyor: 04 D0 00 00 FF 2C. Eski kod yalnizca 0x04'lu bicimi
// (04 D0 04 00 FF 28) ariyordu; gercek yanit ayiklanmadi, "," (0x2C) kodun basina/sonuna yapisti ve
// her okuma once GECERSIZ verdi. Simdi kaynak bayti ne olursa olsun saglama toplami tutan yanit ayiklanir.
static bool ssiCksumOk(const uint8_t* p, size_t n) {   // n = paketin uzunluk bayti (saglama haric)
  uint16_t s = 0;
  for (size_t i = 0; i < n; i++) s += p[i];
  uint16_t ck = (uint16_t)(0x10000u - s);
  return p[n] == (uint8_t)(ck >> 8) && p[n + 1] == (uint8_t)(ck & 0xFF);
}

// buf[i]'de bir ACK/NAK paketi basliyorsa boyunu, yoksa 0 dondurur.
static size_t ssiReplyAt(const uint8_t* buf, size_t len, size_t i) {
  if (i + 6 <= len && buf[i] == 0x04 && buf[i + 1] == 0xD0 && ssiCksumOk(buf + i, 4)) return 6;
  if (i + 7 <= len && buf[i] == 0x05 && buf[i + 1] == 0xD1 && ssiCksumOk(buf + i, 5)) return 7;
  return 0;
}

static uint8_t rxBuf[512];
static size_t rxLen = 0;
static uint32_t rxLastAt = 0;
static char lastText[512];
static uint32_t lastTextAt = 0;

static void scannerCommand(const uint8_t* cmd, size_t len) {
  ScannerPort.write((uint8_t)0x00);   // uyandirma bayti, ardindan 50 ms bekleme gerekir
  ScannerPort.flush();
  delay(50);
  ScannerPort.write(cmd, len);
  ScannerPort.flush();
}

static size_t removeSsiReplies(uint8_t* buf, size_t len) {
  size_t i = 0;
  while (i < len) {
    size_t n = ssiReplyAt(buf, len, i);
    if (n) {
      memmove(buf + i, buf + i + n, len - i - n);
      len -= n;
    } else {
      i++;
    }
  }
  return len;
}

// Tamponda komut yanitlari disinda bayt var mi (okuyucu kodu gondermeye basladi mi)?
static bool codeArriving() {
  static uint8_t tmp[sizeof(rxBuf)];
  if (rxLen == 0) return false;
  memcpy(tmp, rxBuf, rxLen);
  return removeSsiReplies(tmp, rxLen) > 0;
}

// Modulun komut yanitlarini ve bastaki/sondaki yazdirilamayan baytlari ayiklar.
static size_t cleanFrame(uint8_t* buf, size_t len) {
  len = removeSsiReplies(buf, len);
  size_t start = 0;
  while (start < len && (buf[start] <= 0x20 || buf[start] >= 0x7F)) start++;
  while (len > start && (buf[len - 1] <= 0x20 || buf[len - 1] >= 0x7F)) len--;
  if (start > 0) memmove(buf, buf + start, len - start);
  return len - start;
}

// Acilista modulu "komutla okut" moduna alir ve yanit verip vermedigine bakar.
static void scannerSetup() {
  ScannerPort.begin(SCANNER_BAUD, SERIAL_8N1, PIN_SCANNER_RX, PIN_SCANNER_TX);
#if SCANNER_HOST_MODE
  for (int attempt = 0; attempt < 3 && !scannerReady; attempt++) {
    delay(700);   // modulun acilmasini bekle
    while (ScannerPort.available()) ScannerPort.read();
    scannerCommand(CMD_HOST_MODE, sizeof(CMD_HOST_MODE));
    uint8_t rsp[16];
    size_t n = 0;
    uint32_t t0 = millis();
    while (millis() - t0 < 400 && n < sizeof(rsp)) {
      if (ScannerPort.available()) rsp[n++] = (uint8_t)ScannerPort.read();
      else delay(2);
    }
    for (size_t i = 0; i + 6 <= n; i++) {
      if (rsp[i] == 0x04 && rsp[i + 1] == 0xD0 && ssiCksumOk(rsp + i, 4)) scannerReady = true;
    }
  }
  LOGF("GM67: %s\n", scannerReady ? "hazir" : "yanit yok");
#else
  scannerReady = true;
#endif
}

static void startScan() {
#if SCANNER_HOST_MODE
  rxLen = 0;
  scannerCommand(CMD_START_DECODE, sizeof(CMD_START_DECODE));
#endif
  scanning = true;
  scanStartedAt = millis();
#if OLCUM_LOG
  olcTetikUs = micros();
  olcIlkBaytUs = 0;
#endif
  showScanning();
}

static void stopScan() {
#if SCANNER_HOST_MODE
  scannerCommand(CMD_STOP_DECODE, sizeof(CMD_STOP_DECODE));
#endif
  scanning = false;
}

// ---------------------------------------------------------------- okunan kodun islenmesi
static void handleCode(const char* text, size_t len) {
  touchActivity();
  scanning = false;   // modul basarili okumadan sonra kendiliginden durur

#if !SCANNER_HOST_MODE
  // Surekli modda modul ayni kodu tekrar tekrar gonderir; kisa surede geleni yok say.
  if (strcmp(text, lastText) == 0 && millis() - lastTextAt < REPEAT_IGNORE_MS) {
    lastTextAt = millis();
    return;
  }
#endif
  strncpy(lastText, text, sizeof(lastText) - 1);
  lastText[sizeof(lastText) - 1] = 0;
  lastTextAt = millis();

  KqParcel parcel;
#if OLCUM_LOG
  uint32_t cozmeBas = micros();
#endif
  KqResult res = kqDecode(text, len, KQ_KEY, KQ_KEY_ID, &parcel);
#if OLCUM_LOG
  int32_t cozmeUs = (int32_t)(micros() - cozmeBas);
#endif
  LOGF("Kod (%u bayt): %s\n", (unsigned)len, kqResultText(res));

  if (res != KQ_OK) {
    showResult(TFT_RED, TFT_WHITE, "GECERSIZ", kqResultText(res), "Bu kod teslim edilemez", nullptr);
    OLCUM_YAZ("GECERSIZ", len, cozmeUs);
    vibrate(1, 400);
    return;
  }

  // Ayni kargo istendigi kadar okutulabilir; ekranda fark yoktur.
  // Tekrar okumalar yalnizca kayitta durum 2 olarak isaretlenir (olcum icin).
  bool duplicate = seenIds.count(std::string(parcel.id)) > 0;
  time_t ts = timeValid ? time(nullptr) : 0;
  bool saved = appendLog(ts, parcel.id, duplicate ? 2 : 1);
  if (!duplicate) {
    seenIds.insert(std::string(parcel.id));
    sessionOk++;
  }
  showParcel(parcel, saved);
  OLCUM_YAZ("GECERLI", len, cozmeUs);
  vibrate(1, 80);
}

static void scannerPoll() {
  while (ScannerPort.available()) {
    int c = ScannerPort.read();
    if (c < 0) break;
#if OLCUM_LOG
    if (rxLen == 0) olcIlkBaytUs = micros();   // her yeni cercevede; komut onayi ayri cerceve olarak gelir
#endif
    if (rxLen < sizeof(rxBuf) - 1) rxBuf[rxLen++] = (uint8_t)c;
    rxLastAt = millis();
  }
  if (rxLen > 0 && millis() - rxLastAt >= FRAME_IDLE_MS) {
#if HAM_LOG
    // Teshis: okuyucudan gelen ham cerceve. HAM;bayt;tetikten_ms;base64_disi_bayt;ilk24_hex;son24_hex
    {
      size_t disi = 0;
      for (size_t i = 0; i < rxLen; i++) {
        uint8_t c = rxBuf[i];
        bool b64 = (c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z') || (c >= '0' && c <= '9') || c == '-' || c == '_';
        if (!b64) disi++;
      }
      long tms = olcTetikUs ? (long)((micros() - olcTetikUs) / 1000) : -1L;
      Serial.printf("HAM;%u;%ld;%u;", (unsigned)rxLen, tms, (unsigned)disi);
      size_t bas = rxLen < 24 ? rxLen : 24;
      for (size_t i = 0; i < bas; i++) Serial.printf("%02X", rxBuf[i]);
      Serial.printf(";");
      for (size_t i = (rxLen > 24 ? rxLen - 24 : 0); i < rxLen; i++) Serial.printf("%02X", rxBuf[i]);
      Serial.printf("\n");
    }
#endif
    size_t n = cleanFrame(rxBuf, rxLen);
    rxLen = 0;
    if (n > 0) {
      rxBuf[n] = 0;
      handleCode((const char*)rxBuf, n);
    }
  }
}

// ---------------------------------------------------------------- senkronizasyon
// Wi-Fi'ye baglanir, saati ayarlar, bekleyen kayitlari sunucuya gonderir, Wi-Fi'yi kapatir.
// interactive = true ise ekranda ilerleme gosterir. Tetige basilirsa beklemeyi birakir.
static void syncNow(bool interactive) {
  lastSyncTry = millis();
  if (strlen(WIFI_SSID) == 0) return;
  if (interactive) showResult(TFT_BLACK, TFT_WHITE, "Esitleme", "Wi-Fi araniyor...", nullptr, nullptr);

  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASS);
  uint32_t t0 = millis();
  bool aborted = false;
  while (WiFi.status() != WL_CONNECTED && millis() - t0 < WIFI_TIMEOUT_MS) {
    if (digitalRead(PIN_TRIGGER) == LOW) {
      aborted = true;
      break;
    }
    delay(50);
  }

  uint32_t sent = 0;
  bool connected = !aborted && WiFi.status() == WL_CONNECTED;
  bool uploadOk = true;

  if (connected) {
    // Saat: NTP'den al, DS3231'e yaz.
    configTzTime(TZ_INFO, NTP_SERVER);
    struct tm tmv;
    if (getLocalTime(&tmv, 4000)) {
      rtcWrite(time(nullptr));
      timeValid = true;
    }

    // Kayitlar: son gonderilen konumdan itibaren parca parca gonder.
    if (fsReady && pending > 0 && LittleFS.exists(FILE_LOG)) {
      File f = LittleFS.open(FILE_LOG, FILE_READ);
      if (f) {
        f.seek(syncPos);
        while (f.available() && uploadOk) {
          String body = "{\"device\":\"" DEVICE_ID "\",\"scans\":[";
          int count = 0;
          while (f.available() && count < SYNC_BATCH) {
            String line = f.readStringUntil('\n');
            line.trim();
            int c1 = line.indexOf(',');
            int c2 = line.lastIndexOf(',');
            if (c1 < 0 || c2 <= c1) continue;
            if (count > 0) body += ",";
            body += "{\"ts\":";
            body += line.substring(0, c1);
            body += ",\"id\":\"";
            body += line.substring(c1 + 1, c2);
            body += "\",\"status\":";
            body += line.substring(c2 + 1);
            body += "}";
            count++;
          }
          size_t nextPos = f.position();
          body += "]}";
          if (count > 0) {
            WiFiClient client;
            HTTPClient http;
            http.setTimeout(8000);
            int code = -1;
            if (http.begin(client, SERVER_URL)) {
              http.addHeader("Content-Type", "application/json");
              http.addHeader("X-Device-Token", DEVICE_TOKEN);
              code = http.POST(body);
              http.end();
            }
            LOGF("POST %d kayit -> %d\n", count, code);
            if (code != 200) {
              uploadOk = false;
              break;
            }
            sent += (uint32_t)count;
          }
          syncPos = nextPos;
          saveSyncPos();
        }
        f.close();
      }
      pending = (sent >= pending) ? 0 : pending - sent;
    }
  }

  WiFi.disconnect(true);
  WiFi.mode(WIFI_OFF);

  if (interactive) {
    char line[48];
    if (!connected) {
      showResult(TFT_BLACK, TFT_YELLOW, "Wi-Fi yok", "Kayitlar cihazda duruyor", nullptr, nullptr);
    } else if (!uploadOk) {
      showResult(TFT_BLACK, TFT_YELLOW, "Sunucu yok", "Kayitlar cihazda duruyor", SERVER_URL, nullptr);
    } else {
      snprintf(line, sizeof(line), "Gonderilen: %lu kayit", (unsigned long)sent);
      showResult(TFT_BLACK, TFT_GREEN, "Tamam", line, timeValid ? "Saat guncel" : nullptr, nullptr);
    }
  } else if (backlightOn && screen == SCR_IDLE) {
    drawStatusBar();
  }
}

// ---------------------------------------------------------------- kurulum ve dongu
void setup() {
  pinMode(PIN_POWER_ON, OUTPUT);
  digitalWrite(PIN_POWER_ON, HIGH);
#if DEBUG_LOG || OLCUM_LOG
  Serial.begin(115200);
#endif
  setCpuFrequencyMhz(80);   // pil icin; Wi-Fi 80 MHz'de calisir

  pinMode(PIN_TRIGGER, INPUT_PULLUP);
  pinMode(PIN_BTN_USER, INPUT_PULLUP);
  pinMode(PIN_VIBRATION, OUTPUT);
  digitalWrite(PIN_VIBRATION, LOW);

  tft.init();
  tft.setRotation(1);   // yatay: 320 x 170
  tft.fillScreen(TFT_BLACK);
  pinMode(PIN_BACKLIGHT, OUTPUT);
  setBacklight(true);
  tft.setTextColor(TFT_WHITE, TFT_BLACK);
  tft.drawString("Baslatiliyor...", 8, 70, 4);

  setenv("TZ", TZ_INFO, 1);
  tzset();
  WiFi.mode(WIFI_OFF);

  Wire.begin(PIN_I2C_SDA, PIN_I2C_SCL);
  loadTimeFromRtc();

  fsReady = LittleFS.begin(true);   // ilk acilista dosya sistemini bicimlendirir
  loadLog();

  scannerSetup();

  lastActivity = millis();
  lastSyncTry = millis();
  showIdle();
  vibrate(1, 60);
}

void loop() {
  // Her karsilastirmada millis() yeniden okunur: adimlar zaman damgalarini guncelliyor,
  // dongu basinda alinmis tek bir "simdi" degeri isaretsiz cikarmada tasar.
  int trig = buttonUpdate(btnTrigger);
  if (trig > 0) {
    touchActivity();
    startScan();
  } else if (trig < 0 && scanning) {
    // Okuyucu kodu cozup gondermeye basladiysa (isik sonmus, veri 9600 baud'da ~0,2 sn akiyor)
    // tetigi birakmak denemeyi iptal etmez; sonuc gelince normal islenir.
    if (!codeArriving()) {
      stopScan();
      OLCUM_YAZ("IPTAL", 0, -1);
      showIdle();
    }
  }

  if (buttonUpdate(btnUser) > 0) {
    touchActivity();
    if (!scanning) syncNow(true);
  }

  scannerPoll();

  if (scanning && millis() - scanStartedAt > SCAN_TIMEOUT_MS) {
    stopScan();
    showResult(TFT_BLACK, TFT_YELLOW, "Okunamadi", "Yaklastirip tekrar deneyin", nullptr, nullptr);
    OLCUM_YAZ("OKUNAMADI", 0, -1);
    vibrate(2, 150);
  }

  if (screen == SCR_RESULT && millis() - screenAt > RESULT_HOLD_MS) showIdle();

  if (backlightOn && millis() - lastActivity > SCREEN_OFF_MS) setBacklight(false);

  if (backlightOn && screen == SCR_IDLE && millis() - lastBarAt > 15000) drawStatusBar();

#if !OLCUM_LOG
  // Olcum surumunde otomatik esitleme kapali: Wi-Fi aramasi (WIFI_TIMEOUT_MS boyunca dongu bloklanir)
  // bir denemenin ortasina ya da hemen oncesine denk gelip sureleri bozmasin. Elle esitleme (GPIO14) duruyor.
  if (!scanning && pending > 0 && millis() - lastSyncTry > AUTO_SYNC_MS) syncNow(false);
#endif

  delay(5);
}

#endif  // GM67_TEST
