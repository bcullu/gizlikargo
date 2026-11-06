"""Olcum sonuclarini rapor yazimi icin tek dosyada toplar.

  python tools/rapor_paketi.py

Uretir (olcum_sonuclari/ klasorunde):
  OLCUM_SONUCLARI.md          rapora girecek her sey tek dosyada (Claude'a verilecek dosya budur)
  olcum_paketi_<tarih>.zip    bu dosya + tum ham veriler (yedek / rapor eki icin)

Icerik:
  1. Bilgisayar olcumu (olcum_pc.py): en son calismanin tablosu + ortam bilgisi
  2. Cihaz olcumu (olcum_cihaz.py): kosul bazinda tablo, plan tamamlanma kontrolu, protokol notlari
  3. Ham dosyalarin listesi ve SHA-256 ozetleri (verinin sonradan degismedigini gostermek icin)

Ham veriye dokunmaz; yalnizca okur ve yeni dosyalar yazar.
"""
import argparse
import csv
import hashlib
import json
import sys
import zipfile
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import olcum_cihaz as oc  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
KLASOR = ROOT / "olcum_sonuclari"


def sha256(yol):
    h = hashlib.sha256()
    with open(yol, "rb") as f:
        for parca in iter(lambda: f.read(65536), b""):
            h.update(parca)
    return h.hexdigest()


def en_yeni(desen):
    dosyalar = sorted(KLASOR.glob(desen))
    return dosyalar[-1] if dosyalar else None


def pc_bolumu():
    tablo = en_yeni("pc_tablo_*.md")
    if not tablo:
        return ["## 1. Bilgisayar ölçümü (öneride söz verilen, Faaliyet 4)", "",
                "**YAPILMADI.** Çalıştırın: `python tools/olcum_pc.py`", ""], []
    damga = tablo.stem.replace("pc_tablo_", "")
    ortam = KLASOR / f"pc_ortam_{damga}.json"
    satirlar = ["## 1. Bilgisayar ölçümü (öneride söz verilen, Faaliyet 4)", "",
                f"Kaynak: `{tablo.name}` (en son çalıştırma; toplam {len(list(KLASOR.glob('pc_tablo_*.md')))} çalıştırma bulundu)", ""]
    icerik = tablo.read_text(encoding="utf-8").splitlines()
    satirlar += [("#" + s) if s.startswith("#") else s for s in icerik]   # basliklari bir kademe indir
    if ortam.exists():
        satirlar += ["", "Ortam bilgisi:", "```json", ortam.read_text(encoding="utf-8").strip(), "```"]
    ilgili = [p for p in KLASOR.glob(f"pc_*_{damga}.*")]
    return satirlar + [""], ilgili


def cihaz_bolumu(csv_yol, hedef):
    if not csv_yol.exists():
        return ["## 2. Cihaz ölçümü (isteğe bağlı, §3.4)", "", "**YAPILMADI.** Bkz. deney planı.", ""], []
    satirlar = oc.kayitlar(csv_yol)
    # ozet tablosunu olcum_cihaz.py ile ayni kodla uret
    args = argparse.Namespace(out=str(csv_yol), hedef=hedef)
    tampon = sys.stdout
    try:
        sys.stdout = open("/dev/null" if sys.platform != "win32" else "NUL", "w")
        oc.ozetle(args)
    finally:
        sys.stdout.close()
        sys.stdout = tampon
    tablo = csv_yol.with_name("cihaz_tablo.md").read_text(encoding="utf-8").splitlines()

    # plan tamamlanma kontrolu
    kontrol = ["", "### Plan tamamlanma kontrolü", "",
               "| QR | Poşet | Deneme | Hedef | Durum | Oturum sayısı | İptal |", "| --- | --- | --- | --- | --- | --- | --- |"]
    eksik = 0
    for qr, poset in oc.PLAN:
        rr = [r for r in satirlar if r["qr_cm"] == qr and r["poset"] == poset]
        n = sum(r["sonuc"] in oc.SAYILAN for r in rr)
        iptal = sum(r["sonuc"] == "IPTAL" for r in rr)
        durum = "tamam" if n == hedef else ("FAZLA" if n > hedef else f"EKSİK ({hedef - n})")
        eksik += n < hedef
        kontrol.append(f"| {qr} cm | {oc.POSET_ADI.get(poset, poset)} | {n} | {hedef} | {durum} | "
                       f"{len({r['oturum'] for r in rr})} | {iptal} |")
    plan_disi = sorted({(r["qr_cm"], r["poset"]) for r in satirlar} - set(oc.PLAN))
    ortamlar = sorted({(r["mesafe_cm"], r["aci_derece"], r["isik"]) for r in satirlar})
    notlar = ["", "### Protokol notları", ""]
    notlar.append(f"- Plan durumu: {'6 koşulun hepsi tamamlandı.' if not eksik else f'{eksik} koşul eksik; rapor yazılmadan önce tamamlanmalı.'}")
    notlar.append(f"- Ölçüm ortamları (mesafe cm, açı °, ışık): {', '.join('/'.join(o) for o in ortamlar)}"
                  + ("  ⚠ birden fazla ortam: koşullar karşılaştırılırken dikkat" if len(ortamlar) > 1 else ""))
    if plan_disi:
        notlar.append(f"- Plan dışı kayıtlar (rapora girmez): {', '.join(f'{q} cm {p}' for q, p in plan_disi)}")
    zamanlar = sorted(r["zaman"] for r in satirlar)
    if zamanlar:
        notlar.append(f"- Ölçüm aralığı: {zamanlar[0].replace('T', ' ')} – {zamanlar[-1].replace('T', ' ')}; "
                      f"{len({r['oturum'] for r in satirlar})} oturum")
    bolum = ["## 2. Cihaz ölçümü (isteğe bağlı, §3.4)", ""] + \
            [("#" + s) if s.startswith("#") else s for s in tablo] + kontrol + notlar + [""]
    return bolum, [csv_yol, csv_yol.with_name("cihaz_tablo.md")]


def main():
    ap = argparse.ArgumentParser(description="Olcum sonuclarini rapor icin tek dosyada toplar")
    ap.add_argument("--csv", default=str(oc.VARSAYILAN_CSV))
    ap.add_argument("--hedef", type=int, default=oc.HEDEF)
    args = ap.parse_args()
    KLASOR.mkdir(parents=True, exist_ok=True)

    simdi = datetime.now()
    md = ["# GizliKargo PoC — Ölçüm Sonuçları (rapor için)", "",
          f"Oluşturma: {simdi:%d.%m.%Y %H:%M} · Üreten: `tools/rapor_paketi.py` · "
          "Bu dosya ham veriden otomatik üretilir; elle düzenlemeyin.", ""]
    pc, pc_dosyalar = pc_bolumu()
    cihaz, cihaz_dosyalar = cihaz_bolumu(Path(args.csv), args.hedef)
    md += pc + cihaz

    ham = [p for p in pc_dosyalar + cihaz_dosyalar if p.exists()]
    md += ["## 3. Ham dosyalar ve SHA-256 özetleri", "",
           "| Dosya | Boyut (bayt) | SHA-256 |", "| --- | --- | --- |"]
    md += [f"| {p.name} | {p.stat().st_size} | `{sha256(p)}` |" for p in ham]
    md += ["", "Özetler, ham verinin rapor yazıldıktan sonra değişmediğini doğrulamak içindir."]

    cikti = KLASOR / "OLCUM_SONUCLARI.md"
    cikti.write_text("\n".join(md) + "\n", encoding="utf-8")
    paket = KLASOR / f"olcum_paketi_{simdi:%Y%m%d_%H%M}.zip"
    with zipfile.ZipFile(paket, "w", zipfile.ZIP_DEFLATED) as z:
        z.write(cikti, cikti.name)
        for p in ham:
            z.write(p, p.name)
    print(f"Rapor dosyasi : {cikti}")
    print(f"Yedek paket   : {paket}")


if __name__ == "__main__":
    main()
