# 2027 için aylık fiyat senaryoları

14 şirketin her biri için başlangıç noktası 8 Aralık 2026 kapanışıdır. Hesaplamalar gelecekteki temettü veya bölünmeler için ayrıca bir varsayım eklemeden, veri sağlayıcısının bu kesitteki düzeltilmiş USD fiyat ölçeğini kullanır. [12 ayın tablosu](forecast_2027.csv) ve [şirket seçimiyle senaryo grafiği](../../panel-14.html) mevcuttur.

## Hesaplama

1. Her şirkette kesim tarihinden önceki beş takvim yılının günlük log-getirilerini çıkar. Kesim gününün tamamlanmış getirisi dâhildir.
2. Geçmişten geri koyarak ardışık 20 seanslık getiri blokları seç. Her bloğun içinde gerçek hareket sırası korunur. Bir bloğun sonundan diğerinin başına geçiş rastgeledir. Geçmişteki büyüme eğilimi ve dalgalanmanın yeniden görülebileceği varsayılır.
3. Her sembol için 10.000 olası yol üret. Başlangıç seansından itibaren **Aralık 2026'nın kalan seansları da dâhil** getirileri biriktir. Her 2027 ayının son planlı ABD hisse senedi seansında bu yolların yüzde 10, 50 ve 90 değerlerini kaydet. Sembol ve başlangıç tarihine bağlı sabit rastgelelik tohumu aynı veriden aynı sonucu üretir.
4. Ortadaki değer medyandır. Gösterilen bant simülasyon yollarının ortadaki %80'ini kapsar. Gelecekteki bir fiyatın bant içinde kalma olasılığı ayrıca doğrulanmış değildir. Ekonomik rejim değişikliği, şirket olayı ve yeni bilgi bant dışı sonuçlara yol açabilir. Ayrı şirket yolları birlikte bir portföy simülasyonu oluşturmaz. Planlı seanslar için [ABD borsa takvimi](https://www.nyse.com/trade/hours-calendars) kullanılır.

## Yıllık ufuk geçmişte nasıl çalıştı?

2023, 2024 ve 2025 için aynı kural, bir önceki yılın 8 Aralık günü veya öncesindeki son tamamlanmış seansında yeniden başlatıldı. Her başlangıçta yalnızca o tarihe kadar olan getiriler kullanıldı. Yılın son kapanışıyla kıyaslanan şirket sayısı her yıl 14'tür. Geçmiş fiyatlar indirildikleri tarihteki düzeltme sürümüdür.

| Hedef yıl | Bant içinde kalan şirket | Medyan tahminin ortalama mutlak yüzde hatası | Fiyat sabit kalsaydı aynı hata |
|---|---:|---:|---:|
| 2023 | 9 / 14 | %28,05 | %37,02 |
| 2024 | 12 / 14 | %30,36 | %39,12 |
| 2025 | 11 / 14 | %33,86 | %21,06 |
| Toplam | 32 / 42 | %30,76 | %32,40 |

Geçmişte bandın kapsaması %76,2 oldu. Medyan senaryo üç yıldan ikisinde referanstan daha düşük, birinde daha yüksek hata verdi. Üç yıl ve birbiriyle ilişkili 14 hisse, 42 bağımsız piyasa koşulu anlamına gelmez. Bu ölçümler yıl sonu kontrolleridir. Günlük tahminlerin ±%1 isabeti farklı bir ufku ölçer. [Şirket bazında kontrol sonuçları](scenario_backcheck.csv)

## Yeniden üretme

Proje kökünde günlük deneyin oluşturduğu `summary.json` ve `metrics.csv` ile **aynı dondurulmuş girdi dosyasını** kullanın. SHA-256 uyuşmazlığında betik durur. Deney kesiti 2026 içindedir. Bu kesitten sonraki veriler kullanılırsa o çalışma için ayrı tarihli bir sürüm üretin.

```sh
python -m pip install -r scripts/requirements-aapl-data.txt
python scripts/panel_scenario.py --prices YEREL_KESIT/daily_panel.csv --summary analysis/panel/summary.json --out analysis/panel
```

Günlük bir sonraki seans tahminlerinde modelin parametreleri eğitim verisiyle öğrenilir ve yöntem geçmiş doğrulama hatasına göre seçilir. 2027 için bugünden gerçek kapanış bulunmadığı için uzun vadeli çıktı tarihsel getirilerden üretilmiş koşullu bir senaryodur.
