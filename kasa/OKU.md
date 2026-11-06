# Kasa v1.1 — el üstü modüler okuyucu (sağ el)

Üretim: `python3 kasa_v1_1.py` (CadQuery). Tüm ölçüler dosyanın başındaki parametrelerde.
Çakışma ve açıklık kontrolü: `python3 kontrol_v1_1.py` (parça kutuları gövdeyle sıfır çakışma; tüm delikler açık).

## Parçalar
| Dosya | Baskı yönü | Not |
|---|---|---|
| `1_plaka.stl` | Arka kenarı tablada, dik (brim açın) | 84 × 80 mm, el sırtı kavisi R90. Üstte gövde oturma cebi (0,6 mm), yanlarda 25 mm cırt cırt yarıkları, alttan 4 havşalı M3 deliği, arkada 2 TPU şerit deliği |
| `2_govde_J14_dupont.stl` | Tabanı tablada | Kart pinlerine DuPont dişi jumper takılacaksa. Yükseklik 31,8 mm |
| `2_govde_J11_dusuk.stl` | Tabanı tablada | 90° dişi header ya da pinlere yandan direkt lehim yapılacaksa. Yükseklik 28,8 mm (3 mm alçak) |
| `3_kapak.stl` | Düz | Ekran penceresi 23,5 × 58 mm; 4 adet M3 geçiş deliği |

Sadece BİR gövde basın. Plaka ve kapak iki gövdeyle de uyumlu.

## Donanım (M3 varsayıldı)
- 8 adet M3 ısıl gömme somun (delik Ø4,0 × 6 mm): her direğin üstüne ve altına birer tane.
- 8 adet M3×8 vida: 4 kapak (üstten), 4 plaka (alttan, havşadan).
- M2 set alındıysa `INSERT_D = 3.2`, `SCREW_D = 2.4` yapıp yeniden üretin.

## Yerleşim (üstten, parmaklar ileri)
- Sol bölme (başparmak tarafı): GM67, penceresi ön duvardaki 26 × 11,5 mm açıklığa bakar; iki yan ray üzerinde durur, önde duvar dudağı, arkada iki stop kolonu. Kapak takılınca üstten sıkışır.
- Sağ bölme: T-Display-S3, iki uç rafına oturur, USB-C arka duvardaki 13 × 9 mm açıklıktan. Pinler aşağı bakar; dişi jumper gövdeleri kartın altındaki bodrumda.
- Ara duvar altındaki 12 × 7 mm geçit: kart kablolarını sol bölmenin arka bölgesine taşır.
- Tetik kablosu: sol duvar, önde, alçak (Ø3,2). İçeride düğüm atın.
- Bilek kablosu (pil+, GND, 5 V): arka duvar (Ø4,5); içerideki köprüye kablo bağıyla sabitleyin.

## Doğrulanmayan noktalar
2. Ekran camının kart üzerindeki yeri (pencere USB ucundan 4 mm sonra başlar).
3. Pin uzunluğu 8,5 mm ve USB-C merkezinin pin ucundan 10 mm yüksekte olduğu varsayıldı; USB açıklığı ±3 mm tolerans verir.
4. GM67 ön yüzündeki aydınlatma LED'lerinin açıklık dudağı (1 mm) tarafından gölgelenip gölgelenmediği.

---

## v1.1 değişiklikleri (yukarıdaki v1 notlarının üzerine geçerlidir)

1. Kapak ekran penceresi 45 mm (ekran camının ortasına hizalı; kart USB ucundan 6 mm sonra başlayan 56 mm camın merkezi). Pencere kayık çıkarsa `SCREEN_MARGIN_USB` değiştirin.
2. Kart yan tuşu penceresi (+X duvar) kaldırıldı. Açma/kapama anahtarı arka duvara, sol bölmeye (bilek kablosunun yanına) taşındı.
3. Anahtar yuvası: arka duvarda 5 × 3,6 mm sürgü açıklığı; dıştan 1 mm çukur (sürgü duvardan dışarı uzansın diye); içeride 6,4 mm aralıklı iki kılavuz kaburga. Anahtar kaburgaların arasına üstten oturtulur, sürgüsü açıklığa girer, arkasından sıcak silikonla sabitlenir. Sürgü ölçüsü doğrulanmadı.
4. GM67 rayları 1,3 mm alçaldı (ön pencere de birlikte iner).
5. Kapak oturma: (a) raylar 1,3 mm aşağıda, (b) kapak altında kart bölmesi üstünde 0,8 mm rahatlama cebi, (c) direk tepelerinde insert ağzına 0,6 mm havşa (ısıl gömme sırasında taşan plastik buraya kaçar). Kapak artık üst yüzü tablaya gelecek şekilde basılır.
6. Titreşim motoru cebi kart bölmesinin tabanına (pin sıraları arasına) taşındı; bilek kablo deliği 2 mm sağa kaydı.

Plaka değişmedi (v1 plakası kullanılabilir).
