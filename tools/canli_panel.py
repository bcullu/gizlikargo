"""Cihaz olcumu canli izleme paneli (yalnizca okur).

olcum_cihaz.py'nin yazdigi olcum_sonuclari/cihaz_olcumleri.csv dosyasini saniyede bir okur ve
tarayicida gosterir: 6 kosulun ilerlemesi (x/60), su anki kosul, siradaki etiket, oturum gunlugu,
yarim kalan kosullar icin devam komutu. Sonuclar yalnizca bilgi icin, katlanmis bir bolumdedir.

Panel cihaza baglanmaz, CSV'ye yazmaz, hicbir sey silmez. Sayfa yalnizca bu bilgisayarda acilir
(127.0.0.1), internete cikmaz.

Kullanim (iki ayri terminal):
  1) python tools/olcum_cihaz.py --poset parlak --qr-cm 2     # olcum
  2) python tools/canli_panel.py                              # panel -> tarayici kendiligindan acilir
"""
import argparse
import csv
import json
import math
import statistics
import webbrowser
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VARSAYILAN_CSV = ROOT / "olcum_sonuclari" / "cihaz_olcumleri.csv"
SAYILAN = ("GECERLI", "GECERSIZ", "OKUNAMADI")
PLAN_QR = ("2", "5")
PLAN_POSET = ("duz", "kirisik", "parlak")
POSET_ADI = {"duz": "Düz", "kirisik": "Kırışık", "parlak": "Parlak (koli bandı)"}
ETIKETLER = ["TR0001", "TR0002", "TR0003", "TR0004", "TR0005"]


def wilson(k, n, z=1.96):
    if n == 0:
        return None, None
    p = k / n
    d = 1 + z * z / n
    m = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, m - h), min(1.0, m + h)


def oku(yol):
    if not yol.exists():
        return []
    with open(yol, newline="", encoding="utf-8") as f:   # yalnizca okuma
        return list(csv.DictReader(f))


def anahtar(r):
    return (str(r.get("qr_cm", "")), r.get("poset", ""))


def ozet(satirlar, hedef):
    kosullar = {}
    for qr in PLAN_QR:
        for poset in PLAN_POSET:
            kosullar[(qr, poset)] = []
    for r in satirlar:
        kosullar.setdefault(anahtar(r), []).append(r)

    sonuc_kosullar = []
    for (qr, poset), rr in kosullar.items():
        sayilan = [r for r in rr if r["sonuc"] in SAYILAN]
        n = len(sayilan)
        k = sum(r["sonuc"] == "GECERLI" for r in sayilan)
        sureler = [float(r["tetik_ekran_ms"]) / 1000 for r in sayilan
                   if r["sonuc"] == "GECERLI" and float(r["tetik_ekran_ms"] or -1) >= 0]
        alt, ust = wilson(k, n)
        ortamlar = sorted({f'{r["mesafe_cm"]} cm · {r["aci_derece"]}° · {r["isik"]}' for r in rr})
        sonuc_kosullar.append({
            "qr": qr, "poset": poset, "poset_adi": POSET_ADI.get(poset, poset),
            "planda": qr in PLAN_QR and poset in PLAN_POSET,
            "n": n, "hedef": hedef, "kalan": max(0, hedef - n),
            "basarili": k,
            "okunamadi": sum(r["sonuc"] == "OKUNAMADI" for r in sayilan),
            "gecersiz": sum(r["sonuc"] == "GECERSIZ" for r in sayilan),
            "iptal": sum(r["sonuc"] == "IPTAL" for r in rr),
            "oran": (k / n) if n else None, "alt": alt, "ust": ust,
            "sure_ort": statistics.fmean(sureler) if sureler else None,
            "sure_medyan": statistics.median(sureler) if sureler else None,
            "siradaki_etiket": ETIKETLER[n % len(ETIKETLER)] if n < hedef else None,
            "tur": (n // len(ETIKETLER)) + 1 if n < hedef else None,
            "oturum_sayisi": len({r["oturum"] for r in rr}),
            "ortam": ortamlar,
            "komut": f"python tools/olcum_cihaz.py --poset {poset} --qr-cm {qr}",
        })

    oturumlar = {}
    for r in satirlar:
        o = oturumlar.setdefault(r["oturum"], {"oturum": r["oturum"], "qr": r["qr_cm"], "poset": r["poset"],
                                              "poset_adi": POSET_ADI.get(r["poset"], r["poset"]),
                                              "bas": r["zaman"], "son": r["zaman"], "deneme": 0, "iptal": 0,
                                              "ilk_no": None, "son_no": None})
        o["son"] = r["zaman"]
        if r["sonuc"] in SAYILAN:
            o["deneme"] += 1
            no = int(r["deneme"]) if r.get("deneme") else None
            o["ilk_no"] = o["ilk_no"] or no
            o["son_no"] = no or o["son_no"]
        elif r["sonuc"] == "IPTAL":
            o["iptal"] += 1

    son = satirlar[-1] if satirlar else None
    aktif = anahtar(son) if son else None
    son_denemeler = [{"zaman": r["zaman"][11:19], "qr": r["qr_cm"], "poset": POSET_ADI.get(r["poset"], r["poset"]),
                      "deneme": r.get("deneme", ""), "sonuc": r["sonuc"],
                      "sure": (float(r["tetik_ekran_ms"]) / 1000) if r["sonuc"] == "GECERLI" else None}
                     for r in satirlar[-12:]][::-1]
    toplam_n = sum(c["n"] for c in sonuc_kosullar if c["planda"])
    return {
        "guncel": datetime.now().strftime("%H:%M:%S"),
        "toplam": toplam_n, "toplam_hedef": hedef * len(PLAN_QR) * len(PLAN_POSET),
        "kosullar": sonuc_kosullar,
        "aktif": {"qr": aktif[0], "poset": aktif[1]} if aktif else None,
        "son_kayit": son["zaman"] if son else None,
        "oturumlar": sorted(oturumlar.values(), key=lambda o: o["bas"], reverse=True),
        "son_denemeler": son_denemeler,
    }


SAYFA = r"""<!doctype html>
<html lang="tr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Ölçüm Defteri</title>
<style>
:root{--bg:#f6f5f1;--kart:#fff;--yazi:#1d1d1b;--soluk:#6b6a64;--cizgi:#e3e1da;--vurgu:#1f5f8b;
--tamam:#2e7d4f;--uyari:#b26a00;--hata:#b3261e;--bar:#e9e7e0}
@media (prefers-color-scheme:dark){:root{--bg:#141413;--kart:#1e1e1c;--yazi:#ecebe6;--soluk:#9a988f;
--cizgi:#33322e;--vurgu:#6fb0dc;--tamam:#5cc48a;--uyari:#e0a24a;--hata:#ef7a72;--bar:#2b2a27}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--yazi);
font:15px/1.45 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif}
main{max-width:1100px;margin:0 auto;padding:20px 16px 40px}
header{display:flex;justify-content:space-between;align-items:baseline;gap:12px;flex-wrap:wrap;margin-bottom:16px}
h1{font-size:20px;margin:0}h2{font-size:14px;text-transform:uppercase;letter-spacing:.06em;color:var(--soluk);margin:28px 0 10px}
.meta{color:var(--soluk);font-size:13px}.nokta{display:inline-block;width:8px;height:8px;border-radius:50%;background:var(--tamam);margin-right:6px}
.nokta.yok{background:var(--hata)}
.aktif{background:var(--kart);border:2px solid var(--vurgu);border-radius:12px;padding:18px 20px;display:grid;
grid-template-columns:1fr auto;gap:8px 24px;align-items:center}
.aktif .baslik{font-size:13px;color:var(--soluk)}.aktif .kosul{font-size:22px;font-weight:600}
.aktif .sayi{font-size:44px;font-weight:700;font-variant-numeric:tabular-nums;text-align:right;line-height:1}
.aktif .sayi small{font-size:20px;color:var(--soluk);font-weight:500}
.aktif .alt{grid-column:1/-1;display:flex;gap:24px;flex-wrap:wrap;font-size:14px}
.etiket{font-weight:700;color:var(--vurgu);font-size:18px}
.izgara{display:grid;grid-template-columns:repeat(3,1fr);gap:12px}
@media(max-width:720px){.izgara{grid-template-columns:1fr}.aktif{grid-template-columns:1fr}.aktif .sayi{text-align:left}}
.satirbas{font-size:13px;color:var(--soluk);margin:14px 0 6px;font-weight:600}
.kart{background:var(--kart);border:1px solid var(--cizgi);border-radius:10px;padding:12px 14px}
.kart.suan{border-color:var(--vurgu);box-shadow:0 0 0 1px var(--vurgu)}
.kart .ust{display:flex;justify-content:space-between;align-items:baseline}
.kart .ad{font-weight:600}.kart .n{font-variant-numeric:tabular-nums;font-weight:600}
.bar{height:8px;background:var(--bar);border-radius:4px;margin:8px 0 6px;overflow:hidden}
.bar i{display:block;height:100%;background:var(--vurgu)}.kart.bitti .bar i{background:var(--tamam)}
.durum{font-size:13px;color:var(--soluk)}.durum b{color:var(--yazi)}
.rozet{font-size:11px;padding:2px 7px;border-radius:999px;border:1px solid var(--cizgi);color:var(--soluk)}
.rozet.tamam{color:var(--tamam);border-color:var(--tamam)}.rozet.suan{color:var(--vurgu);border-color:var(--vurgu)}
code{font:12.5px ui-monospace,Menlo,monospace;background:var(--bar);padding:2px 6px;border-radius:4px;word-break:break-all}
button{font:inherit;font-size:12px;border:1px solid var(--cizgi);background:var(--kart);color:var(--yazi);
border-radius:6px;padding:2px 8px;cursor:pointer;margin-left:6px}
table{width:100%;border-collapse:collapse;background:var(--kart);border:1px solid var(--cizgi);border-radius:10px;overflow:hidden;font-size:14px}
th,td{padding:7px 10px;text-align:left;border-bottom:1px solid var(--cizgi);font-variant-numeric:tabular-nums}
th{font-size:12px;color:var(--soluk);font-weight:600}tr:last-child td{border-bottom:0}
.s-GECERLI{color:var(--tamam)}.s-OKUNAMADI,.s-GECERSIZ{color:var(--hata);font-weight:600}.s-IPTAL{color:var(--soluk)}
details{margin-top:28px}summary{cursor:pointer;color:var(--soluk);font-size:14px}
.not{font-size:13px;color:var(--soluk);margin:8px 0 10px}
.ikili{display:grid;grid-template-columns:1fr 1fr;gap:16px}@media(max-width:860px){.ikili{grid-template-columns:1fr}}
.bos{color:var(--soluk);padding:20px;text-align:center;background:var(--kart);border:1px dashed var(--cizgi);border-radius:10px}
</style></head><body><main>
<header><h1>Ölçüm Defteri · PoC okuma deneyi</h1>
<div class="meta"><span id="canli" class="nokta"></span><span id="guncel">bağlanıyor…</span></div></header>
<div id="aktif"></div>
<h2>Plan: 2 boyut × 3 poşet · <span id="toplam"></span></h2>
<div id="plan"></div>
<div class="ikili">
 <div><h2>Oturum günlüğü</h2><div id="oturumlar"></div></div>
 <div><h2>Son denemeler</h2><div id="son"></div></div>
</div>
<details id="sonuc"><summary>Sonuçlar (yalnızca bilgi için)</summary>
<p class="not">Her koşul 60 denemede biter; bu sayılar ölçümü durdurma ya da tekrarlama gerekçesi değildir.</p>
<div id="sonuctablo"></div></details>
<p class="not" style="margin-top:24px">Bu panel yalnızca okur: cihaza bağlanmaz, kayıt dosyasına yazmaz. Kaynak: <code id="dosya"></code></p>
</main>
<script>
const $=id=>document.getElementById(id);
const yuzde=x=>x==null?"–":"%"+(100*x).toFixed(1);
const sn=x=>x==null?"–":x.toFixed(2)+" sn";
function kopyala(t,b){navigator.clipboard&&navigator.clipboard.writeText(t);b.textContent="kopyalandı";setTimeout(()=>b.textContent="kopyala",1200)}
function kart(c,aktif){
 const bitti=c.n>=c.hedef, suan=aktif&&aktif.qr===c.qr&&aktif.poset===c.poset;
 const rozet=bitti?'<span class="rozet tamam">tamam</span>':suan?'<span class="rozet suan">şu an</span>':c.n?'<span class="rozet">yarım</span>':'<span class="rozet">başlanmadı</span>';
 const w=Math.min(100,100*c.n/c.hedef);
 const alt=bitti?`<div class="durum">${c.oturum_sayisi} oturumda tamamlandı</div>`
  :`<div class="durum"><b>${c.kalan}</b> deneme kaldı · sıradaki <b>${c.siradaki_etiket}</b> (tur ${c.tur}/12)</div>
    <div class="durum" style="margin-top:4px"><code>${c.komut}</code><button onclick="kopyala('${c.komut}',this)">kopyala</button></div>`;
 return `<div class="kart ${bitti?'bitti':''} ${suan?'suan':''}"><div class="ust"><span class="ad">${c.poset_adi}</span>
  <span class="n">${c.n}/${c.hedef}</span></div><div class="bar"><i style="width:${w}%"></i></div>
  <div class="ust" style="margin-bottom:4px"><span></span>${rozet}</div>${alt}</div>`}
async function yenile(){
 let d;try{d=await (await fetch("/veri",{cache:"no-store"})).json();$("canli").className="nokta"}
 catch(e){$("canli").className="nokta yok";$("guncel").textContent="panel sunucusu kapalı";return}
 $("guncel").textContent=`güncellendi ${d.guncel}`+(d.son_kayit?` · son kayıt ${d.son_kayit.slice(11,19)}`:"");
 $("dosya").textContent=d.dosya;$("toplam").textContent=`${d.toplam}/${d.toplam_hedef} deneme`;
 const plan=d.kosullar.filter(c=>c.planda), disi=d.kosullar.filter(c=>!c.planda&&c.n+c.iptal>0);
 if(d.aktif){const c=d.kosullar.find(c=>c.qr===d.aktif.qr&&c.poset===d.aktif.poset);
  const bitti=c.n>=c.hedef;
  $("aktif").innerHTML=`<div class="aktif"><div><div class="baslik">Şu anki koşul${c.planda?"":" (plan dışı)"}</div>
   <div class="kosul">${c.qr}×${c.qr} cm · ${c.poset_adi}</div></div>
   <div class="sayi">${c.n}<small>/${c.hedef}</small></div>
   <div class="alt">${bitti?'<span>Bu koşul tamamlandı. Plandaki bir sonraki koşula geçin.</span>'
    :`<span>Kalan: <b>${c.kalan}</b></span><span>Sıradaki etiket: <span class="etiket">${c.siradaki_etiket}</span></span><span>Tur ${c.tur}/12</span>`}
   <span>İptal (sayılmadı): ${c.iptal}</span><span>Ortam: ${c.ortam.join(" | ")||"–"}</span></div></div>`}
 else $("aktif").innerHTML='<div class="bos">Henüz kayıt yok. Ölçümü başlatın: <code>python tools/olcum_cihaz.py --poset duz --qr-cm 5</code></div>';
 let h="";for(const qr of ["2","5"]){h+=`<div class="satirbas">QR ${qr}×${qr} cm</div><div class="izgara">`+
  plan.filter(c=>c.qr===qr).map(c=>kart(c,d.aktif)).join("")+"</div>"}
 if(disi.length)h+=`<div class="satirbas">Plan dışı kayıtlar (rapora girmez)</div><div class="izgara">`+disi.map(c=>kart(c,d.aktif)).join("")+"</div>";
 $("plan").innerHTML=h;
 $("oturumlar").innerHTML=d.oturumlar.length?`<table><tr><th>Başlangıç</th><th>Koşul</th><th>Denemeler</th><th>İptal</th></tr>`+
  d.oturumlar.map(o=>`<tr><td>${o.bas.slice(0,16).replace("T"," ")}</td><td>${o.qr} cm · ${o.poset_adi}</td>
  <td>${o.deneme?`${o.ilk_no}–${o.son_no} (${o.deneme})`:"0"}</td><td>${o.iptal}</td></tr>`).join("")+"</table>":'<div class="bos">Oturum yok</div>';
 $("son").innerHTML=d.son_denemeler.length?`<table><tr><th>Saat</th><th>Koşul</th><th>No</th><th>Sonuç</th><th>Süre</th></tr>`+
  d.son_denemeler.map(r=>`<tr><td>${r.zaman}</td><td>${r.qr} cm · ${r.poset}</td><td>${r.deneme||"–"}</td>
  <td class="s-${r.sonuc}">${r.sonuc}</td><td>${sn(r.sure)}</td></tr>`).join("")+"</table>":'<div class="bos">Deneme yok</div>';
 $("sonuctablo").innerHTML=`<table><tr><th>Koşul</th><th>n</th><th>Başarılı</th><th>Okunamadı</th><th>Geçersiz</th><th>Oran</th><th>%95 GA</th><th>Ort. süre</th></tr>`+
  d.kosullar.filter(c=>c.n).map(c=>`<tr><td>${c.qr} cm · ${c.poset_adi}</td><td>${c.n}</td><td>${c.basarili}</td><td>${c.okunamadi}</td>
  <td>${c.gecersiz}</td><td>${yuzde(c.oran)}</td><td>${c.alt==null?"–":yuzde(c.alt)+"–"+yuzde(c.ust).slice(1)}</td><td>${sn(c.sure_ort)}</td></tr>`).join("")+"</table>";
}
yenile();setInterval(yenile,1000);
</script></body></html>"""


def sunucu(yol, hedef):
    class Isleyici(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path.startswith("/veri"):
                veri = ozet(oku(yol), hedef)
                veri["dosya"] = str(yol)
                govde = json.dumps(veri, ensure_ascii=False).encode("utf-8")
                tur = "application/json; charset=utf-8"
            elif self.path in ("/", "/index.html"):
                govde, tur = SAYFA.encode("utf-8"), "text/html; charset=utf-8"
            else:
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header("Content-Type", tur)
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(govde)

        def log_message(self, *a):
            pass
    return Isleyici


def main():
    ap = argparse.ArgumentParser(description="Cihaz olcumu canli izleme paneli (yalnizca okur)")
    ap.add_argument("--csv", default=str(VARSAYILAN_CSV), help="olcum_cihaz.py'nin kayit dosyasi")
    ap.add_argument("--hedef", type=int, default=60, help="kosul basina deneme")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--tarayici-acma", action="store_true", help="tarayiciyi kendiligindan acma")
    args = ap.parse_args()
    yol = Path(args.csv)
    srv = ThreadingHTTPServer(("127.0.0.1", args.port), sunucu(yol, args.hedef))
    adres = f"http://127.0.0.1:{args.port}"
    print(f"Panel: {adres}  (kaynak: {yol})\nKapatmak icin Ctrl+C. Panel kayit dosyasina yazmaz.")
    if not args.tarayici_acma:
        webbrowser.open(adres)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nPanel kapatildi.")


if __name__ == "__main__":
    main()
