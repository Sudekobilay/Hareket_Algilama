# Hareket Algılayan Güvenlik Kamerası

**Alt başlık:** Frame Differencing ile gerçek zamanlı hareket algılama  
**Proje sahibi:** Sudenaz

Bu depo, frame differencing tabanlı hareket algılama uygulamasını, CDnet 2014 değerlendiricisini ve isteğe bağlı web arayüzünü içerir. Proje `Ortak_Sablon` veya başka bir yerel klasöre bağlı değildir.

## Gereksinimler

- Python 3.10 veya üzeri
- Masaüstü arayüzü için Tkinter (Windows Python kurulumunda genellikle dahildir)
- Web arayüzü için Node.js 20.19+ veya 22.12+ ve npm
- Webcam veya test videosu (masaüstü uygulaması için)
- CDnet değerlendirmesi için ayrıca CDnet 2014 veri seti (aşağıya bakın)

## Masaüstü uygulamasını kurma

Depo kök klasöründe:

### Windows PowerShell

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python main.py
```

### Linux/macOS

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python main.py
```

Kamera yoksa uygulamadaki video açma seçeneğiyle `test_videolari/` içindeki WebM örneklerinden birini seçin. Masaüstü arayüzü hareketli bölge kutuları ve kısa süreli bölge numaraları gösterir; numaralar kişi tanıma veya kalıcı nesne kimliği değildir. Kendi videolarınızı Git’e eklemeden `recordings/` altında tutabilirsiniz.

## Web uygulamasını çalıştırma

### Backend

Depo kökünde yeni bir terminal açın:

```powershell
cd webapp/backend
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Linux/macOS'ta `py -3` yerine `python3` kullanın; etkinleştirme komutu `source .venv/bin/activate` olur. API sağlık kontrolü: <http://127.0.0.1:8000/api/health>.

### Frontend

İkinci terminalde depo kökünden:

```powershell
cd webapp/frontend
npm ci
npm run dev
```

Linux/macOS'ta da aynı npm komutları kullanılır. Uygulama <http://127.0.0.1:5173> adresinde açılır. Backend farklı bir adresteyse PowerShell'de `$env:VITE_API_BASE="http://127.0.0.1:8000"`, Linux/macOS'ta `export VITE_API_BASE="http://127.0.0.1:8000"` ayarlayıp frontend'i başlatın. Üretim derlemesi için `npm run build` çalıştırın.

Canlı Kamera sayfası tarayıcı kamera izniyle çalışır. Hareket algılanınca yerel olay listesi oluşur; “Bildirim izni ver” ile tarayıcı bildirimi açılabilir. Tespit karesi indirilebilir ve “Video kaydını başlat / Kaydı bitir” ile WebM kayıt tarayıcıda oluşturulup indirilebilir. Olay metaverisi tarayıcının `localStorage` alanındadır; kamera görüntüsü sunucuya arşiv olarak kaydedilmez. API ve web sunucusu varsayılan olarak yalnızca `127.0.0.1` üzerinde dinler; kimlik doğrulamalı uzaktan izleme sistemi değildir.

## CDnet 2014 veri seti

Depoda CDnet 2014'ün bu projede kullanılan yedi sekanslık alt kümesi bulunur: `backdoor`, `fountain02`, `highway`, `office`, `streetCornerAtNight`, `turnpike_0_5fps` ve `winterStreet` (yaklaşık 230 MB). Görüntüler Git LFS ile saklanır. Klonlamadan önce Git LFS kurulu olmalıdır; LFS kullanılamıyorsa clone, görüntülerin yerine pointer dosyaları getirebilir.

```powershell
git lfs install
git clone https://github.com/Sudekobilay/Hareket_Algilama.git
cd Hareket_Algilama
git lfs pull
```

Linux/macOS'ta aynı komutları terminalde çalıştırın. LFS dosyaları geldikten sonra depo kökünde `python setup_cdnet.py` (Windows'ta `py setup_cdnet.py` de kullanılabilir) çalıştırın. Bu komut depodaki `CDnet2014/Sudenaz/` alt kümesini uygulamanın varsayılan olarak aradığı, depo klasörünün yanındaki `CDnet2014/Sudenaz/` konumuna kopyalar. Hedefte zaten veri varsa üzerine yazmaz. Kopyalama istemiyorsanız değerlendirme CLI'sine `--data-root CDnet2014/Sudenaz` verin; web API ise mevcut kodda varsayılan kardeş klasör yolunu kullanır.

Veri/GT/ROI dosyalarını kontrol etmek ve bir sekansı çalıştırmak için depo kökünden:

```powershell
python evaluate_cdnet.py --validate-only
python evaluate_cdnet.py --sequence office
```

`--validate-only` veri/GT/ROI yapısını kontrol eder. `--sequence office` Sabit ve Otsu yöntemlerini çalıştırır ve sonuçları `experiments/cdnet_offline_results.csv` dosyasına yazar. Tüm uygun sekansları çalıştırmak için `--sequence` seçeneğini vermeyin. Algoritma seçenekleri için `python evaluate_cdnet.py --help` kullanın. Değerlendirme komutu çıktı CSV'sine yeni satırlar ekler; mevcut final sonuç dosyası ayrı ve salt okunur tutulur. Web performans sayfası `cdnet_final_results.csv` ile `cdnet_highway_results.csv` dosyalarını birleştirip yedi sekansın macro ortalamasını hesaplar.

## Testler

Python ve API test bağımlılıkları: `python -m pip install -r requirements-test.txt`. Depo kökünden `python -m pytest tests/test_cdnet_evaluator.py tests/test_frame_differencing.py webapp/backend/tests/test_api.py -q` ile çalıştırın. Frontend tip kontrolü ve üretim derlemesi için `cd webapp/frontend` ardından `npm run build` kullanın. Testler sentetik kareler ve geçici dosyalarla çalışır; fiziksel webcam testi ayrıca gerçek cihaz/kamera izni gerektirir.

## Dosya ve veri notları

- `src/`: frame differencing ve CDnet değerlendirme/deney kodu.
- `webapp/`: React + TypeScript + Vite frontend ve FastAPI backend.
- `tests/`, `webapp/backend/tests/`: otomatik testler.
- `test_videolari/`: sürümlenmiş küçük örnek videolar.
- `experiments/`: mevcut CSV sonuçları ve deney kayıtları; yeni deney/değerlendirmeler bu dosyalara yazabilir.
- `report/`: proje raporu.
- `screenshots/`, `recordings/`: yerel kullanıcı dosyaları; Git'e dahil edilmez.

`node_modules`, derleme çıktıları, sanal ortamlar, önbellekler, geçici dosyalar ve yüklenen kullanıcı videoları `.gitignore` ile dışarıda tutulur.
