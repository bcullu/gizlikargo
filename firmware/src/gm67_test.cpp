// GM67 masa testi: yalnizca T-Display-S3 + GM67, pil ve diger parcalar olmadan.
// Derleme ve yukleme:  pio run -e gm67test -t upload   ardindan   pio device monitor
//
// - Acilista okuyucuya "komutla okut" ayarini gonderir, kabul edip etmedigini ekrana yazar.
// - Kartin BOOT tusu tetik gibi calisir: basili tut, QR'a tut, birak.
// - Okuyucudan gelen her seyi ekranda metin, bilgisayarda metin + onaltilik olarak gosterir.
// Anahtar ya da secrets.h gerekmez.
#ifdef GM67_TEST

#include <Arduino.h>
#include <TFT_eSPI.h>

#include <string.h>

#define PIN_POWER_ON   15
#define PIN_BACKLIGHT  38
#define PIN_BTN        0    // BOOT tusu (acildiktan sonra basin; acilirken basili tutmayin)
#define PIN_RX         13   // GM67 TX buraya
#define PIN_TX         10   // GM67 RX buraya
#define SCAN_MS        5000
#define FRAME_IDLE_MS  60

static const uint8_t CMD_START[] = {0x04, 0xE4, 0x04, 0x00, 0xFF, 0x14};
static const uint8_t CMD_STOP[] = {0x04, 0xE5, 0x04, 0x00, 0xFF, 0x13};
static const uint8_t CMD_HOST[] = {0x07, 0xC6, 0x04, 0x08, 0x00, 0x8A, 0x08, 0xFE, 0x95};
static const uint8_t RSP_ACK[] = {0x04, 0xD0, 0x04, 0x00, 0xFF, 0x28};

static TFT_eSPI tft;
static uint8_t buf[512];
static size_t bufLen = 0;
static uint32_t lastByteAt = 0;
static bool scanning = false;
static uint32_t scanAt = 0;
static bool btnDown = false;
static uint32_t btnChangedAt = 0;
static int reads = 0;
static const char* status = "";

static void sendCmd(const uint8_t* cmd, size_t len) {
  Serial1.write((uint8_t)0x00);   // uyandirma
  Serial1.flush();
  delay(50);
  Serial1.write(cmd, len);
  Serial1.flush();
}

static void header() {
  tft.fillScreen(TFT_BLACK);
  tft.setTextColor(TFT_CYAN, TFT_BLACK);
  tft.drawString("GM67 testi", 6, 4, 4);
  tft.setTextColor(TFT_WHITE, TFT_BLACK);
  tft.drawString(status, 6, 34, 2);
  char line[48];
  snprintf(line, sizeof(line), "Okuma: %d   BOOT: okut", reads);
  tft.drawString(line, 6, 52, 2);
}

// Uzun metni ekrana satir satir yazar (font 2, satira ~38 karakter).
static void showText(const char* text, uint16_t color) {
  header();
  tft.setTextColor(color, TFT_BLACK);
  const int perLine = 38;
  char line[perLine + 1];
  size_t n = strlen(text);
  int y = 76;
  for (size_t i = 0; i < n && y < 166; i += perLine, y += 16) {
    size_t k = n - i < (size_t)perLine ? n - i : perLine;
    memcpy(line, text + i, k);
    line[k] = 0;
    tft.drawString(line, 6, y, 2);
  }
}

static bool hasAck(const uint8_t* p, size_t n) {
  for (size_t i = 0; i + sizeof(RSP_ACK) <= n; i++)
    if (memcmp(p + i, RSP_ACK, sizeof(RSP_ACK)) == 0) return true;
  return false;
}

static void handleFrame() {
  // Bilgisayara ham hali
  Serial.printf("[%lu ms] %u bayt  HEX:", (unsigned long)millis(), (unsigned)bufLen);
  for (size_t i = 0; i < bufLen; i++) Serial.printf(" %02X", buf[i]);
  Serial.printf("\n");

  // Komut yanitlarini ve yazdirilamayan baytlari ayikla
  char text[sizeof(buf) + 1];
  size_t t = 0;
  for (size_t i = 0; i < bufLen; i++) {
    if (i + sizeof(RSP_ACK) <= bufLen && memcmp(buf + i, RSP_ACK, sizeof(RSP_ACK)) == 0) {
      i += sizeof(RSP_ACK) - 1;
      continue;
    }
    if (buf[i] >= 0x20 && buf[i] < 0x7F) text[t++] = (char)buf[i];
  }
  text[t] = 0;
  bufLen = 0;
  if (t == 0) return;   // yalnizca komut yaniti geldi

  reads++;
  scanning = false;
  Serial.printf("METIN (%u karakter): %s\n", (unsigned)t, text);
  showText(text, TFT_GREEN);
}

void setup() {
  pinMode(PIN_POWER_ON, OUTPUT);
  digitalWrite(PIN_POWER_ON, HIGH);
  pinMode(PIN_BTN, INPUT_PULLUP);
  Serial.begin(115200);
  Serial1.begin(9600, SERIAL_8N1, PIN_RX, PIN_TX);

  tft.init();
  tft.setRotation(1);
  pinMode(PIN_BACKLIGHT, OUTPUT);
  digitalWrite(PIN_BACKLIGHT, HIGH);
  status = "Okuyucu bekleniyor...";
  header();

  // Okuyucuyu komutla okutma moduna almayi 3 kez dene
  bool ack = false;
  for (int i = 0; i < 3 && !ack; i++) {
    delay(700);
    while (Serial1.available()) Serial1.read();
    sendCmd(CMD_HOST, sizeof(CMD_HOST));
    uint8_t rsp[32];
    size_t n = 0;
    uint32_t t0 = millis();
    while (millis() - t0 < 400 && n < sizeof(rsp)) {
      if (Serial1.available()) rsp[n++] = (uint8_t)Serial1.read();
      else delay(2);
    }
    Serial.printf("Ayar komutu denemesi %d: %u bayt yanit\n", i + 1, (unsigned)n);
    ack = hasAck(rsp, n);
  }
  status = ack ? "Okuyucu komutu kabul etti (ACK)"
               : "Yanit yok: kablo/TX-RX? Kod gelirse yine gosterilir";
  Serial.printf("%s\n", status);
  header();
}

void loop() {
  // BOOT tusu: basinca okumayi baslat, birakinca durdur (30 ms titresim suzgeci)
  bool down = digitalRead(PIN_BTN) == LOW;
  if (down != btnDown && millis() - btnChangedAt > 30) {
    btnDown = down;
    btnChangedAt = millis();
    if (down) {
      bufLen = 0;
      sendCmd(CMD_START, sizeof(CMD_START));
      scanning = true;
      scanAt = millis();
      Serial.printf("Okuma basladi\n");
      showText("Okutuluyor...", TFT_YELLOW);
    } else if (scanning) {
      sendCmd(CMD_STOP, sizeof(CMD_STOP));
      scanning = false;
      Serial.printf("Okuma durduruldu\n");
    }
  }

  if (scanning && millis() - scanAt > SCAN_MS) {
    sendCmd(CMD_STOP, sizeof(CMD_STOP));
    scanning = false;
    showText("Kod bulunamadi (5 sn)", TFT_RED);
  }

  while (Serial1.available()) {
    int b = Serial1.read();
    if (bufLen < sizeof(buf)) buf[bufLen++] = (uint8_t)b;
    lastByteAt = millis();
  }
  if (bufLen > 0 && millis() - lastByteAt > FRAME_IDLE_MS) handleFrame();

  delay(2);
}

#endif  // GM67_TEST
