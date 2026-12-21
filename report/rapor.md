# Hareket Algılayan Güvenlik Kamerası

**Alt başlık:** Frame Differencing ile gerçek zamanlı hareket algılama

**Ders:** Görüntü İşleme  
**Öğrenci:** Sudenaz  
**Durum:** Yedi CDnet sekansı iki eşikleme yöntemiyle değerlendirildi. Canlı tarayıcı kamerası için gerçek cihaz doğrulaması ayrıca sunum öncesinde yapılmalıdır.

## 1. Amaç

Webcam veya video akışında ardışık karelerdeki değişimleri bularak hareketli bölgeleri gerçek zamanlı işaretleyen bir güvenlik kamerası prototipi geliştirmek.

## 2. Yöntemin çalışma mantığı

Ardışık gri tonlu kareler karşılaştırılır. Gürültü Gaussian Blur ile azaltılır; `absdiff` piksel bazındaki mutlak değişimi verir. Threshold değişim maskesini ikili hale getirir. Dilation ve morphological closing yakın bölgeleri birleştirir. Dış konturlar alan eşiği ile süzülür ve kalan nesnelere sınırlayıcı kutu çizilir. İlk kare yalnızca referans kare olduğundan hareket sonucu üretmez.

## 3. Görüntü işleme adımları

1. BGR kareyi gri tona çevir.
2. Tek boyutlu, pozitif Gaussian Blur kernel uygula.
3. Önceki ve güncel kareyi `cv2.absdiff` ile karşılaştır.
4. Threshold ve morfolojik işlemleri uygula.
5. Dış konturları bul; minimum alanı geçenleri kutula.

Uygulama: `src/frame_differencing.py`.

## 4. Parametreler

| Parametre | Varsayılan | Arayüz aralığı | Etkisi |
|---|---:|---:|---|
| Threshold | 25 | 0–100 | Duyarlılık / gürültü dengesi |
| Gaussian kernel | 21 | 1–51 | Gürültü azaltma; tek sayıya yuvarlanır |
| Minimum contour alanı | 600 px² | 50–10000 | Küçük bölgeleri eleme |

## 5. Canlı deney planı ve kayıt durumu

Her seferinde bir parametreyi değiştirin; aynı video/sahne, çözünürlük ve hareketi koruyun. Ekrandaki **Ölçümü CSV'ye kaydet** düğmesiyle FPS, işlem süresi ve tespit sayısını saklayın; not alanına ışık ve hareket türünü yazın. Plan: threshold için 15/25/40; blur için 7/15/25; minimum alan için 300/600/1200; aydınlık/loş/arkadan ışık; yavaş/yatay/hızlı hareket.

| Koşul / parametre | Gerçek ölçüm / gözlem |
|---|---|
| Threshold varyasyonu | — |
| Blur kernel varyasyonu | — |
| Minimum alan varyasyonu | — |
| Işık koşulları | — |
| Hareket türleri | — |
| Genel sonuç | Gerçek deneylerden sonra doldurulacak |

CSV: `experiments/deney_kayitlari.csv` şu an yalnızca başlık içeriyor; bu nedenle fiziksel webcam üzerinde ölçüm kaydı henüz raporlanmıyor. CDnet sonuçları ayrı dosyalardadır.

## 6. Avantajlar ve sınırlılıklar

**Avantajlar:** basit, hızlı, az parametreli; sabit kamera ve doğrudan kare değişiminde anlaşılır. **Sınırlılıklar:** kamera sarsıntısı ve ışık değişimine duyarlı; arka plan modeli/uzun dönem adaptasyonu yok; çok yavaş hareket küçük fark yaratabilir; ilk kare referans alınır.

## 7. Sonuç

İlk altı sekansın orijinal kayıtları `experiments/cdnet_final_results.csv` dosyasında korunmuştur. `highway` ölçümü ayrı `experiments/cdnet_highway_results.csv` dosyasındadır. Yedi sekans birlikte değerlendirildiğinde macro average değerleri:

- Sabit Threshold: Precision 0.6240, Recall 0.3305, F1 0.3473, IoU 0.2235.
- Otsu Threshold: Precision 0.1110, Recall 0.6695, F1 0.1646, IoU 0.0993.

`highway` sekansında Sabit Threshold F1 0.3953, Otsu Threshold F1 0.3109 üretmiştir. Sabit eşik bu yedi sekansın macro F1 ve IoU değerlerinde daha yüksektir; Otsu recall değerini artırırken daha fazla yanlış pozitif üretir. Sonuçlar yalnızca belirtilen veri alt kümesi ve varsayılan parametrelerle ilgilidir.

Bu değerler gerçek evaluator çıktılarıdır; canlı kamera performansı veya gerçek kamera doğrulaması olarak yorumlanmamalıdır.

## 8. Kaynakça

- OpenCV, *Image Thresholding*: https://docs.opencv.org/4.x/d7/d4d/tutorial_py_thresholding.html
- OpenCV, *Smoothing Images*: https://docs.opencv.org/4.x/d4/d13/tutorial_py_filtering.html
- OpenCV, *Contour Features*: https://docs.opencv.org/4.x/dd/d49/tutorial_py_contour_features.html
- OpenCV, *Morphological Transformations*: https://docs.opencv.org/4.x/d9/d61/tutorial_py_morphological_ops.html

## 9. Eşikleme yöntemleri

İki seçenek de Gaussian Blur sonrasında hesaplanan aynı `absdiff` görüntüsünü eşikler; eşikleme sonrasındaki dilation, closing ve contour adımları ortaktır.

### Sabit Threshold

Kullanıcı arayüzündeki 0–100 değeri eşik olarak doğrudan uygulanır: eşikten büyük fark pikselleri foreground maskesinde beyaz olur. Yöntem basit ve öngörülebilirdir; aynı sahnede parametreyi sabit tutarak karşılaştırma yapmak kolaydır. Bununla birlikte farklı ışık, kamera gürültüsü veya sahneler için elle ayar gerekebilir.

### Otsu Threshold

OpenCV Otsu, her karenin fark görüntüsü histogramından ikili sınıfları ayıran eşiği otomatik seçer (`THRESH_BINARY | THRESH_OTSU`). Böylece sabit değeri elle ayarlama ihtiyacı azalabilir. Histogramın iki belirgin sınıfa ayrılmadığı veya fark görüntüsünün çoğunlukla boş olduğu sahnelerde eşik uygun olmayabilir ve kareler arasında değişebilir. Bu nedenle otomatik eşik, tespit doğruluğu garantisi değildir.

Arayüz kullanılan yöntemi ve son işlenen kare için uygulanan eşik değerini gösterir. İlk kare yalnızca referans olduğundan henüz fark/otomatik eşik hesaplanmaz. Deney CSV'si `threshold_method` ve `threshold_used` alanlarını içerir; `threshold` alanı sabit ayar kontrol değeridir. Otsu modunda bu kontrol değeri işlemde kullanılmaz.

## 10. Güvenlik kamerası prototipinin kapsamı

Canlı web arayüzü hareket başlangıçlarını yerel olay listesine ekler; kullanıcı izin verirse tarayıcı bildirimi gösterir. Tespit edilmiş kare indirilebilir, canlı akış WebM olarak tarayıcıda elle kaydedilebilir. Hareket bölgelerine verilen kısa süreli numaralar nesne kimliği/kişiyi tanıma değildir. Sistem uzaktan izleme, hesap doğrulama veya profesyonel alarm altyapısı sunmaz; yerel demo olarak kullanılmalıdır.
