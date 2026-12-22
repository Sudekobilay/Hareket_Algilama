# Rapor ekran görüntüleri

Bu klasör, raporda kullanılmak üzere düzenlenmiş ekran görüntülerini içerir.
Dosya adlarındaki sıra numaraları önerilen rapor sırasını gösterir.

| Dosya | İçerik / kullanım |
|---|---|
| `01_genel_bakis.png` | Uygulamanın genel bakışı ve özet metrikler |
| `02_metodoloji_islem_hatti.png` | Frame Differencing işlem hattı |
| `03_canli_kamera_baslangic_esik25_blur21_alan600.png` | Canlı kamera temel ayarları ve hareket sonucu |
| `04_canli_kamera_esik15.png` | Sabit eşik 15 deney görüntüsü |
| `05_canli_kamera_esik40.png` | Sabit eşik 40 deney görüntüsü |
| `06_canli_kamera_blur7.png` | Gaussian blur 7 × 7 deney görüntüsü |
| `07_canli_kamera_blur25.png` | Gaussian blur 25 × 25 deney görüntüsü |
| `08_canli_kamera_minimum_alan300.png` | Minimum alan 300 deney görüntüsü |
| `09_canli_kamera_minimum_alan1200.png` | Minimum alan 1200 deney görüntüsü |
| `10_video_analizi_tamamlandi.png` | Video analizinin tamamlanması ve üçlü önizleme |
| `11_cdnet_highway_kare1700.png` | highway sekansı; kare 1700, Ground Truth `scored` |
| `12_kod_fark_ve_esikleme_ornegi.png` | Fark ve eşikleme kodu biçimlendirilmiş görseli |
| `13_kod_maske_kontur_alan_filtresi_ornegi.png` | Maske, kontur ve alan filtresi kodu biçimlendirilmiş görseli |
| `15_cdnet_sonuclar_tablosu.png` | CDnet web deneyi sonuç tablosu (seçili sekanslar) |
| `16_performans_grafikleri.png` | Final CSV performans grafikleri |
| `17_cdnet_yedi_sekans_temsel_kareler.png` | CDnet 2014: the seven project sequences and representative input frames; dataset overview only, not predictions or metrics |

## Kullanım notları

- `04`–`09` canlı kamera görüntülerinde ekran yakalama sırasında arayüz kararmış görünüyor. Deney kaydı olarak saklanmıştır; nihai raporda kullanmadan önce normal parlaklıkta yeniden ekran görüntüsü alınması önerilir.
- `12` ve `13` kod görselleri biçimlendirilmiş kod parçalarıdır; editör adı ve satır numarası görünmediği için tek başlarına kaynak kodun VS Code kanıtı sayılmaz. Kod kanıtı isteniyorsa gerçek `src/frame_differencing.py` dosyasından ekran görüntüsü ekleyin.
- `11` kare karşılaştırmasını, `15` ise tabloyu gösterir; bunlar farklı kanıtlardır. `15` yalnızca ekranda yer alan seçili sekans sonuçlarını gösterir, yedi sekansın tamamı olarak yorumlanmamalıdır.
- `screenshots/e-destek/` klasöründeki beş aday görsel yerel sunum/yükleme kopyalarıdır ve `.gitignore` nedeniyle GitHub'a eklenmez.
