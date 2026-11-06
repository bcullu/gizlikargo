// Kurye QR okuyucu PoC - donanim ve davranis ayarlari
#pragma once

// ---------------- Pinler (T-Display-S3) ----------------
// Kart uzerinde sabit olanlar
#define PIN_POWER_ON     15   // Pilde calisirken HIGH olmali, yoksa ekran acilmaz
#define PIN_BACKLIGHT    38
#define PIN_BAT_ADC       4   // Kart uzerinde 1:2 gerilim bolucu var
#define PIN_BTN_BOOT      0   // Kartin BOOT tusu (kullanilmiyor)
#define PIN_BTN_USER     14   // Kartin diger tusu: simdi esitle

// Sizin lehimleyecekleriniz
#define PIN_SCANNER_RX   13   // ESP32 RX  <- GM67 TX
#define PIN_SCANNER_TX   10   // ESP32 TX  -> GM67 RX
#define PIN_I2C_SDA      18   // DS3231 SDA
#define PIN_I2C_SCL      17   // DS3231 SCL
#ifndef PIN_TRIGGER
#define PIN_TRIGGER       1   // Tetik butonu (diger ucu GND); "masa" ortaminda BOOT tusu (0)
#endif
#define PIN_VIBRATION     2   // Titresim motoru (transistor uzerinden)

// ---------------- GM67 okuyucu ----------------
#define SCANNER_BAUD        9600
// 1: Tetige basinca seri komutla okut (onerilen, pil dostu)
// 0: Modul surekli okur, cihaz yalnizca dinler (komutlar calismazsa yedek yol)
#ifndef SCANNER_HOST_MODE
#define SCANNER_HOST_MODE   1
#endif
#define SCAN_TIMEOUT_MS     5000   // Tetik basili kalsa da okuma denemesi bu surede biter
#define FRAME_IDLE_MS       60     // Bu sure veri gelmezse okuma tamamlanmis sayilir
#define REPEAT_IGNORE_MS    3000   // Surekli modda ayni kodu bu sure icinde yok say

// ---------------- Ekran ve geri bildirim ----------------
#define RESULT_HOLD_MS      10000  // Sonuc ekraninin kalma suresi (adresi okumaya yetecek kadar)
#define SCREEN_OFF_MS       30000  // Bu kadar hareketsizlikten sonra arka isik kapanir
#define TZ_INFO             "<+03>-3"   // Turkiye saati (UTC+3)

// ---------------- Senkronizasyon ----------------
#define AUTO_SYNC_MS        600000 // Bekleyen kayit varsa 10 dakikada bir dene
#define WIFI_TIMEOUT_MS     6000
#define SYNC_BATCH          25     // Tek istekte gonderilen kayit sayisi
#define NTP_SERVER          "pool.ntp.org"

// ---------------- Dosyalar (dahili flash, LittleFS) ----------------
#define FILE_LOG            "/scans.csv"   // satir: epoch,id,durum
#define FILE_SYNC_POS       "/sync.pos"    // sunucuya gonderilmis son bayt konumu

// ---------------- Pil ----------------
#define BAT_EMPTY_MV        3300
#define BAT_FULL_MV         4150
