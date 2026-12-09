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

### 2030 tablosu ve dört yıllık ufuk

[Üç vadeli tabloda](scenarios_to_2030.csv) başlangıç 8 Aralık 2026, hedefler 8 Mart 2027, 8 Aralık 2027 ve 31 Aralık 2030'dur. Aynı dondurulmuş veri kesitiyle bu dosya ve [dört yıllık geçmiş kontrol](four_year_backcheck.csv) tek komutla yeniden üretilebilir:

```sh
python scripts/panel_long_horizon.py --prices YEREL_KESIT/daily_panel.csv --summary analysis/panel/summary.json --out analysis/panel
```

Her tarihsel başlangıç, 8 Aralık veya öncesindeki son seanstır; hedef dört takvim yılı sonraki aralık ayının son seansıdır. Simülatöre geçmişteki başlangıçtan sonrasına ait fiyatlar verilmez. Referans, o başlangıçtaki fiyatı hedef seansa taşır. 2017 ilk ortak başlangıçtır: önceki aralıkta META'nın beş tam yıllık geçmişi yoktur. Aralık 2022'de başlayan pencerenin hedefi, veri kesitinden sonraki 2026 yıl sonudur; bu pencere değerlendirmeye alınmamıştır.

| Başlangıç → hedef yıl sonu | Bant içinde | Medyan senaryo MAPE | Sabit fiyat MAPE |
|---|---:|---:|---:|
| 2017 → 2021 | 12 / 14 | %49,79 | %59,35 |
| 2018 → 2022 | 6 / 14 | %101,16 | %38,06 |
| 2019 → 2023 | 11 / 14 | %55,20 | %48,71 |
| 2020 → 2024 | 9 / 14 | %102,50 | %52,81 |
| 2021 → 2025 | 6 / 14 | %213,73 | %43,32 |
| Birleşik | 44 / 70 | %104,48 | %48,45 |

%10–90 bandı olguların %62,86'sını kapsadı. Simülasyon medyanı dört yıllık geçmiş kontrolde sabit fiyat referansına göre daha yüksek ortalama mutlak yüzde hata verdi. Örneğin 2021'de başlayan TSLA senaryosunun hedef fiyatına göre mutlak yüzde hatası %1.054,01 oldu. Mutlak yüzde hata, özellikle tahmin gerçekleşenin çok üzerinde kaldığında %100'ü aşabilir. Başlangıçlar yıllık, her değerlendirme ufku yaklaşık dört yıllıktır: pencereler birbiriyle örtüşür. Aynı takvimdeki 14 şirket de ortak piyasa etkileri taşır. Dolayısıyla 70 gözlem, 70 bağımsız deney değildir. Bu küçük geçmiş kontrol 2030 senaryolarının istatistiksel kesinlik göstergesi olarak yorumlanamaz. [Dönem özetleri](four_year_summary.json)

### Aylık 2027 senaryoları

Proje kökünde günlük deneyin oluşturduğu `summary.json` ve `metrics.csv` ile **aynı dondurulmuş girdi dosyasını** kullanın. SHA-256 uyuşmazlığında betik durur. Deney kesiti 2026 içindedir. Bu kesitten sonraki veriler kullanılırsa o çalışma için ayrı tarihli bir sürüm üretin.

```sh
python -m pip install -r scripts/requirements-aapl-data.txt
python scripts/panel_scenario.py --prices YEREL_KESIT/daily_panel.csv --summary analysis/panel/summary.json --out analysis/panel
```

Günlük bir sonraki seans tahminlerinde modelin parametreleri eğitim verisiyle öğrenilir ve yöntem geçmiş doğrulama hatasına göre seçilir. 2027 için bugünden gerçek kapanış bulunmadığı için uzun vadeli çıktı tarihsel getirilerden üretilmiş koşullu bir senaryodur.
