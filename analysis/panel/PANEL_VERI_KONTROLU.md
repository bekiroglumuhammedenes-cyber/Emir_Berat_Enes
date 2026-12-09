# 14 teknoloji hissesi için günlük veri denetimi

**Kesit zamanı 9 Aralık 2026 00.11.01 TSİ (8 Aralık 21.11.01 UTC).** 14 şirketin tamamında en son kapanmış ABD seansı **8 Aralık 2026**. Bu seans New York saatiyle 16.00'da sona erdi. Günlük gözlemlerde para birimi ABD dolarıdır. Veri, Yahoo Finance günlük fiyat uç noktasından her sembol için tek tarihçe olarak çekildi.

| Kapsam | Sonuç |
|---|---:|
| Şirket / borsa | 14 şirket, son kotasyona göre 11 Nasdaq ve 3 NYSE |
| Tüm dönem | 4 Ocak 2010 – 8 Aralık 2026 |
| Şirket × seans satırı | 58.905 |
| 2026'da şirket × seans satırı | 3.290 (14 × 235) |
| İlk işlemden sonra eksik veya takvim dışı seans | 0 |
| Tekrarlı şirket-tarih anahtarı / boş hücre | 0 / 0 |
| Açık seanstan eklenen satır | 0 |

| Şirketler | İlk gözlem | Şirket başına seans | Borsa |
|---|---|---:|---|
| AAPL, ADBE, AMZN, CSCO, GOOGL, INTC, MSFT, NFLX, NVDA | 4 Ocak 2010 | 4.259 | Nasdaq |
| CRM, IBM, ORCL | 4 Ocak 2010 | 4.259 | NYSE |
| TSLA | 29 Haziran 2010 | 4.137 | Nasdaq |
| META | 18 Mayıs 2012 | 3.660 | Nasdaq |

Tesla'nın halka arzından önceki 122 ve Meta'nın halka arzından önceki 599 planlı seans gözlem kümesinin dışında tutuldu. Eski proje dosyasında Tesla'nın ilk günü 30 Haziran 2010 idi. Yeni kayıttaki 29 Haziran şirketin bildirdiği ilk işlem günüdür. Meta'nın geçmişi eski FB sembolünden itibaren izlenir. Şirket 9 Haziran 2022'de META sembolüne geçti. GOOGL serisi A sınıfı hisseyi izler. A sınıfı, 3 Nisan 2014'ten önce GOOG sembolünü kullanıyordu. O tarihten sonra GOOG, C sınıfının simgesidir. [Tesla yatırımcı ilişkileri](https://ir.tesla.com/node/16) · [Facebook halka arzı](https://investor.atmeta.com/investor-news/press-release-details/2012/Facebook-Announces-Pricing-of-Initial-Public-Offering/default.aspx) · [Meta sembol değişimi](https://investor.atmeta.com/investor-news/press-release-details/2022/Meta-Platforms-Inc.-to-Change-Ticker-Symbol-to-META-on-June-9/default.aspx) · [Google 2014 faaliyet raporu, bölüm II](https://abc.xyz/assets/investor/static/pdf/2014_google_annual_report.pdf#page=23)

**Takvim denetimi.** Betik, New York gününü ve USD kotasyonunu doğrular. Sağlayıcının borsa bilgisine göre NASDAQ veya NYSE takvimini kullanır. Bu dönemde iki takvimin 4.259 seansının açılışları ve kapanışları eşleşti. Erken kapanışlar ve resmî tatiller hesaba katıldı. Her şirket için tüm beklenen seanslar birebir kontrol edildi. Geçersiz fiyat aralığı, sıfır/negatif fiyat, geçersiz hacim, eksik veya yinelenmiş tarih indirmeyi durdurur. [Takvim kitaplığı](https://pandas-market-calendars.readthedocs.io/en/latest/) · [Nasdaq tatil ve işlem saatleri](https://www.nasdaq.com/market-activity/stock-market-holiday-schedule)

**Aralık 2022 karşılaştırması.** Eski ve yeni dosyalarda 13 şirket için 20'şer, META için 21 ortak işlem günü bulundu. NVIDIA ve Netflix'in yeni kapanışlarının eski dosyaya medyan oranı 0,1; diğer 12 şirket için 1,0 oldu. NVIDIA Haziran 2024'te, Netflix Kasım 2025'te 10'a 1 bölündü. Bu nedenle iki dosyanın fiyat seviyeleri arka arkaya eklenirse yapay fiyat sıçramaları oluşabilir. 14 şirket içinde iki sürümün ortak günlerdeki ardışık düzeltilmiş getirileri arasındaki en büyük mutlak fark 0,0045 baz puandan küçüktü. [NVIDIA bölünmesi](https://investor.nvidia.com/news/press-release-details/2024/NVIDIA-Announces-Financial-Results-for-First-Quarter-Fiscal-2025/) · [Netflix bölünmesi](https://ir.netflix.net/investor-news-and-events/financial-releases/press-release-details/2025/Netflix-Announces-Ten-For-One-Stock-Split/default.aspx) · [Karşılaştırılan sabit eski veri](https://github.com/bekiroglumuhammedenes-cyber/Emir_Berat_Enes/blob/d1d6e34bcbb863e03e1f88e2104527d67ae609c2/data/big_tech_stock_prices.csv)

**İkinci kaynak.** Aynı kesitte Nasdaq tarihsel fiyat hizmeti 14 şirketin her biri için en son 7 Aralık'ı yayımlamıştı. O seansın 14 kapanışının tamamı Yahoo Finance ile cent düzeyinde eşleşti. 8 Aralık satırları Yahoo Finance gün sonu kesitindendir; ikinci sağlayıcının 8 Aralık tarihli yayımlaması henüz gelmemişti. Sorgu saatleri ve URL'leri `price_crosscheck.json` içinde bulunur. [Nasdaq tarihsel fiyat örneği](https://www.nasdaq.com/market-activity/stocks/aapl/historical)

## Yenileme ve izlenebilirlik

Python 3.12 ile `pandas`, `numpy`, `requests` ve `pandas-market-calendars` gerekir. Teslim kesitinde takvim kitaplığının 5.7.1 sürümü kullanıldı. Betiğin bulunduğu klasörde komutları çalıştırın.

```sh
python -m pip install -r requirements-panel-data.txt
python refresh_daily_panel.py --output panel-snapshots
```

`--legacy-csv` ile eski proje dosyasının yerel yolu verilebilir. Varsayılan durumda aynı dosyanın sabit GitHub sürümü okunur. Her çalıştırma yeni bir UTC damgalı klasör üretir. İçinde `daily_panel.csv` ile zaman, kaynağa erişim URL'si, şema, şirket bazında takvim/örtüşme sonuçları ve SHA-256 parmak izini taşıyan `panel_audit.json` vardır.

- **Sütunlar:** `stock_symbol, date, open, high, low, close, adj_close, volume`. `date` ABD piyasa tarihidir. Hacim adet, fiyat alanları USD'dir. `adj_close` sağlayıcının bölünme ve temettü düzeltmelerini içerir.
- **Kesit SHA-256:** `c5b193614e5832aba5e7a6de89bd415862de0ce137b9674c27558736a9c9720f`.
- **Sınırlar:** Fiyat ve hacim sağlayıcı tarafından sonradan düzeltilebilir. Bugün indirilen geçmiş düzeltilmiş fiyatlar eski tarihlerde bilinen fiyat seviyelerinin arşivi değildir. Kapsam Kaggle'daki 14 şirketle sınırlı olduğundan tüm ABD teknoloji şirketlerini temsil ettiği ileri sürülemez. Kamuya açık projede yeniden üretme betiği ve türetilmiş kontroller paylaşılır. Ham fiyat arşivinin paylaşımı için sağlayıcının veri koşulları geçerlidir. [Yahoo Finance](https://finance.yahoo.com/quote/AAPL/history/) · [Yahoo kullanım koşulları](https://legal.yahoo.com/us/en/yahoo/terms/otos/index.html)
