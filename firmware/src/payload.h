// Sifreli QR icerigini cozer. Donanimdan bagimsizdir; bilgisayarda da test edilir.
//
// QR metni = base64url( surum[1] | anahtarNo[1] | nonce[12] | sifreliMetin[n] | etiket[16] )
// Sifreleme: AES-256-GCM. Ilk iki bayt ek dogrulanan veri (AAD) olarak kullanilir.
// Acik metin (UTF-8): kargoNo|adSoyad|adres|telefon|gonderici   (surum 3)
#pragma once
#include <stddef.h>
#include <stdint.h>

#define KQ_VERSION    3     // 1 ve 2 (gondericisiz) eski bicimler, artik kabul edilmez
#define KQ_MAX_TEXT   280   // acik metnin en fazla bayt uzunlugu

enum KqResult {
  KQ_OK = 0,
  KQ_ERR_FORMAT,    // base64url degil ya da cok kisa/uzun: bizim kodumuz degil
  KQ_ERR_VERSION,   // bilinmeyen surum
  KQ_ERR_KEY,       // baska bir anahtarla uretilmis
  KQ_ERR_AUTH,      // dogrulama basarisiz: degistirilmis ya da sahte
  KQ_ERR_FIELDS     // cozuldu ama kargo numarasi yok
};

// Alan uzunluklari tools/kq.py icindeki FIELD_LIMITS ile ayni (+1 sonlandirici)
struct KqParcel {
  char id[40];
  char name[64];      // alici adi soyadi
  char address[112];
  char phone[24];
  char sender[44];    // gonderici adi ya da sirket adi
};

KqResult kqDecode(const char* text, size_t len, const uint8_t key[32], uint8_t keyId, KqParcel* out);
const char* kqResultText(KqResult r);
