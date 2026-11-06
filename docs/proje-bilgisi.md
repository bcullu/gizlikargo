# Kargo Poşetinde Gizlilik: Kurye QR Okuyucu Prototipi — Proje Bilgisi

Son güncelleme: 6 Ekim 2026. Bu belge projenin güncel durumunu tek yerde toplar.

## Amaç ve gereksinimler

- Kargo poşetindeki QR kodu kuryenin kolayca okutabileceği, mobil, uzun pil ömürlü, kullanımı kolay ve hızlı bir el cihazı prototipi.
- İleride giyilebilir biçimlere (gözlük, el terminali, saat) taşınabilir.
- Olabildiğince telefonsuz; kendi ekranı var; internet olmayan yerde de çalışır.
- QR içeriği şifrelidir ve cihazın kendi anahtarıyla çözülür. Telefonla okutan biri yalnızca anlamsız metin görür (alıcı bilgisinin gizliliği).
- Türkiye'de bulunabilen malzemeler. TÜBİTAK 2209-A başvurusu olarak hazırlandı.

## Çalışma akışı

1. Bilgisayarda `make_qr.py` kargo bilgisini AES-256-GCM ile şifreler ve QR basar.
2. Kurye tetiğe basar; GM67 modülü QR'ı okur, metni UART ile ESP32-S3'e gönderir.
3. Cihaz kendi anahtarıyla çözer ve doğrular; sonucu ekranda gösterir, titreşimle bildirir.
4. Her okuma cihazın belleğine yazılır; Wi-Fi bulununca sunucuya gönderilir.

QR içeriği (base64url): sürüm (1 bayt) | anahtar no (1 bayt) | nonce (12 bayt) | şifreli `kargoNo|ad soyad|adres|telefon` (en fazla 240 bayt; ad ≤63, adres ≤110, telefon ≤20 bayt). Sürüm 2; eski sürüm 1 kodları reddedilir | doğrulama etiketi (16 bayt). Tek bit değişirse etiket tutmaz, kod reddedilir.

Cihaz tepkileri:

| Durum | Ekran | Titreşim | Kayıt |
| --- | --- | --- | --- |
| Geçerli kargo | Yeşil şerit + kargo no; ad soyad, adres, telefon (10 sn) | 1 kısa | Yazılır |
| Aynı kargo yeniden | Aynı ekran, uyarı yok | 1 kısa | "Tekrar" olarak yazılır |
| Sahte, bozuk, yabancı QR | GEÇERSİZ | 1 uzun | Yazılmaz |
| 5 sn'de kod yok | OKUNAMADI | 2 orta | Yazılmaz |

## Donanım ve bağlantılar

- LilyGO T-Display-S3 (ESP32-S3, 1,9″ ekran, USB-C pil şarjı, iki tuş).
- GM67 QR okuyucu (UART 9600 8N1, 5 V besleme).
- DS3231 saat modülü (I2C), 3,7 V korumalı LiPo, MT3608 (GM67 için 5 V).
- Pil + ucu anahtardan geçer, kart pil konnektörüne ve MT3608 girişine ayrılır.

| Kart pini | Bağlanan uç |
| --- | --- |
| Pil konnektörü (JST-GH 1,25 mm) | Anahtar çıkışı (+), pil (−) |
| GPIO13 | GM67 TX (3,3 V'u aşıyorsa gerilim bölücü) |
| GPIO10 | GM67 RX |
| GPIO18 / GPIO17 | DS3231 SDA / SCL (3V3 besleme) |
| GPIO1 | Tetik butonu (diğer ucu GND) |
| GPIO2 | 470 Ω–4,7 kΩ direnç → BC337 base; motor collector–3V3 arası, motora ters 1N4148 |
| GPIO14 | Kart üzerindeki eşitleme tuşu |

## Yazılım

- `firmware/`: PlatformIO, ESP32 cihaz yazılımı (okuma, çözme, ekran, kayıt, Wi-Fi eşitleme).
- `firmware/test_host/`: yazılımı bilgisayarda sahte donanımla çalıştıran test (32 kontrolün hepsi geçti).
- `tools/`: `keygen.py` (anahtar), `make_qr.py` (QR üretimi), `decode_qr.py` (çözme).
- `server/server.py`: kayıtları alan ve listeleyen test sunucusu (SQLite).
- `docs/kurulum-rehberi.html`: şema ve adım adım kurulum. Yayınlanmış hali: https://claude.ai/artifact/XdHhvGPSJw6xGpefFbrVqz

## Malzeme durumu

Sipariş edilenler (toplam 3.332,32 TL): T-Display-S3 (1.289,45), GM67 (1.633,46), MT3608 (46,59), IC206 90° sürgülü anahtar ×2 (12,30), şaftsız titreşim motoru 10x3 mm ×2 (139,76), BC337-40 ×3 (12,54), 1N4148 ×50 (38,82), 24AWG çok damarlı kablo 20 m mavi (123,63), 6,4 mm makaron 1 m (17,86), küçük metal basmalı buton ×2 (17,92).

Alınacaklar (tahmini 730–1.250 TL): 3000 mAh korumalı LiPo, JST-GH 1,25 mm 2 pin kablo (kartla gelmediyse), DS3231 + CR2032, 470 Ω–4,7 kΩ bacaklı direnç (1 kΩ bulunamadı), 0,8 mm flaksli lehim teli + fitil, 1,5–3 mm ince makaron, siyah/kırmızı ince kablo.

Tahmini toplam: 4.060–4.580 TL. Kasa kendi 3D yazıcıda basılırsa yalnızca filament gider.

Kontrol edilecekler: buton anlık (momentary) mı; IC206'nın akım değeri; GM67 kablosunun 4 uçlu UART olduğu; titreşim motorunun 3 V olduğu; kart pinlerinin (GPIO13, 10, 1, 2) başlıkta çıktığı.

## Bütçe (TÜBİTAK 2209-A)

Önerilen: makine teçhizat 6.000 TL, sarf 3.000 TL, hizmet alımı 0, ulaşım 0. Başvurular kapandıktan sonra bütçe değiştirilemez; demirbaşlar proje bitince üniversite envanterine kaydedilir.

| Kalem | Parçalar | Tahmini tutar |
| --- | --- | --- |
| Makine teçhizat | T-Display-S3, GM67, LiPo, DS3231 | ≈ 3.420–3.740 TL |
| Sarf | Motor, kablo, makaron, transistör, diyot, anahtar, buton, direnç, lehim, pil kablosu | ≈ 590–790 TL |
| Sınırda | MT3608 | 46,59 TL |

Bu dağılım bir yorumdur. Kesin sınıflandırma, fatura (tek fatura, kalemler ayrı satırda, üniversite adına, proje numarasıyla) ve ödeme yolu proje yürütücüsü ve üniversitenin mali işler birimiyle netleştirilecek. Kaynaklar: 2209-A 2025 Çağrı Duyurusu; TÜBİTAK Proje Bütçesi Ekonomik Kodlarına İlişkin Açıklamalar.

## Masa testi (6 Ekim 2026)

- Yazılım ESP32 için derlendi ve karta yüklendi (`gm67test` ve `masa` ortamları).
- Breadboard bağlantısı: kartın 5V pini j61'e gelecek şekilde; okuyucu 5V→j61, GND→j60, TX→j57 (GPIO13), RX→j54 (GPIO10). Okuyucu, USB yazmayan sokete takılır.
- Okuyucu karta veri gönderiyor ve kartın okut komutunu kabul ediyor. Açılıştaki ayar komutuna verdiği onay beklenen biçimde değil; ekrandaki "okuyucu yanıt vermedi" uyarısı bu yüzden çıkıyor, işleyişi etkilemiyor (düzeltilecek).
- Şifreli QR okutma, çözme ve geçersiz kodu reddetme gerçek donanımda çalıştı; powerbank ile bilgisayarsız çalışıyor.
- Kullanıcı isteğiyle değiştirildi: ekranda büyük "GEÇERLİ" yazısı yerine alıcı bilgileri (ad soyad, adres, telefon) gösteriliyor; tekrar okumada uyarı yok, yalnızca kayıtta işaretleniyor.

## Doğrulanmayanlar ve açık riskler

- Saat modülü, tetik butonu, titreşim motoru ve pil ile tam cihaz henüz denenmedi.
- GM67 komutları kabul ediyor ama onay mesajının biçimi farklı; açılış uyarısı yazılımda düzeltilecek. Komut kabul etmeyen bir modülde `masa_dinle` ortamı (S1 tetik) kullanılır.
- Pil ömrü ölçülmedi; uyku modu yok.
- Anahtar yazılımın içinde açık duruyor; sahada flash şifreleme ve güvenli açılış gerekli. Sahte etiketi önlemek için dijital imza daha uygun.
- Tekrar kontrolü yalnızca aynı cihazın kayıtlarına bakar; sunucu bağlantısı şifresiz HTTP.

## PoC'de ölçülecekler

Okuma süresi (< 1 sn), ilk denemede okuma oranı (≥ %95, düz/kırışık/parlak poşet), ışık koşulları, mesafe ve açı (5–20 cm, 0–45°), bir vardiyalık pil süresi, piyasadaki yüzük tipi okuyucuyla kıyas.
