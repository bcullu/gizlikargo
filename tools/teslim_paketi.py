"""Olcumler bitince danismana gonderilecek TEK dosyayi hazirlar.

  python tools/teslim_paketi.py

Yaptiklari:
  1. tools/rapor_paketi.py'yi calistirir (OLCUM_SONUCLARI.md + SHA-256 ozetleri).
  2. Teslim kontrollerini yapar ve olcum_sonuclari/TESLIM_KONTROL.md dosyasina yazar:
     bilgisayar olcumu var mi / adaptorle mi alindi, 6 kosul x 60 deneme tamam mi,
     tek olcum ortami mi, deney notlari dolduruldu mu, fotograf var mi, etiket PDF'i degismemis mi.
  3. olcum_sonuclari/ klasorunun tamamini GizliKargo_PoC2_Teslim_<tarih>.zip olarak paketler.

Kontrollerden biri tutmasa da paket uretilir (eksik teslim de gorulebilsin), ama ekranda acikca yazar.
Ham veriye dokunmaz.
"""
import hashlib
import json
import subprocess
import sys
import zipfile
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import olcum_cihaz as oc  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
KLASOR = ROOT / "olcum_sonuclari"
FOTO_UZANTI = {".jpg", ".jpeg", ".png", ".heic", ".webp"}
DOLDUR = "‹doldur›"


def sha256(yol):
    h = hashlib.sha256()
    with open(yol, "rb") as f:
        for parca in iter(lambda: f.read(65536), b""):
            h.update(parca)
    return h.hexdigest()


def kontroller():
    sonuc = []   # (gecti_mi, baslik, ayrinti)

    # 1. Bilgisayar olcumu
    tablolar = sorted(KLASOR.glob("pc_tablo_*.md"))
    if not tablolar:
        sonuc.append((False, "Bilgisayar ölçümü", "yapılmamış: python tools/olcum_pc.py"))
    else:
        damga = tablolar[-1].stem.replace("pc_tablo_", "")
        ortam_yol = KLASOR / f"pc_ortam_{damga}.json"
        makine = json.loads(ortam_yol.read_text(encoding="utf-8")).get("makine", {}) if ortam_yol.exists() else {}
        guc = makine.get("guc", "bilinmiyor")
        ayrinti = (f"en son çalıştırma {damga}; {makine.get('model') or 'model bilinmiyor'} · "
                   f"{makine.get('islemci', '?')} · güç: {guc}")
        sonuc.append((guc != "pil", "Bilgisayar ölçümü (adaptörle)",
                      ayrinti + ("  → PİLLE ALINMIŞ, adaptörle yeniden çalıştırın" if guc == "pil" else "")))

    # 2. Cihaz olcumu
    satirlar = oc.kayitlar(oc.VARSAYILAN_CSV)
    if not satirlar:
        sonuc.append((False, "Cihaz ölçümü", "kayıt yok"))
    else:
        eksikler = []
        for qr, poset in oc.PLAN:
            n = sum(r["sonuc"] in oc.SAYILAN and r["qr_cm"] == qr and r["poset"] == poset for r in satirlar)
            if n != oc.HEDEF:
                eksikler.append(f"{qr} cm {poset}: {n}/{oc.HEDEF}")
        sonuc.append((not eksikler, "Cihaz ölçümü: 6 koşul × 60",
                      "hepsi tamam" if not eksikler else "eksik/fazla: " + "; ".join(eksikler)))
        ortamlar = sorted({(r["mesafe_cm"], r["aci_derece"], r["isik"]) for r in satirlar})
        sonuc.append((len(ortamlar) == 1, "Tek ölçüm ortamı (mesafe/açı/ışık)",
                      ", ".join("/".join(o) for o in ortamlar)))
        iptal = sum(r["sonuc"] == "IPTAL" for r in satirlar)
        sonuc.append((True, "İptal edilen basış (bilgi)", f"{iptal} (oranlara girmez)"))

    # 3. Deney notlari
    notlar = KLASOR / "deney_notlari.md"
    if not notlar.exists():
        sonuc.append((False, "Deney notları", "deney_notlari.md yok"))
    else:
        bos = notlar.read_text(encoding="utf-8").count(DOLDUR)
        sonuc.append((bos == 0, "Deney notları dolduruldu", "tamam" if bos == 0 else f"{bos} alan boş ({DOLDUR})"))

    # 4. Fotograflar
    fotolar = [p for p in (KLASOR / "fotograflar").glob("*") if p.suffix.lower() in FOTO_UZANTI]
    sonuc.append((len(fotolar) >= 4, "Fotoğraflar (en az 4)", f"{len(fotolar)} fotoğraf"))

    # 5. Etiket PDF'i
    beklenen_yol = ROOT / "etiketler" / "test_sayfasi.sha256"
    pdf = ROOT / "etiketler" / "test_sayfasi.pdf"
    if beklenen_yol.exists() and pdf.exists():
        beklenen = beklenen_yol.read_text().split()[0]
        gercek = sha256(pdf)
        sonuc.append((beklenen == gercek, "Etiket PDF'i değişmemiş", gercek[:16] + "…"))
    else:
        sonuc.append((False, "Etiket PDF'i değişmemiş", "etiketler/test_sayfasi.pdf ya da .sha256 bulunamadı"))
    return sonuc


def main():
    KLASOR.mkdir(parents=True, exist_ok=True)
    (KLASOR / "fotograflar").mkdir(exist_ok=True)

    print("1/3 Rapor dosyası üretiliyor (rapor_paketi.py) ...")
    r = subprocess.run([sys.executable, str(ROOT / "tools" / "rapor_paketi.py")], capture_output=True, text=True)
    print(r.stdout.strip() or r.stderr.strip())
    if r.returncode != 0:
        print("rapor_paketi.py hata verdi; yukarıdaki çıktıyı danışmanınıza gönderin.")

    print("\n2/3 Teslim kontrolleri ...")
    k = kontroller()
    simdi = datetime.now()
    md = ["# PoC-2 Teslim Kontrolü", "",
          f"Oluşturma: {simdi:%d.%m.%Y %H:%M} · Üreten: `tools/teslim_paketi.py`", "",
          "| Durum | Kontrol | Ayrıntı |", "| --- | --- | --- |"]
    for gecti, baslik, ayrinti in k:
        md.append(f"| {'✔' if gecti else '✘'} | {baslik} | {ayrinti} |")
        print(f"  [{'TAMAM' if gecti else 'EKSIK'}] {baslik}: {ayrinti}")
    eksik = sum(not g for g, _, _ in k)
    md += ["", f"Sonuç: {'bütün kontroller geçti.' if not eksik else f'{eksik} kontrol geçmedi.'}"]
    (KLASOR / "TESLIM_KONTROL.md").write_text("\n".join(md) + "\n", encoding="utf-8")

    print("\n3/3 Paketleniyor ...")
    paket = ROOT / f"GizliKargo_PoC2_Teslim_{simdi:%Y%m%d_%H%M}.zip"
    with zipfile.ZipFile(paket, "w", zipfile.ZIP_DEFLATED) as z:
        for p in sorted(KLASOR.rglob("*")):
            if p.is_file() and p.suffix.lower() != ".zip" and not p.name.startswith("."):
                z.write(p, Path("olcum_sonuclari") / p.relative_to(KLASOR))
        sha_yol = ROOT / "etiketler" / "test_sayfasi.sha256"
        if sha_yol.exists():
            z.write(sha_yol, "olcum_sonuclari/etiket_pdf.sha256")
    boyut = paket.stat().st_size / 1024 ** 2
    print(f"\nTeslim paketi: {paket}  ({boyut:.1f} MB)")
    if eksik:
        print(f"UYARI: {eksik} kontrol geçmedi (olcum_sonuclari/TESLIM_KONTROL.md). "
              "Tamamlayabiliyorsanız tamamlayıp bu komutu yeniden çalıştırın; tamamlayamıyorsanız "
              "paketi yine de gönderin ve nedenini deney notlarına yazın.")
    else:
        print("Bütün kontroller geçti. Bu .zip dosyasını danışmanınıza gönderin.")


if __name__ == "__main__":
    main()
