"""Cihaz ile bilgisayar arasindaki seri baglantiyi dener. HICBIR KAYIT YAZMAZ.

  python tools/baglanti_testi.py              # portu kendisi bulur
  python tools/baglanti_testi.py --port /dev/ttyACM0

Ne yapar:
  1. Bilgisayara takili seri portlari listeler.
  2. Cihazin portunu acar (izin sorunu varsa ne yapilacagini soyler).
  3. Ayni etiketin 3 kez okutulmasini bekler. Uc okumanin da tek ve temiz GECERLI satiri
     vermesi gerekir; arada GECERSIZ ya da denemesiz satir gelirse olcume baslanmaz.

Bu testteki okumalar olcum_sonuclari/ klasorune YAZILMAZ; deneme sayisina katilmaz.
"""
import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))


def main():
    ap = argparse.ArgumentParser(description="Cihaz seri baglanti testi (kayit yazmaz)")
    ap.add_argument("--port")
    ap.add_argument("--sure", type=int, default=90, help="okumalar icin beklenecek toplam saniye")
    ap.add_argument("--okuma", type=int, default=3, help="kac GECERLI okuma bekleneceği (hepsi temiz olmali)")
    args = ap.parse_args()
    try:
        import serial
        from serial.tools import list_ports
    except ImportError:
        raise SystemExit("pyserial kurulu degil. Once: source .venv/bin/activate  (ya da bash kurulum.sh)")
    import olcum_cihaz as oc

    print("Takili seri portlar:")
    portlar = list(list_ports.comports())
    for p in portlar:
        print(f"  {p.device:<20} {p.description}  [{p.hwid}]")
    if not portlar:
        print("  (hic yok) -> USB-C kablosunu kontrol edin; yalnizca sarj eden kablolar veri tasimaz.")
    port = args.port or oc.port_bul()
    print(f"\nKullanilacak port: {port}")
    with oc.port_ac(serial, port) as ser:
        print(f"Port acildi. {args.sure} sn icinde ayni etiketi {args.okuma} kez okutun (her seferinde tetige basin, isik sonene kadar tutun)...")
        bitis = time.time() + args.sure
        olcum_satiri = False
        gecerli = sorun = 0
        while time.time() < bitis:
            satir = ser.readline().decode("utf-8", "replace").strip()
            if not satir:
                continue
            print(f"  cihaz: {satir}")
            if satir.startswith("OLCUM;"):
                olcum_satiri = True
                parca = satir.split(";")
                if len(parca) == 6 and oc.siniflandir(parca[1], parca[4]) == oc.GEC_KOD:
                    sorun += 1
                    print("  -> Bu kod acik bir denemeye ait degil (sure -1). Kartta eski yazilim olabilir;\n"
                          "     danismaniniza haber verin.")
                    continue
                if len(parca) == 6 and parca[1] == "IPTAL":
                    print("  -> IPTAL: tetik, okuyucu kodu bulamadan birakildi (sayilmaz). Okuyucunun isigi sonene kadar basili tutun.")
                    continue
                if len(parca) == 6 and parca[1] == "GECERLI":
                    gecerli += 1
                    print(f"  -> GECERLI {gecerli}/{args.okuma}: {float(parca[4]) / 1000:.2f} sn (kaydedilmedi)")
                    if gecerli >= args.okuma:
                        break
                    continue
                sorun += 1
                print(f"  -> Sonuc {parca[1] if len(parca) > 1 else '?'}; kartin ekranindaki ikinci satiri "
                      "(or. 'Taninmayan kod', 'Farkli anahtar') not edin ve tekrar deneyin.")
        if gecerli >= args.okuma and not sorun:
            print(f"\nTAMAM: Baglanti calisiyor, kartta OLCUM yazilimi var; {gecerli} okumanin hepsi temiz GECERLI.")
            return 0
        if sorun:
            print(f"\nSORUN: {gecerli} GECERLI okumanin yaninda {sorun} GECERSIZ/denemesiz satir geldi. "
                  "Olcume BASLAMAYIN; bu ciktiyi danismaniniza gonderin.")
            return 1
        if olcum_satiri:
            print("\nBaglanti calisiyor ama GECERLI okuma gelmedi. Etiketi yaklastirip tekrar deneyin; "
                  "surekli GECERSIZ cikiyorsa danismaniniza haber verin.")
        else:
            print("\nCihazdan OLCUM satiri gelmedi. Olasi nedenler: kartta OLCUM yazilimi yuklu degil, "
                  "yanlis port, ya da tetige basilmadi. Danismaniniza haber verin.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
