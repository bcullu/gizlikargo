#!/bin/sh
# Cihaz yazilimini bilgisayarda derleyip senaryo testini calistirir.
# Gerekenler: g++, curl, python3 (cryptography), internet (ilk seferde mbedTLS indirilir).
set -e
cd "$(dirname "$0")"
[ -f build/libmbedgcm.a ] || ./fetch_mbedtls.sh
[ -f ../../keys/kurye.key ] || python3 ../../tools/keygen.py
rm -rf build/fs build/secrets build/test.db build/rtc.bin
mkdir -p build/secrets

# Test icin secrets.h ve ornek QR metinleri
python3 - <<'PY'
import os, sys
sys.path.insert(0, "../../tools")
import kq
key, key_id = kq.load_key()
token = kq.TOKEN_FILE.read_text().strip()
hexes = ", ".join(f"0x{b:02X}" for b in key)
open("build/secrets/secrets.h", "w").write(f"""#pragma once
#include <stdint.h>
#define KQ_KEY_ID {key_id}
static const uint8_t KQ_KEY[32] = {{ {hexes} }};
#define DEVICE_ID "test-cihaz"
#define DEVICE_TOKEN "{token}"
#define WIFI_SSID "test"
#define WIFI_PASS "test"
#define SERVER_URL "http://127.0.0.1:8099/api/scans"
""")
def oldver():
    import base64
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    header = bytes([2, key_id]); nonce = os.urandom(12)
    sealed = AESGCM(key).encrypt(nonce, "TR0009|Eski Bicim|Soke / Aydin|0555".encode(), header)
    return base64.urlsafe_b64encode(header + nonce + sealed).rstrip(b"=").decode()
ok1 = kq.encrypt(key, key_id, "TR0001", "Ayşe Yılmaz", "Cumhuriyet Mah. 1203. Sok. No:4 D:2 Söke/Aydın", "0555 000 00 01", "Ege Örnek Tekstil Ltd.")
swap = "A" if ok1[40] != "A" else "B"
cases = {
    "ok1": ok1,
    "ok2": kq.encrypt(key, key_id, "TR0002", "Mehmet Öztürk", "Türkmen Mah. Atatürk Bulv. No:118 Kuşadası/Aydın"),
    "ok3": kq.encrypt(key, key_id, "TR0003", "Gülşen Çağlar", "Efeler Mah. 640. Sokak Yalı Sitesi B Blok No:9 Daire:14 Altınkum Mevkii Didim/Aydın", "0555 000 00 03"),
    "oldver": oldver(),
    "tampered": ok1[:40] + swap + ok1[41:],
    "wrongkey": kq.encrypt(os.urandom(32), key_id, "TR0666", "Sahte"),
    "otherkeyid": kq.encrypt(key, (key_id + 1) % 256, "TR0777", "Eski anahtar"),
    "url": "https://example.com/kargo?id=123",
}
open("build/cases.txt", "w").write("".join(f"{k}={v}\n" for k, v in cases.items()))
PY

FLAGS="-std=c++17 -Wall -Wextra -Istubs -Ibuild/secrets -I../include -I../src -Imbedtls/include"
# Yedek (surekli okuma) modu ve log acik hali de derleniyor mu?
g++ $FLAGS '-DMBEDTLS_CONFIG_FILE="mbedtls_config.h"' -I. -DSCANNER_HOST_MODE=0 -DDEBUG_LOG=1 -fsyntax-only ../src/main.cpp
g++ $FLAGS '-DMBEDTLS_CONFIG_FILE="mbedtls_config.h"' -I. -DDEBUG_LOG=0 \
    test_main.cpp ../src/main.cpp ../src/payload.cpp build/libmbedgcm.a -o build/test_host

python3 ../../server/server.py --port 8099 --db build/test.db > build/server.log 2>&1 &
SERVER=$!
trap 'kill $SERVER 2>/dev/null' EXIT
sleep 1

./build/test_host 1
./build/test_host 2
./build/test_host 3
echo "Sunucudaki kayitlar:"
curl -s --noproxy '*' http://127.0.0.1:8099/api/scans | python3 -c "
import json, sys
rows = json.load(sys.stdin)
for r in sorted(rows, key=lambda r: (r['ts'], r['status'])): print('  ', r['device'], r['ts'], r['id'], r['status'])
assert len(rows) == 5, f'5 kayit beklenirken {len(rows)} geldi'
print('  sunucuda 5 kayit: dogru')"
