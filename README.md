# Big Tech Hisse Analizi

Kastamonu Üniversitesi Tosya Meslek Yüksekokulu Robotik ve Yapay Zeka Bölümü, Yapay Zeka Uygulamaları dersi için hazırlanmış öğrenci projesi.

**Etkileşimli arayüz:** [Big Tech Hisse Analizi](https://bekiroglumuhammedenes-cyber.github.io/Emir_Berat_Enes/)  
**GitHub deposu:** [bekiroglumuhammedenes-cyber/Emir_Berat_Enes](https://github.com/bekiroglumuhammedenes-cyber/Emir_Berat_Enes)

![Proje arayüzünü açan QR kod](slides/qr-code.png)

[QR kodu GitHub deposunu doğrudan açsın](slides/qr-repository.png).

> **Yayın durumu:** Arayüz GitHub Pages üzerinde yayımlanmıştır. Sunumda kullanılacak QR kodu yukarıdaki görseli açar; depo ve tüm dosyalar için [GitHub deposu bağlantısını](https://github.com/bekiroglumuhammedenes-cyber/Emir_Berat_Enes) kullanın.

## Proje içeriği

- [14 şirketin günlük hisse verileri](data/big_tech_stock_prices.csv)
- [Makroekonomik veri dosyası](data/DATA.csv)
- [Temizlenmiş ve aylık makro verileriyle birleştirilmiş veri](data/big_tech_stock_macro_cleaned.csv)
- [Çıktıları temizlenmiş Colab notebook'u](notebooks/big_tech_stock_analysis_clean.ipynb)
- [FastAPI kodu, kurulum ve uç noktalar](api/README.md)
- [API ekran görüntüleri](api/screenshots/)
- [Sunum](slides/borsa_big_tech_sunum.html)
- [Veri hazırlama kodu](scripts/prepare_data.py)
- [Zaman sıralı model değerlendirmesi ve sonuçları](analysis/model_evaluation_report.md)

## Arayüz

Sayfa, depodaki hisse CSV'sini tarayıcıda okur. Seçilen şirketlerin düzeltilmiş kapanış fiyatlarını ortak bir 100 başlangıç değerine endeksleyerek gösterir. Korelasyon tablosu günlük fiyat seviyelerini değil aylık getirileri karşılaştırır.

Makro tahmini ve ARIMA uçları FastAPI servisini kullanır. API paketi varsayılan olarak yerel bilgisayarda çalışır; sayfadaki API adresini çalışan servise göre ayarlayın. Başlatma adımları ve CORS yapılandırması [API rehberinde](api/README.md) bulunur. Eski makro model testinde negatif R² vermiştir. Yeni zaman sıralı günlük tahmin pilotunda Ridge ve Random Forest naif “yarın = bugün” referansını geçememiştir; modellerin başarı sağladığı iddia edilmemektedir. Ayrıntılar [model değerlendirme raporundadır](analysis/model_evaluation_report.md).

## Veri kaynakları

- Hisse verisi: [Kaggle — Big Tech Stock Prices](https://www.kaggle.com/datasets/evangower/big-tech-stock-prices). 14 sembollü dosya genel olarak 4 Ocak 2010'dan başlar; şirketlerin borsaya giriş tarihleri nedeniyle başlangıçları farklıdır. Tüm şirketlerin ortak son işlem tarihi 29 Aralık 2022'dir; META için dosyada 24 Ocak 2023'e kadar ek satırlar bulunur.
- Projede temel alınan çalışma: [Kaggle — Big Tech Stock Analysis](https://www.kaggle.com/code/pinuto/big-tech-stock-analysis).
- Makro verisi: [Kaggle — US Macro-Economic Factors data from 2002–2022](https://www.kaggle.com/datasets/sagarvarandekar/macroeconomic-factors-affecting-us-housing-prices).

Notebook'ta `DATA.csv` tarihleri gün-ay-yıl biçiminde olduğundan `dayfirst=True` ile okunur. Hisse ve makro tabloları ay anahtarına göre birleştirilir; temizlenmiş çıktı `scripts/prepare_data.py` ile yeniden üretilebilir.

## Tekrar üretme

Proje kök dizininde `py api/evaluate_forecasts.py` komutunu çalıştırarak ortak 29 Aralık 2022 kesimine göre model karşılaştırmasını yeniden üretebilirsiniz. Betik sembol bazında sonuç CSV'sini `analysis/forecast_evaluation_2020_2022.csv` konumuna kaydeder.

## GitHub Pages

Site `main` dalındaki `.github/workflows/pages.yml` iş akışıyla yayımlanır. Son yayınlama iş akışı başarılıdır. Yeni bir commit, Pages sitesini günceller. İş akışı durumunu [Actions](https://github.com/bekiroglumuhammedenes-cyber/Emir_Berat_Enes/actions) sekmesinden görebilirsiniz.
