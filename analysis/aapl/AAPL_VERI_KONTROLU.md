# Apple günlük veri kontrolü

8 Aralık 2026 saat 23.39.45 TSİ itibarıyla AAPL için 4.258 tamamlanmış düzenli Nasdaq seansı doğrulandı. Aralık kesiti bir ders projesi için donduruldu. Model yalnızca gün sonu fiyatlarını kullanır.

| Denetim | Sonuç |
|---|---|
| Kapsam | 4 Ocak 2010 – 7 Aralık 2026 |
| 2026 içindeki tamamlanmış seans | 234 |
| Örnekleme | Her tamamlanmış normal piyasa seansı için bir günlük çubuk, erken kapanışlar dâhil |
| Takvim | pandas-market-calendars 5.7.1, NASDAQ |
| Eksik seans / takvim dışı seans / yinelenen tarih / boş hücre | 0 / 0 / 0 / 0 |
| Hariç bırakılan açık seans | 8 Aralık 2026. Kontrol anı New York'ta 15.39, düzenli seans kapanışı 16.00 |
| Son kapanış | 7 Aralık, 349,46 USD |
| Dosya SHA-256 | `1cd6259dfa349028c2865dfc5adb90e646650985aeddb2ce8ac5e3e7b68ed02b` |

## Veri alanları

`stock_symbol` ve `date` birlikte bir seansı tanımlar. Tarih New York yerel işlem tarihidir. `open`, `high`, `low` ve `close` sağlayıcının günlük fiyat alanlarıdır ve USD cinsindendir. `adj_close` sağlayıcının bölünme ve temettü düzeltmelerini içeren kapanış serisidir. `volume` sağlayıcının bildirdiği hisse adedidir. Güncel kesit, geçmiş yıllarda aynı gün kullanıma sunulmuş fiyat sürümlerini arşivlemediğinden düzeltilmiş serinin seviyeleri geriye doğru değişebilir.

## Eski fiyat dosyasına karşı kontrol

Eski proje sürümü `d1d6e34bcbb863e03e1f88e2104527d67ae609c2` içindeki AAPL kayıtlarıyla 1–29 Aralık 2022 arasında 20 ortak tarih bulundu. 30 Aralık yeni seride yer aldı. Günlük ham kapanışların en büyük mutlak farkı 0,000000494 USD oldu. Yeni düzeltilmiş kapanışın eski düzeltilmiş kapanışa medyan oranı 0,981718 idi. Ardışık 19 ortaktaki günlük düzeltilmiş getiri farkı en fazla 0,00426 baz puan oldu. Bu nedenle yeni model tüm geçmişi tek sağlayıcı sürümünden okur. 2022 tarihli pilot eski veri sürümünde tekrar edilir. [Eski veri dosyası](https://github.com/bekiroglumuhammedenes-cyber/Emir_Berat_Enes/blob/d1d6e34bcbb863e03e1f88e2104527d67ae609c2/data/big_tech_stock_prices.csv)

Nasdaq'ın 7 Aralık satırı açılış 348,84, en yüksek 352,16, en düşük 345,33 ve kapanış 349,46 USD değerlerini yayımladı. Dördü de Yahoo satırıyla iki ondalıkta eşleşti. Hacim Nasdaq'ta 30.017.580, Yahoo'da 30.014.900 adet çıktı. Model tutarlılık için Yahoo hacmini kullanır. Bu ikinci kaynak kontrolü yalnızca son seans içindir. [Nasdaq tarihsel sorgusu](https://api.nasdaq.com/api/quote/AAPL/historical?assetclass=stocks&fromdate=2026-12-01&todate=2026-12-07&limit=10)

## Yeniden üretme

Python 3.12 ortamında `refresh_aapl.py` dosyasının bulunduğu dizinde çalıştırın. Girdi olarak yerel eski CSV kullanılacaksa ilk satırdaki kurulumdan sonra ikinci komuta `--legacy-csv DOSYA_YOLU` ekleyin.

```sh
python -m pip install -r requirements-aapl-data.txt
python refresh_aapl.py --output aapl-snapshots
```

Her başarılı çalıştırma UTC zaman damgalı ayrı bir klasöre `aapl_daily.csv` ve `aapl_data_audit.json` kaydeder. Beklenen bir seans yoksa, fiyat aralığı tutarsızsa veya hacim geçersizse araç hata ile durur. Önceki kesit korunur. Sağlayıcı kapanış satırını henüz göndermediyse tamamlanmış seans kontrolü dolayısıyla indirme sonraki denemede yapılmalıdır. Yukarıdaki SHA değeri teslimdeki kesiti tanımlar. Sonraki indirmelerin parmak izi güncellenebilir.

Fiyatların kaynağı Yahoo Finance chart API'dir. Nasdaq saat ve tatil kuralları işlem günlerine esas alınır. Tam yeni fiyat arşivi yerel çalışmada tutulur. Sağlayıcı, indirme zamanından sonra fiyat ve hacim serisini güncelleyebilir. Piyasa verisini halka açık olarak yeniden dağıtacak kullanım için sağlayıcının ilgili izinleri ayrıca geçerlidir. [Yahoo Finance AAPL geçmişi](https://finance.yahoo.com/quote/AAPL/history/) · [Yahoo koşulları](https://legal.yahoo.com/us/en/yahoo/terms/otos/index.html) · [Nasdaq seans ve tatil kuralları](https://www.nasdaq.com/market-activity/stock-market-holiday-schedule) · [Takvim kitaplığı](https://pandas-market-calendars.readthedocs.io/en/latest/)
