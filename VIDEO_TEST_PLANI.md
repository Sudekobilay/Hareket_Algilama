# Sudenaz — Video Test Planı

Bu plan, Sudenaz'ın **Frame Differencing** uygulamasını gerçek video kayıtlarıyla sınamak için hazırlanmıştır.

## 1. Test seti

| Dosya | İçerik | Kaynak / lisans | Metadata | Test amacı |
|---|---|---|---|---|
| `test_videolari\kalabalik_trafik_1896.webm` | 1896 Bradford Town Hall Square; çok sayıda insan, tramvay/araç ve hareketli trafik | Wikimedia Commons — `Bradford Town Hall Square (1896).webm`; Public Domain; BFI/Unknown | 644×480, 25 FPS, 106.72 s, 2668 kare, 8.35 MB | Kalabalık ve çoklu hareket; sabit/otsu eşiklerin yoğun hareketteki davranışı |
| `test_videolari\sahilde_yuruyus.webm` | Sahilde dalga kenarında yürüyen kişi | Wikimedia Commons — `Walking in the sands.webm`; CC BY 3.0; `sgu18ify` | 1280×720, 30 FPS, 17.87 s, 536 kare, 7.97 MB | Basit tek kişi hareketi; arka plan ve hareketli nesne ayrımı |

Kaynak sayfaları:

- [Bradford Town Hall Square (1896)](https://commons.wikimedia.org/wiki/File:Bradford_Town_Hall_Square_(1896).webm)
- [Walking in the sands](https://commons.wikimedia.org/wiki/File:Walking_in_the_sands.webm)

Direct media URL'leri `test_videolari` içindeki dosyaların indirme kaynağıdır.

## 2. Uygulama destek bilgisi

Sudenaz backend'i şu uzantıları kabul eder:

- `.mp4`
- `.avi`
- `.mov`
- `.mkv`
- `.webm`

En fazla yükleme boyutu: 512 MB.

İki video da backend tarafından başarıyla açıldı ve `cv2.VideoCapture` ile okundu.

## 3. Test 1 — Kalabalık trafik

### Amaç

Frame Differencing'in çok sayıda hareketli nesne, tramvay/araç ve insan bulunduğunda nasıl davrandığını görmek.

### Hipotez

Sabit Threshold, yoğun hareketten dolayı çok sayıda küçük/bağlantılı hareket bölgesi üretebilir. Otsu Threshold, kare farkı histogramına göre değişen eşik kullanacağından sahnede daha agresif veya daha seçici sonuç verebilir.

### Sabit parametreler

- Threshold yöntemi: Sabit Threshold
- Threshold: 25
- Blur kernel: 21
- Minimum contour alanı: 600
- İlk kare: referans olarak tutulur

### Gerçek uygulama testi

- Backend API testi: tamamlandı
- İşlenen kare: 2667 / 2668
- Tespit edilen kontur toplamı: 16901
- Sonuç: `completed`
- Web UI testi: yükleme ve analiz başlatma başarılı; UI 2667/2668 kareye ulaştı ve tamamlandı

### Beklenen gözlem

- İlk karede maske boş olmalı.
- İkinci kareden itibaren hareket farkları oluşmalı.
- Kalabalık trafik nedeniyle çok sayıda küçük bölge veya birden fazla kutu oluşabilir.
- Kamera sabit olsa bile çoklu nesne hareketi nedeniyle maske yoğunlaşabilir.

### Sunum anlatımı

"Bu kayıt eski bir şehir meydanındaki yoğun insan ve araç hareketini gösteriyor. Frame Differencing, ardışık kareler arasındaki farkı ölçtüğü için çok sayıda hareketli nesneyi aynı anda işaretleyebilir. Bu, yöntemin güçlü tarafını gösterir; ancak yoğun sahnede yanlış pozitif ve bölge parçalanması da oluşabilir."

## 4. Test 2 — Sahilde tek kişi yürüyüşü

### Amaç

Tek kişinin hareketini, sabit sahil/deniz arka planına karşı izole etmek.

### Hipotez

Basit sahnede Fixed Threshold, hareketli kişinin çevresindeki farkı daha temiz bir kutuya dönüştürebilir. Düşük kontrastlı veya dalgalı arka plan gürültü üretebilir.

### Sabit parametreler

- Threshold yöntemi: Sabit Threshold
- Threshold: 25
- Blur kernel: 21
- Minimum contour alanı: 600

### Gerçek uygulama testi

- Backend API testi: tamamlandı
- İşlenen kare: 533 / 536
- Tespit edilen kontur toplamı: 1088
- Sonuç: `completed`

### Beklenen gözlem

- Kişi hareket ettikçe kutu takip edilmeli.
- Dalgalar, kum veya gölge benzeri arka plan değişimleri gürültü üretebilir.
- Bir kişi hareketi durdurduğunda ardışık kare farkı azalacağı için kutu kaybolabilir.

### Sunum anlatımı

"Bu sahnede tek bir yürüyen kişi var. Frame Differencing'in ardışık kare farkı mantığı nedeniyle kişi hareket ettiğinde kutu oluşur; kişi durduğunda önceki ve yeni kare arasındaki fark azalır ve kutu kaybolabilir."

## 5. Önerilen sunum sırası

1. `sahilde_yuruyus.webm` — basit, anlaşılır tek kişi hareketi
2. `kalabalik_trafik_1896.webm` — yoğun hareket, çoklu nesne, yanlış pozitif tartışması

Bu sıra, önce yöntemi kolay anlaşılır örnekle gösterebilmek, ardından zor sahnede sınırları açıklamak için uygundur.

## 6. Uygulama test yöntemi

Sudenaz web uygulamasında:

1. `Video Analizi` sayfasını aç.
2. Dosyayı seç.
3. `Threshold yöntemi` olarak Sabit Threshold seç.
4. Threshold 25, Gaussian Blur 21 ve minimum alan 600 değerlerini kullan.
5. `Analizi başlat`.
6. İşlem tamamlanana kadar bekle.
7. Orijinal kare, threshold maskesi ve hareket sonucu panellerini incele.

## 7. Gözlenecek hata türleri

- İlk karede boş maske beklenmeli.
- Çoklu hareket sahnesinde bölge parçalanması.
- Gölge veya arka plan hareketinden yanlış pozitif.
- Kişi durduğunda kutunun kaybolması.
- Yüksek hareket nedeniyle iki ardışık karede nesnenin eski/yeni konumunun birlikte işaretlenmesi.
- Minimum alan filtresinin küçük bölgeleri elemesi.

## 8. Gerçek test sonucu özeti

| Video | Durum | İşlenen kare | Tespit toplamı |
|---|---|---:|---:|
| kalabalik_trafik_1896.webm | Tamamlandı | 2667 / 2668 | 16901 |
| sahilde_yuruyus.webm | Tamamlandı | 533 / 536 | 1088 |

Bu sonuçlar gerçek uygulama API testlerinden alınmıştır.
