# 14 şirket için bir seans ileri kapanış tahmini

Her şirkete ayrı model uydurulur. Tahmin o günkü seans kapandıktan sonra üretilir. Ölçülen hedef ertesi borsa seansının düzeltilmiş USD kapanışıdır. Tarihler ABD piyasasının yerel seans tarihleridir.

## Deney düzeni

1. **Pilot.** Projenin eski CSV dosyasında her şirket için aynı kronolojik deney yeniden çalıştırılır. Eğitim hedefleri 2020'den öncedir. Test hedefleri 2020–2022 arasındadır. META'nın eski kaynakta 30 Aralık 2022 kaydı bulunduğundan 756, diğer şirketlerin her birinde 755 test hedefi vardır.
2. **Doğrulama.** Güncel kaynağın tüm geçmişi aynı sağlayıcıdan alınır. Her şirket için 2023, 2024 ve 2025'in ilk tahmininden önce o güne kadar sonuçlanmış örneklerle eğitim yapılır. Modeller aynı 250, 252 ve 250 hedef seansında karşılaştırılır. Üç yılın 752 doğrulama satırında en düşük ortalama mutlak hatayı (MAE) sağlayan yöntem seçilir. Eşitlikte sıra naif, Ridge, ARIMA'dır.
3. **Final.** 2026'dan önceki verilerle seçilmiş model eğitilir. 2 Ocak–8 Aralık 2026 arasında şirket başına 235 tahmin puanlanır. Kıyas için son kapanışı taşıyan naif yöntem aynı günlerde ölçülür. Final verileri seçim adımına girmez. Final sonuçlarını gördükten sonra seçimi değiştirmek yeni bir değerlendirme dönemi gerektirir.

Ridge getiri modeli, eğitim penceresinde öğrenilen bir StandardScaler ve `alpha=1` kullanır. Girdiler o günkü kapanışta bilinen 1, 5, 20 günlük getiriler, 20 günlük oynaklık ve göreli hacimdir. Tahmin edilen getiri fiyat düzeyine çevrilir. ARIMA(5,1,0) önceki kapanışlara uydurulur. Katsayıları sabit tutularak her seans sonu durumu güncellenir. Naif yöntem o anki son kapanışı kullanır. İlk tahmin anından sonra gerçekleşen fiyat bir sonraki iterasyonda kullanılabilir.

## Final ölçümü

Bir tahminin **±%1 fiyat isabeti** sayılması için mutlak hatanın gerçekleşen kapanışın %1'ini aşmaması gerekir. Her şirket-seansın tek oyu vardır. Artış ve düşüş yönünü tahmin etmek ayrı bir sorudur. Bulgular yalnız 14 şirket ve belirtilen dönem için ölçülmüştür.

| Şirket | Doğrulamada seçilen | Final MAE (USD) | ±%1 içindeki tahmin / 235 |
|---|---|---:|---:|
| AAPL | Naif | 3,5444 | 127 |
| ADBE | Naif | 5,2743 | 83 |
| AMZN | Ridge | 4,0325 | 89 |
| CRM | Ridge | 4,4663 | 69 |
| CSCO | Naif | 1,8047 | 95 |
| GOOGL | Ridge | 5,1601 | 98 |
| IBM | Naif | 5,2780 | 77 |
| INTC | Naif | 3,3241 | 50 |
| META | Ridge | 12,5233 | 89 |
| MSFT | Ridge | 6,9852 | 97 |
| NFLX | Ridge | 1,3015 | 99 |
| NVDA | Ridge | 4,2055 | 71 |
| ORCL | Naif | 4,6536 | 47 |
| TSLA | Ridge | 8,8207 | 77 |

Seçilen yöntemlerde toplam 1.168 / 3.290 (%35,50), her şirkette naif yöntem kullanıldığında 1.192 / 3.290 (%36,23) tahmin tolerans içinde kaldı. Seçilen modellerde MAPE %2,1084, naifte %2,0963. Yüksek fiyatlı hisselerin dolar hataları farklı ölçeklerdedir. Şirketler arası kıyaslama için MAPE ve ±%1 isabet oranına bakılabilir. Toplu dolar MAE'si tüm şirket-seanslardan hesaplandı ve seçilenlerde 5,0982, naifte 5,0654 bulundu. Doğrulamada Ridge seçilen sekiz şirketin tümünde final MAE'si naifin üstünde kaldı.

AAPL için 7 Aralık'ta biten önceki tek-hisse deneyinin yeniden üretim kontrolünde, yeni veri sürümü aynı 234 tahminde 3,5399132 USD MAE üretti. Önceki değer 3,5399136 USD idi. 8 Aralık hedefi dahil olduğunda MAE 3,5443816 USD oldu.

## Yeniden çalıştırma

Proje kökünde NumPy, pandas, scikit-learn ve statsmodels gerekir. Önce veri denetiminden geçirilmiş 14 şirketlik güncel paneli hazırlayın. Girdi, `stock_symbol,date,adj_close,volume` alanlarını içermelidir. Piyasaların ortak seans tarihlerini kapsamayan panel reddedilir. Sağlayıcının revizyonları tekrarlanan isteklerde küçük sayısal değişiklikler doğurabilir. Aynı dosyayla yeniden üretim için SHA-256 özetini `summary.json` ile karşılaştırın.

```bash
python scripts/panel_backtest.py --pilot-prices data/big_tech_stock_prices.csv --prices /path/to/daily_panel.csv --private-predictions /private/path/panel_predictions.csv
```

`metrics.csv` şirket, pencere ve yöntem bazında MAE, RMSE, MAPE, naife göre hata farkı ve ±%1 isabetini içerir. `summary.json` şirketlerin seçimlerini ve panelin toplu final sonuçlarını, `folds.json` her eğitim ve değerlendirme penceresinin sınırlarını, örnek sayılarını ve yerel eğitim sürelerini kaydeder. Günlük tahmin çıktısının yolu komutta ayrıca verilir.
