// ORNEK DOSYA. Gercegi "python tools/keygen.py" ile firmware/include/secrets.h olarak uretilir.
// secrets.h dosyasini kimseyle paylasmayin ve surum kontrolune eklemeyin.
#pragma once
#include <stdint.h>

#define KQ_KEY_ID 1
static const uint8_t KQ_KEY[32] = {
  0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
  0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00
};

#define DEVICE_ID     "kurye-01"
#define DEVICE_TOKEN  "degistirin"

// Senkronizasyon icin (internet yokken cihaz bunlar olmadan da calisir)
#define WIFI_SSID     "ag-adi"
#define WIFI_PASS     "ag-sifresi"
#define SERVER_URL    "http://192.168.1.10:8080/api/scans"
