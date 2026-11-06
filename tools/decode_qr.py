"""QR kodunu cihaz olmadan bilgisayarda cozer (uretimi dogrulamak icin).

  python tools/decode_qr.py --metin "AQF..."        QR metnini dogrudan ver
  python tools/decode_qr.py --resim cikti/TR0001.png  PNG'den oku (opencv-python gerekir)
"""
import argparse

from kq import decrypt, load_key


def read_image(path):
    try:
        import cv2
    except ImportError as exc:
        raise SystemExit("Resimden okumak icin: pip install opencv-python") from exc
    img = cv2.imread(path)
    if img is None:
        raise SystemExit(f"Resim acilamadi: {path}")
    text, _, _ = cv2.QRCodeDetector().detectAndDecode(img)
    if not text:
        raise SystemExit("Resimde QR kod bulunamadi")
    return text


def main():
    ap = argparse.ArgumentParser(description="Sifreli kargo QR cozucu")
    ap.add_argument("--metin", help="QR metni")
    ap.add_argument("--resim", help="QR iceren resim dosyasi")
    args = ap.parse_args()
    if not args.metin and not args.resim:
        ap.error("--metin ya da --resim verin")

    text = args.metin or read_image(args.resim)
    key, key_id = load_key()
    try:
        parcel = decrypt(key, key_id, text)
    except ValueError as exc:
        raise SystemExit(f"GECERSIZ: {exc}")
    print("GECERLI")
    for name, value in parcel.items():
        print(f"  {name:8}: {value}")


if __name__ == "__main__":
    main()
