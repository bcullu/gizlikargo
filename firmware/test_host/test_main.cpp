// Cihaz yazilimini (src/main.cpp) bilgisayarda, sahte donanimla calistiran senaryo testi.
// Sifre cozme gercek mbedTLS ile, sunucuya gonderim gercek server.py ile yapilir.
//
//   test_host <asama>   1: ilk acilis   2: yeniden baslatma sonrasi   3: okuyucu bagli degil
#include <fstream>
#include <map>

#include "HTTPClient.h"
#include "LittleFS.h"
#include "TFT_eSPI.h"
#include "WiFi.h"
#include "Wire.h"
#include "config.h"

#undef time

namespace sim {
uint32_t nowMs = 0;
int pinLevel[64];
int pinOut[64];
int vibrationPulses = 0;
int batteryMv = 3900;
long epochBase = 0;
bool ntpAvailable = true;
std::vector<std::string> screenLines;
std::string statusBar;
bool wifiAvailable = false;
uint8_t rtcReg[0x13];
bool rtcPresent = true;
std::string presentedCode;     // okuyucunun onunde duran QR'in metni ("" = kod yok)
bool scannerAnswers = true;
}

HardwareSerial Serial;
HardwareSerial Serial1;
LittleFSClass LittleFS;
WiFiClass WiFi;
TwoWire Wire;

void setup();
void loop();

void digitalWrite(uint8_t pin, uint8_t level) {
  if (pin == PIN_VIBRATION && level == HIGH && sim::pinOut[pin] == LOW) sim::vibrationPulses++;
  sim::pinOut[pin] = level;
}
void configTzTime(const char*, const char*) {}
bool getLocalTime(struct tm*, uint32_t) {
  if (!sim::ntpAvailable) return false;
  struct timeval tv = {1790000000, 0};   // NTP'den gelen saat
  sim::setTime(&tv);
  return true;
}

// ---- GM67 benzetimi: komutlara kilavuzdaki gibi yanit verir
static const uint8_t ACK[] = {0x04, 0xD0, 0x04, 0x00, 0xFF, 0x28};
static const uint8_t START[] = {0x04, 0xE4, 0x04, 0x00, 0xFF, 0x14};
static const uint8_t STOP[] = {0x04, 0xE5, 0x04, 0x00, 0xFF, 0x13};
static const uint8_t HOST[] = {0x07, 0xC6, 0x04, 0x08, 0x00, 0x8A, 0x08, 0xFE, 0x95};
static int startCount = 0, stopCount = 0;

static bool endsWith(const std::vector<uint8_t>& v, const uint8_t* seq, size_t n) {
  return v.size() >= n + 1 && memcmp(v.data() + v.size() - n, seq, n) == 0 &&
         v[v.size() - n - 1] == 0x00;   // komuttan once uyandirma bayti gelmis olmali
}
static void gm67(HardwareSerial& s) {
  if (!sim::scannerAnswers) return;
  bool known = false;
  if (endsWith(s.tx, HOST, sizeof(HOST))) known = true;
  if (endsWith(s.tx, STOP, sizeof(STOP))) { known = true; stopCount++; }
  bool start = endsWith(s.tx, START, sizeof(START));
  if (start) { known = true; startCount++; }
  if (!known) return;
  s.rx.insert(s.rx.end(), ACK, ACK + sizeof(ACK));
  if (start) s.rx.insert(s.rx.end(), sim::presentedCode.begin(), sim::presentedCode.end());
}

// ---- test yardimcilari
static int failures = 0;
static void runFor(uint32_t ms) {
  uint32_t end = sim::nowMs + ms;
  while (sim::nowMs < end) loop();
}
static bool screenHas(const char* text) {
  for (auto& l : sim::screenLines)
    if (l.find(text) != std::string::npos) return true;
  return false;
}
static void expect(bool ok, const char* what) {
  printf("  [%s] %s\n", ok ? "GECTI" : "KALDI", what);
  if (!ok) {
    failures++;
    printf("        ekran:");
    for (auto& l : sim::screenLines) printf(" <%s>", l.c_str());
    printf("\n        cubuk: %s\n", sim::statusBar.c_str());
  }
}
// Tetige basar, kodu gosterir, birakir. Sonuc ekrani hala gorunurken doner.
static void scan(const std::string& code, uint32_t holdMs = 400) {
  sim::presentedCode = code;
  sim::pinLevel[PIN_TRIGGER] = LOW;
  runFor(holdMs);
  sim::pinLevel[PIN_TRIGGER] = HIGH;
  runFor(100);
}
static std::string readFile(const char* path) {
  std::ifstream f(path);
  return std::string((std::istreambuf_iterator<char>(f)), std::istreambuf_iterator<char>());
}

int main(int argc, char** argv) {
  int phase = argc > 1 ? atoi(argv[1]) : 1;
  for (int i = 0; i < 64; i++) sim::pinLevel[i] = HIGH;
  Serial1.onWrite = gm67;

  std::map<std::string, std::string> cases;
  std::ifstream cf("build/cases.txt");
  std::string line;
  while (std::getline(cf, line)) {
    size_t eq = line.find('=');
    if (eq != std::string::npos) cases[line.substr(0, eq)] = line.substr(eq + 1);
  }

  // DS3231 durumu asamalar arasinda diskte tutulur (gercek modulde pil bunu saglar).
  memset(sim::rtcReg, 0, sizeof(sim::rtcReg));
  sim::rtcReg[0x0F] = 0x80;   // ilk acilis: saat hic ayarlanmamis
  if (phase == 2) {
    std::string r = readFile("build/rtc.bin");
    memcpy(sim::rtcReg, r.data(), r.size() < sizeof(sim::rtcReg) ? r.size() : sizeof(sim::rtcReg));
  }

  if (phase == 1) {
    printf("ASAMA 1: ilk acilis, internetsiz kullanim, sonra esitleme\n");
    setup();
    expect(screenHas("Hazir") && screenHas("saat ayarli degil"), "acilis: hazir ekrani, saat uyarisi");
    expect(sim::statusBar.find("Bekleyen: 0") != std::string::npos, "acilis: bekleyen kayit yok");

    scan(cases["ok1"]);
    expect(screenHas("TR0001 | Gonderen: Ege Ornek Tekstil") && screenHas("Ayse Yilmaz") && screenHas("Cumhuriyet Mah.") &&
               screenHas("Soke/Aydin") && screenHas("0555 000 00 01") && !screenHas("GECERLI"),
           "gecerli kod: ad soyad, adres, telefon gosterildi, Turkce harfler sadelesti");
    expect(sim::vibrationPulses == 2, "gecerli okumada tek titresim (acilistaki ile 2)");
    expect(stopCount == 0, "basarili okumadan sonra gereksiz durdurma komutu yok");

    runFor(RESULT_HOLD_MS + 200);
    expect(screenHas("Hazir") && screenHas("Bu oturum: 1 okuma"), "sonuc ekrani suresi dolunca hazir ekranina dondu");

    scan(cases["ok1"]);
    expect(screenHas("Ayse Yilmaz") && !screenHas("TEKRAR"), "ayni kargo ikinci kez: uyari yok, bilgiler yine gosterildi");
    expect(sim::vibrationPulses == 3, "tekrar okumada da tek kisa titresim");

    scan(cases["ok2"]);
    expect(screenHas("Kargo TR0002") && screenHas("Mehmet Ozturk"), "ikinci kargo gecerli (telefonsuz da gosterilir)");

    scan(cases["tampered"]);
    expect(screenHas("GECERSIZ") && screenHas("Sahte ya da bozuk"), "icerigi degistirilmis kod reddedildi");

    scan(cases["wrongkey"]);
    expect(screenHas("GECERSIZ") && screenHas("Sahte ya da bozuk"), "baska anahtarla uretilmis kod reddedildi");

    scan(cases["otherkeyid"]);
    expect(screenHas("GECERSIZ") && screenHas("Farkli anahtar"), "baska anahtar numarali kod reddedildi");

    scan(cases["url"]);
    expect(screenHas("GECERSIZ") && screenHas("Taninmayan kod"), "siradan bir QR (web adresi) reddedildi");

    scan(cases["oldver"]);
    expect(screenHas("GECERSIZ") && screenHas("Bilinmeyen surum"), "eski bicimli (gondericisiz surum 2) kod reddedildi");

    int before = stopCount;
    sim::presentedCode = "";
    sim::pinLevel[PIN_TRIGGER] = LOW;
    runFor(SCAN_TIMEOUT_MS + 300);
    expect(screenHas("Okunamadi") && stopCount == before + 1, "kod yokken zaman asimi: okunamadi, okuyucu durduruldu");
    sim::pinLevel[PIN_TRIGGER] = HIGH;
    runFor(RESULT_HOLD_MS + 200);

    before = stopCount;
    sim::pinLevel[PIN_TRIGGER] = LOW;
    runFor(300);
    sim::pinLevel[PIN_TRIGGER] = HIGH;
    runFor(100);
    expect(screenHas("Hazir") && stopCount == before + 1, "tetik erken birakildi: okuma iptal");

    expect(sim::statusBar.find("Bekleyen: 3") != std::string::npos, "3 kayit bekliyor (2 gecerli + 1 tekrar)");
    std::string log = readFile("build/fs/scans.csv");
    expect(log == "0,TR0001,1\n0,TR0001,2\n0,TR0002,1\n", "kayit dosyasi dogru (saat yokken zaman 0)");

    // Ekran karartma
    runFor(SCREEN_OFF_MS + 500);
    expect(sim::pinOut[PIN_BACKLIGHT] == LOW, "hareketsizlikte arka isik kapandi");

    // Wi-Fi yokken esitleme: kayitlar yerinde kalmali
    sim::wifiAvailable = false;
    sim::pinLevel[PIN_BTN_USER] = LOW;
    runFor(100);
    sim::pinLevel[PIN_BTN_USER] = HIGH;
    runFor(100);
    expect(sim::pinOut[PIN_BACKLIGHT] == HIGH && screenHas("Wi-Fi yok"), "Wi-Fi yok: uyari, ekran uyandi");
    expect(sim::statusBar.find("Bekleyen: 3") != std::string::npos, "Wi-Fi yok: kayitlar duruyor");
    runFor(RESULT_HOLD_MS + 200);

    // Wi-Fi varken esitleme: saat ayarlanir, kayitlar gider
    sim::wifiAvailable = true;
    sim::pinLevel[PIN_BTN_USER] = LOW;
    runFor(100);
    sim::pinLevel[PIN_BTN_USER] = HIGH;
    runFor(100);
    expect(screenHas("Tamam") && screenHas("Gonderilen: 3 kayit"), "esitleme: 3 kayit sunucuya gitti");
    expect(sim::statusBar.find("Bekleyen: 0") != std::string::npos, "esitleme sonrasi bekleyen yok");
    expect(sim::statusBar.find("--:--") == std::string::npos, "esitleme sonrasi saat gosteriliyor");
    expect((sim::rtcReg[0x0F] & 0x80) == 0 && sim::rtcReg[6] == 0x26, "saat DS3231'e yazildi (yil 2026)");
    runFor(RESULT_HOLD_MS + 200);

    scan(cases["ok3"]);
    expect(screenHas("Kargo TR0003") && screenHas("Gulsen Caglar") && screenHas("Didim/Aydin") &&
               screenHas("0555 000 00 03"), "esitlemeden sonra yeni kargo; uzun adres satirlara bolundu");
    log = readFile("build/fs/scans.csv");
    expect(log.find("\n179000") != std::string::npos && log.find(",TR0003,1\n") != std::string::npos,
           "yeni kayit gercek zaman damgasi tasiyor");

    std::ofstream rf("build/rtc.bin", std::ios::binary);
    rf.write((const char*)sim::rtcReg, sizeof(sim::rtcReg));
  } else if (phase == 2) {
    printf("ASAMA 2: cihaz kapatilip acildi\n");
    sim::wifiAvailable = true;
    setup();
    long drift = (long)sim::getTime() - 1790000000L;
    expect(screenHas("Hazir") && !screenHas("UYARI"), "acilis: uyari yok");
    expect(drift >= 0 && drift < 60, "saat DS3231'den dogru okundu");
    expect(sim::statusBar.find("Bekleyen: 1") != std::string::npos, "gonderilmemis 1 kayit hatirlandi");

    scan(cases["ok1"]);
    std::string relog = readFile("build/fs/scans.csv");
    expect(relog.size() > 10 && relog.compare(relog.size() - 10, 10, ",TR0001,2\n") == 0,
           "yeniden baslatmadan sonra da tekrar okuma kayitta isaretlendi");

    // Otomatik esitleme: tusa basmadan, sure dolunca
    runFor(AUTO_SYNC_MS + 1000);
    std::string pos = readFile("build/fs/sync.pos");
    std::string log = readFile("build/fs/scans.csv");
    expect(log.size() > 0 && (size_t)atol(pos.c_str()) == log.size(),
           "otomatik esitleme: tum kayitlar gonderildi olarak isaretli");
  } else {
    printf("ASAMA 3: okuyucu bagli degil\n");
    sim::scannerAnswers = false;
    setup();
    expect(screenHas("okuyucu yanit vermedi"), "okuyucu yanit vermezse acilista uyari");
    sim::pinLevel[PIN_TRIGGER] = LOW;
    runFor(SCAN_TIMEOUT_MS + 300);
    expect(screenHas("Okunamadi"), "okuyucu yokken tetik: okunamadi");
  }

  printf(failures ? "SONUC: %d kontrol KALDI\n" : "SONUC: tum kontroller gecti\n", failures);
  return failures ? 1 : 0;
}
