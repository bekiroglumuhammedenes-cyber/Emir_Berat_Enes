# Big Tech Stock Analysis API

Eğitilen modelleri yerelde HTTP servisi olarak sunan küçük bir FastAPI uygulaması.

- `POST /predict/macro`: 5 makro göstergeden kapanış fiyatı tahmini (Doğrusal Regresyon, 2020 öncesi veriyle eğitildi)
- `GET /forecast/{symbol}`: ARIMA(5,1,0) ile ileri iş günü fiyat tahmini
- `GET /symbols`, `GET /model-info`, `GET /health`

> **Uyarı:** Eğitim ödevi içindir, yatırım tavsiyesi değildir. Makro modelin test R² değeri −0,174 (baseline −0,88), yani test döneminde fiyatları açıklayamıyor. ARIMA tahmini de "yarın = bugün" tahmininden belirgin üstün değil.

## Kurulum ve çalıştırma

### Apple pilot modeli ve isteğe bağlı gün içi veri

`POST /predict/aapl/next-session` son 21 tamamlanmış AAPL seansının artan tarih sırasında düzeltilmiş kapanış ve hacim dizilerini alır. Aynı seansları içeren iki dizi gönderilir. Servis beş girdiyi hesaplar ve 2020 öncesinde eğitilmiş Ridge katsayılarını uygular. Pilotun API örneğinde basit tahmin 131,860001 USD, Ridge tahmini 131,883057 USD'dir. Bu uç doğrulamada seçilen son-kapanış kuralından ayrı olarak eğitilmiş modeli gösterir.

Proje kökünden, yerel sunucu çalışırken gerçek örneği gönderin:

```python
import json
from pathlib import Path
import requests

ornek = json.loads(Path("analysis/aapl/pilot/api_example.json").read_text(encoding="utf-8"))
yanit = requests.post("http://127.0.0.1:8000/predict/aapl/next-session", json=ornek["input"], timeout=10)
yanit.raise_for_status()
print(yanit.json())
```

Geçersiz dizi uzunluğu ve fiyat girdileri HTTP 422 döndürür. Ağırlık dosyası eksikse HTTP 503 alınır. `api` dizininde `python -m pip install httpx` ve `python -m unittest -v test_apple` ile sözleşme testlerini çalıştırabilirsiniz.

`GET /quote/AAPL` isteğe bağlı Alpha Vantage bağlantısıdır. Erişim hakkı olan hesap için sunucuda `ALPHAVANTAGE_API_KEY` ve `ALPHAVANTAGE_ENTITLEMENT` (realtime veya delayed) tanımlanır. Normal seansın son bir dakikalık fiyatı, kaynağı, zaman damgası ve veri türü döner. Kota veya eksik erişim HTTP 503, bağlantı sorunu HTTP 502 üretir. Piyasa kapalıyken en son yayımlanan çubuğun saati gösterilir. [Sağlayıcı belgeleri](https://www.alphavantage.co/documentation/#intraday)

### Yerel sunucu
Python 3.10+ gerekir. `api` klasöründe:

```bash
pip install -r requirements.txt
```

CSV dosyaları (`big_tech_stock_prices.csv`, `DATA.csv`) reponun kökünde ya da `data/` klasöründe olmalı. Başka yerdeyse `DATA_DIR` ortam değişkeniyle klasörü belirtin.

```bash
python train_model.py          # model.joblib üretir (bir kez)
uvicorn main:app --reload      # sunucuyu başlatır
```

Etkileşimli dokümantasyon (Swagger): <http://127.0.0.1:8000/docs>
Çalışırken test için başka bir terminalde: `python test_api.py`

## GitHub Pages arayüzü

Arayüz depodaki `index.html` dosyasıdır. API varsayılan olarak yalnızca yerel bilgisayarda çalışır; sayfadaki API adresini çalışan servise göre ayarlayın. Başka cihazların tahmin uçlarına erişmesi için API'yi ayrıca internete açık bir sunucuda barındırmak gerekir. CORS, yayımlanan `https://bekiroglumuhammedenes-cyber.github.io` kaynağına izin verir.

## Uç noktalar

### POST /predict/macro
```bash
curl -X POST http://127.0.0.1:8000/predict/macro -H "Content-Type: application/json" \
  -d '{"unemployment_rate":6.0,"cpi":100.0,"inflation_rate":2.0,"mortgage_interest_rate":4.0,"corporate_bond_yield":3.5}'
```
Yanıt (200):
```json
{"tahmin_kapanis_fiyati": 65.28,
 "uyarilar": ["Bu servis bir eğitim ödevi içindir, yatırım tavsiyesi değildir. Makro model test döneminde negatif R² verdi, ARIMA tahmini 'yarın = bugün' tahmininden belirgin üstün değil."]}
```
Girdi eğitim aralığının dışındaysa yanıta ek uyarı eklenir. Örnek: `cpi=123.3` (eğitimde en yüksek 108,58).

| Alan | Kabul edilen aralık |
|---|---|
| unemployment_rate | 0 - 30 |
| cpi | 0'dan büyük, en çok 1000 |
| inflation_rate | −10 - 30 |
| mortgage_interest_rate | 0 - 30 |
| corporate_bond_yield | 0 - 30 |

### GET /forecast/{symbol}?days=30
`days` 1 ile 60 arasındadır. Sembol büyük/küçük harf fark etmez. Hedef günler sembolün borsasına göre NYSE veya Nasdaq işlem takviminden seçilir; hafta sonları ve planlı tatiller atlanır. Örnek istek: `GET /forecast/AAPL?days=5`.

Bu uç nokta depodaki tarihsel CSV üzerinde ARIMA(5,1,0) eğitir. Dolayısıyla tahmin başlangıcı CSV içindeki son gözlem tarihidir; veri dosyası yenilenmedikçe çıktı güncel piyasa tahmini değildir. Yanıttaki `son_gercek_tarih` bu başlangıcı gösterir. Tahmin aralıkları modelin %95 güven aralıklarıdır ve yatırım başarısı garantilemez.

### GET /ledger?limit=100
Yerel SQLite kayıt defterindeki tahminleri ve hedef seans kapandıktan sonra kesinleşen sonuçları döndürür. `limit` 1–1000 arasındadır. Hiç kayıt yoksa boş liste döner. Uç nokta kayıt oluşturmaz; kayıt ve sonuçlandırma yerel komutlarla yapılır.

14 şirketlik tahmin modellerini sabit veri kesitinden üretmek için proje kökünde:

```bash
python scripts/freeze_panel_models.py --prices /path/to/daily_panel.csv
```

Her yeni seans kapanışından sonra, veri sağlayıcısından alınmış ve denetim raporu bulunan yeni kesitle tahmin kaydı oluşturun:

```bash
python api/ledger.py record --snapshot /path/to/verified-snapshot
```

Hedef seans kapandıktan ve gerçekleşen fiyat yeni kesitte yer aldıktan sonra sonucu ekleyin:

```bash
python api/ledger.py settle --snapshot /path/to/verified-snapshot
```

Tahmin ve sonuç kayıtları SQLite dosyasında değiştirilemez; varsayılan yer `~/.big-tech-analysis/forecasts.sqlite3` konumudur. Başka konum için `FORECAST_LEDGER_DB` ortam değişkenini kullanın. Gerçekleşen fiyat sağlayıcının düzeltilmiş fiyat ölçeğine göre tahmin anındaki ölçeğe taşınır. Bu defter yalnız tahmin kaydedildikten sonraki dönemleri puanlar; eski tarihli tahminleri geriye dönük eklemeyi reddeder.

### Diğerleri
- `GET /symbols`: 14 sembolün listesi
- `GET /ledger`: kaydedilmiş ileri tahminler ve gerçekleşen sonuçlar
- `GET /model-info`: özellikler, eğitim aralığı, veri bilgisi, test metrikleri
- `GET /health`: `{"durum": "ok", "model_yuklu": true}`

## Hata yönetimi
Tüm hatalar `{"hata": ...}` biçiminde döner.

| Durum | Kod | Örnek |
|---|---|---|
| Eksik / fazla / yanlış tür / aralık dışı alan | 422 | `{"hata":"Girdi doğrulanamadı.","detay":[{"alan":"unemployment_rate","mesaj":"Input should be less than or equal to 30"}]}` |
| Bilinmeyen sembol | 404 | `{"hata":"'XYZ' bulunamadı. Geçerli semboller için GET /symbols kullanın."}` |
| Model ya da CSV yok | 503 | `{"hata":"Model yüklenmedi. Önce 'python train_model.py' çalıştırın, ..."}` |

## Tasarım notları
- Makro model, notebook'taki tarihe göre bölmeyle (2020-01-01 öncesi eğitim) aynıdır. Test metrikleri `model-info` içinde görülebilir.
- Makro veri aylıktır ve ilgili ayın her gününe bağlanmıştır.
- Test dönemindeki makro değerler (ör. 2022 enflasyonu) eğitim aralığının dışındadır. API bu durumda uyarı verir.
- ARIMA, veri değiştirilmeden sayısal indeksle eğitilir. Tahmin hedefleri sembolün borsa takvimindeki planlı seanslardır; tarihsel CSV yenilenmediği sürece sonuçlar güncel fiyat tahmini değildir.
- ARIMA modeli ilk istekte eğitilir (birkaç saniye), sonra önbellekten gelir.
- API tahmin defteri yerel SQLite kullanır; tahmin/sonuç kayıtları kaynak kesit ve model özeti SHA-256 değerlerini taşır.
