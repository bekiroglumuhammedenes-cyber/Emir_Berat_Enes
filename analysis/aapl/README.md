# AAPL için bir sonraki seans deneyi

Her tahmin AAPL seansı kapandıktan sonra üretilir. Hedef, veri kaynağının izleyen seans için verdiği USD cinsinden düzeltilmiş kapanıştır. Pilot, proje deposundaki sabit veri sürümünü yeniden üretir. Uzatılmış deney tek sağlayıcının güncel tarihsel serisini baştan sona kullanır. Sağlayıcıların düzeltme katsayıları farklı olabildiği için iki serinin fiyat düzeyleri birleştirilmez.

## Yeniden çalıştırma

Proje kökünde Python, NumPy, pandas, scikit-learn ve statsmodels gerekir. Doğrulanan ortamda kütüphane sürümleri sırasıyla 2.5.5, 3.1.1, 1.9.1 ve 0.15.0 idi.

```bash
python scripts/aapl_backtest.py --mode pilot
python scripts/aapl_backtest.py --mode extended --prices /path/to/aapl_daily.csv --out /path/to/local-results
```

Girdi CSV dosyasında `date`, `adj_close` ve `volume` alanları bulunur. Birden çok sembol içeren dosyada `stock_symbol` veya `symbol` alanı AAPL satırlarını seçer. Her fiyat satırının ardışık borsa seanslarına denk geldiğini güncel veri hazırlama adımında kontrol edin. Tarih sırası, yinelenen tarihler ve pozitif/sayısal değerler eğitim betiğinde yeniden denetlenir.

Betik dönem, satır sayıları, ölçülen eğitim süreleri ve kaynak dosyasının SHA-256 özetini `run.json` içine kaydeder. Her örnek için tahmin üretim seansı `origin_date`, hedef seans `target_date`, sonuç `actual` alanındadır. Pilot için API’nin kullanabileceği Ridge katsayıları ve StandardScaler parametreleri `ridge.json` içinde yer alır. Hacim göreli ölçekte, getiri ve oynaklık ondalık kesir olarak modele girer.

## Değerlendirme

| Yöntem | Tek seans tahmini |
|---|---|
| Naif | Son gerçekleşmiş düzeltilmiş kapanışı kullanır. |
| Ridge | Son 1, 5 ve 20 seansın getirilerini, 20 seanslık günlük getiri standart sapmasını ve hacmin 20 seanslık ortalamasına oranını kullanır. Eğitim kümesinde ölçeklenen girdilerle ertesi seansın getirisini tahmin eder. `alpha=1`. Getiri son fiyatla çarpılarak fiyat tahminine çevrilir. |
| ARIMA(5,1,0) | Geçmiş kapanışlara uyum sağlar. Her hedef seans için yalnızca önceki kapanışlar koşulunda tahmin üretir. Bir seansın fiyatı gözlenince durum güncellenir. Katsayılar dönem boyunca sabittir. |

Ridge'in son eğitim etiketi ilk tahmin anında gerçekleşmiştir. ARIMA ilk tahmin anına kadar bilinen tüm kapanışları kullanır. Yöntemlerin üçü de aynı hedef seanslarda puanlanır. Ortalama mutlak hata (MAE) ve karekök ortalama kare hata (RMSE) düzeltilmiş USD cinsindendir. MAPE ortalama mutlak yüzde hatayı, `100 × (1 − model MAE / naif MAE)` ise naife göre hata azalmasını verir.

Pilot 2020 başında eğitimi keser. Uzatılmış deney 2023, 2024 ve 2025 başlarında genişleyen eğitim pencereleri kullanır. Her yılın verisi yalnızca o yılın tahminleri tamamlandıktan sonra sonraki eğitim penceresine katılır. Üç doğrulama yılının tahminleri bir araya getirilir ve en küçük MAE'ye sahip yöntem seçilir. Eşitlikte öncelik sırası naif, Ridge, ARIMA’dır. 2026 değerlendirmesinde yalnız seçilen yöntem ve naif referans puanlanır.

| Pencere | Seans | Naif MAE | Ridge MAE | ARIMA MAE |
|---|---:|---:|---:|---:|
| Eski kaynaktan pilot, 2020–2022 | 755 | 2,0604 | 2,0641 | 2,0634 |
| Güncel kaynaktan doğrulama, 2023–2025 | 752 | 2,1977 | 2,2037 | 2,2192 |
| Dokunulmamış dönem, 2 Ocak–7 Aralık 2026 | 234 | 3,5399 | — | — |

Ridge 2023 ve 2024'te naif yönteme göre küçük MAE düşüşleri sağladı. 2025 sonuçları bu kazanımı geri aldı. Toplam doğrulama MAE’si naif yöntem için en düşüktü. Bu nedenle final dönemi seçilmiş naif yöntemin 234 öngörüsünü içerir. Final RMSE 4,8525 USD, MAPE %1,1840. Bu metrikler fiyat hatasını ölçer ve hareket yönünü doğru bilme yüzdesi vermez.

23 Aralık 2022 kapanışından 27 Aralık kapanışına naif tahmin 131,8600, Ridge 131,8831, ARIMA 131,8886 ve gerçekleşme 130,0300 USD'dir. 10 Kasım 2022'de kapanış bir önceki seansa göre 12 USD yükselmiş, üç tahmin de yaklaşık 12 USD aşağıda kalmıştır. Bu iki örnek küçük hareketlerden ani sıçramalara kadar hatanın değişebildiğini gösterir.

Pencereler tarih sırasına göre ayrılmıştır. Güncel veri sağlayıcısının tarihsel düzeltmeleri sonradan revize edilebilir. Deney, her tarihte yayımlanan ham fiyat akışının arşivlenmiş kopyasıyla yapılan bir işlem simülasyonu değildir. Tek hissedeki sonuçlar diğer şirketlere genellenemez.
