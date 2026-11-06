"""Sifreleme anahtarini ve cihaz parolasini uretir.

Olusturur:
  keys/kurye.key            AES-256 anahtari (QR ureten bilgisayarda kalir)
  keys/key_id.txt           anahtar numarasi
  keys/device_token.txt     cihazin sunucuya kendini tanittigi parola
  firmware/include/secrets.h  cihaza derlenen kopya (Wi-Fi bilgilerini elle doldurun)

Kullanim:  python tools/keygen.py [--key-id 1] [--device kurye-01] [--force]
"""
import argparse
import secrets

from kq import KEY_DIR, KEY_FILE, KEY_ID_FILE, ROOT, TOKEN_FILE

SECRETS_H = ROOT / "firmware" / "include" / "secrets.h"

TEMPLATE = """// keygen.py tarafindan uretildi. Paylasmayin, surum kontrolune eklemeyin.
#pragma once
#include <stdint.h>

#define KQ_KEY_ID {key_id}
static const uint8_t KQ_KEY[32] = {{
  {row1},
  {row2}
}};

#define DEVICE_ID     "{device}"
#define DEVICE_TOKEN  "{token}"

// Senkronizasyon icin doldurun (internet yokken cihaz bunlar olmadan da calisir).
// WIFI_SSID bos birakilirsa cihaz hic Wi-Fi aramaz.
#define WIFI_SSID     ""
#define WIFI_PASS     ""
#define SERVER_URL    "http://192.168.1.10:8080/api/scans"
"""


def main():
    ap = argparse.ArgumentParser(description="Kurye QR anahtar uretici")
    ap.add_argument("--key-id", type=int, default=1, help="anahtar numarasi (0-255)")
    ap.add_argument("--device", default="kurye-01", help="cihaz adi")
    ap.add_argument("--force", action="store_true", help="var olan anahtarin uzerine yaz")
    args = ap.parse_args()

    if not 0 <= args.key_id <= 255:
        raise SystemExit("Anahtar numarasi 0-255 arasinda olmali")
    if (KEY_FILE.exists() or SECRETS_H.exists()) and not args.force:
        raise SystemExit(
            "Anahtar zaten var. Uzerine yazarsaniz eski QR kodlar gecersiz olur ve\n"
            "secrets.h icindeki Wi-Fi ayarlari silinir. Eminseniz --force ekleyin."
        )

    key = secrets.token_bytes(32)
    token = secrets.token_urlsafe(24)
    hexes = [f"0x{b:02X}" for b in key]

    KEY_DIR.mkdir(exist_ok=True)
    KEY_FILE.write_text(key.hex() + "\n")
    KEY_ID_FILE.write_text(f"{args.key_id}\n")
    TOKEN_FILE.write_text(token + "\n")
    SECRETS_H.write_text(
        TEMPLATE.format(
            key_id=args.key_id,
            row1=", ".join(hexes[:16]),
            row2=", ".join(hexes[16:]),
            device=args.device,
            token=token,
        )
    )
    print(f"Anahtar       : {KEY_FILE}")
    print(f"Cihaz parolasi: {TOKEN_FILE}")
    print(f"Cihaz dosyasi : {SECRETS_H}  (Wi-Fi ve sunucu adresini doldurun)")


if __name__ == "__main__":
    main()
