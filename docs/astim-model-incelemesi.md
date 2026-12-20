# Astım modeli incelemesi

> Sentetik veri; klinik doğrulama değildir. Bu inceleme modeli veya veriyi DEĞİŞTİRMEZ; yalnızca "neden zayıf?" sorusunu yanıtlar.
> Yeniden üretmek için: `python -m ml.astim_inceleme` (yalnızca `_dev` veritabanında).

## Sonuç: astım modeli zayıftır ve zayıf olarak raporlanır
Kaydedilen model (XGBoost, derinlik 3): 5 kat ROC-AUC **0,572 ± 0,018**, recall 0,816, precision 0,073. LogisticRegression baseline: AUC 0,592.
Bu, ayırt ediciliğin düşük olduğu anlamına gelir; model klinik kullanım için uygun DEĞİLDİR (zaten hiçbir model klinik olarak doğrulanmamıştır).

## Neden?
Sentetik üreticide (`backend/veri/fabrika.py`) astım olasılığı **yalnızca** (yaş bandı × cinsiyet) tabanına ve anne/babada astım olmasına (×2,0) bağlıdır.
BKİ, sigara ve diğer hastalıklar astımı etkilemez; astım için "gizli" (teşhis edilmemiş) kayıt da yoktur. Yani veride öğrenilecek sinyal zaten çok zayıftır.

| Deney (aynı 5 kat, aile gruplu) | ROC-AUC |
|---|---|
| Yalnızca yaş + yaş² + cinsiyet, LogisticRegression | 0,600 ± 0,017 |
| Mevcut girdiler (G,P,C,M + ham), XGBoost derinlik 3 (kayıtlı model) | 0,572 ± 0,018 |
| XGBoost derinlik 1, 100 ağaç | 0,600 ± 0,019 |
| XGBoost derinlik 2 / 3 / 4 (100 ağaç) | 0,588 / 0,579 / 0,574 |
| Üst sınır analizi: yaş+cinsiyet + **gerçek** ebeveyn astım öyküsü (onaysız veri, modele GİRMEZ) | 0,612 ± 0,019 |

- **Ağaç derinliği arttıkça AUC düşüyor:** kayıtlı model sinyalsiz değişkenlere uyum sağlıyor (aşırı uyum). Sığ ağaç yaş+cinsiyet referansına eşit oluyor (≈0,60).
- **Üst sınır ≈ 0,61:** üreticideki gerçek ilişkilerin tamamı bilinse bile AUC yaklaşık 0,61'i geçemez. Ebeveyn öyküsü modele yalnızca aile onayıyla girer (kişilerin %78'inde G = 0), bu bilinçli bir gizlilik tercihidir.
- Aile öyküsü olanlarda astım oranı %9,5, olmayanlarda %6,7: etki küçük.

## Kararlar
- **Hiperparametre ayarıyla modeli değiştirmedik.** Derinlik 1'in kazancı (+0,03) standart sapma düzeyinde ve ayarı aynı katlarda seçmek iyimser olur.
- **Üreticiyi değiştirmedik.** AUC'yi yükseltmek için yapay ilişki (örn. astım ← sigara/BKİ) eklemek, sonucu şişirmek olurdu. Epidemiyolojik gerekçeli ve belgelenmiş yeni bir ilişki (örn. atopi/alerjik rinit birlikteliği) eklenecekse, kaynağıyla birlikte ayrı bir değişiklik olarak yapılmalı ve model yeniden değerlendirilmelidir.
- **Zayıf model etiketlenir:** `/api/analiz` her hastalık riskinde `ayirt_edicilik` (ROC-AUC ve `zayif` / `orta_veya_iyi`) döndürür; eşik 0,65 (`ml/yapilandirma.py: ZAYIF_AUC_ESIGI`). Hekim karar destek özeti astım için "ayırt edicilik gücü zayıf" uyarısını yazar.
- Diğer zayıf/sınırlı hedefler: hipotiroidi (AUC 0,724; precision 0,028), hiperlipidemi (0,740), kardiyovasküler (0,801 ama pozitif oranı %2,8 ve precision 0,057). Kolorektal kanser için yeterli örnek (9 pozitif) yoktur; ML modeli yoktur.
