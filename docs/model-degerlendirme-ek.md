# Model değerlendirmesi — ek analizler (Y2)

> **UYARI — klinik doğrulama değildir.** Tüm sonuçlar SENTETİK veride, veri üreticisinin bilinen kurallarıyla üretilmiş etiketler üzerindedir. Bu rapor `docs/model-sonuclari.md` ve `ml/modeller/ozet.json` dosyalarının YERİNE GEÇMEZ, onları değiştirmez; yalnızca ek bir değerlendirme sunar. Mevcut `.joblib` modelleri bu betik tarafından okunmaz, yazılmaz.

Üretim tarihi: 2026-12-18 · Betik: `python -m ml.degerlendirme_ek` · Veritabanı: `saglik_izi_test_dev` (yalnızca okundu) · Kohort: 10008 kişi / 786 aile · Tohumlar: 2026, 11, 22, 33, 44

## 1. Yöntem ve metodolojik güvenceler

- **Doğrulama:** `StratifiedGroupKFold(n_splits=5, shuffle=True, groups=aile_no)`, her tohum için ayrı bölme. Aynı aile eğitim ve test katında birlikte yer almaz (tüm koşularda ölçülen aile çakışması: **0**).
- **Ara Rapor'dan fark:** Ara Rapor'da "tabakalı 5 kat çapraz doğrulama" (Stratified 5-Fold) yazar; uygulamada aynı aileden bireylerin eğitim ve teste dağılıp **aile bazlı veri sızıntısı** yaratmaması için **aile gruplu** çapraz doğrulama (StratifiedGroupKFold) kullanılmıştır. Bu sapma bilinçlidir; son akademik raporda bu gerekçeyle açıklanmalıdır.
- **Ön işleme ve eşik:** medyan imputer + StandardScaler (yalnızca LogisticRegression) ve karar eşiği her katta SADECE eğitim kısmında (eşik: 3 katlı gruplu iç doğrulama, pozitiflerin ≥ %80'ini yakalayan en yüksek eşik) belirlenir. Test katı hiçbir ayar için kullanılmaz.
- **Eşik-süpürme (§7) ve karar eğrisi (§8)** yalnızca *raporlama* içindir; bu eşiklerle model/eşik seçimi yapılmamıştır.
- **Güven aralıkları:** (a) *yaklaşık* %95 t-aralığı: tohum başına kat ortalamaları üzerinden (5 tohum). Katlar eğitim verisini paylaştığı için bağımsız değildir; aralıklar gerçek belirsizliği olduğundan dar gösterebilir. (b) Aile kümelerine göre bootstrap (500 tekrar, ilk tohumun kat-dışı tahminleri) yüzdelik aralığı — model farklarının anlamlılığı için bu daha güvenilirdir.
- **Yetersiz örnek:** toplam pozitif < 50 ya da bir test katında pozitif < 5 ise metrik üretilmez. Bu koşulu sağlamayan hedefler: Kolorektal kanser (`kolon`).
- **Karşılaştırılan modeller:** XGBoost ve LogisticRegression (mevcut girdiler: G, P, C, M alt skorları + ham kişisel özellikler; tahlil/ilaç YOK), yaş+cinsiyet baseline'ı (LR), ve **yalnızca ablasyon amaçlı** tahlilli iki model.

## 2. Ana sonuçlar (tohumlar arası ortalama; ROC-AUC, PR-AUC, Brier)

PR-AUC = Average Precision. **Brier** düşük = iyi; referans: sınıf oranı sabit tahmini `p̄(1−p̄)`.

| Hedef | Pozitif/N | Model | ROC-AUC (≈%95 aralık) | PR-AUC | Brier | Brier ref. |
|---|---|---|---|---|---|---|
| Kardiyovasküler olay | 279/10008 | XGBoost (mevcut girdiler, tahlilsiz) | 0.797 [0.793–0.800] | 0.103 | 0.0263 | 0.0271 |
| Kardiyovasküler olay | 279/10008 | LogisticRegression (mevcut girdiler) | 0.806 [0.802–0.810] | 0.120 | 0.0260 | 0.0271 |
| Kardiyovasküler olay | 279/10008 | Yaş + cinsiyet baseline (LR) | 0.794 [0.794–0.795] | 0.096 | 0.0262 | 0.0271 |
| Tip 2 diyabet | 1638/10008 | XGBoost (mevcut girdiler, tahlilsiz) | 0.841 [0.840–0.841] | 0.489 | 0.1063 | 0.1369 |
| Tip 2 diyabet | 1638/10008 | LogisticRegression (mevcut girdiler) | 0.833 [0.833–0.833] | 0.470 | 0.1090 | 0.1369 |
| Tip 2 diyabet | 1638/10008 | Yaş + cinsiyet baseline (LR) | 0.815 [0.815–0.815] | 0.384 | 0.1154 | 0.1369 |
| Kolorektal kanser | 9/10008 | — | *yetersiz örnek: metrik üretilmedi* | — | — | — |
| Astım | 700/10008 | XGBoost (mevcut girdiler, tahlilsiz) | 0.578 [0.569–0.587] | 0.098 | 0.0650 | 0.0651 |
| Astım | 700/10008 | LogisticRegression (mevcut girdiler) | 0.596 [0.593–0.599] | 0.103 | 0.0646 | 0.0651 |
| Astım | 700/10008 | Yaş + cinsiyet baseline (LR) | 0.602 [0.602–0.603] | 0.109 | 0.0644 | 0.0651 |
| Hipotiroidi | 163/10008 | XGBoost (mevcut girdiler, tahlilsiz) | 0.727 [0.714–0.739] | 0.046 | 0.0160 | 0.0160 |
| Hipotiroidi | 163/10008 | LogisticRegression (mevcut girdiler) | 0.733 [0.724–0.743] | 0.043 | 0.0159 | 0.0160 |
| Hipotiroidi | 163/10008 | Yaş + cinsiyet baseline (LR) | 0.748 [0.747–0.749] | 0.046 | 0.0158 | 0.0160 |
| Hipertansiyon | 2365/10008 | XGBoost (mevcut girdiler, tahlilsiz) | 0.839 [0.839–0.840] | 0.651 | 0.1264 | 0.1805 |
| Hipertansiyon | 2365/10008 | LogisticRegression (mevcut girdiler) | 0.838 [0.837–0.838] | 0.640 | 0.1286 | 0.1805 |
| Hipertansiyon | 2365/10008 | Yaş + cinsiyet baseline (LR) | 0.820 [0.820–0.820] | 0.569 | 0.1365 | 0.1805 |
| Hiperlipidemi | 1966/10008 | XGBoost (mevcut girdiler, tahlilsiz) | 0.741 [0.738–0.743] | 0.367 | 0.1402 | 0.1579 |
| Hiperlipidemi | 1966/10008 | LogisticRegression (mevcut girdiler) | 0.727 [0.726–0.728] | 0.342 | 0.1443 | 0.1579 |
| Hiperlipidemi | 1966/10008 | Yaş + cinsiyet baseline (LR) | 0.723 [0.723–0.723] | 0.329 | 0.1453 | 0.1579 |

## 3. XGBoost ve LogisticRegression — fark anlamlı mı?

Aile-kümeli bootstrap ile AUC farkı (XGBoost − LR; %95 aralık). Aralık 0'ı içeriyorsa iki model **istatistiksel olarak ayırt edilemez**.

| Hedef | ΔAUC (XGB−LR) | %95 aralık | Yorum |
|---|---|---|---|
| Kardiyovasküler olay | -0.010 | [-0.021, +0.002] | aralık 0'ı içeriyor → ayırt edilemez |
| Tip 2 diyabet | +0.007 | [+0.004, +0.011] | XGBoost lehine küçük fark |
| Astım | -0.021 | [-0.037, -0.005] | LogisticRegression lehine fark |
| Hipotiroidi | -0.002 | [-0.027, +0.025] | aralık 0'ı içeriyor → ayırt edilemez |
| Hipertansiyon | +0.001 | [-0.001, +0.004] | aralık 0'ı içeriyor → ayırt edilemez |
| Hiperlipidemi | +0.013 | [+0.007, +0.020] | XGBoost lehine küçük fark |

**Dürüst özet:** 6 değerlendirilen hedefin 3 tanesinde XGBoost ile LogisticRegression arasındaki AUC farkının %95 aralığı 0'ı içerir (ayırt edilemez): kardiyovaskuler, hipotiroidi, hipertansiyon. Fark olan hedeflerde bile büyüklük küçüktür. Bu veri/özellik kümesinde XGBoost'un lineer baseline'a göre belirgin bir üstünlüğü kanıtlanmamıştır; seçim tek başına başarıma değil, SHAP açıklanabilirliği ve doğrusal olmayan etkileşimlere açıklığa dayanır.

## 4. Beş tohumla kararlılık (tohum başına kat ortalaması)

| Hedef | Model | tohum 2026 | tohum 11 | tohum 22 | tohum 33 | tohum 44 | tohum std |
|---|---|---|---|---|---|---|---|
| Kardiyovasküler olay (ROC-AUC) | xgboost | 0.798 | 0.796 | 0.800 | 0.794 | 0.795 | 0.0026 |
| Kardiyovasküler olay (ROC-AUC) | logistic_regression | 0.807 | 0.806 | 0.802 | 0.810 | 0.805 | 0.0029 |
| Tip 2 diyabet (ROC-AUC) | xgboost | 0.840 | 0.841 | 0.840 | 0.841 | 0.841 | 0.0004 |
| Tip 2 diyabet (ROC-AUC) | logistic_regression | 0.833 | 0.833 | 0.833 | 0.833 | 0.833 | 0.0003 |
| Astım (ROC-AUC) | xgboost | 0.571 | 0.590 | 0.577 | 0.578 | 0.573 | 0.0074 |
| Astım (ROC-AUC) | logistic_regression | 0.592 | 0.599 | 0.595 | 0.599 | 0.595 | 0.0028 |
| Hipotiroidi (ROC-AUC) | xgboost | 0.726 | 0.721 | 0.734 | 0.739 | 0.714 | 0.0102 |
| Hipotiroidi (ROC-AUC) | logistic_regression | 0.726 | 0.738 | 0.731 | 0.744 | 0.728 | 0.0076 |
| Hipertansiyon (ROC-AUC) | xgboost | 0.840 | 0.839 | 0.839 | 0.840 | 0.839 | 0.0004 |
| Hipertansiyon (ROC-AUC) | logistic_regression | 0.838 | 0.838 | 0.838 | 0.838 | 0.837 | 0.0002 |
| Hiperlipidemi (ROC-AUC) | xgboost | 0.740 | 0.741 | 0.742 | 0.743 | 0.738 | 0.0019 |
| Hiperlipidemi (ROC-AUC) | logistic_regression | 0.727 | 0.727 | 0.727 | 0.728 | 0.727 | 0.0005 |

## 5. Kat bazında sonuçlar (ilk tohum, ROC-AUC / PR-AUC)

**Kardiyovasküler olay** — test katlarındaki pozitif sayıları: [56, 57, 57, 54, 55]

| Kat | XGB ROC-AUC | LR ROC-AUC | Baseline ROC-AUC | XGB PR-AUC | LR PR-AUC |
|---|---|---|---|---|---|
| 1 | 0.794 | 0.813 | 0.785 | 0.086 | 0.102 |
| 2 | 0.813 | 0.829 | 0.821 | 0.116 | 0.152 |
| 3 | 0.826 | 0.826 | 0.824 | 0.106 | 0.104 |
| 4 | 0.742 | 0.746 | 0.731 | 0.067 | 0.081 |
| 5 | 0.815 | 0.821 | 0.812 | 0.142 | 0.180 |

**Tip 2 diyabet** — test katlarındaki pozitif sayıları: [328, 328, 327, 326, 329]

| Kat | XGB ROC-AUC | LR ROC-AUC | Baseline ROC-AUC | XGB PR-AUC | LR PR-AUC |
|---|---|---|---|---|---|
| 1 | 0.828 | 0.826 | 0.806 | 0.460 | 0.459 |
| 2 | 0.845 | 0.834 | 0.817 | 0.496 | 0.475 |
| 3 | 0.857 | 0.843 | 0.823 | 0.519 | 0.482 |
| 4 | 0.856 | 0.853 | 0.838 | 0.520 | 0.506 |
| 5 | 0.814 | 0.808 | 0.790 | 0.449 | 0.426 |

**Astım** — test katlarındaki pozitif sayıları: [139, 141, 141, 139, 140]

| Kat | XGB ROC-AUC | LR ROC-AUC | Baseline ROC-AUC | XGB PR-AUC | LR PR-AUC |
|---|---|---|---|---|---|
| 1 | 0.577 | 0.617 | 0.613 | 0.099 | 0.108 |
| 2 | 0.580 | 0.600 | 0.623 | 0.102 | 0.092 |
| 3 | 0.543 | 0.574 | 0.583 | 0.083 | 0.098 |
| 4 | 0.572 | 0.569 | 0.596 | 0.090 | 0.099 |
| 5 | 0.585 | 0.603 | 0.598 | 0.090 | 0.097 |

**Hipotiroidi** — test katlarındaki pozitif sayıları: [32, 32, 32, 33, 34]

| Kat | XGB ROC-AUC | LR ROC-AUC | Baseline ROC-AUC | XGB PR-AUC | LR PR-AUC |
|---|---|---|---|---|---|
| 1 | 0.788 | 0.764 | 0.766 | 0.057 | 0.054 |
| 2 | 0.725 | 0.717 | 0.751 | 0.049 | 0.034 |
| 3 | 0.685 | 0.688 | 0.728 | 0.038 | 0.039 |
| 4 | 0.721 | 0.721 | 0.733 | 0.029 | 0.034 |
| 5 | 0.708 | 0.739 | 0.760 | 0.043 | 0.039 |

**Hipertansiyon** — test katlarındaki pozitif sayıları: [475, 470, 475, 472, 473]

| Kat | XGB ROC-AUC | LR ROC-AUC | Baseline ROC-AUC | XGB PR-AUC | LR PR-AUC |
|---|---|---|---|---|---|
| 1 | 0.837 | 0.832 | 0.820 | 0.652 | 0.636 |
| 2 | 0.842 | 0.842 | 0.818 | 0.655 | 0.650 |
| 3 | 0.842 | 0.840 | 0.827 | 0.652 | 0.641 |
| 4 | 0.833 | 0.834 | 0.811 | 0.628 | 0.627 |
| 5 | 0.844 | 0.841 | 0.823 | 0.661 | 0.649 |

**Hiperlipidemi** — test katlarındaki pozitif sayıları: [396, 393, 391, 390, 396]

| Kat | XGB ROC-AUC | LR ROC-AUC | Baseline ROC-AUC | XGB PR-AUC | LR PR-AUC |
|---|---|---|---|---|---|
| 1 | 0.749 | 0.742 | 0.742 | 0.362 | 0.350 |
| 2 | 0.731 | 0.719 | 0.709 | 0.366 | 0.332 |
| 3 | 0.733 | 0.726 | 0.722 | 0.353 | 0.330 |
| 4 | 0.747 | 0.731 | 0.731 | 0.379 | 0.356 |
| 5 | 0.740 | 0.715 | 0.712 | 0.375 | 0.334 |

## 6. Ablasyon: tahlilli ve tahlilsiz özellik grupları

> **Dikkat:** tahlil değerleri bu sentetik veri üreticisinde hastalıktan türetilir (ör. HbA1c ← diyabet). Bu yüzden "tahlilli" modeller **etiket sızıntısı** içerir ve üretim modelinde KULLANILMAZ. Bu tablo, tahlilsiz tasarımın neden doğru olduğunu gösteren bir **tanı testidir**; tahlilli sonuçlar başarım olarak sunulamaz. Hesap maliyeti nedeniyle tahlilli modeller yalnızca ilk tohumda (5 kat) değerlendirilmiş, eşik metrikleri (Recall/Precision) hesaplanmamıştır; tahlilsiz modeller tüm tohumlardadır.

| Hedef | Girdi kümesi | Model | ROC-AUC | PR-AUC | Brier |
|---|---|---|---|---|---|
| Kardiyovasküler olay | tahlilsiz (mevcut) | xgboost | 0.797 | 0.103 | 0.0263 |
| Kardiyovasküler olay | tahlilli (sızıntı riskli) | xgboost | 0.799 | 0.113 | 0.0261 |
| Kardiyovasküler olay | tahlilsiz (mevcut) | logistic_regression | 0.806 | 0.120 | 0.0260 |
| Kardiyovasküler olay | tahlilli (sızıntı riskli) | logistic_regression | 0.802 | 0.118 | 0.0260 |
| Kardiyovasküler olay | yaş+cinsiyet | yas_cinsiyet_baseline | 0.794 | 0.096 | 0.0262 |
| Tip 2 diyabet | tahlilsiz (mevcut) | xgboost | 0.841 | 0.489 | 0.1063 |
| Tip 2 diyabet | tahlilli (sızıntı riskli) | xgboost | 0.998 | 0.995 | 0.0072 |
| Tip 2 diyabet | tahlilsiz (mevcut) | logistic_regression | 0.833 | 0.470 | 0.1090 |
| Tip 2 diyabet | tahlilli (sızıntı riskli) | logistic_regression | 0.998 | 0.994 | 0.0077 |
| Tip 2 diyabet | yaş+cinsiyet | yas_cinsiyet_baseline | 0.815 | 0.384 | 0.1154 |
| Astım | tahlilsiz (mevcut) | xgboost | 0.578 | 0.098 | 0.0650 |
| Astım | tahlilli (sızıntı riskli) | xgboost | 0.573 | 0.098 | 0.0651 |
| Astım | tahlilsiz (mevcut) | logistic_regression | 0.596 | 0.103 | 0.0646 |
| Astım | tahlilli (sızıntı riskli) | logistic_regression | 0.594 | 0.100 | 0.0647 |
| Astım | yaş+cinsiyet | yas_cinsiyet_baseline | 0.602 | 0.109 | 0.0644 |
| Hipotiroidi | tahlilsiz (mevcut) | xgboost | 0.727 | 0.046 | 0.0160 |
| Hipotiroidi | tahlilli (sızıntı riskli) | xgboost | 0.941 | 0.420 | 0.0116 |
| Hipotiroidi | tahlilsiz (mevcut) | logistic_regression | 0.733 | 0.043 | 0.0159 |
| Hipotiroidi | tahlilli (sızıntı riskli) | logistic_regression | 0.847 | 0.400 | 0.0116 |
| Hipotiroidi | yaş+cinsiyet | yas_cinsiyet_baseline | 0.748 | 0.046 | 0.0158 |
| Hipertansiyon | tahlilsiz (mevcut) | xgboost | 0.839 | 0.651 | 0.1264 |
| Hipertansiyon | tahlilli (sızıntı riskli) | xgboost | 0.977 | 0.944 | 0.0476 |
| Hipertansiyon | tahlilsiz (mevcut) | logistic_regression | 0.838 | 0.640 | 0.1286 |
| Hipertansiyon | tahlilli (sızıntı riskli) | logistic_regression | 0.973 | 0.936 | 0.0508 |
| Hipertansiyon | yaş+cinsiyet | yas_cinsiyet_baseline | 0.820 | 0.569 | 0.1365 |
| Hiperlipidemi | tahlilsiz (mevcut) | xgboost | 0.741 | 0.367 | 0.1402 |
| Hiperlipidemi | tahlilli (sızıntı riskli) | xgboost | 0.915 | 0.782 | 0.0831 |
| Hiperlipidemi | tahlilsiz (mevcut) | logistic_regression | 0.727 | 0.342 | 0.1443 |
| Hiperlipidemi | tahlilli (sızıntı riskli) | logistic_regression | 0.893 | 0.721 | 0.0951 |
| Hiperlipidemi | yaş+cinsiyet | yas_cinsiyet_baseline | 0.723 | 0.329 | 0.1453 |

**Alt-skor katkısı (yaş+cinsiyet baseline'ına göre ΔAUC, XGBoost):** G/P/C ve kendi_* tanı göstergeleri baseline'a ne kadar ekliyor?

| Hedef | Baseline AUC | XGBoost AUC | Δ |
|---|---|---|---|
| Kardiyovasküler olay | 0.794 | 0.797 | +0.002 |
| Tip 2 diyabet | 0.815 | 0.841 | +0.026 |
| Astım | 0.602 | 0.578 | -0.025 |
| Hipotiroidi | 0.748 | 0.727 | -0.021 |
| Hipertansiyon | 0.820 | 0.839 | +0.020 |
| Hiperlipidemi | 0.723 | 0.741 | +0.018 |

## 7. Farklı karar eşiklerinde Precision ve Recall (ilk tohum, kat-dışı tahminler)

Eşikler sabit bir ızgaradır (raporlama); her satır için işaretlenen kişi oranı da verilmiştir. Recall hedefi (%80) ile eğitim katında seçilen eşiğin ürettiği Recall/Precision için `docs/model-sonuclari.md`'ye bakınız.

**Kardiyovasküler olay** (prevalans %2.79)

| Eşik | XGB Recall | XGB Precision | XGB işaretlenen | LR Recall | LR Precision |
|---|---|---|---|---|---|
| 0.05 | 0.523 | 0.089 | %16.4 | 0.566 | 0.090 |
| 0.10 | 0.233 | 0.118 | %5.5 | 0.254 | 0.128 |
| 0.20 | 0.050 | 0.144 | %1.0 | 0.050 | 0.194 |
| 0.30 | 0.007 | 0.077 | %0.3 | 0.000 | 0.000 |
| 0.40 | 0.000 | 0.000 | %0.0 | 0.000 | — |
| 0.50 | 0.000 | — | %0.0 | 0.000 | — |

**Tip 2 diyabet** (prevalans %16.37)

| Eşik | XGB Recall | XGB Precision | XGB işaretlenen | LR Recall | LR Precision |
|---|---|---|---|---|---|
| 0.05 | 0.969 | 0.264 | %60.0 | 0.977 | 0.250 |
| 0.10 | 0.916 | 0.311 | %48.3 | 0.908 | 0.306 |
| 0.20 | 0.810 | 0.357 | %37.1 | 0.706 | 0.377 |
| 0.30 | 0.578 | 0.427 | %22.2 | 0.524 | 0.442 |
| 0.40 | 0.314 | 0.526 | %9.8 | 0.364 | 0.486 |
| 0.50 | 0.214 | 0.646 | %5.4 | 0.228 | 0.547 |

**Astım** (prevalans %6.99)

| Eşik | XGB Recall | XGB Precision | XGB işaretlenen | LR Recall | LR Precision |
|---|---|---|---|---|---|
| 0.05 | 0.731 | 0.075 | %68.3 | 0.811 | 0.075 |
| 0.10 | 0.234 | 0.103 | %15.9 | 0.210 | 0.111 |
| 0.20 | 0.013 | 0.099 | %0.9 | 0.000 | 0.000 |
| 0.30 | 0.001 | 0.111 | %0.1 | 0.000 | — |
| 0.40 | 0.000 | — | %0.0 | 0.000 | — |
| 0.50 | 0.000 | — | %0.0 | 0.000 | — |

**Hipotiroidi** (prevalans %1.63)

| Eşik | XGB Recall | XGB Precision | XGB işaretlenen | LR Recall | LR Precision |
|---|---|---|---|---|---|
| 0.05 | 0.135 | 0.034 | %6.4 | 0.110 | 0.036 |
| 0.10 | 0.049 | 0.093 | %0.9 | 0.012 | 0.069 |
| 0.20 | 0.000 | 0.000 | %0.1 | 0.000 | — |
| 0.30 | 0.000 | — | %0.0 | 0.000 | — |
| 0.40 | 0.000 | — | %0.0 | 0.000 | — |
| 0.50 | 0.000 | — | %0.0 | 0.000 | — |

**Hipertansiyon** (prevalans %23.63)

| Eşik | XGB Recall | XGB Precision | XGB işaretlenen | LR Recall | LR Precision |
|---|---|---|---|---|---|
| 0.05 | 1.000 | 0.301 | %78.6 | 0.973 | 0.318 |
| 0.10 | 0.944 | 0.336 | %66.3 | 0.920 | 0.364 |
| 0.20 | 0.816 | 0.445 | %43.3 | 0.815 | 0.440 |
| 0.30 | 0.657 | 0.544 | %28.5 | 0.693 | 0.510 |
| 0.40 | 0.529 | 0.634 | %19.7 | 0.580 | 0.599 |
| 0.50 | 0.446 | 0.700 | %15.1 | 0.464 | 0.676 |

**Hiperlipidemi** (prevalans %19.64)

| Eşik | XGB Recall | XGB Precision | XGB işaretlenen | LR Recall | LR Precision |
|---|---|---|---|---|---|
| 0.05 | 0.998 | 0.250 | %78.6 | 0.999 | 0.220 |
| 0.10 | 0.966 | 0.260 | %73.0 | 0.956 | 0.264 |
| 0.20 | 0.809 | 0.302 | %52.6 | 0.678 | 0.317 |
| 0.30 | 0.449 | 0.369 | %23.9 | 0.386 | 0.355 |
| 0.40 | 0.169 | 0.423 | %7.8 | 0.174 | 0.381 |
| 0.50 | 0.037 | 0.477 | %1.5 | 0.051 | 0.379 |

## 8. Karar eğrisi analizi (net fayda; ilk tohum, kat-dışı tahminler)

Net fayda = TP/n − FP/n · pt/(1−pt). Model, "herkesi işaretle" ve "kimseyi işaretleme (=0)" stratejileriyle karşılaştırılır; modelin net faydası diğer ikisinden büyükse o eşik olasılığında kullanışlıdır. **Modeller kalibre edilmemiştir** (§9): karar eğrisi ham olasılıkla yorumlanmalı, klinik eşik önerisi olarak değil.

**Kardiyovasküler olay**

| pt | XGB | LR | Hepsini işaretle | Hiçbiri |
|---|---|---|---|---|
| 0.05 | +0.0067 | +0.0074 | -0.0233 | 0 |
| 0.10 | +0.0011 | +0.0017 | -0.0801 | 0 |
| 0.20 | -0.0007 | -0.0000 | -0.2152 | 0 |
| 0.30 | -0.0008 | -0.0004 | -0.3887 | 0 |

**Tip 2 diyabet**

| pt | XGB | LR | Hepsini işaretle | Hiçbiri |
|---|---|---|---|---|
| 0.05 | +0.1353 | +0.1346 | +0.1197 | 0 |
| 0.10 | +0.1130 | +0.1113 | +0.0707 | 0 |
| 0.20 | +0.0728 | +0.0679 | -0.0454 | 0 |
| 0.30 | +0.0401 | +0.0394 | -0.1948 | 0 |

**Astım**

| pt | XGB | LR | Hepsini işaretle | Hiçbiri |
|---|---|---|---|---|
| 0.05 | +0.0179 | +0.0202 | +0.0210 | 0 |
| 0.10 | +0.0005 | +0.0016 | -0.0334 | 0 |
| 0.20 | -0.0011 | -0.0002 | -0.1626 | 0 |
| 0.30 | -0.0002 | +0.0000 | -0.3287 | 0 |

**Hipotiroidi**

| pt | XGB | LR | Hepsini işaretle | Hiçbiri |
|---|---|---|---|---|
| 0.05 | -0.0011 | -0.0008 | -0.0355 | 0 |
| 0.10 | -0.0001 | -0.0001 | -0.0930 | 0 |
| 0.20 | -0.0002 | +0.0000 | -0.2296 | 0 |
| 0.30 | +0.0000 | +0.0000 | -0.4053 | 0 |

**Hipertansiyon**

| pt | XGB | LR | Hepsini işaretle | Hiçbiri |
|---|---|---|---|---|
| 0.05 | +0.2074 | +0.2040 | +0.1961 | 0 |
| 0.10 | +0.1742 | +0.1751 | +0.1515 | 0 |
| 0.20 | +0.1328 | +0.1313 | +0.0454 | 0 |
| 0.30 | +0.0995 | +0.0964 | -0.0910 | 0 |

**Hiperlipidemi**

| pt | XGB | LR | Hepsini işaretle | Hiçbiri |
|---|---|---|---|---|
| 0.05 | +0.1651 | +0.1597 | +0.1542 | 0 |
| 0.10 | +0.1298 | +0.1296 | +0.1072 | 0 |
| 0.20 | +0.0672 | +0.0614 | -0.0044 | 0 |
| 0.30 | +0.0235 | +0.0167 | -0.1479 | 0 |

## 9. Kalibrasyon (ilk tohum, kat-dışı tahminler; 10 eşit kişi sayılı kutu)

İyi kalibre bir modelde *ortalama tahmin ≈ gözlenen oran*. Büyük sapma, olasılığın "yüzde risk" olarak okunmaması gerektiğini gösterir (XGBoost `scale_pos_weight` kullanmaz ama zayıf sinyalde olasılıklar yine de sapabilir; LR çoğunlukla daha iyi kalibredir).

**Kardiyovasküler olay** — kalibrasyon eğimi/kesişimi (logit; ideal 1/0): XGB 0.80/-0.58, LR 0.95/-0.15

| Kutu | XGB ort. tahmin | XGB gözlenen | LR ort. tahmin | LR gözlenen | n |
|---|---|---|---|---|---|
| 1 | 0.001 | 0.000 | 0.001 | 0.000 | 1001 |
| 2 | 0.001 | 0.003 | 0.002 | 0.000 | 1001 |
| 3 | 0.002 | 0.001 | 0.004 | 0.006 | 1001 |
| 4 | 0.005 | 0.014 | 0.007 | 0.009 | 1001 |
| 5 | 0.010 | 0.011 | 0.011 | 0.015 | 1001 |
| 6 | 0.016 | 0.016 | 0.016 | 0.015 | 1001 |
| 7 | 0.024 | 0.027 | 0.024 | 0.023 | 1001 |
| 8 | 0.036 | 0.044 | 0.036 | 0.043 | 1001 |
| 9 | 0.055 | 0.063 | 0.057 | 0.051 | 1000 |
| 10 | 0.125 | 0.100 | 0.120 | 0.117 | 1000 |

**Tip 2 diyabet** — kalibrasyon eğimi/kesişimi (logit; ideal 1/0): XGB 0.97/-0.03, LR 0.99/-0.02

| Kutu | XGB ort. tahmin | XGB gözlenen | LR ort. tahmin | LR gözlenen | n |
|---|---|---|---|---|---|
| 1 | 0.001 | 0.000 | 0.008 | 0.000 | 1001 |
| 2 | 0.002 | 0.000 | 0.014 | 0.002 | 1001 |
| 3 | 0.011 | 0.017 | 0.027 | 0.020 | 1001 |
| 4 | 0.032 | 0.034 | 0.048 | 0.033 | 1001 |
| 5 | 0.074 | 0.075 | 0.077 | 0.083 | 1001 |
| 6 | 0.127 | 0.127 | 0.118 | 0.138 | 1001 |
| 7 | 0.211 | 0.221 | 0.172 | 0.218 | 1001 |
| 8 | 0.276 | 0.289 | 0.246 | 0.266 | 1001 |
| 9 | 0.354 | 0.351 | 0.359 | 0.374 | 1000 |
| 10 | 0.549 | 0.524 | 0.569 | 0.504 | 1000 |

**Astım** — kalibrasyon eğimi/kesişimi (logit; ideal 1/0): XGB 0.49/-1.29, LR 0.74/-0.65

| Kutu | XGB ort. tahmin | XGB gözlenen | LR ort. tahmin | LR gözlenen | n |
|---|---|---|---|---|---|
| 1 | 0.028 | 0.057 | 0.036 | 0.059 | 1001 |
| 2 | 0.040 | 0.055 | 0.043 | 0.050 | 1001 |
| 3 | 0.046 | 0.060 | 0.050 | 0.043 | 1001 |
| 4 | 0.052 | 0.056 | 0.056 | 0.050 | 1001 |
| 5 | 0.057 | 0.059 | 0.062 | 0.063 | 1001 |
| 6 | 0.063 | 0.049 | 0.067 | 0.060 | 1001 |
| 7 | 0.071 | 0.072 | 0.074 | 0.066 | 1001 |
| 8 | 0.083 | 0.082 | 0.083 | 0.087 | 1001 |
| 9 | 0.103 | 0.109 | 0.097 | 0.100 | 1000 |
| 10 | 0.152 | 0.101 | 0.128 | 0.122 | 1000 |

**Hipotiroidi** — kalibrasyon eğimi/kesişimi (logit; ideal 1/0): XGB 0.66/-1.24, LR 0.80/-0.74

| Kutu | XGB ort. tahmin | XGB gözlenen | LR ort. tahmin | LR gözlenen | n |
|---|---|---|---|---|---|
| 1 | 0.000 | 0.000 | 0.002 | 0.001 | 1001 |
| 2 | 0.001 | 0.000 | 0.003 | 0.005 | 1001 |
| 3 | 0.002 | 0.003 | 0.005 | 0.005 | 1001 |
| 4 | 0.005 | 0.007 | 0.007 | 0.007 | 1001 |
| 5 | 0.007 | 0.017 | 0.008 | 0.005 | 1001 |
| 6 | 0.011 | 0.020 | 0.012 | 0.016 | 1001 |
| 7 | 0.016 | 0.025 | 0.016 | 0.024 | 1001 |
| 8 | 0.023 | 0.026 | 0.022 | 0.028 | 1001 |
| 9 | 0.033 | 0.026 | 0.033 | 0.036 | 1000 |
| 10 | 0.064 | 0.039 | 0.056 | 0.036 | 1000 |

**Hipertansiyon** — kalibrasyon eğimi/kesişimi (logit; ideal 1/0): XGB 0.99/-0.01, LR 0.99/-0.01

| Kutu | XGB ort. tahmin | XGB gözlenen | LR ort. tahmin | LR gözlenen | n |
|---|---|---|---|---|---|
| 1 | 0.002 | 0.000 | 0.013 | 0.000 | 1001 |
| 2 | 0.002 | 0.000 | 0.023 | 0.006 | 1001 |
| 3 | 0.072 | 0.094 | 0.042 | 0.076 | 1001 |
| 4 | 0.103 | 0.104 | 0.077 | 0.103 | 1001 |
| 5 | 0.133 | 0.128 | 0.124 | 0.135 | 1001 |
| 6 | 0.186 | 0.189 | 0.192 | 0.193 | 1001 |
| 7 | 0.257 | 0.256 | 0.275 | 0.263 | 1001 |
| 8 | 0.341 | 0.337 | 0.375 | 0.332 | 1001 |
| 9 | 0.504 | 0.492 | 0.522 | 0.518 | 1000 |
| 10 | 0.767 | 0.765 | 0.723 | 0.739 | 1000 |

**Hiperlipidemi** — kalibrasyon eğimi/kesişimi (logit; ideal 1/0): XGB 0.91/-0.09, LR 0.92/-0.10

| Kutu | XGB ort. tahmin | XGB gözlenen | LR ort. tahmin | LR gözlenen | n |
|---|---|---|---|---|---|
| 1 | 0.001 | 0.000 | 0.038 | 0.000 | 1001 |
| 2 | 0.002 | 0.000 | 0.058 | 0.015 | 1001 |
| 3 | 0.081 | 0.114 | 0.087 | 0.081 | 1001 |
| 4 | 0.126 | 0.103 | 0.120 | 0.166 | 1001 |
| 5 | 0.189 | 0.208 | 0.153 | 0.188 | 1001 |
| 6 | 0.222 | 0.239 | 0.188 | 0.229 | 1001 |
| 7 | 0.255 | 0.264 | 0.231 | 0.270 | 1001 |
| 8 | 0.296 | 0.281 | 0.280 | 0.304 | 1001 |
| 9 | 0.347 | 0.344 | 0.345 | 0.333 | 1000 |
| 10 | 0.446 | 0.413 | 0.469 | 0.380 | 1000 |

## 10. Sınırlılıklar ve açık notlar

- **M (mevsimsel/bulaşıcı) bileşeni model tarafından ÖĞRENİLMEDİ.** Kohortta referans ay sabittir ve (ölçüm: 6/6 değerlendirilen hedefte `m_skoru` sütunu sabit) M sütunu bilgi taşımaz; XGBoost'un M'den öğrenmesi mümkün değildir. M, canlı analizde yalnızca **kural tabanlı bir göstergedir** (aktif akut kayıt × sezon); Sağlık İzi Skoru'nu ve ML çıktısını değiştirmez. Bu nedenle "dört alt skorlu ML modeli" ifadesi G, P, C için geçerlidir; M için geçerli değildir.
- **Etiket tanımı** gelecekteki olay değil, *mevcut/teşhis edilmemiş sentetik durumdur*; veri üreticisinin kuralları etiketleri üretir (yaş, ebeveyn hastalığı, obezite…). Yüksek AUC gerçek dünya başarısı anlamına gelmez; tersine, üretici kuralı girdilerde yoksa AUC düşer (örn. astım).
- Tek sentetik kohort (tek veri üretimi) kullanıldı; tohumlar yalnızca *bölme* ve model rastgeleliğini değiştirir, veri üretimini değil. Farklı bir veri üretimine genelleme ölçülmedi.
- Kat içi iç doğrulama ve eşik seçimi her tohumda yeniden yapıldı; ancak ilk tohum dışındaki OOF tahminleri bootstrap/kalibrasyon/karar eğrisi için kullanılmadı.
- Kolorektal kanser: yetersiz pozitif örnek nedeniyle metrik üretilmedi (kural tabanlı gösterge).
- Dış doğrulama, zamansal doğrulama ve gerçek hasta verisi **yoktur**. Bu çalışma klinik doğrulama değildir.

