"""Kurye QR ortak kodu: sifreli QR iceriginin uretilmesi ve cozulmesi.

QR metni = base64url( surum[1] | anahtarNo[1] | nonce[12] | sifreliMetin[n] | etiket[16] )
Sifreleme: AES-256-GCM, ilk iki bayt ek dogrulanan veri (AAD).
Acik metin (UTF-8): kargoNo|adSoyad|adres|telefon|gonderici   (surum 3)

Cihaz yazilimindaki firmware/src/payload.cpp ile ayni bicimi kullanir.
"""
import base64
import os
import re
from pathlib import Path

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

VERSION = 3             # 1: kargoNo|alici|bolge|not, 2: gondericisiz (eski bicimler)
MAX_TEXT = 280          # cihazdaki KQ_MAX_TEXT ile ayni olmali
FIELDS = ("id", "ad", "adres", "telefon", "gonderici")   # QR icindeki sira; cihazdaki KqParcel ile ayni
FIELD_LIMITS = {"id": 39, "ad": 63, "adres": 110, "telefon": 20, "gonderici": 40}   # bayt cinsinden
ID_PATTERN = re.compile(r"^[A-Za-z0-9._-]+$")

ROOT = Path(__file__).resolve().parent.parent
KEY_DIR = ROOT / "keys"
KEY_FILE = KEY_DIR / "kurye.key"
KEY_ID_FILE = KEY_DIR / "key_id.txt"
TOKEN_FILE = KEY_DIR / "device_token.txt"


def load_key():
    if not KEY_FILE.exists():
        raise SystemExit("Anahtar bulunamadi. Once calistirin: python tools/keygen.py")
    key = bytes.fromhex(KEY_FILE.read_text().strip())
    key_id = int(KEY_ID_FILE.read_text().strip())
    if len(key) != 32:
        raise SystemExit("Anahtar dosyasi bozuk: 32 bayt olmali")
    return key, key_id


def encrypt(key, key_id, parcel_id, ad="", adres="", telefon="", gonderici=""):
    """Kargo bilgisinden QR'a yazilacak metni uretir."""
    fields = {"id": parcel_id, "ad": ad, "adres": adres, "telefon": telefon, "gonderici": gonderici}
    for name, value in fields.items():
        if "|" in value or "\n" in value or "\r" in value:
            raise ValueError(f"'{name}' alaninda | ya da satir sonu olamaz")
        if len(value.encode("utf-8")) > FIELD_LIMITS[name]:
            raise ValueError(f"'{name}' alani cok uzun (en fazla {FIELD_LIMITS[name]} bayt)")
    if not ID_PATTERN.match(parcel_id):
        raise ValueError("Kargo numarasi yalnizca harf, rakam, nokta, tire ve alt cizgi icerebilir")

    plain = "|".join([parcel_id, ad, adres, telefon, gonderici]).rstrip("|").encode("utf-8")
    if len(plain) > MAX_TEXT:
        raise ValueError(f"Icerik cok uzun: {len(plain)} bayt (en fazla {MAX_TEXT})")

    header = bytes([VERSION, key_id])
    nonce = os.urandom(12)
    sealed = AESGCM(key).encrypt(nonce, plain, header)   # sifreliMetin + 16 baytlik etiket
    return base64.urlsafe_b64encode(header + nonce + sealed).rstrip(b"=").decode("ascii")


def decrypt(key, key_id, text):
    """QR metnini cozer. Gecersizse ValueError firlatir."""
    text = text.strip()
    try:
        raw = base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))
    except Exception as exc:
        raise ValueError("Taninmayan kod") from exc
    if len(raw) < 2 + 12 + 16 + 1:
        raise ValueError("Taninmayan kod")
    if raw[0] != VERSION:
        raise ValueError("Bilinmeyen surum")
    if raw[1] != key_id:
        raise ValueError("Farkli anahtar")
    try:
        plain = AESGCM(key).decrypt(raw[2:14], raw[14:], raw[:2])
    except InvalidTag as exc:
        raise ValueError("Sahte ya da bozuk") from exc
    parts = plain.decode("utf-8").split("|") + [""] * len(FIELDS)
    return dict(zip(FIELDS, parts))
