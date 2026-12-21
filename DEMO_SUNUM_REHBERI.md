# Sunum Rehberi — Hareket Algılayan Güvenlik Kamerası

Bu rehber, projeyi Windows'ta kendi klasörünüzden başlatıp web arayüzündeki ekranları sırayla denemeniz içindir.

## 1. Proje klasörüne geçin

PowerShell açın. İlk terminalde:

```powershell
Set-Location -LiteralPath "$env:USERPROFILE\Desktop\Hareket_Algilama_Projeleri\Sudenaz_Projesi"
Get-Location
```

Çıktı proje klasörünün sonunun `Sudenaz_Projesi` olduğunu göstermeli. Klasör başka bir yere taşındıysa `Set-Location` içindeki yolu kendi gerçek konumunuzla değiştirin.

## 2. Backend'i başlatın

İlk kez kuruyorsanız veya `.venv312` yoksa:

```powershell
py -3.12 -m venv .venv312
.\.venv312\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pip install -r webapp\backend\requirements.txt
```

PowerShell aktivasyon engeli verirse yalnızca o terminal oturumu için şunu çalıştırıp aktivasyonu tekrar deneyin:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv312\Scripts\Activate.ps1
```

Python 3.12 sanal ortamı hazırsa yalnızca proje klasörüne geçip onu etkinleştirin:

```powershell
Set-Location -LiteralPath "$env:USERPROFILE\Desktop\Hareket_Algilama_Projeleri\Sudenaz_Projesi"
.\.venv312\Scripts\Activate.ps1
```

Ardından backend'i çalıştırın; bu pencere açık kalmalı:

```powershell
python -m uvicorn webapp.backend.app.main:app --host 127.0.0.1 --port 8000
```

`Uvicorn running on http://127.0.0.1:8000` benzeri satır görünce backend hazırdır. Hata olursa bu pencereyi kapatmayın; hata metni backend'e aittir.

## 3. Web arayüzünü başlatın

İkinci PowerShell penceresi açın. İkinci pencere proje klasöründe değilse yine proje köküne geçin. Frontend paketleri henüz kurulmamışsa `npm ci` bir kez çalıştırın:

```powershell
Set-Location -LiteralPath "$env:USERPROFILE\Desktop\Hareket_Algilama_Projeleri\Sudenaz_Projesi\webapp\frontend"
npm ci
npm run dev
```

`npm ci` daha önce başarılı olduysa her sunum açılışında şu iki komut yeterlidir:

```powershell
Set-Location -LiteralPath "$env:USERPROFILE\Desktop\Hareket_Algilama_Projeleri\Sudenaz_Projesi\webapp\frontend"
npm run dev
```

`Local: http://127.0.0.1:5173/` satırından sonra tarayıcıda **http://127.0.0.1:5173** adresini açın. Sunum boyunca iki terminal penceresini de açık bırakın. Bitirince her terminalde `Ctrl+C` ile durdurun.

## 4. Sunum sırası: tıklamalar, değerler ve anlatım

Gerçek kamera sunumun **ilk ve ana demosu** olacak. Sıra şu: **Canlı Kamera → Genel Bakış → Algılama Ayarları → Video Analizi → CDnet Deneyleri → Performans Analizi → Metodoloji/Kaynaklar**. Aşağıdaki Canlı Kamera adımını önce prova edin; diğer bölümler sonraki sıralı anlatım içindir. Toplam akış yaklaşık 8–10 dakika sürer. İlk sunumda her ayarı değiştirmek zorunda değilsiniz; önerilen değerleri aşağıda aynen girin. Bir sayı alanına tıklayıp `Ctrl+A` ile eski değeri seçin, yeni değeri yazın. Açılır listede değere tıklayın.

### Sunumdan önce canlı kamera provası — mutlaka önce yapın

1. Kamera uygulaması, Zoom/Teams veya tarayıcıdaki başka kamera sekmeleri açıksa kapatın; kamerayı aynı anda başka uygulama kullanmasın.
2. Backend terminalinde `(.venv312)` göründüğünü ve `python -m uvicorn ...` komutunun hâlâ çalıştığını doğrulayın. Frontend terminalinde Vite çalışıyor olmalı.
3. Tarayıcıda `http://127.0.0.1:5173/canli-kamera` adresini açın. Üstte **Backend bağlı** görmeden devam etmeyin.
4. **Kamerayı başlat**'a basın. Tarayıcı izin penceresi çıkarsa **İzin ver** deyin. İzin daha önce reddedildiyse adres çubuğunun solundaki site izinleri/kilit simgesinden kamera iznini **İzin ver** yapın ve sayfayı yenileyin.
5. Gerçek görüntü **Orijinal** panelinde görünmeli. Elinizi kadraja sokup çıkarın; `Hareket sonucu` panelinde kutu ve `BÖLGE` sayısı değişmeli. **Anlık ölçüm** alanındaki FPS/İşlem/Eşik değerleri `—` olmaktan çıkmalı.
6. Değerleri kontrol edin: `Sabit Threshold`, `25`, `21 × 21`, `600`. Bir hareket yaptırdıktan sonra **Ayarları uygula**'ya basın.
7. Hareket bildirimi gösterecekseniz **Bildirim izni ver**'e basın ve izin verin; sonra kadraja tekrar hareket yaptırın.
8. Kısa kayıt için **Video kaydını başlat** → 3–5 saniye hareket → **Kaydı bitir** → **Son kaydı indir** adımlarını prova edin. Hareket geçmişinde olay zamanı ve **Anlık görüntüyü indir** bağlantısını da kontrol edin.
9. Prova sonunda **Durdur**'a basın. Sunum günü aynı adımları canlı olarak tekrarlayın.

**Canlı kamera başarısız olursa:** Önce üstteki backend durumunu kontrol edin. “Backend çevrimdışı” ise backend komutu çalışmıyor; `(.venv312)` etkin terminalde backend'i yeniden başlatın. Backend bağlı olduğu halde kamera başlamıyorsa işletim sistemi kamera gizlilik izinlerini kontrol edin, kamerayı kullanan diğer uygulamaları kapatın, tarayıcı site iznini açın ve sayfayı yenileyin. Bu kontrolleri sunumdan önce deneyin; sunumda ilk kez izin ayarı aramayın.

### Başlangıçta söyleyebileceğiniz giriş

> “Projem Hareket Algılayan Güvenlik Kamerası. Kameradan veya videodan gelen ardışık kareleri karşılaştırarak hareket bölgelerini bulan bir prototip. Bu ekranda gerçek zamanlı görüntüyü ve CDnet veri kümesindeki ölçüm sonuçlarını göstereceğim.”

### A. Genel Bakış — önce sonuçları gösterin (1 dakika)

1. Sol kenar çubuğunun en üstündeki **Genel Bakış**'a tıklayın.
2. Başlığın altında/üst çubukta **Backend bağlı** durumunu görün. “Backend çevrimdışı” ise sunuma devam etmeyin; backend terminalini kontrol edin.
3. Metrik kartlarını ve Sabit/Otsu çubuk grafiğini gösterin. Sayfa yüklenirken kısa süre `—` görünürse 2–3 saniye bekleyin.
4. Şunu söyleyin: “Sabit eşik, her karede aynı 25 değerini kullanıyor. Otsu, eşiği her karede otomatik seçiyor. Bu yedi sekansın makro F1 değeri Sabit için yaklaşık 34,7%, Otsu için yaklaşık 16,5%. Otsu daha çok hareketi yakalayabiliyor ama yanlış alarmlar da arttığından F1'i daha düşük.”

### B. Algılama Ayarları — önerilen değerleri girin (1 dakika)

1. Sol menüden **Algılama Ayarları**'na tıklayın.
2. **Sabit Threshold** kartını seçin.
3. **Fixed threshold** kaydırıcısını `25` yapın. Değerin yanında `25` yazmalı.
4. **Gaussian Blur kernel** listesinden `21 × 21` seçin.
5. **Minimum contour alanı** alanına `600` yazın.
6. **Ayarları kaydet**'e basın; “Kaydedildi” mesajı görünmeli. Ayar bu tarayıcıda saklanır ve Canlı Kamera, Video Analizi ve CDnet Deneyleri ekranlarında başlangıç ayarı olarak yüklenir.
7. Otsu'yu göstermek için **Otsu Threshold** kartına bir kez tıklayın; fixed threshold kaydırıcısının devre dışı kaldığını belirtin.
8. Sunumun geri kalanında Sabit örneği kullanmak için tekrar **Sabit Threshold**'a tıklayın ve değerleri `25`, `21 × 21`, `600` olarak kontrol edin.
9. Şunu söyleyin: “Threshold fark görüntüsündeki değişimin ne kadar güçlü olması gerektiğini belirliyor. Blur küçük görüntü gürültülerini yumuşatıyor. Minimum alan ise çok küçük konturları eliyor.”

#### Kısa ve etkili canlı karşılaştırma

Blur ve minimum alanı değiştirmeyin; sunum boyunca `21 × 21` ve `600` kalsın. Böylece iki kısa denemede yalnızca threshold yöntemini/eşiğini karşılaştırırsınız. Kamera açıkken sağdaki **Algılama kontrolü** alanını kullanın; her değişiklikten sonra **Ayarları uygula**'ya basın. Aynı el hareketini/kadrajı tekrar edin.

1. **Başlangıç:** Algılama Ayarları sekmesinde `Sabit Threshold`, eşik `25`, blur `21 × 21`, minimum alan `600` seçip **Ayarları kaydet**'e basın. **Canlı Kamera**'ya geçip kamerayı başlatın. Elinizi 2–3 saniye hareket ettirin. Önce **Grayscale / Blur** panelinde renkli karenin gri ve yumuşatılmış halini; sonra **Difference / Threshold** panelinde değişen piksellerin beyaz çıktığını; son olarak **Hareket sonucu** panelinde yeterince büyük konturun kutuya dönüştüğünü gösterin.
2. **Eşik değişikliği:** Kamera açıkken `Fixed threshold` değerini `50` yapın; blur `21 × 21` ve minimum alan `600` kalsın. **Ayarları uygula**'ya basıp aynı el hareketini yapın. Önce **Difference / Threshold** panelindeki beyaz piksel alanlarının azalıp azalmadığını, sonra **Hareket sonucu** panelindeki küçük kutuların azalıp azalmadığını gösterin. Şunu söyleyin: “Eşik yükselince daha küçük kare farklarını beyaz maske yapmıyoruz. Maske küçülebilir; alan filtresini geçen kontur sayısı da azalabilir.”
3. **Otsu karşılaştırması:** `Threshold yöntemi`ni `Otsu Threshold` seçin; blur `21 × 21`, minimum alan `600` kalsın. **Ayarları uygula**'ya basın. **Difference / Threshold** panelindeki yeni maskeyi ve anlık **Eşik** değerini gösterin; Fixed threshold'un devre dışı kaldığını belirtin. Şunu söyleyin: “Sabit yöntemde eşiği ben verdim; Otsu ise her karede görüntü histogramından seçiyor. Otomatik olması her sahnede mutlaka daha iyi demek değil.” Kutu sayısının kesin artacağını/azalacağını iddia etmeyin; sahneye göre değişir.
4. **Sunum sonu ayarını geri yükleyin:** `Sabit Threshold / 25 / 21 × 21 / 600` seçip **Ayarları uygula**'ya basın.

Her denemede elinizi benzer hız ve büyüklükte hareket ettirin, kamerayı/ışığı değiştirmeyin. Öğretmen blur veya minimum alanın sonucunu da görmek isterse aşağıdaki kısa ek denemeleri yapın.

#### Blur ve minimum alanı panellerle gösterin (sorulursa)

- **Blur denemesi:** `Sabit / eşik 25 / blur 5 × 5 / alan 600` seçip **Ayarları uygula**'ya basın. **Grayscale / Blur** panelinde 21 × 21'e göre daha az yumuşatma ve daha fazla küçük ayrıntı/gürültü görünmesini bekleyin. **Difference / Threshold** panelinde daha ayrıntılı fark pikselleri çıkabilir; **Hareket sonucu**nda küçük bölgeler de kutuya dönüşebilir. “Blur eşik değildir; karşılaştırmadan önce görüntüyü yumuşatır. Küçük kernel ayrıntıyı, büyük kernel gürültü azaltmayı öne alır.” Blur değişikliğinden sonra 1 saniye bekleyip aynı hareketi tekrarlayın.
- **Minimum alan denemesi:** `Sabit / eşik 25 / blur 21 × 21 / alan 1500` seçip uygulayın. **Grayscale / Blur** ve **Difference / Threshold** panelleri benzer kalmalı; minimum alan bu iki aşamayı değil, kutu çizilecek konturları filtreler. **Hareket sonucu**nda 1500 piksel-kareden küçük konturların kutusu kaybolmalı, daha büyük hareketler kalmalıdır. “Eşik maskeyi üretir; minimum alan maskeden sonra küçük konturları kutu olmaktan çıkarır.”

Her ek denemeden sonra temel ayara dönün: `Sabit / 25 / 21 × 21 / 600`.

#### Kısa soru-cevap hazırlığı

- **“Threshold'u düşürürsek ne olur?”** — Daha zayıf piksel değişimleri maskeye girer; hassasiyet artar ama yanlış alarmlar da artabilir.
- **“Otsu neden her zaman daha iyi değil?”** — Otsu otomatik eşik seçer; fakat görüntü histogramı her zaman hareket/arka planı iyi ayırmaz. Bu projedeki yedi sekansın makro F1'inde Sabit daha yüksek çıktı.
- **“Blur paneli neyi gösteriyor?”** — Kameradan gelen karenin gri tona çevrilmiş ve Gaussian kernel ile yumuşatılmış halini. `21 × 21` daha güçlü yumuşatma yapar; gürültüyü azaltabilir ama küçük ayrıntıyı da yumuşatır.
- **“Threshold ile minimum alanın farkı ne?”** — Threshold piksel farkının beyaz maske olup olmayacağını belirler. Minimum alan daha sonra kontur alanını piksel-kare (px²) olarak kontrol edip küçük kontura kutu çizmez.
- **“Minimum alanı artırınca maskem neden aynı?”** — Minimum alan maske üretme aşamasında değil, konturları kutuya çevirme aşamasında çalışır. Fark Threshold maskesinde değil, Hareket sonucu panelindeki kutularda görünür.
- **“Neden aynı hareketi tekrarlıyoruz?”** — Kontrollü karşılaştırma için; tek ayarı değiştirip hareketi benzer tutarak farkı o ayara bağlarız.
- **“Kişi durursa kutu kalır mı?”** — Ardışık kare farkı azaldığı için kişi durunca kutu kaybolabilir. Sistem nesne/kişi tanıma yapmaz.
- **“Kamera oynarsa?”** — Kamera sarsıntısı veya ışık değişimi tüm sahnede piksel farkı oluşturup yanlış bölgeler çıkarabilir; prototip kamera hareketini telafi etmiyor.
- **“İnsan/araç tanıyor mu?”** — Hayır. Sistem piksel farkından hareket bölgeleri çıkarır; kutular kişi kimliği veya nesne sınıfı anlamına gelmez.

### C. Video Analizi — kameradan bağımsız yedek demo

1. Sol menüden **Video Analizi**'na tıklayın.
2. **Video dosyasını seçin veya bırakın** alanına tıklayın; proje klasöründe `test_videolari` klasörünü açıp `kalabalik_trafik_1896.webm` dosyasını seçin. Bu trafik videosu 2.668 kare içerir ve hareketi sahil videosundan daha belirgin göstermek için önerilir.
3. Sağdaki **İşleme ayarları** bölümünde şu değerleri girin: `Threshold yöntemi = Sabit Threshold`, `Fixed threshold = 25`, `Gaussian blur = 21 × 21`, `Minimum alan = 600`.
4. **Analizi başlat**'a bir kez basın. `Kuyrukta`/`İşleniyor` durumunu ve ilerleme çubuğunu gösterin. Aynı düğmeye tekrar basmayın.
5. İş durumu **Tamamlandı** olunca üç önizlemeyi soldan sağa anlatın: orijinal kare, siyah-beyaz threshold maskesi, hareket kutuları çizilmiş sonuç. Videonun sonunda siyah kapanış kareleri varsa uygulama artık önizlemeyi siyah kareyle değiştirmeden önceki anlamlı kareyi korur.
6. Şunu söyleyin: “Video kare kare ve sıralı işleniyor; bu yüzden sonucu videonun farklı anlarından örnek karelerle görebiliyorum.”
7. Beklenenden uzun sürerse **İptal et** düğmesi iş varken görünür. Ancak sunumdan önce aynı videoyu bir kez deneyip tamamlanmasını bekleyin.

### D. Canlı Kamera, olaylar ve kayıt

1. Sol menüden **Canlı Kamera**'ya tıklayın. Önce `Threshold yöntemi = Sabit Threshold`, `Fixed threshold = 25`, `Gaussian blur = 21 × 21`, `Minimum alan = 600` değerlerini girin (kamera başlamadan ayar alanları etkindir).
2. **Kamerayı başlat**'a tıklayın. Tarayıcı “Kameraya izin verilsin mi?” diye sorarsa **İzin ver**'i seçin.
3. Önce kameranın görüntü verdiğini kontrol edin. Elinizi kameranın önünde yavaşça hareket ettirin.
4. Dört paneli soldan sağa gösterin: **Orijinal**, **Grayscale / Blur**, **Difference / Threshold**, **Hareket sonucu**. Hareket kutusu çıktığında ekranda `BÖLGE` sayısı artar.
5. **Anlık ölçüm** kartında `FPS`, `İşlem`, `Bölge`, `Eşik` alanlarını gösterin. FPS kare hızını, işlem ms değeri bir kare için harcanan süreyi belirtir; bunlar bilgisayara göre değişir.
6. **Ayarları uygula**'ya basmadan önce bir değeri değiştirip (ör. threshold'u `35` yapıp) hareket kutularındaki değişimi gösterebilirsiniz. Sonra tekrar `25` yapıp **Ayarları uygula**'ya basın.
7. Bildirim göstermek için kamera izninden ayrı olarak **Bildirim izni ver**'e basın. Tarayıcı sorarsa **İzin ver**'i seçin; buton **Bildirimler açık** olmalı. Bu, sesli alarm değil, tarayıcı/Windows'un görsel bildirim banner'ıdır; uygulama özel bir bildirim sesi çalmaz.
8. Bildirimi tetiklemek için önce kamerada hareketsiz bekleyip **Bölge** değerinin `0` olmasını sağlayın, sonra elinizi kadrajda belirgin biçimde hareket ettirin. Her sürekli hareket dönemi için hareket başlangıcında bir bildirim beklenir; her video karesinde yeni bildirim atılmaz. **Hareket olay geçmişi**'nde yeni olay da görünmelidir.
9. Olay geçmişine olay ekleniyor ama masaüstü bildirimi görünmüyorsa tarayıcının bu site için **Bildirimler** iznini ve Windows **Bildirimler / Rahatsız Etmeyin** ayarlarını kontrol edin. Olay geçmişine de eklenmiyorsa hareket bölgesi algılanmamıştır; kadrahta daha büyük/belirgin hareket yapıp tekrar deneyin.
10. **Video kaydını başlat**'a basın, 3–5 saniye bekleyin ve **Kaydı bitir**'e basın. Sonra görünen **Son kaydı indir** bağlantısına basın; indirilen dosya `.webm` olur.
11. **Hareket olay geçmişi** bölümünde olayın saati ve bölge sayısı görünür. **Anlık görüntüyü indir** bağlantısını gösterin. **Olay geçmişini temizle**'ye basmayın; sunum için kayıt kalsın.
12. En son **Durdur**'a basın. Böylece kamera kullanımda kalmaz.

Bu bilgisayarda fiziksel webcam doğrulanamadı. Sunum öncesi kendi bilgisayarınızda kısa bir kamera denemesi yapın. Kamera açılamazsa hata üzerinde oyalanmayın; **Video Analizi** akışına geçin ve bunun örnek video üzerinden aynı algılama hattını gösterdiğini söyleyin. Bölge numaraları kısa süreli hareket bölgelerini izler; kişi tanıma/kimlik doğrulama değildir.

### E. CDnet Deneyleri

1. Sol menüden **CDnet Deneyleri**'ne tıklayın. Sekansların yanında `HAZIR` yazdığını ve sayacın `7/7` olduğunu gösterin.
2. Uzun bir toplu deney başlatmamak için **Temizle**'ye tıklayın. Listede yalnızca **highway** satırının solundaki kutuyu işaretleyin; sayaç `1/7` olmalı.
3. **Yöntemler** altında hem **Sabit Threshold** hem **Otsu Threshold** işaretli kalsın.
4. **Deney parametreleri** bölümünde `Threshold yöntemi = Sabit Threshold`, `Fixed threshold = 25`, `Gaussian blur = 21 × 21`, `Minimum alan = 600` seçin.
5. **Deneyi başlat**'a bir kez basın. İş durumu/ilerleme alanı çıkana kadar bekleyin. Bu deney tüm 1700 kareyi değerlendirebildiği için diğer ekranlardan uzun sürebilir.
6. Tamamlanınca orijinal kare, Ground Truth (veri kümesinin gerçek etiketi), tahmin maskesi ve iki yöntemin sonuç satırlarını gösterin.
7. Şunu söyleyin: “Bu, model tahmini ile CDnet'in elle etiketlenmiş Ground Truth maskesini karşılaştırıyor. Web deneyi ayrı kaydedilir; daha önceki final sonuç CSV'sini ezmez.”
8. Sunum kısa ise bu deneyi başlatmayın; yalnızca `HAZIR` sekans listesini gösterin ve sonraki **Performans Analizi** ekranındaki hazır sonuçları kullanın.

### F. Performans Analizi

1. Sol menüden **Performans Analizi**'ne tıklayın.
2. Üstte **Final CSV** seçili kalsın. Metrik kartlarını, F1/IoU grafiğini, Precision–Recall grafiğini, hata oranlarını ve işlem süresi grafiğini aşağı doğru gösterin.
3. Tablo arama alanına `highway` yazın; yalnızca o sekansa ait satırları inceleyin. Aramayı silin.
4. Yöntem açılır listesinden önce `Sabit Threshold`, sonra `Otsu Threshold` seçerek tablo satırlarının değiştiğini gösterin; en son `Tümü`ne dönün.
5. Tablo başlığındaki `F1`'e tıklayarak sıralamayı deneyin. Sunum sonunda **CSV indir**'e basmak zorunlu değil; basarsanız yalnızca tarayıcıya indirme yapar.
6. **Web deneyi** düğmesine ancak CDnet deneyini gerçekten çalıştırdıysanız tıklayın. Henüz çalıştırmadıysanız boş görünmesi normal; tekrar **Final CSV**'ye dönün.

### G. Metodoloji ve Kaynaklar

1. Sol menüden **Metodoloji**'ye tıklayın. Şemayı soldan sağa anlatın: kamera/video karesi → gri görüntü → blur → ardışık kare farkı → threshold maskesi → kontur/alan filtresi → hareket kutusu.
2. Sonra **Kaynaklar**'a tıklayıp OpenCV ve CDnet bağlantılarının kaynak olarak bulunduğunu gösterin. Sunum süreniz azsa bu son ekranı hızlı geçebilirsiniz.

### Sunum bitiş cümlesi

> “Prototip, kamera veya videoda hareket bölgelerini gerçek zamanlı buluyor; CDnet deney ekranı da tahminleri Ground Truth ile ölçüyor. Bu bir hareket algılama çalışmasıdır, yüz veya kişi kimliği tanımaz.”

## 5. Sunum öncesi kısa kontrol

- Backend terminalinde uvicorn hata vermeden çalışıyor.
- Frontend terminalinde Vite `127.0.0.1:5173` adresini yazıyor.
- Genel Bakış'ta **Backend bağlı** ve yedi CDnet sekansı görünüyor.
- Örnek `kalabalik_trafik_1896.webm` video dosyası proje içindeki `test_videolari` klasöründe mevcut.
- Kamera izni ve webcam önceden denenmiş; olmazsa video analizi yedek akış olarak hazır.

