# GizliKargo — Kurye QR Okuyucu (Kavram Kanıtlama)

Kargo etiketlerindeki kişisel verileri (ad-soyad, adres, telefon) AES-256-GCM ile şifreleyip
QR koda gömen ve yalnızca yetkili okuyucunun, internet ve telefon gerektirmeden çözebildiği
bir kavram kanıtlama (PoC) prototipi. Etiket üzerinde yalnızca kargo takip numarası ve alıcı
adının maskeli hâli (ör. `Ay*** ***az`) açık kalır; QR'ı telefonla okutan yetkisiz biri anlamsız
bir metin görür.

Bu depo, TÜBİTAK 2209-A Üniversite Öğrencileri Araştırma Projeleri Destekleme Programı
kapsamında desteklenen **"Kargo Lojistiğinde Veri Güvenliği: Kargo Etiketlerinde Güvenli Veri
Görselleştirme İçin Bir Prototip Geliştirilmesi"** projesinin açık kaynak çıktısıdır
(Proje no: 1919B012511482; Aydın Adnan Menderes Üniversitesi, Söke İşletme Fakültesi).

- **Veri Dönüştürme Modülü:** `tools/make_qr.py` (şifreleme + QR + basıma hazır etiket)
- **Veri Çözümleme Modülü:** `tools/decode_qr.py` (çözme + bütünlük doğrulaması)
- **Gömülü okuyucu:** `firmware/` (LilyGO T-Display-S3 + GM67 QR okuyucu)
- **Ölçüm araçları ve sonuçları:** `tools/olcum_*.py`, `olcum_sonuclari/`
- **Kargo etiketi veri envanteri:** `etiket_analizi/Kargo_Etiket_Analizi.xlsx`
- **3D baskı kasa:** `kasa/`

Görsel şema ve adım adım rehber için `docs/kurulum-rehberi.html` dosyasını tarayıcıda açın.
## Prototip

![Breadboard üzerindeki okuyucu prototipi](docs/gorseller/prototip_genel.jpg)

![Prototipin üstten görünüşü](docs/gorseller/prototip_ustten.jpg)

Breadboard üzerinde çalışan okuyucu: solda LilyGO T-Display-S3 (ESP32-S3, ekran), ortada
DS3231 saat modülü, sağda GM67 QR okuyucu modülü; titreşim motoru, BC337 sürücü devresi ve
krokodil kablolarla bağlı metal tetik butonu. Ölçümler bu düzenekle yapılmıştır.

Kısa çalışma videoları: [okuma ve ekran](docs/gorseller/Ek4_video1_okuma_ve_ekran.mp4), [tetik ve okuyucu](docs/gorseller/Ek4_video2_tetik_ve_okuyucu.mp4).

## Nasıl çalışır

1. Bilgisayarda `make_qr.py` kargo bilgisini AES-256-GCM ile şifreler ve QR basar.
2. Kurye tetiğe basar; GM67 modülü QR'ı okur, metni UART ile ESP32-S3'e gönderir.
3. Cihaz kendi anahtarıyla çözer ve doğrular. Sonucu ekranda gösterir, titreşimle bildirir.
4. Her okuma cihazın dahili belleğine yazılır. Wi-Fi bulununca sunucuya gönderilir.

## Klasörler

| Klasör | İçerik |
| --- | --- |
| `firmware/` | Cihaz yazılımı (PlatformIO, LilyGO T-Display-S3) |
| `firmware/test_host/` | Yazılımı bilgisayarda sahte donanımla çalıştıran senaryo testi |
| `tools/` | Anahtar üretme, QR üretme, QR çözme |
| `server/` | Kayıtları alan ve listeleyen test sunucusu |
| `olcum_sonuclari/` | Ham bilgisayar/cihaz ölçüm verileri, deney notları ve SHA-256 özetleri |
| `etiket_analizi/` | 20 kargo etiketine ait veri envanteri ve veri gereksinimleri tablosu |
| `kasa/` | 3D baskı kasa dosyaları (STL ve oluşturma betikleri) |
| `docs/` | Şema, kurulum rehberi, prototip görselleri ve kısa videolar |

## Bağlantılar

| T-Display-S3 | Bağlanan uç | Not |
| --- | --- | --- |
| Pil konnektörü + | Anahtar çıkışı | Kutupları ölçerek doğrulayın |
| GPIO13 | GM67 TX | Çıkış 3,3 V'u aşıyorsa gerilim bölücü ekleyin |
| GPIO10 | GM67 RX | |
| GPIO18 | DS3231 SDA | |
| GPIO17 | DS3231 SCL | |
| 3V3 | DS3231 VCC, motor + | |
| GPIO1 | Tetik butonu | Diğer ucu GND |
| GPIO2 | 1 kΩ üzerinden transistör bazı | Motor için |
| GND | Tüm GND uçları | |

Pil + ucu anahtardan geçer, sonra ikiye ayrılır: kartın pil konnektörü ve MT3608 girişi.
MT3608 çıkışı (5 V) yalnızca GM67'yi besler. Pil, kartın USB-C girişinden şarj olur
(anahtar açıkken).

## Küçük parçalar

| Parça | Ne almalı | Bağlantıdaki yeri |
| --- | --- | --- |
| Tetik butonu | Deneme için 6x6 mm 4 pinli tact switch (aynı kenardaki iki bacak içeride bağlıdır, iki uç kullanılır). Gerçek cihaz için kablolu 12 mm anlık (momentary) push buton | GPIO1 ile GND arası; direnç gerekmez |
| Sürgülü anahtar | Küçük SPDT slide switch, en az 0,5 A ("SS12D00") | Orta bacak ve bir yan bacak; pil + hattına seri |
| Direnç | Bacaklı, 470 Ω – 4,7 kΩ arası (ideali 1 kΩ: kahverengi, siyah, kırmızı). SMD olanı değil | GPIO2 ile transistör base ucu arası |
| NPN transistör | BC337 ya da 2N2222, TO-92. Bacak sırasını datasheet'ten kontrol edin | Emitter GND, base 1 kΩ üzerinden GPIO2, collector motorun eksi ucu |
| 1N4148 diyot | Cam gövdeli, bir ucunda siyah çizgi var | Motora ters yönde paralel; çizgili uç 3V3 tarafı |
| Titreşim motoru | 3 V DC mini disk ya da silindir tip | Artı uç 3V3, eksi uç collector |
| Montaj kablosu | Çok damarlı, silikon yalıtkanlı, 26–28 AWG. Tek damarlı tel kırılır. Isıyla küçülen makaron da alın | Tüm lehimli bağlantılar |
| Pil kablosu | JST-GH 1,25 mm 2 pinli (JST-PH 2,0 ve SH 1,0 uymaz). Pil koruma devreli olmalı | Kartın pil konnektörü. Kırmızı/siyah ters olabilir, artıyı multimetreyle ölçün |
| Lehim teli | 0,8 mm, flaksli, Sn60/Pb40; yanında lehim fitili | — |

Sipariş edilen parçalar, alınacaklar ve TÜBİTAK 2209-A bütçe dağılımı `docs/kurulum-rehberi.html`
içindedir.

## İlk masa testi (pil olmadan)

Kart USB-C'den beslenir; GM67'yi kartın 5V pinine bağlamak yeterlidir. Kartın sol pin
sırasında 3V3, GPIO1, 2, 3, 10, 11, 12, 13, boş, boş, GND, 5V bulunur.

| GM67 | Kart |
| --- | --- |
| 5V | 5V |
| GND | GND |
| TX | GPIO13 |
| RX | GPIO10 |

GM67'nin sinyalleri 3,3 V'tur, gerilim bölücü gerekmez.

```
cd firmware
pio run -e gm67test -t upload     # yalnızca okuyucu testi, anahtar gerekmez
pio device monitor                # bilgisayarda ham çıktı
```

Kartın BOOT tuşu tetik olur. Okunan metin ekranda ve bilgisayarda görünür. Ardından asıl
yazılımı aynı düzenekle denemek için `python tools/keygen.py` sonrası
`pio run -e masa -t upload`; saat modülü yokken "saat ayarli degil" uyarısı normaldir.

## Kurulum

```
pip install -r tools/requirements.txt
pip install platformio

python tools/keygen.py                 # anahtar ve firmware/include/secrets.h
# secrets.h içinde WIFI_SSID, WIFI_PASS, SERVER_URL değerlerini doldurun

cd firmware
pio run -t upload                      # kartı USB-C ile bağlayın
cd ..

python tools/make_qr.py --csv tools/ornek_kargolar.csv    # cikti/ klasörüne PNG
python server/server.py                # http://<bilgisayar-ip>:8080/
```

Yükleme başlamazsa kartın BOOT tuşunu basılı tutarak USB'yi takın.

## Kullanım

| Eylem | Sonuç |
| --- | --- |
| Tetiğe bas, QR'a tut | Üstte yeşil şerit ve kargo no; ad soyad, adres, telefon. Bir kısa titreşim |
| Aynı kargoyu yeniden okut | Aynı ekran, uyarı yok. Kayıtta "tekrar" olarak işaretlenir |
| Sahte, bozuk ya da yabancı QR | Kırmızı GEÇERSİZ, bir uzun titreşim |
| Kartın BOOT yazmayan tuşu (GPIO14) | Wi-Fi'ye bağlanır, saati ayarlar, kayıtları gönderir |

Bekleyen kayıt varsa cihaz 10 dakikada bir kendiliğinden göndermeyi dener.

## Sorun giderme

- **"okuyucu yanit vermedi"**: GM67 TX/RX uçlarını yer değiştirin, modülün 5 V aldığını ölçün. Modül seri
  komutları kabul etmiyorsa `config.h` içinde `SCANNER_HOST_MODE` değerini 0 yapın; modül
  fabrika ayarındaki sürekli okuma modunda çalışır.
- **Ekran açılmıyor**: Pilde çalışırken GPIO15 HIGH olmalı; yazılım bunu yapıyor. Pil
  kutuplarını ve anahtarı kontrol edin.
- **"saat ayarli degil"**: Bir kez Wi-Fi ile eşitleyin. DS3231 pili (CR2032) takılı olmalı.
- **Kod okunmuyor**: QR'ı en az 4 x 4 cm basın, 5–15 cm mesafeden tutun.

## Test

```
firmware/test_host/run_test.sh
```

Cihaz yazılımını bilgisayarda derler, GM67, ekran, saat ve Wi-Fi'yi taklit eder; şifre çözmeyi
gerçek mbedTLS ile, gönderimi gerçek `server.py` ile dener. Linux ya da macOS gerekir.

## Ölçüm sonuçları (13.10.2026)

Ham veriler `olcum_sonuclari/` klasöründedir.

**Bilgisayar** (Intel i7-7700HQ, Python 3.14, 1.000 tekrar; ms):

| Veri | Şifreleme | QR görüntüsü üretimi | Çözme + doğrulama |
| --- | --- | --- | --- |
| Kısa (51 bayt) | 0,014 | 10,8 | 0,019 |
| Orta (119 bayt) | 0,016 | 18,2 | 0,021 |
| Uzun (276 bayt) | 0,016 | 33,3 | 0,020 |

Tutarlılık: her veri uzunluğunda doğru çözme, tek bit değiştirilmiş kodun reddi ve yanlış
anahtarla reddin her biri 1.000/1.000.

**Cihaz** (ESP32-S3 80 MHz + GM67; 2 QR boyutu × 3 poşet durumu; 379 deneme):

| Poşet | İlk denemede okuma | Ortalama okuma süresi |
| --- | --- | --- |
| Düz | 118/122 (%96,7) | 0,49–0,54 sn |
| Kırışık | 120/120 (%100) | 0,51 sn |
| Şeffaf bantlı (parlak) | 120/137 (%87,6) | 0,91–1,26 sn |

Cihazda şifre çözme ortalama 1,44 ms sürer; okuma süresinin darboğazı optik okumadır.
2 cm ve 5 cm QR boyutları arasında okuma oranı farkı bulunmamıştır.

## Sınırlar

- Ölçümler tek cihaz ve tek okuyucu modülüyle, laboratuvar koşullarında (10 cm, 0°, iç mekân)
  yapılmıştır; saha koşullarına doğrudan genellenemez.
- Şeffaf bantla kaplı (yansıtıcı) etiketlerde okuma oranı belirgin biçimde düşer.
- Anahtar yazılımın içinde durur. Cihaz çalınırsa anahtar okunabilir. Saha kullanımından
  önce flash şifreleme ve güvenli açılış açılmalı.
- Tekrar okuma kontrolü yalnızca aynı cihazın kayıtlarına bakar.
- Sunucu bağlantısı şifresiz HTTP'dir; yalnızca yerel ağda deneme içindir.
- Kayıt dosyası sınırsız büyür; PoC süresince sorun olmaz.
- Ekran yazı tipi Türkçe harf içermez; adlar sadeleştirilerek gösterilir (Ş → S).

## Yazarlar

- Atalay Kurtulmuş — proje yürütücüsü
- Batuhan Çullu — danışman

## Teşekkür

Bu çalışma TÜBİTAK 2209-A Üniversite Öğrencileri Araştırma Projeleri Destekleme Programı
tarafından 1919B012511482 numaralı proje kapsamında desteklenmiştir. İçerik yazarların sorumluluğundadır ve TÜBİTAK'ın görüşlerini
yansıtmaz.

## Lisans

MIT. Ayrıntılar için `LICENSE` dosyasına bakın.
