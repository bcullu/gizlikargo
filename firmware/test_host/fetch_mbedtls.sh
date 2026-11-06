#!/bin/sh
# mbedTLS 2.28.8 kaynaklarindan AES-GCM icin gerekenleri indirir ve derler.
# (ESP32 Arduino cekirdegi 2.0.x ayni 2.28 serisini kullanir.)
set -e
cd "$(dirname "$0")"
BASE=https://raw.githubusercontent.com/Mbed-TLS/mbedtls/v2.28.8
mkdir -p mbedtls/library mbedtls/include/mbedtls build
for f in aes.c gcm.c cipher.c cipher_wrap.c platform_util.c constant_time.c; do
  [ -f mbedtls/library/$f ] || curl -fsS -o mbedtls/library/$f $BASE/library/$f
done
i=0
while [ $i -lt 80 ]; do
  i=$((i+1))
  if out=$(gcc -O1 -Imbedtls/include -Imbedtls/library -I. '-DMBEDTLS_CONFIG_FILE="mbedtls_config.h"' -c mbedtls/library/*.c 2>&1); then break; fi
  miss=$(echo "$out" | sed -n 's/.*fatal error: \(.*\): No such file.*/\1/p' | head -1)
  [ -n "$miss" ] || { echo "$out"; exit 1; }
  case "$miss" in
    mbedtls/*|psa/*) mkdir -p mbedtls/include/$(dirname $miss); curl -fsS -o mbedtls/include/$miss $BASE/include/$miss ;;
    *) curl -fsS -o mbedtls/library/$miss $BASE/library/$miss ;;
  esac
done
mv ./*.o build/
ar rcs build/libmbedgcm.a build/aes.o build/gcm.o build/cipher.o build/cipher_wrap.o build/platform_util.o build/constant_time.o
echo "mbedTLS hazir: build/libmbedgcm.a"
