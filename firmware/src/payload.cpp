#include "payload.h"

#include <string.h>

#include "mbedtls/gcm.h"

#define KQ_HEADER_LEN 2
#define KQ_NONCE_LEN  12
#define KQ_TAG_LEN    16
#define KQ_MAX_RAW    (KQ_HEADER_LEN + KQ_NONCE_LEN + KQ_MAX_TEXT + KQ_TAG_LEN)

static int b64Value(char c) {
  if (c >= 'A' && c <= 'Z') return c - 'A';
  if (c >= 'a' && c <= 'z') return c - 'a' + 26;
  if (c >= '0' && c <= '9') return c - '0' + 52;
  if (c == '-' || c == '+') return 62;
  if (c == '_' || c == '/') return 63;
  return -1;
}

// Cozulen bayt sayisini dondurur; gecersiz karakter ya da tasma durumunda -1.
static int b64UrlDecode(const char* in, size_t inLen, uint8_t* out, size_t outCap) {
  uint32_t acc = 0;
  int bits = 0;
  size_t n = 0;
  for (size_t i = 0; i < inLen; i++) {
    char c = in[i];
    if (c == '=') break;
    int v = b64Value(c);
    if (v < 0) return -1;
    acc = (acc << 6) | (uint32_t)v;
    bits += 6;
    if (bits >= 8) {
      bits -= 8;
      if (n >= outCap) return -1;
      out[n++] = (uint8_t)((acc >> bits) & 0xFF);
    }
  }
  return (int)n;
}

// src icinden '|' ile ayrilmis bir alani dst'ye kopyalar, sonraki alanin basini dondurur.
static const char* takeField(const char* src, char* dst, size_t dstCap) {
  size_t n = 0;
  while (*src && *src != '|') {
    if (n + 1 < dstCap) dst[n++] = *src;
    src++;
  }
  dst[n] = 0;
  return (*src == '|') ? src + 1 : src;
}

KqResult kqDecode(const char* text, size_t len, const uint8_t key[32], uint8_t keyId, KqParcel* out) {
  uint8_t raw[KQ_MAX_RAW];
  uint8_t plain[KQ_MAX_TEXT + 1];

  memset(out, 0, sizeof(*out));

  int n = b64UrlDecode(text, len, raw, sizeof(raw));
  if (n < KQ_HEADER_LEN + KQ_NONCE_LEN + KQ_TAG_LEN + 1) return KQ_ERR_FORMAT;
  if (raw[0] != KQ_VERSION) return KQ_ERR_VERSION;
  if (raw[1] != keyId) return KQ_ERR_KEY;

  const uint8_t* nonce = raw + KQ_HEADER_LEN;
  const uint8_t* cipher = nonce + KQ_NONCE_LEN;
  size_t cipherLen = (size_t)n - KQ_HEADER_LEN - KQ_NONCE_LEN - KQ_TAG_LEN;
  const uint8_t* tag = cipher + cipherLen;

  mbedtls_gcm_context ctx;
  mbedtls_gcm_init(&ctx);
  int rc = mbedtls_gcm_setkey(&ctx, MBEDTLS_CIPHER_ID_AES, key, 256);
  if (rc == 0) {
    rc = mbedtls_gcm_auth_decrypt(&ctx, cipherLen, nonce, KQ_NONCE_LEN, raw, KQ_HEADER_LEN,
                                  tag, KQ_TAG_LEN, cipher, plain);
  }
  mbedtls_gcm_free(&ctx);
  if (rc != 0) return KQ_ERR_AUTH;
  plain[cipherLen] = 0;

  const char* p = (const char*)plain;
  p = takeField(p, out->id, sizeof(out->id));
  p = takeField(p, out->name, sizeof(out->name));
  p = takeField(p, out->address, sizeof(out->address));
  p = takeField(p, out->phone, sizeof(out->phone));
  takeField(p, out->sender, sizeof(out->sender));
  if (out->id[0] == 0) return KQ_ERR_FIELDS;
  return KQ_OK;
}

const char* kqResultText(KqResult r) {
  switch (r) {
    case KQ_OK:          return "Gecerli";
    case KQ_ERR_FORMAT:  return "Taninmayan kod";
    case KQ_ERR_VERSION: return "Bilinmeyen surum";
    case KQ_ERR_KEY:     return "Farkli anahtar";
    case KQ_ERR_AUTH:    return "Sahte ya da bozuk";
    case KQ_ERR_FIELDS:  return "Eksik bilgi";
  }
  return "Hata";
}
