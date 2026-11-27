# GizliKargo (PoC-2) Deney Notları

Bu belge, TÜBİTAK 2209-A (Proje No: `1919B012511482`) kapsamında `13.10.2026` tarihinde yürütülen bilgisayar ve gömülü okuyucu cihaz performans ölçümlerinin ortam, düzenek ve oturum kayıtlarını içerir.

## 1. Genel
- **Operatör:** Atalay Kurtulmuş
- **Ölçüm tarihi ve saat aralıkları:** `13.10.2026` — Bilgisayar ölçümü `11:25–11:26`, cihaz ölçümleri `13:20–16:01` (tek günde tamamlandı)
- **Yer:** Fakülte — Sanal Gerçeklik Laboratuvarı
- **Işık:** Sabit iç mekân aydınlatması

## 2. Bilgisayar (`olcum_pc.py`)
- **Bilgisayar marka / model:** LENOVO 80YY (Lenovo Y520-15IKBM), Intel Core i7-7700HQ @ 2.80 GHz (4 fiziksel / 8 mantıksal çekirdek), 15,5 GB RAM
- **İşletim sistemi:** Fedora Linux 43 (Workstation Edition), çekirdek `Linux-7.2.8-100.fc43.x86_64`
- **Yazılım ortamı:** Python `3.14.7`, `cryptography 50.0.2`, `qrcode 8.2`, `Pillow 12.3.0`
- **Güç durumu:** Adaptör takılı (`governor=powersave`)
- **Ölçüm parametreleri:** 1.000 tekrar, 50 ısınma turu, sabit tohum `2209`, `time.perf_counter_ns` (ölçüm sırasında çöp toplayıcı kapalı)

## 3. Baskı
- **Yazıcı:** Danışman odasındaki ofis yazıcısı (marka/model kaydedilmedi)
- **Kâğıt:** Standart A4 beyaz mat kâğıt
- **Baskı ölçeği:** Yazıcının küçültme eğilimini dengelemek amacıyla `%104` ölçekle basıldı
- **Cetvel doğrulaması:** Sayfadaki 5 cm kontrol çizgisi cetvel üzerinde doğrulandı; ölçülen QR kenar uzunlukları 2 cm etiketlerde `1,93–2,07 cm`, 5 cm etiketlerde `4,91–4,95 cm` aralığındadır (Rapor Şekil 8–9)

## 4. Etiket ve poşet hazırlığı
- **Etiket seti:** `TR0001–TR0005` kodlu 5 örnek kargo etiketi (2 cm ve 5 cm)
- **Sabitleme yöntemi:** Kesilen kâğıt etiketler kargo poşetine iğne ile tutturuldu
- **Düz poşet:** Etiket doğrudan düz poşet yüzeyine tutturuldu
- **Kırışık poşet:** Etiket poşetle birlikte avuç içinde 5 saniye buruşturularak hazırlandı
- **Parlak poşet:** Etiket üzerine tek kat şeffaf koli bandı çekilerek hazırlandı

## 5. Düzenek
- **Dayanak:** Okuyucu sabit bir kutu dayanağına yerleştirildi (Rapor Şekil 6–7)
- **Mesafe ve açı:** Okuyucu penceresi ile etiket yüzeyi arası `10 cm`, okuma açısı `0°` (dik)
- **Cihaz ayarları:** ESP32-S3 frekansı `80 MHz` olarak sabitlendi, otomatik Wi-Fi eşitlemesi kapatıldı

## 6. Koşulların sırası ve oturum saatleri (`cihaz_olcumleri.csv`)
Toplam 459 ham satır kaydedilmiştir (analize giren: 358 başarılı, 21 başarısız = 379 geçerli deneme; analiz dışı bırakılan: 21 kısa dokunuş + 29 erken tetik bırakma ve ön/ek satırlar).

| Sıra | Koşul | Oturum kimliği | Saat aralığı (`13.10.2026`) | Ham satır | Not |
| --- | --- | --- | --- | ---: | --- |
| 1 | 5 cm düz | `20261013_131959` | `13:20:03–13:39:21` | 81 | 2 çerçeve birleşmesi (`GEÇERSİZ`) başarısız sayıldı |
| 2 | 2 cm düz | `20261013_141153` | `14:12:05–14:32:06` | 106 | Tek oturum |
| 3 | 5 cm kırışık | `20261013_143714` | `14:37:46–14:51:21` | 71 | Tek oturum |
| 4 | 5 cm parlak | `20261013_152402` | `15:24:23–15:37:57` | 73 | Tek oturum |
| 5 | 2 cm parlak | `20261013_154105` / `20261013_155104` | `15:41:10–15:44:24` ve `15:51:04–15:53:44` | 7 + 61 | Aynı düzenekle iki ayrı oturum |
| 6 | 2 cm kırışık | `20261013_155903` / `20261013_155922` | `15:59:03` ve `15:59:31–16:01:45` | 2 + 58 | Aynı düzenekle iki ayrı oturum (~2,7 dk) |

## 7. Olağandışı durumlar ve protokolden sapmalar
Ham CSV kayıtları üzerinde hiçbir elle düzenleme yapılmamıştır. Ölçüm sürecinde kaydedilen durumlar şunlardır:

- **Ön test yazılım düzeltmesi:** Ölçümlerden önceki ön testte okuyucu iletişim katmanında komut yanıtı ayrıştırma hatası saptandı; ham çerçeveleri kaydeden tanı sürümüyle giderildi ve kayıtlı tüm ölçümler düzeltilmiş yazılımla gerçekleştirildi.
- **Koşul sırası değişikliği:** Planlanan sıra yerine `2 cm kırışık` koşulu en sona kaldı ve 60 deneme yaklaşık `2,7` dakikada tamamlandı.
- **İki oturumlu koşullar:** `2 cm parlak` ve `2 cm kırışık` koşulları aynı gün ve aynı düzenek bozulmadan iki ayrı oturumda tamamlandı.
- **Çerçeve birleşmesi (`5 cm düz`):** Hızlı bir dokunuşun ardından önceki okumadan kalan veriyle yeni kodun birleştiği 2 deneme ekranda `GEÇERSİZ` verdiği için kural gereği başarısız sayıldı.
- **Süre ve tetik filtrelemesi:** 0,5 sn ve üzeri basışta kod üretilemeyen 19 deneme başarısız ("gizli başarısızlık") sayıldı; 0,5 sn'den kısa 21 dokunuş ile erken tetik bırakılan 29 basış analiz dışı bırakıldı.
- **Etiket döngüsü:** İptal edilen denemeler sonrasında `TR0001–TR0005` döngüsünde küçük kaymalar oluştu ancak dağılım dengeli kaldı.

## 8. Görsel kayıtlar
Düzenek, etiket hazırlıkları ve cetvel doğrulama fotoğrafları sonuç raporunda (Şekil 6–9) ve Ek-4 paketinde yer almaktadır:
- `sekil6_duzenek_genel.jpg` — Okuyucu dayanağı ve genel düzenek
- `sekil7_okuyucu_ekseni.jpg` — 10 cm mesafe ve 0° okuma ekseni
- `sekil8_etiket_hazirliklari.jpg` — Düz, kırışık ve parlak poşet setleri
- `sekil9_test_sayfasi.jpg` — Basılmış test sayfası ve cetvel doğrulaması
