# Model sonuçları (XGBoost vs LogisticRegression)

> **UYARI — klinik doğrulama değildir.** Tüm sonuçlar SENTETİK veride, veri üreticisinin bilinen kurallarıyla üretilmiş etiketler üzerinde elde edilmiştir. Bu değerler modelin tanımlı risk ilişkilerini sentetik veriden ne ölçüde öğrenebildiğini gösterir; gerçek hastalarda başarım, kesin tanı ya da tedavi önerisi anlamına gelmez.

Üretim tarihi: 2026-12-18 · Model sürümü: 1.0.0 · Sabit tohum: 2026

## Yöntem

- **Kohort:** `veri/fabrika.py` ile üretilen 10008 yaşayan sentetik kişi (786 aile; hedef 10.000, fabrika aileleri bütün üretir). Demo kişiler ve vefat etmiş kişiler satır olarak kullanılmadı; vefat etmiş akrabaların hastalıkları yalnızca aile öyküsü (G) hesabında geçer.
- **Etiket:** gelecekteki olay insidansı DEĞİL, **mevcut / teşhis edilmemiş sentetik hastalık durumu** (tanı kaydı veya `gizli_hastalik`). `I25.2` *geçirilmiş* miyokard enfarktüsü öyküsüdür; "kardiyovasküler olay" hedefi bu öykünün var olup olmadığıdır.
- **Girdiler:** dört alt skor (G, P, C, M) + ham kişisel özellikler (`yas, erkek, bki, sigara`, hedef dışı `kendi_*` tanı göstergeleri). **Kullanılmayanlar:** tahlil değerleri (hastalıktan türetildiği için), ilaçlar, hedefin kendi tanı kaydı, gizli hastalık bilgisi.
- **Doğrulama:** `StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=2026, groups=aile_no)`; aynı aileden bireyler eğitim ve test katmanlarına dağılmaz (her katta aile çakışması kontrol edildi). Ön işleme (medyan imputer + standartlaştırma, yalnızca LogisticRegression) her katta yalnızca eğitim kısmına fit edilir.
- **Karar eşiği (recall öncelikli):** her katta, yalnızca eğitim kısmı içindeki 3 katlı iç doğrulamada pozitiflerin en az %80'ini yakalayan en yüksek eşik seçilir; test katı eşik seçiminde kullanılmaz. Kaydedilen son model eşiği, kat dışı (out-of-fold) tahminlerden aynı kuralla seçilmiştir.
- **Modeller:** `XGBClassifier(n_estimators=200, max_depth=3, learning_rate=0.05, subsample=0.8, colsample_bytree=0.8)`; baseline: `LogisticRegression` (medyan imputer + StandardScaler).
- **Yetersiz örnek kuralı:** toplam pozitif < 50 veya herhangi bir test katında pozitif < 5 ise 5 katlı doğrulama uygulanmaz, başarım değeri üretilmez, model kaydedilmez.

## Karşılaştırma tablosu (5 kat ortalama ± std)

| Hedef | Pozitif / N | Model | Recall | Precision | Accuracy | ROC-AUC |
|---|---|---|---|---|---|---|
| Kardiyovasküler olay | 279 / 10008 (%2.79) | XGBoost | 0.827 ± 0.079 | 0.058 ± 0.003 | 0.619 ± 0.019 | 0.798 ± 0.030 |
| Kardiyovasküler olay | 279 / 10008 (%2.79) | LogisticRegression | 0.795 ± 0.082 | 0.064 ± 0.005 | 0.670 ± 0.016 | 0.807 ± 0.031 |
| Tip 2 diyabet | 1638 / 10008 (%16.37) | XGBoost | 0.816 ± 0.040 | 0.357 ± 0.015 | 0.729 ± 0.012 | 0.840 ± 0.017 |
| Tip 2 diyabet | 1638 / 10008 (%16.37) | LogisticRegression | 0.800 ± 0.032 | 0.347 ± 0.012 | 0.721 ± 0.010 | 0.833 ± 0.015 |
| Kolorektal kanser | 9 / 10008 (%0.09) | — | *yetersiz örnek* | — | — | — |
| Astım | 700 / 10008 (%6.99) | XGBoost | 0.809 ± 0.041 | 0.073 ± 0.002 | 0.272 ± 0.022 | 0.571 ± 0.015 |
| Astım | 700 / 10008 (%6.99) | LogisticRegression | 0.794 ± 0.028 | 0.078 ± 0.003 | 0.327 ± 0.018 | 0.592 ± 0.018 |
| Hipotiroidi | 163 / 10008 (%1.63) | XGBoost | 0.846 ± 0.083 | 0.028 ± 0.002 | 0.512 ± 0.030 | 0.726 ± 0.034 |
| Hipotiroidi | 163 / 10008 (%1.63) | LogisticRegression | 0.833 ± 0.065 | 0.029 ± 0.002 | 0.535 ± 0.048 | 0.726 ± 0.025 |
| Hipertansiyon | 2365 / 10008 (%23.63) | XGBoost | 0.802 ± 0.022 | 0.452 ± 0.009 | 0.723 ± 0.009 | 0.840 ± 0.004 |
| Hipertansiyon | 2365 / 10008 (%23.63) | LogisticRegression | 0.800 ± 0.007 | 0.451 ± 0.008 | 0.723 ± 0.008 | 0.838 ± 0.004 |
| Hiperlipidemi | 1966 / 10008 (%19.64) | XGBoost | 0.817 ± 0.017 | 0.300 ± 0.009 | 0.590 ± 0.013 | 0.740 ± 0.007 |
| Hiperlipidemi | 1966 / 10008 (%19.64) | LogisticRegression | 0.802 ± 0.026 | 0.296 ± 0.008 | 0.587 ± 0.010 | 0.727 ± 0.009 |

Düşük precision, recall'u (%80 hedef) öne çıkaran eşiğin ve nadir sınıfların doğal sonucudur; accuracy tek başına yanıltıcıdır (örn. pozitif oranı %1 olan hedefte hep "yok" demek %99 accuracy verir).

## Hedef ayrıntıları

### Kardiyovasküler olay (`kardiyovaskuler`)

- Tanım: Geçirilmiş miyokard enfarktüsü öyküsü (I25.2, I21, I22) — mevcut sentetik hastalık durumu. I25.2 'eski miyokard enfarktüsü' kodudur; gelecekteki kardiyovasküler olay insidansı DEĞİLDİR.
- Pozitif örnek: 279 / 10008 (%2.79)
- Test katlarındaki pozitif sayıları: [56, 57, 57, 54, 55] · aile çakışması (eğitim∩test): 0
- Kaydedilen karar eşiği: 0.0239 · G=0 olan kişi oranı: %90.2 (aile onayı/akraba yoksa G = 0)
- Kohort ortalaması |SHAP| grup payları (model katkı dağılımıdır, nedensel klinik risk değildir): Ailesel yatkınlık %1.5, Kişisel geçmiş ve yaşam tarzı %97.0, Çapraz etkiler %1.5, Mevsimsel risk %0.0
- Model girdileri (15): `g_skor, yas, erkek, bki, sigara, kendi_hipertansiyon, kendi_diyabet, kendi_hiperlipidemi, kendi_astim, kendi_hipotiroidi, kendi_kolon, kendi_osteoporoz, p_skoru, c_skoru, m_skoru`

### Tip 2 diyabet (`diyabet`)

- Tanım: Tip 2 diyabet (E11) tanı kaydı OLAN ya da gizli_hastalik tablosunda teşhis edilmemiş diyabeti olan kişi (mevcut sentetik durum).
- Pozitif örnek: 1638 / 10008 (%16.37)
- Test katlarındaki pozitif sayıları: [328, 328, 327, 326, 329] · aile çakışması (eğitim∩test): 0
- Kaydedilen karar eşiği: 0.2046 · G=0 olan kişi oranı: %76.6 (aile onayı/akraba yoksa G = 0)
- Kohort ortalaması |SHAP| grup payları (model katkı dağılımıdır, nedensel klinik risk değildir): Ailesel yatkınlık %4.6, Kişisel geçmiş ve yaşam tarzı %95.0, Çapraz etkiler %0.4, Mevsimsel risk %0.0
- Model girdileri (15): `g_skor, yas, erkek, bki, sigara, kendi_hipertansiyon, kendi_hiperlipidemi, kendi_astim, kendi_hipotiroidi, kendi_kolon, kendi_kalp_krizi, kendi_osteoporoz, p_skoru, c_skoru, m_skoru`

### Kolorektal kanser (`kolon`)

- Tanım: Kolorektal kanser tanısı (C18–C20) — mevcut sentetik durum.
- Pozitif örnek: 9 / 10008 (%0.09)
- **Durum: yetersiz örnek — toplam 9 pozitif örnek var (en az 50 gerekir).** 5 katlı doğrulama uygulanamadı, ML modeli eğitilmedi ve başarım değeri uydurulmadı. API bu hedef için *kural tabanlı gösterge* döndürür (`yontem: "kural"`), ML çıktısı gibi sunulmaz.

### Astım (`astim`)

- Tanım: Astım tanısı (J45) — mevcut sentetik durum.
- Pozitif örnek: 700 / 10008 (%6.99)
- Test katlarındaki pozitif sayıları: [139, 141, 141, 139, 140] · aile çakışması (eğitim∩test): 0
- Kaydedilen karar eşiği: 0.0460 · G=0 olan kişi oranı: %78.2 (aile onayı/akraba yoksa G = 0)
- Kohort ortalaması |SHAP| grup payları (model katkı dağılımıdır, nedensel klinik risk değildir): Ailesel yatkınlık %6.7, Kişisel geçmiş ve yaşam tarzı %91.7, Çapraz etkiler %1.5, Mevsimsel risk %0.0
- Model girdileri (15): `g_skor, yas, erkek, bki, sigara, kendi_hipertansiyon, kendi_diyabet, kendi_hiperlipidemi, kendi_hipotiroidi, kendi_kolon, kendi_kalp_krizi, kendi_osteoporoz, p_skoru, c_skoru, m_skoru`

### Hipotiroidi (`hipotiroidi`)

- Tanım: Hipotiroidi tanısı (E03) — mevcut sentetik durum.
- Pozitif örnek: 163 / 10008 (%1.63)
- Test katlarındaki pozitif sayıları: [32, 32, 32, 33, 34] · aile çakışması (eğitim∩test): 0
- Kaydedilen karar eşiği: 0.0096 · G=0 olan kişi oranı: %94.8 (aile onayı/akraba yoksa G = 0)
- Kohort ortalaması |SHAP| grup payları (model katkı dağılımıdır, nedensel klinik risk değildir): Ailesel yatkınlık %0.2, Kişisel geçmiş ve yaşam tarzı %98.7, Çapraz etkiler %1.0, Mevsimsel risk %0.0
- Model girdileri (15): `g_skor, yas, erkek, bki, sigara, kendi_hipertansiyon, kendi_diyabet, kendi_hiperlipidemi, kendi_astim, kendi_kolon, kendi_kalp_krizi, kendi_osteoporoz, p_skoru, c_skoru, m_skoru`

### Hipertansiyon (`hipertansiyon`)

- Tanım: Hipertansiyon (I10) tanı kaydı OLAN ya da gizli_hastalik tablosunda teşhis edilmemiş hipertansiyonu olan kişi (mevcut sentetik durum). Hedefin kendi tanısı ve tansiyon tahlilleri girdi DEĞİLDİR.
- Pozitif örnek: 2365 / 10008 (%23.63)
- Test katlarındaki pozitif sayıları: [475, 470, 475, 472, 473] · aile çakışması (eğitim∩test): 0
- Kaydedilen karar eşiği: 0.2123 · G=0 olan kişi oranı: %67.7 (aile onayı/akraba yoksa G = 0)
- Kohort ortalaması |SHAP| grup payları (model katkı dağılımıdır, nedensel klinik risk değildir): Ailesel yatkınlık %3.8, Kişisel geçmiş ve yaşam tarzı %95.6, Çapraz etkiler %0.7, Mevsimsel risk %0.0
- Model girdileri (15): `g_skor, yas, erkek, bki, sigara, kendi_diyabet, kendi_hiperlipidemi, kendi_astim, kendi_hipotiroidi, kendi_kolon, kendi_kalp_krizi, kendi_osteoporoz, p_skoru, c_skoru, m_skoru`

### Hiperlipidemi (`hiperlipidemi`)

- Tanım: Hiperlipidemi tanısı (E78) — mevcut sentetik durum.
- Pozitif örnek: 1966 / 10008 (%19.64)
- Test katlarındaki pozitif sayıları: [396, 393, 391, 390, 396] · aile çakışması (eğitim∩test): 0
- Kaydedilen karar eşiği: 0.2033 · G=0 olan kişi oranı: %58.6 (aile onayı/akraba yoksa G = 0)
- Kohort ortalaması |SHAP| grup payları (model katkı dağılımıdır, nedensel klinik risk değildir): Ailesel yatkınlık %4.0, Kişisel geçmiş ve yaşam tarzı %95.1, Çapraz etkiler %0.9, Mevsimsel risk %0.0
- Model girdileri (15): `g_skor, yas, erkek, bki, sigara, kendi_hipertansiyon, kendi_diyabet, kendi_astim, kendi_hipotiroidi, kendi_kolon, kendi_kalp_krizi, kendi_osteoporoz, p_skoru, c_skoru, m_skoru`

## Sınırlar ve açık notlar

- **M (mevsimsel/bulaşıcı) skoru öğrenilmedi.** Eğitim kohortunda tüm kişiler için referans ay aynıdır (BUGUN = 14.12.2026) ve akut enfeksiyon kaydı olan kişi sayısı 0'dır; bu yüzden M sütunu kohortta sabittir ve XGBoost'un M'den bir şey öğrenmesi mümkün değildir (SHAP'te Mevsimsel pay %0). M, canlı analizde yalnızca kural tabanlı bir **gösterge** olarak (J06.9 vb. aktif akut kayıt varsa) raporlanır; Sağlık İzi Skoru'nu değiştirmez. Mevcut `Tani` tablosunda tanı tarihi olmadığı için akut tanının ne zaman konduğu bilinemez; tarih uydurulmadı.
- **G'deki `g` (genetik geçiş oranı)** için belgelenmiş bir değer yoktur; varsayılan 1,0'dır (`ml/yapilandirma.py`, "doğrulanmamış prototip varsayımı"). `frontend/js/mock-data.js`'deki g değerleri en yüksek ailesel katkı *puanı*dır, genetik geçiş oranı değildir ve modelde kullanılmaz.
- **C ve P** kural tabanlı, yapılandırılabilir ve doğrulanmamış prototip varsayımlarıdır; bilimsel katsayı değildir.
- **Veri üreticisi etkisi:** etiketler veri üreticisinin bilinen kurallarıyla (yaş, cinsiyet, ebeveyn hastalığı, obezite, sigara, eşlik eden hastalıklar) üretildiğinden yüksek AUC, gerçek dünyada başarı anlamına gelmez.
- **Vücut sistemi eşlemesi** (`ml/yapilandirma.py` SISTEMLER, mock-data.js BILESEN_HASTALIK ile uyumlu): kalpDamar → kardiyovasküler olay + hipertansiyon + hiperlipidemi (en yüksek düzey; ESC 2021 önleme kılavuzunda hipertansiyon ve dislipidemi başlıca değiştirilebilir risk etkenleri), solunum → astım, bağışıklık → hipotiroidi, sindirim → kolorektal kanser. Tanısı kayıtlı hastalık kutuda en az Orta gösterilir. 300 kişilik örnekte (tohum 7) kalp-damar kutusu önceden 299 Düşük / 1 Orta / 0 Yüksek iken artık 170 / 98 / 32. Veri bir sistemi desteklemiyorsa ML başarısı üretilmez (kolorektal kanser: kural tabanlı).
- Tek bir sentetik kohort ve tek tohum kullanıldı; farklı tohumlarla tekrar edilmedi.
