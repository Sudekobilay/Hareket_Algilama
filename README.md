# Sudenaz — Frame Differencing Hareket Algılama

Bu proje, Ortak_Sablon'dan bağımsız çalışır. Algoritma `src/frame_differencing.py` içindedir; kod akışı gri ton, Gaussian Blur, absdiff, binary threshold, dilation/closing ve contour alan filtresidir. İlk kare referans olarak tutulur; takip eden karelerde değişim bulununca sınırlayıcı kutular çizilir.

## Kurulum / çalıştırma

Python 3.10+ (Tkinter dâhil), webcam veya video dosyası gerekir.

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python main.py
```

Linux/macOS: etkinleştirme komutu `source .venv/bin/activate` olur. Kamera izni veya aygıtı yoksa “Video dosyası seç” ile MP4/AVI/MOV/MKV kullanın. Videolar sona gelince başa sarar.

## Webapp'i çalıştırma

Webapp, React + TypeScript + Vite frontend ve FastAPI backend bileşenlerinden oluşur. Backend mevcut `src/frame_differencing.py`, `src/cdnet_evaluator.py` ve proje CSV dosyalarını doğrudan kullanır.

### Backend

`Sudenaz_Projesi\webapp\backend` klasöründe:

```powershell
cd webapp\backend
py -m venv .venv
.\.venv\Scripts\Activate.ps1
py -m pip install -r requirements.txt
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Backend adresi `http://127.0.0.1:8000` olur. API sağlık kontrolü: `http://127.0.0.1:8000/api/health`.

### Frontend

Yeni terminalde `Sudenaz_Projesi\webapp\frontend` klasöründe:

```powershell
cd webapp\frontend
npm install
npm run dev
```

Frontend adresi `http://127.0.0.1:5173` olur. Varsayılan backend adresi `http://127.0.0.1:8000`'dir. Farklı bir backend adresi için:

```powershell
$env:VITE_API_BASE="http://127.0.0.1:8000"
npm run dev
```

Production build:

```powershell
npm run build
```

Türkçe IEEE rapor PDF'i backend üzerinden `http://127.0.0.1:8000/api/report/pdf` adresinden indirilebilir.

## Kullanım ve parametreler

- **Threshold:** düşük değerler küçük parlaklık farklarına daha duyarlıdır; gürültü de artabilir.
- **Blur kernel:** Gaussian yumuşatma boyutu; işlem tek pozitif sayıya yuvarlar.
- **Minimum contour alanı:** küçük değişim bölgelerini eler.
- FPS, her karenin işlem süresi ve tespit edilen contour sayısı alt satırda görünür.
- Işık/hareket notunu yazıp **Ölçümü CSV'ye kaydet** seçin. O andaki parametreler ve metrikler `experiments/deney_kayitlari.csv` dosyasına eklenir. Deney yapılmadıkça dosyada yalnızca başlık satırı bulunur.

## Klasörler

`src/`: algoritma ve CSV kodu · `experiments/`: boş kayıt şablonu · `screenshots/`: kendi ekran görüntüleriniz · `recordings/`: kendi kayıtlarınız · `report/`: proje raporu.

Rapor: [report/rapor.md](report/rapor.md). CSV ölçümleri otomatik başarı iddiası değildir; farklı koşulları deneyerek kaydedin.

## Eşikleme seçenekleri

Arayüzde **Sabit Threshold** varsayılan olarak seçilidir ve mevcut 0–100 threshold kontrolünü kullanır. **Otsu Threshold** seçildiğinde bu kontrol devre dışı kalır; Otsu, o anki `absdiff` görüntüsünün histogramından eşiği her kare için otomatik belirler. İki mod da aynı threshold maskesi, dilation/closing ve contour hattına devam eder. Alt bölümde kullanılan yöntem ve son işlem karesindeki eşik değeri gösterilir.

CSV'ye hem `threshold_method` hem de `threshold_used` (gerçek karede uygulanan değer) yazılır. `threshold` sütunu sabit eşik ayarını ayrıca saklar; Otsu modunda bu ayar kullanılmaz.

## CDnet 2014 offline değerlendirme

Canlı GUI'den bağımsız değerlendirici, proje kökünden çalıştırılır:

```powershell
py evaluate_cdnet.py --validate-only
py evaluate_cdnet.py --sequence office
```

Varsayılan veri yolu ana klasördeki `CDnet2014/Sudenaz` klasörüdür. İkinci komut seçilen sekansın Sabit ve Otsu eşikleme sonuçlarını aynı karelerde işler ve `experiments/cdnet_offline_results.csv` dosyasına sekans ve makro ortalama satırları ekler. Tüm sekansları çalıştırmak için `--sequence` vermeyin. Özel veri yolu `--data-root` ile belirtilebilir.

Kareler sayısal kimlikleriyle eşleştirilir (`inNNNNNN.jpg` / `gtNNNNNN.png`); kare eksikse başka GT ile kaydırma yapılmaz. Algoritma her sekans başında sıfırlanır ve tüm input karelerini sıralı işler. Skor yalnızca temporalROI içinde, ROI.bmp beyaz bölgesinde ve GT 0/50/255 etiketlerinde hesaplanır; 50 background, 85 ve 170 ignore kabul edilir. PWC yüzde olarak, FPR-S yalnızca GT shadow (50) piksellerindeki yanlış foreground oranı olarak kaydedilir. Decode süreleri input ve GT için ayrı, algoritma işlem süresi ayrıca ölçülür. Varsayılan parametreler GUI varsayılanlarıdır; test GT'sine bakarak ayarlanmaz.

CSV'deki `MACRO_AVERAGE` satırları sekans metriklerinin ağırlıksız ortalamasıdır. `--algorithm` ve parametre seçenekleriyle tek yöntem/ayar seçilebilir; tüm seçenekler `py evaluate_cdnet.py --help` çıktısındadır. Ön kontrol, GT/ROI boyutlarını, temporalROI aralığını, etiketleri ve skorlanabilir piksel sayılarını raporlar.
