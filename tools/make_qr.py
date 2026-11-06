"""Sifreli kargo QR kodu uretir.

Tek kargo:
  python tools/make_qr.py --id TR0001 --ad "Ayse Yilmaz" --adres "Cumhuriyet Mah. 12. Sok. No:4 Soke/Aydin" \
      --telefon "0555 000 00 01" --gonderici "Ege Ornek Tekstil Ltd."
Toplu (CSV basliklari: id,ad,adres,telefon,gonderici):
  python tools/make_qr.py --csv tools/ornek_kargolar.csv

Her kargo icin birkac boyutta PNG uretilir (varsayilan 2, 3, 4 ve 5 cm; --boyutlar ile degisir).
Boyut, QR karesinin kenaridir (beyaz kenar bosluguyla birlikte). Ayrica tum QR'lari gercek
olculeriyle iceren bir A4 test sayfasi (PDF) yazilir: yazdirirken olcek %100 / "Gercek boyut" secin.

QR'in altinda kargo numarasi ve alici adinin maskeli hali acik yazilir:
  ad soyadin ilk kelimesinin ilk iki harfi + son kelimesinin son iki harfi ("Ayse Yilmaz" -> "Ay*** ***az").
  Yildiz sayisi sabittir; adin uzunlugu belli olmaz. Diger bilgiler yalnizca sifreli QR'in icindedir.
"""
import argparse
import csv
from pathlib import Path

import qrcode
from PIL import Image, ImageDraw, ImageFont

from kq import ROOT, encrypt, load_key

FONT_ADAYLARI = [
    "DejaVuSans.ttf",
    "/System/Library/Fonts/Supplemental/Arial.ttf",      # macOS
    "/Library/Fonts/Arial.ttf",
    "/System/Library/Fonts/Helvetica.ttc",
    "C:/Windows/Fonts/arial.ttf",                         # Windows
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",    # Linux
]


def font_yukle(boyut):
    for yol in FONT_ADAYLARI:
        try:
            return ImageFont.truetype(yol, boyut)
        except OSError:
            continue
    try:
        return ImageFont.load_default(boyut)
    except TypeError:            # Pillow < 10.1
        return ImageFont.load_default()


def maskele(ad_soyad):
    """'Ayse Nur Yilmaz' -> 'Ay*** ***az'. Tek kelimelik ad: 'Ay***'."""
    kelimeler = ad_soyad.split()
    if not kelimeler:
        return ""
    ilk = kelimeler[0][:2] + "***"
    if len(kelimeler) == 1:
        return ilk
    return f"{ilk} ***{kelimeler[-1][-2:]}"


def qr_ciz(text, kenar_px):
    """QR'i, kenari kenar_px'e en yakin olacak tam sayi modul boyutuyla cizer."""
    qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=1, border=4)
    qr.add_data(text)
    qr.make(fit=True)
    moduller = qr.modules_count + 2 * qr.border
    qr.box_size = max(1, round(kenar_px / moduller))
    img = qr.make_image(fill_color="black", back_color="white").convert("RGB")
    return img, qr.version, qr.box_size


def etiket(text, alt_yazi, kenar_cm, dpi):
    """QR + altinda yazi. Yazi yuksekligi QR boyutuyla olceklenir (en az ~2 mm)."""
    kenar_px = round(kenar_cm / 2.54 * dpi)
    img, surum, modul = qr_ciz(text, kenar_px)
    w, h = img.size
    yazi_px = max(round(0.2 / 2.54 * dpi), round(w * 0.085))
    font = font_yukle(yazi_px)
    cizim = ImageDraw.Draw(img)
    while yazi_px > 8 and cizim.textlength(alt_yazi, font=font) > w * 0.96:
        yazi_px -= 1
        font = font_yukle(yazi_px)
    bosluk = round(yazi_px * 0.5)
    tuval = Image.new("RGB", (w, h + yazi_px + 2 * bosluk), "white")
    tuval.paste(img, (0, 0))
    d = ImageDraw.Draw(tuval)
    tw = d.textlength(alt_yazi, font=font)
    d.text(((w - tw) / 2, h + bosluk // 2), alt_yazi, fill="black", font=font)
    gercek_cm = w / dpi * 2.54
    return tuval, surum, modul, gercek_cm


def test_sayfasi(etiketler, yol, dpi):
    """Etiketleri gercek olculeriyle A4 sayfalara dizer ve tek PDF olarak kaydeder."""
    a4 = (round(21.0 / 2.54 * dpi), round(29.7 / 2.54 * dpi))
    kenar = round(1.0 / 2.54 * dpi)
    ara = round(0.6 / 2.54 * dpi)
    baslik_font = font_yukle(round(0.35 / 2.54 * dpi))
    not_font = font_yukle(round(0.25 / 2.54 * dpi))
    sayfalar = []

    def yeni_sayfa():
        s = Image.new("RGB", a4, "white")
        d = ImageDraw.Draw(s)
        d.text((kenar, kenar), "GizliKargo QR test sayfasi - %100 olcekle (Gercek boyut) yazdirin",
               fill="black", font=baslik_font)
        # 5 cm'lik kontrol cetveli: yazdirdiktan sonra cetvelle olcun
        y = kenar + round(0.6 / 2.54 * dpi)
        L = round(5 / 2.54 * dpi)
        d.line([(kenar, y), (kenar + L, y)], fill="black", width=3)
        for i in range(6):
            x = kenar + round(i / 2.54 * dpi)
            d.line([(x, y - 15), (x, y + 15)], fill="black", width=3)
        d.text((kenar + L + 20, y - 20), "kontrol: bu cizgi 5 cm olmali", fill="black", font=not_font)
        sayfalar.append(s)
        return s, y + round(0.8 / 2.54 * dpi)

    sayfa, y = yeni_sayfa()
    x, satir_h = kenar, 0
    for img, aciklama in etiketler:
        w, h = img.size
        toplam_h = h + round(0.45 / 2.54 * dpi)
        if x + w > a4[0] - kenar:
            x, y, satir_h = kenar, y + satir_h + ara, 0
        if y + toplam_h > a4[1] - kenar:
            sayfa, y = yeni_sayfa()
            x, satir_h = kenar, 0
        sayfa.paste(img, (x, y))
        d = ImageDraw.Draw(sayfa)
        d.rectangle([x - 2, y - 2, x + w + 1, y + h + 1], outline=(180, 180, 180))   # kesim cizgisi
        d.text((x, y + h + 6), aciklama, fill=(90, 90, 90), font=not_font)
        x += w + ara
        satir_h = max(satir_h, toplam_h)

    sayfalar[0].save(yol, "PDF", resolution=dpi, save_all=True, append_images=sayfalar[1:])
    return len(sayfalar)


def main():
    ap = argparse.ArgumentParser(description="Sifreli kargo QR uretici")
    ap.add_argument("--id", help="kargo numarasi")
    ap.add_argument("--ad", default="", help="alici adi soyadi")
    ap.add_argument("--adres", default="")
    ap.add_argument("--telefon", default="")
    ap.add_argument("--gonderici", default="", help="gonderici adi ya da sirket adi (en fazla 40 bayt)")
    ap.add_argument("--csv", help="toplu uretim icin CSV dosyasi")
    ap.add_argument("--boyutlar", default="2,3,4,5", help="QR kenar uzunluklari, cm (virgulle)")
    ap.add_argument("--dpi", type=int, default=600, help="baski cozunurlugu")
    ap.add_argument("--out", default=str(ROOT / "cikti"), help="cikti klasoru")
    args = ap.parse_args()

    if not args.id and not args.csv:
        ap.error("--id ya da --csv verin")
    boyutlar = [float(b) for b in args.boyutlar.split(",") if b.strip()]

    key, key_id = load_key()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    rows = []
    if args.csv:
        with open(args.csv, newline="", encoding="utf-8-sig") as f:
            for row in csv.DictReader(f):
                rows.append(tuple((row.get(k) or "").strip()
                                  for k in ("id", "ad", "adres", "telefon", "gonderici")))
    else:
        rows.append((args.id, args.ad, args.adres, args.telefon, args.gonderici))

    sayfa_etiketleri = []
    for parcel_id, ad, adres, telefon, gonderici in rows:
        try:
            text = encrypt(key, key_id, parcel_id, ad, adres, telefon, gonderici)
        except ValueError as exc:
            print(f"ATLANDI {parcel_id}: {exc}")
            continue
        alt_yazi = f"{parcel_id}  {maskele(ad)}".strip()
        for cm in boyutlar:
            img, surum, modul, gercek = etiket(text, alt_yazi, cm, args.dpi)
            ad_cm = f"{cm:g}".replace(".", "_")
            path = out / f"{parcel_id}_{ad_cm}cm.png"
            img.save(path, dpi=(args.dpi, args.dpi))
            sayfa_etiketleri.append((img, f"{parcel_id} | {gercek:.1f} cm | surum {surum}"))
            print(f"{parcel_id} {cm:g} cm: {path.name}  (QR surum {surum}, gercek kenar {gercek:.2f} cm, "
                  f"modul {modul / args.dpi * 25.4:.2f} mm)")
        if not args.csv:
            print(f"QR metni ({len(text)} karakter): {text}")

    if sayfa_etiketleri:
        pdf = out / "test_sayfasi.pdf"
        n = test_sayfasi(sayfa_etiketleri, pdf, args.dpi)
        print(f"\nTest sayfasi: {pdf} ({n} sayfa). Yazdirirken olcek %100 / 'Gercek boyut' secin;")
        print("sayfadaki 5 cm cizgiyi cetvelle olcerek dogrulayin.")


if __name__ == "__main__":
    main()
