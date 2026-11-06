"""Cihaz (PoC) okuma hizi ve ilk denemede okuma orani olcumu.

Hazirlik (bir kez):
  1. pip install pyserial
  2. cd firmware && pio run -e olcum -t upload      (kurye ile ayni yazilim + olcum kaydi)
  3. python tools/make_qr.py --csv tools/ornek_kargolar.csv   -> cikti/test_sayfasi.pdf %100 olcekle yazdirilir,
     QR'lar kesilip poşetlere yapistirilir (2, 3, 4, 5 cm)

Olcum protokolu (her kosul icin ayri calistirin):
  - Etiketi belirtilen mesafe ve aciyla tutun, tetige BIR KEZ basin ve sonuc gelene kadar basili tutun.
  - Sonuc (GECERLI / GECERSIZ / OKUNAMADI) gelince birakin; bu bir "deneme"dir. Ikinci basis yeni denemedir.
  - Tetigi sonuc gelmeden birakirsaniz deneme IPTAL sayilir ve oranlara katilmaz.
  - Her kosulda 60 deneme (5 etiket x 12). Basarisiz okumalar (OKUNAMADI, GECERSIZ) otomatik sayilir.

Kullanim:
  python tools/olcum_cihaz.py --plan                          # 6 kosulun durumu ve kalan komutlar
  python tools/olcum_cihaz.py --poset duz --qr-cm 2          # bir kosulu 60 denemeye tamamlar
  (diger secenekler: --port /dev/ttyACM0 [Linux] | /dev/cu.usbmodem101 [macOS] --mesafe 10 --aci 0 --isik ic --hedef 60)

Plan: QR 2 cm ve 5 cm x poset duz / kirisik / parlak = 6 kosul x 60 deneme = 360 deneme.
60 deneme: hic hata yoksa okuma oraninin %95 guvenle en az %95 oldugu gosterilebilir.
Her kosulda 5 farkli etiket (TR0001-TR0005) sirayla, her biri 12 kez okutulur.

Poset durumlari: duz | kirisik | parlak. "parlak": QR etiketinin onune saydam koli bandi cekilerek hazirlanir.
  python tools/olcum_cihaz.py --ozet          # tum kayitlarin kosul bazinda ozeti + rapora hazir tablo

Port bilinmiyorsa --port vermeyin; tek bir USB seri cihaz varsa kendisi bulur.
Kayitlar olcum_sonuclari/cihaz_olcumleri.csv dosyasina EKLENIR (onceki oturumlar silinmez).

Sure tanimlari (cihazin kendi saatiyle, mikro saniye cozunurlukle):
  tetik_kod_ms      : tetige basistan QR verisinin okuyucudan gelmeye baslamasina kadar (GM67'nin QR'i bulup cozmesi)
  tetik_ekran_ms    : tetige basistan alici bilgisinin ekrana cizilmesinin bitmesine kadar = "QR okuma suresi"
                      (kuryenin bekledigi sure; ozet tabloda saniye olarak verilir)
                      Not: yazilim, okuyucudan 60 ms veri gelmeyince okumayi bitmis sayar (FRAME_IDLE_MS);
                      bu bekleme bu sureye dahildir.
  cozme_us          : yalnizca AES-256-GCM cozme + dogrulama (ESP32-S3, 80 MHz)
"""
import argparse
import csv
import math
import statistics
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VARSAYILAN_CSV = ROOT / "olcum_sonuclari" / "cihaz_olcumleri.csv"
KOLONLAR = ["zaman", "oturum", "poset", "qr_cm", "mesafe_cm", "aci_derece", "isik", "deneme", "sonuc",
            "kod_bayt", "tetik_kod_ms", "tetik_ekran_ms", "cozme_us"]
SAYILAN = ("GECERLI", "GECERSIZ", "OKUNAMADI")   # IPTAL oranlara girmez
HEDEF = 60                                        # kosul basina deneme (0 hata -> tek yonlu %95 alt sinir >= %95)
PLAN = [(qr, poset) for qr in ("2", "5") for poset in ("duz", "kirisik", "parlak")]
POSET_ADI = {"duz": "Düz", "kirisik": "Kırışık", "parlak": "Parlak (saydam koli bandı)"}


GEC_KOD = "DENEMESIZ_KOD"


def siniflandir(sonuc, ekran):
    """Acik bir denemeye ait olmayan kod cercevesini ayirir (tetik_ekran_ms = -1 olan GECERLI/GECERSIZ).

    Cihaz bir denemeyi (GECERLI/GECERSIZ/OKUNAMADI/IPTAL) yazinca deneme saatini sifirlar. Ardindan
    gelen bir kod cercevesi hicbir basisa ait degildir; ikinci kez sayilmaz. 13.10.2026 yazilim
    duzeltmesinden (okuyucu ACK'sinin ayiklanmasi) sonra beklenmez; gorulurse ham satir CSV'de kalir.
    """
    if sonuc in ("GECERLI", "GECERSIZ"):
        try:
            if float(ekran) < 0:
                return GEC_KOD
        except ValueError:
            pass
    return sonuc


def port_bul():
    from serial.tools import list_ports
    adaylar = [p.device for p in list_ports.comports()
               if "usb" in p.device.lower() or "acm" in p.device.lower() or p.device.upper().startswith("COM")]
    if len(adaylar) == 1:
        return adaylar[0]
    raise SystemExit(f"Port bulunamadi ya da birden fazla: {adaylar}. --port ile belirtin "
                     "(Linux: /dev/ttyACM0, macOS: /dev/cu.usbmodem..., Windows: COM5).")


def port_ac(serial, port):
    """Seri portu acar; Linux'taki izin sorununu anlasilir bir mesajla bildirir."""
    try:
        return serial.Serial(port, 115200, timeout=1)
    except serial.SerialException as exc:
        if "Permission denied" in str(exc) or "Errno 13" in str(exc):
            raise SystemExit(f"{port} acilamadi: izin yok.\n"
                             "Linux'ta kullanicinizi seri port grubuna ekleyin, sonra oturumu kapatip acin:\n"
                             "  sudo usermod -aG dialout $USER     (Ubuntu/Debian/Mint/Fedora)\n"
                             "  sudo usermod -aG uucp $USER        (Arch/Manjaro)")
        if "busy" in str(exc).lower() or "Errno 16" in str(exc):
            raise SystemExit(f"{port} baska bir program tarafindan kullaniliyor (pio device monitor, Arduino IDE, "
                             "ModemManager?). Onu kapatin: sudo systemctl stop ModemManager")
        raise SystemExit(f"{port} acilamadi: {exc}")


def olc(args):
    try:
        import serial
    except ImportError:
        raise SystemExit("Once kurun: pip install pyserial")
    port = args.port or port_bul()
    yol = Path(args.out)
    yol.parent.mkdir(parents=True, exist_ok=True)
    yeni = not yol.exists()
    oturum = datetime.now().strftime("%Y%m%d_%H%M%S")

    onceki = kosul_sayisi(yol, args)
    if onceki >= args.hedef:
        raise SystemExit(f"Bu kosulda zaten {onceki} deneme var (hedef {args.hedef}). --plan ile durumu gorun.")
    print(f"Port {port} | poset={args.poset} qr={args.qr_cm} cm mesafe={args.mesafe} cm aci={args.aci} isik={args.isik}")
    if onceki:
        print(f"Bu kosulda onceki oturumlardan {onceki} deneme var; {args.hedef}'a tamamlaniyor.")
    print(f"{args.hedef - onceki} deneme bekleniyor. Tetige basin... (bitirmek icin Ctrl+C)\n")

    sayac = {k: 0 for k in SAYILAN + ("IPTAL",)}
    sureler = []
    deneme = onceki
    with port_ac(serial, port) as ser, open(yol, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=KOLONLAR)
        if yeni:
            w.writeheader()
        try:
            while deneme < args.hedef:
                satir = ser.readline().decode("utf-8", "replace").strip()
                if not satir.startswith("OLCUM;"):
                    continue
                parca = satir.split(";")
                if len(parca) != 6:
                    continue
                _, sonuc, bayt, ilk, ekran, coz = parca
                sonuc = siniflandir(sonuc, ekran)
                sayac[sonuc] = sayac.get(sonuc, 0) + 1
                if sonuc in SAYILAN:
                    deneme += 1
                w.writerow({"zaman": datetime.now().isoformat(timespec="seconds"), "oturum": oturum,
                            "poset": args.poset, "qr_cm": args.qr_cm, "mesafe_cm": args.mesafe, "aci_derece": args.aci,
                            "isik": args.isik, "deneme": deneme if sonuc in SAYILAN else "",
                            "sonuc": sonuc, "kod_bayt": bayt, "tetik_kod_ms": ilk,
                            "tetik_ekran_ms": ekran, "cozme_us": coz})
                f.flush()
                if sonuc == "GECERLI":
                    sureler.append(float(ekran))
                if sonuc == GEC_KOD:
                    print(f"{deneme:3d}/{args.hedef}  {sonuc}: acik denemeye ait olmayan kod, SAYILMADI. "
                          "Deney notlarina yazin; tekrar ederse danismaniniza haber verin.")
                    continue
                gecerli = sayac["GECERLI"]
                basarisiz = sayac["OKUNAMADI"] + sayac["GECERSIZ"]
                print(f"{deneme:3d}/{args.hedef}  {sonuc:9s}  ekrana {ekran:>7s} ms  cozme {coz:>5s} us"
                      f"   | bu oturum: basarili {gecerli}, basarisiz {basarisiz}")
        except KeyboardInterrupt:
            print("\nDurduruldu.")
        except serial.SerialException as exc:
            print(f"\nSeri baglanti koptu ({exc}). Kaydedilen denemeler korunuyor; kabloyu kontrol edip "
                  "ayni komutu yeniden calistirin, kaldigi yerden devam eder.")

    yeni = deneme - onceki
    if yeni:
        print(f"\nBu oturum: {yeni} deneme | basarili {sayac['GECERLI']} | okunamadi {sayac['OKUNAMADI']} | "
              f"gecersiz {sayac['GECERSIZ']} | iptal (sayilmadi) {sayac['IPTAL']}")
        print(f"Bu kosulda toplam: {deneme}/{args.hedef} deneme")
    if sureler:
        print(f"QR okuma suresi (tetikten ekrana): ortalama {statistics.fmean(sureler) / 1000:.2f} sn, "
              f"medyan {statistics.median(sureler) / 1000:.2f} sn")
    print(f"Kayit: {yol}")


def kayitlar(yol):
    if not Path(yol).exists():
        return []
    with open(yol, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def kosul_sayisi(yol, args):
    return sum(1 for r in kayitlar(yol)
               if r["sonuc"] in SAYILAN and r["poset"] == args.poset and r["qr_cm"] == str(args.qr_cm)
               and r["mesafe_cm"] == str(args.mesafe) and r["aci_derece"] == str(args.aci)
               and r["isik"] == args.isik)


def plan_goster(args):
    rr = kayitlar(args.out)
    print(f"Olcum plani: 2 boyut x 3 poset = {len(PLAN)} kosul, her biri {args.hedef} deneme "
          f"(toplam {len(PLAN) * args.hedef}). Mesafe {args.mesafe} cm, aci {args.aci}, isik {args.isik}.\n")
    print(f"{'QR':>4} {'Poset':<9} {'Deneme':>8} {'Basarili':>9} {'Okunamadi':>10} {'Gecersiz':>9}  Komut")
    for qr, poset in PLAN:
        k = [r for r in rr if r["poset"] == poset and r["qr_cm"] == qr and r["mesafe_cm"] == str(args.mesafe)
             and r["aci_derece"] == str(args.aci) and r["isik"] == args.isik and r["sonuc"] in SAYILAN]
        n = len(k)
        say = {s_: sum(r["sonuc"] == s_ for r in k) for s_ in SAYILAN}
        durum = "TAMAM" if n >= args.hedef else f"--poset {poset} --qr-cm {qr}"
        print(f"{qr + ' cm':>4} {poset:<9} {n:>4}/{args.hedef:<3} {say['GECERLI']:>9} {say['OKUNAMADI']:>10} "
              f"{say['GECERSIZ']:>9}  {durum}")


def cp_alt_sinir(k, n, alfa=0.05):
    """Clopper-Pearson tek yonlu alt sinir (k=n icin kapali form; aksi halde ikili arama)."""
    if n == 0:
        return float("nan")
    if k == 0:
        return 0.0
    if k == n:
        return alfa ** (1 / n)
    lo, hi = 0.0, 1.0
    for _ in range(60):   # P(X >= k | p) = alfa olan p
        p = (lo + hi) / 2
        kuyruk = sum(math.comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(k, n + 1))
        lo, hi = (lo, p) if kuyruk > alfa else (p, hi)
    return (lo + hi) / 2


def wilson(k, n, z=1.96):
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    d = 1 + z * z / n
    m = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (m - h, m + h)


def istat(x):
    """ms listesi -> saniye cinsinden ortalama, SS, medyan, p95 (2 ondalik)."""
    if not x:
        return "–", "–", "–", "–"
    s = sorted(v / 1000 for v in x)
    p95 = s[min(len(s) - 1, int(round(0.95 * (len(s) - 1))))]
    ss = statistics.stdev(s) if len(s) > 1 else 0.0
    return f"{statistics.fmean(s):.2f}", f"{ss:.2f}", f"{statistics.median(s):.2f}", f"{p95:.2f}"


def ozetle(args):
    yol = Path(args.out)
    if not yol.exists():
        raise SystemExit(f"Kayit yok: {yol}")
    with open(yol, newline="", encoding="utf-8") as f:
        satirlar = list(csv.DictReader(f))

    gruplar = {}
    for r in satirlar:
        anahtar = (float(r["qr_cm"]), ["duz", "kirisik", "parlak"].index(r["poset"])
                   if r["poset"] in ("duz", "kirisik", "parlak") else 9,
                   r["poset"], r["qr_cm"], r["mesafe_cm"], r["aci_derece"], r["isik"])
        gruplar.setdefault(anahtar, []).append(r)

    md = [f"# Cihaz Okuma Performansı ({datetime.now():%d.%m.%Y})", "",
          "Donanım: LilyGO T-Display-S3 (ESP32-S3, 80 MHz) + GM67 QR okuyucu. "
          "Süreler cihazın kendi saatiyle ölçülmüştür; yalnızca geçerli okumalar.", "",
          "| QR (cm) | Poşet | Mesafe (cm) | Açı (°) | Işık | Deneme | Başarılı | Okunamadı | Geçersiz | "
          "İlk denemede okuma | %95 GA (Wilson) | Tek yönlü %95 alt sınır | "
          "QR okuma süresi ort. (sn) | SS (sn) | Medyan (sn) | p95 (sn) | Çözme ort. (µs) |",
          "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    tum_ekran, tum_coz, tum_k, tum_n, tum_ok, tum_gs = [], [], 0, 0, 0, 0
    for (_, _, poset, qr_cm, mesafe, aci, isik), rr in sorted(gruplar.items()):
        sayilan = [r for r in rr if r["sonuc"] in SAYILAN]
        gecerli = [r for r in sayilan if r["sonuc"] == "GECERLI"]
        n, k = len(sayilan), len(gecerli)
        if n == 0:
            continue
        ekran = [float(r["tetik_ekran_ms"]) for r in gecerli if float(r["tetik_ekran_ms"]) >= 0]
        coz = [float(r["cozme_us"]) for r in gecerli if float(r["cozme_us"]) >= 0]
        alt, ust = wilson(k, n)
        o, ss, med, p95 = istat(ekran)
        okunamadi = sum(r["sonuc"] == "OKUNAMADI" for r in sayilan)
        gecersiz = sum(r["sonuc"] == "GECERSIZ" for r in sayilan)
        tum_ok += okunamadi
        tum_gs += gecersiz
        md.append(f"| {qr_cm} | {POSET_ADI.get(poset, poset)} | {mesafe} | {aci} | {isik} | {n} | {k} | {okunamadi} | "
                  f"{gecersiz} | %{100 * k / n:.1f} | %{100 * alt:.1f}–{100 * ust:.1f} | %{100 * cp_alt_sinir(k, n):.1f} | "
                  f"{o} | {ss} | {med} | {p95} | "
                  f"{(statistics.fmean(coz) if coz else float('nan')):.0f} |")
        tum_ekran += ekran
        tum_coz += coz
        tum_k += k
        tum_n += n
    if tum_n:
        alt, ust = wilson(tum_k, tum_n)
        o, ss, med, p95 = istat(tum_ekran)
        md.append(f"| **Toplam** | | | | | {tum_n} | {tum_k} | {tum_ok} | {tum_gs} | %{100 * tum_k / tum_n:.1f} | "
                  f"%{100 * alt:.1f}–{100 * ust:.1f} | %{100 * cp_alt_sinir(tum_k, tum_n):.1f} | {o} | {ss} | {med} | {p95} | "
                  f"{(statistics.fmean(tum_coz) if tum_coz else float('nan')):.0f} |")
    iptal = sum(r["sonuc"] == "IPTAL" for r in satirlar)
    gec = sum(r["sonuc"] == GEC_KOD for r in satirlar)
    md += ["", "Başarısız okuma = Okunamadı (5 sn içinde kod okunamadı) + Geçersiz (kod okundu ama doğrulanamadı). "
           "Her tetik basışı ayrı bir denemedir; başarısız denemeden sonraki basış yeni deneme sayılır.",
           f"İptal edilen deneme (tetik sonuçtan önce bırakıldı, orana katılmadı): {iptal}.",
           f"Açık bir denemeye ait olmayan kod çerçevesi (orana katılmadı; yazılım düzeltmesinden sonra 0 beklenir): {gec}.",
           "Tek yönlü %95 alt sınır (Clopper-Pearson): gerçek okuma oranının %95 güvenle en az bu değer olduğu.",
           "Hedefler (proje notları): okuma süresi < 1 sn; ilk denemede okuma ≥ %95."]
    cikti = yol.with_name("cihaz_tablo.md")
    cikti.write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))
    print(f"\nTablo: {cikti}")


def main():
    ap = argparse.ArgumentParser(description="Kurye QR cihazi okuma olcumu")
    ap.add_argument("--port", help="seri port (or. /dev/ttyACM0, /dev/cu.usbmodem101, COM5)")
    ap.add_argument("--poset", default="duz",
                    help="duz | kirisik | parlak (parlak = etiketin onune saydam koli bandi cekilmis)")
    ap.add_argument("--qr-cm", dest="qr_cm", default="3", help="okutulan QR'in boyutu, cm (make_qr.py --boyutlar)")
    ap.add_argument("--mesafe", default="10", help="cm")
    ap.add_argument("--aci", default="0", help="derece")
    ap.add_argument("--isik", default="ic", help="ic | dis | los ...")
    ap.add_argument("--hedef", type=int, default=HEDEF,
                    help="kosul basina toplam deneme (varsayilan 60; onceki oturumlar sayilir, kalan kadar istenir)")
    ap.add_argument("--plan", action="store_true", help="olcum planinin durumunu goster (6 kosul)")
    ap.add_argument("--out", default=str(VARSAYILAN_CSV))
    ap.add_argument("--ozet", action="store_true", help="olcum yapma, kayitlari ozetle")
    args = ap.parse_args()
    if args.plan:
        plan_goster(args)
    elif args.ozet:
        ozetle(args)
    else:
        olc(args)


if __name__ == "__main__":
    sys.exit(main())
