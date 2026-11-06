"""Bilgisayar tarafi performans ve tutarlilik olcumu (TUBITAK 2209-A, Faaliyet 4).

Olculenler (her biri ayri ayri, milisaniye):
  sifreleme   : kq.encrypt()  -> kargo bilgisinin sifreli QR metnine donusturulmesi
  qr_uretimi  : QR matrisinin ve PNG goruntusunun uretilmesi (diske yazmadan)
  cozme       : kq.decrypt()  -> QR metninin anahtarla cozulmesi ve dogrulanmasi
  qr_okuma    : PNG goruntusunden QR'in yazilimla okunmasi (istege bagli: --opencv)

Tutarlilik testleri:
  dogruluk    : cozulen bilgi, sifrelenen bilgiyle birebir ayni mi
  sahte_kod   : sifreli metinde rastgele 1 bit degistirilince kod reddediliyor mu
  yanlis_anahtar : baska bir anahtarla cozmeye calisilinca kod reddediliyor mu

Uc veri uzunlugu denenir: kisa, orta (tipik bir adres) ve uzun (alan sinirlarinin tamami, 276 bayt).
Olcum gercek anahtari KULLANMAZ; her calismada gecici rastgele bir anahtar uretilir.

Kullanim (kurye-qr-poc 2 klasorunde):
  python tools/olcum_pc.py                 # her uzunluk icin 1000 tekrar
  python tools/olcum_pc.py --tekrar 5000   # daha fazla tekrar
Ciktilar: olcum_sonuclari/ klasorune ham veri (CSV), ozet (CSV) ve rapora hazir tablo (MD).
"""
import argparse
import csv
import gc
import io
import json
import os
import platform
import random
import statistics
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

import qrcode

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kq import FIELD_LIMITS, ROOT, decrypt, encrypt  # noqa: E402

KEY_ID = 1

# Turkce karakterler UTF-8'de 2 bayt tutar; alan sinirlari bayt cinsindendir.
VERILER = {
    "kisa": ("TR0001", "Ali Can", "Soke/Aydin", "0555 000 00 01", "Ahmet Kaya"),
    "orta": ("TR0002", "Mehmet Öztürk",
             "Türkmen Mah. Atatürk Bulv. No:118 D:7 Kuşadası/Aydın", "0555 000 00 02",
             "Ege Örnek Tekstil Ltd."),
    "uzun": ("T" * FIELD_LIMITS["id"], "A" * FIELD_LIMITS["ad"],
             "B" * FIELD_LIMITS["adres"], "0" * FIELD_LIMITS["telefon"], "G" * FIELD_LIMITS["gonderici"]),
}


def qr_png(text):
    qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=10, border=4)
    qr.add_data(text)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue(), qr.version


def zaman(fn, *args):
    t0 = time.perf_counter_ns()
    out = fn(*args)
    return out, (time.perf_counter_ns() - t0) / 1e6


def bit_boz(text):
    """Sifreli metindeki rastgele bir baytin rastgele bir bitini degistirir (base64url korunur)."""
    import base64
    raw = bytearray(base64.urlsafe_b64decode(text + "=" * (-len(text) % 4)))
    i = random.randrange(2, len(raw))          # basliktan (surum, anahtar no) sonrasi
    raw[i] ^= 1 << random.randrange(8)
    return base64.urlsafe_b64encode(bytes(raw)).rstrip(b"=").decode("ascii")


def ozet(ms):
    s = sorted(ms)
    p95 = s[min(len(s) - 1, int(round(0.95 * (len(s) - 1))))]
    return {
        "n": len(s),
        "ortalama_ms": statistics.fmean(s),
        "ss_ms": statistics.stdev(s) if len(s) > 1 else 0.0,
        "medyan_ms": statistics.median(s),
        "p95_ms": p95,
        "min_ms": s[0],
        "maks_ms": s[-1],
    }


def _oku(yol):
    try:
        return Path(yol).read_text(errors="replace").strip()
    except OSError:
        return ""


def _komut(*k):
    try:
        return subprocess.run(k, capture_output=True, text=True, timeout=5).stdout.strip()
    except Exception:
        return ""


def makine_bilgisi():
    """Olcum bilgisayarinin modeli, islemcisi, bellegi ve guc durumu (Linux, macOS, Windows).

    guc: "adaptor" | "pil" | "pil yok (masaustu / sanal makine)" | "bilinmiyor"
    """
    sistem = platform.system()
    b = {"model": "", "islemci": "", "cekirdek_fiziksel": None, "cekirdek_mantiksal": os.cpu_count(),
         "bellek_gb": None, "isletim_sistemi_adi": "", "guc": "bilinmiyor", "guc_profili": ""}
    if sistem == "Linux":
        gecersiz = ("", "none", "not applicable", "to be filled by o.e.m.", "default string", "system product name")
        parcalar = [_oku(f"/sys/class/dmi/id/{a}") for a in ("sys_vendor", "product_name", "product_version")]
        b["model"] = " ".join(p for p in parcalar if p.lower() not in gecersiz) or _oku("/proc/device-tree/model")
        cpu = _oku("/proc/cpuinfo")
        for satir in cpu.splitlines():
            if satir.lower().startswith(("model name", "hardware", "cpu model")):
                b["islemci"] = satir.split(":", 1)[1].strip()
                break
        if not b["islemci"]:
            for satir in _komut("lscpu").splitlines():
                if satir.lower().startswith("model name"):
                    b["islemci"] = satir.split(":", 1)[1].strip()
                    break
        cekirdekler, fiz = set(), None
        for satir in cpu.splitlines():
            if satir.startswith("physical id"):
                fiz = satir.split(":", 1)[1].strip()
            elif satir.startswith("core id"):
                cekirdekler.add((fiz, satir.split(":", 1)[1].strip()))
        b["cekirdek_fiziksel"] = len(cekirdekler) or None
        for satir in _oku("/proc/meminfo").splitlines():
            if satir.startswith("MemTotal"):
                b["bellek_gb"] = round(int(satir.split()[1]) / 1024 ** 2, 1)
        try:
            b["isletim_sistemi_adi"] = platform.freedesktop_os_release().get("PRETTY_NAME", "")
        except (OSError, AttributeError):
            pass
        adaptor, pil = None, False
        for d in Path("/sys/class/power_supply").glob("*"):
            tur = _oku(d / "type")
            if tur == "Mains":
                adaptor = (adaptor or False) or _oku(d / "online") == "1"
            elif tur == "Battery" and _oku(d / "scope") != "Device":   # fare/klavye pilleri haric
                pil = True
                if adaptor is None and _oku(d / "status") == "Discharging":
                    adaptor = False
        if adaptor is True:
            b["guc"] = "adaptor"
        elif adaptor is False and pil:
            b["guc"] = "pil"
        elif not pil:
            b["guc"] = "pil yok (masaustu / sanal makine)"
        profil = _komut("powerprofilesctl", "get")
        yonetici = _oku("/sys/devices/system/cpu/cpu0/cpufreq/scaling_governor")
        b["guc_profili"] = ", ".join(x for x in (f"powerprofiles={profil}" if profil else "",
                                                 f"governor={yonetici}" if yonetici else "") if x)
    elif sistem == "Darwin":
        b["model"] = _komut("sysctl", "-n", "hw.model")
        b["islemci"] = _komut("sysctl", "-n", "machdep.cpu.brand_string")
        try:
            b["cekirdek_fiziksel"] = int(_komut("sysctl", "-n", "hw.physicalcpu"))
            b["bellek_gb"] = round(int(_komut("sysctl", "-n", "hw.memsize")) / 1024 ** 3, 1)
        except ValueError:
            pass
        b["isletim_sistemi_adi"] = f"macOS {platform.mac_ver()[0]}"
        batt = _komut("pmset", "-g", "batt")
        b["guc"] = "adaptor" if "AC Power" in batt else ("pil" if "Battery Power" in batt else "bilinmiyor")
        b["guc_profili"] = "lowpowermode=" + (_komut("pmset", "-g").split("lowpowermode")[-1].split()[0]
                                              if "lowpowermode" in _komut("pmset", "-g") else "?")
    else:
        b["islemci"] = platform.processor()
        b["isletim_sistemi_adi"] = f"{sistem} {platform.release()}"
    if not b["islemci"]:
        b["islemci"] = platform.processor() or platform.machine()
    return b


def makine_satiri(m):
    cek = f"{m['cekirdek_fiziksel']} fiziksel / {m['cekirdek_mantiksal']} mantıksal çekirdek" \
        if m["cekirdek_fiziksel"] else f"{m['cekirdek_mantiksal']} mantıksal çekirdek"
    return (f"{m['model'] or 'model bilinmiyor'} · {m['islemci']} · {cek} · "
            f"{m['bellek_gb'] if m['bellek_gb'] is not None else '?'} GB RAM · {m['isletim_sistemi_adi']} · "
            f"güç: {m['guc']}" + (f" ({m['guc_profili']})" if m["guc_profili"] else ""))


def _surum(paket):
    try:
        from importlib.metadata import version
        return version(paket)
    except Exception:
        return "?"


def ortam_bilgisi(cv2_var, makine):
    import cryptography
    bilgi = {
        "tarih": datetime.now().isoformat(timespec="seconds"),
        "isletim_sistemi": platform.platform(),
        "islemci": makine["islemci"],
        "makine": makine,
        "python": platform.python_version(),
        "cryptography": cryptography.__version__,
        "qrcode": getattr(qrcode, "__version__", None) or _surum("qrcode"),
    }
    try:
        import PIL
        bilgi["pillow"] = PIL.__version__
    except Exception:
        pass
    if cv2_var:
        import cv2
        bilgi["opencv"] = cv2.__version__
    return bilgi


def main():
    ap = argparse.ArgumentParser(description="Sifreli kargo QR performans olcumu (bilgisayar)")
    ap.add_argument("--tekrar", type=int, default=1000, help="her uzunluk icin tekrar sayisi")
    ap.add_argument("--isinma", type=int, default=50, help="olcume katilmayan isinma turu")
    ap.add_argument("--out", default=str(ROOT / "olcum_sonuclari"))
    ap.add_argument("--tohum", type=int, default=2209, help="rastgelelik tohumu (tekrarlanabilirlik)")
    ap.add_argument("--opencv", action="store_true",
                    help="QR'in goruntuden yazilimla okunmasini da olc (opencv-python gerekir). "
                         "Bu, OpenCV'nin dedektorunu olcer, cihazdaki GM67'yi degil; raporda ana metrik yapmayin.")
    args = ap.parse_args()

    random.seed(args.tohum)
    cv2_var = False
    if args.opencv:
        try:
            import cv2
            import numpy as np
            dedektor = cv2.QRCodeDetector()
            cv2_var = True
        except ImportError:
            print("Not: opencv-python kurulu degil; 'qr_okuma' olcumu atlanacak.")

    makine = makine_bilgisi()
    print(f"Ölçüm bilgisayarı: {makine_satiri(makine)}")
    if makine["guc"] == "pil":
        print("\n!!! UYARI: Bilgisayar pille çalışıyor. Raporlanacak ölçüm adaptör takılıyken alınmalı.\n"
              "!!! Adaptörü takıp bu komutu yeniden çalıştırın (bu çalıştırma da kaydedilir ama kullanılmaz).\n",
              flush=True)

    key = os.urandom(32)
    baska_key = os.urandom(32)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    damga = datetime.now().strftime("%Y%m%d_%H%M%S")

    ham = []
    tutarlilik = {}
    qr_surumleri = {}

    for ad, alanlar in VERILER.items():
        acik_bayt = len("|".join(alanlar).encode("utf-8"))
        print(f"[{ad}] {acik_bayt} bayt acik metin, {args.tekrar} tekrar ...", flush=True)

        for _ in range(args.isinma):   # isinma: onbellek ve kutuphane yuklemesi olcume girmesin
            t = encrypt(key, KEY_ID, *alanlar)
            decrypt(key, KEY_ID, t)
            qr_png(t)

        dogru = sahte_red = anahtar_red = okuma_dogru = 0
        gc.disable()
        try:
            for i in range(args.tekrar):
                metin, t_sif = zaman(encrypt, key, KEY_ID, *alanlar)
                (png, surum), t_qr = zaman(qr_png, metin)
                sonuc, t_coz = zaman(decrypt, key, KEY_ID, metin)
                satir = {"veri": ad, "acik_bayt": acik_bayt, "qr_metin_karakter": len(metin),
                         "qr_surum": surum, "tekrar": i + 1, "sifreleme_ms": t_sif,
                         "qr_uretimi_ms": t_qr, "cozme_ms": t_coz}
                qr_surumleri[ad] = surum

                if cv2_var:
                    img = cv2.imdecode(np.frombuffer(png, np.uint8), cv2.IMREAD_GRAYSCALE)
                    (okunan, _, _), t_oku = zaman(dedektor.detectAndDecode, img)
                    satir["qr_okuma_ms"] = t_oku
                    okuma_dogru += okunan == metin

                dogru += tuple(sonuc[k] for k in ("id", "ad", "adres", "telefon", "gonderici")) == alanlar
                try:
                    decrypt(key, KEY_ID, bit_boz(metin))
                except ValueError:
                    sahte_red += 1
                try:
                    decrypt(baska_key, KEY_ID, metin)
                except ValueError:
                    anahtar_red += 1
                ham.append(satir)
        finally:
            gc.enable()

        tutarlilik[ad] = {"dogruluk": dogru, "sahte_kod_reddi": sahte_red,
                          "yanlis_anahtar_reddi": anahtar_red, "n": args.tekrar}
        if cv2_var:
            tutarlilik[ad]["yazilimla_qr_okuma_dogru"] = okuma_dogru

    # --- dosyalar
    alanlar_ham = list(ham[0].keys())
    with open(out / f"pc_ham_{damga}.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=alanlar_ham)
        w.writeheader()
        w.writerows(ham)

    islemler = [("sifreleme_ms", "Şifreleme"), ("qr_uretimi_ms", "QR görüntüsü üretimi"),
                ("cozme_ms", "Çözme ve doğrulama")]
    if cv2_var:
        islemler.append(("qr_okuma_ms", "QR'ın görüntüden okunması (yazılım)"))

    ozet_satirlari = []
    for ad in VERILER:
        for kol, etiket in islemler:
            o = ozet([r[kol] for r in ham if r["veri"] == ad])
            ozet_satirlari.append({"veri": ad, "acik_bayt": next(r["acik_bayt"] for r in ham if r["veri"] == ad),
                                   "qr_surum": qr_surumleri[ad], "islem": etiket, **o})
    with open(out / f"pc_ozet_{damga}.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(ozet_satirlari[0].keys()))
        w.writeheader()
        w.writerows(ozet_satirlari)

    ortam = ortam_bilgisi(cv2_var, makine)
    ortam.update({"tekrar": args.tekrar, "isinma": args.isinma, "tohum": args.tohum,
                  "zamanlayici": "time.perf_counter_ns, olcum sirasinda gc kapali"})
    (out / f"pc_ortam_{damga}.json").write_text(json.dumps(ortam, indent=2, ensure_ascii=False))

    # --- rapora hazir tablo
    veri_adi = {"kisa": "Kısa", "orta": "Orta", "uzun": "Uzun"}
    md = [f"# Performans Metrikleri Tablosu ({ortam['tarih']})", "",
          f"Ölçüm bilgisayarı: {makine_satiri(makine)}", ""]
    if makine["guc"] == "pil":
        md += ["**UYARI: Bu ölçüm pille alındı; raporda kullanılmamalı. Adaptörle yeniden alın.**", ""]
    md += [f"Ortam: {ortam['islemci']}, {ortam['isletim_sistemi']}, Python {ortam['python']}, "
          f"cryptography {ortam['cryptography']}. Her satır {args.tekrar} tekrar "
          f"({args.isinma} ısınma turu hariç).", "",
          "| Veri uzunluğu | İşlem | Ortalama (ms) | SS (ms) | Medyan (ms) | p95 (ms) | Maks. (ms) |",
          "| --- | --- | --- | --- | --- | --- | --- |"]
    for o in ozet_satirlari:
        md.append(f"| {veri_adi[o['veri']]} ({o['acik_bayt']} bayt, QR sürüm {o['qr_surum']}) | {o['islem']} | "
                  f"{o['ortalama_ms']:.3f} | {o['ss_ms']:.3f} | {o['medyan_ms']:.3f} | "
                  f"{o['p95_ms']:.3f} | {o['maks_ms']:.3f} |")
    md += ["", "## Tutarlılık testleri", "",
           "| Veri uzunluğu | Doğru çözme | Bit değiştirilmiş kodun reddi | Yanlış anahtarla reddi |"
           + (" Yazılımla QR okuma |" if cv2_var else ""),
           "| --- | --- | --- | ---" + (" | --- |" if cv2_var else " |")]
    for ad, t in tutarlilik.items():
        n = t["n"]
        satir = (f"| {veri_adi[ad]} | {t['dogruluk']}/{n} | {t['sahte_kod_reddi']}/{n} | "
                 f"{t['yanlis_anahtar_reddi']}/{n} |")
        if cv2_var:
            satir += f" {t['yazilimla_qr_okuma_dogru']}/{n} |"
        md.append(satir)
    (out / f"pc_tablo_{damga}.md").write_text("\n".join(md) + "\n", encoding="utf-8")

    print("\n".join(md))
    print(f"\nDosyalar: {out}/pc_*_{damga}.*")


if __name__ == "__main__":
    main()
