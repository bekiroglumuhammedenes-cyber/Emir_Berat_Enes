# Model değerlendirmesi (2010–2022)

## Amaç ve yöntem

Bu pilot, eski makro regresyonundaki yüksek görünen/negatif R² değerini “doğruluk yüzdesi” diye sunmak yerine, tahmini basit bir fiyat referansına karşı denetler. Her şirket için ayrı model kurulur. Hedef, bir sonraki işlem seansının düzeltilmiş kapanış fiyatıdır (`adj_close`). Özellikler yalnızca tahmin anına kadar bilinen 1, 5 ve 20 seanslık log getiriler ile 20 seanslık oynaklıktır.

- Eğitim hedef tarihleri: şirket verisinin başlangıcından 31 Aralık 2019'a kadar.
- Test hedef tarihleri: 2 Ocak 2020–29 Aralık 2022; her 14 şirkette aynı ortak bitiş.
- Test boyunca model yeniden eğitilmez. Eğitim/test ayrımı kronolojiktir; rastgele karıştırma yoktur.
- Modeller: `yarın = bugün` naif referansı, son günlük getirinin tekrar edeceği momentum varsayımı, StandardScaler + Ridge ve Random Forest.
- Özellik ölçekleme yalnızca eğitim bölümünde öğrenilir. Ay içi makro göstergeler kullanılmaz; bu çalışma için piyasada yayımlanma zamanları doğrulanmış makro veriler olmadığı için olası ileriye bakma riski dışarıda bırakılmıştır.
- Ölçüler: MAPE, MAE ve RMSE (fiyat hataları USD cinsindedir), tahmin yönü isabeti. MAPE şirketler arası ortalama ile raporlanır. Naif tahmin değişim yönü üretmediğinden yön skoru verilmez.

## Sonuç

Her şirkette 755 test seansı, toplam 10.570 şirket-seans tahmini vardır.

| Yöntem | Ortalama MAPE | Yön isabeti | Naif yönteme göre MAPE kazananı olduğu şirket |
|---|---:|---:|---:|
| Naif: yarın = bugün | **%1,866** | Uygulanamaz | Referans |
| Ridge: gecikmeli getiriler | %1,869 | %51,27 | 4 / 14 |
| Random Forest: gecikmeli getiriler | %1,899 | %50,76 | 0 / 14 |
| Momentum: son getiri tekrar eder | %2,778 | %48,34 | 0 / 14 |

Bu pilotta karmaşık modeller naif referansı geçmedi. Ridge farkı çok küçük ve olumsuzdur; Random Forest ve momentum daha kötüdür. Dolayısıyla bu veri ve bu günlük tahmin hedefi için doğruluğun yükseldiği iddia edilemez. Sonuç, fiyatların yarın ne kadar değişeceğini geçmiş günlük getirilerden öğrenmenin bu testte ek değer sağlamadığını gösterir.

## Yorum ve sınırlar

`api/train_model.py` içindeki eski makro modeli, günlük hisse fiyatlarını beş aylık makro değişkene karşı ortak bir havuzda regresyona sokar. Farklı fiyat ölçekleri ve makro özelliklerin ay içinde nasıl yayımlandığı dikkate alınmadığı için bu R², hisse yönü tahmin başarısı değildir. Eski notebook'ta rastgele bölme hücreleri de bulunur; zaman serisi başarısını raporlamak için kullanılmamalıdır.

Bu pilot da geleceği garanti etmez: 2020–2022 tek test aralığıdır; hiperparametreler zaman serisi çapraz doğrulamasıyla taranmamıştır; 2023 sonrası ve gerçek kullanım dönemi değerlendirilmemiştir. `MAPE` fiyat seviyesi hatasını ölçer, yatırım getirisi ya da kârlılık değildir. Yön skorunun %50 çevresinde olması rastgele tahmin seviyesine yakındır.

## Tekrar üretme

Proje kök dizininde:

```powershell
py api/evaluate_forecasts.py
```

Betik, sembol bazında ayrıntılı sonuçları `analysis/forecast_evaluation_2020_2022.csv` dosyasına yazar. Ana betik: `api/evaluate_forecasts.py`.
