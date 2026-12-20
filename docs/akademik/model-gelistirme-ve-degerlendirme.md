# Model geliştirme ve değerlendirme yöntemi (dürüst özet)

> **Klinik doğrulama değildir.** Aşağıdaki tüm sayılar, veri üreticisinin kurallarıyla etiketlenmiş **sentetik** veride elde edilmiştir. ROC-AUC ve diğer metrikler, modelin bu sentetik veride tanımlı ilişkileri ne ölçüde yeniden bulabildiğini gösterir; **gerçek hastalarda doğruluk veya klinik başarı anlamına gelmez.**
>
> Bu belge yeni hesap içermez. Sayıların kaynakları `docs/model-sonuclari.md` (eğitim çıktısı, `ml/modeller/ozet.json`) ve `docs/model-degerlendirme-ek.md` (`ml/degerlendirme/degerlendirme_ek.json`, `python -m ml.degerlendirme_ek`) dosyalarıdır. Bu iki dosyada bulunmayan hiçbir metrik burada hesaplanmış gibi sunulmaz.

## 1. Veri ve hedefler
- **Kohort:** `backend/veri/fabrika.py` (sabit tohum 2026) ile üretilen 10.008 yaşayan sentetik kişi, 786 aile. Oranlar resmî toplu istatistiklerden alınmış, sentetik kişilere uygulanmıştır (`docs/veri-kaynaklari.md`; her oranın güven düzeyi orada belirtilir, bazıları varsayımdır).
- **Etiket:** gelecekteki olay insidansı **değil**; *mevcut veya teşhis edilmemiş sentetik hastalık durumu* (tanı kaydı ya da üreticinin `gizli_hastalik` tablosu). "Kardiyovasküler olay" hedefi, geçirilmiş miyokard enfarktüsü öyküsünün var olup olmadığıdır.
- **Hedefler:** kardiyovasküler olay, tip 2 diyabet, astım, hipotiroidi, hipertansiyon, hiperlipidemi (altı ML modeli) ve kolorektal kanser (ML modeli yok, bkz. §5).
- **Girdiler:** G, P, C, M alt skorları ve ham kişisel özellikler (yaş, cinsiyet, BKİ, sigara, hedef dışı `kendi_*` tanı göstergeleri). Hedefin kendi tanısı, tahlil değerleri ve ilaçlar girdi **değildir**.

## 2. Doğrulama ve veri sızıntısını önleme
| Önlem | Uygulama | Kanıt |
|---|---|---|
| **Aile bazlı ayrım** | `StratifiedGroupKFold(n_splits=5, shuffle=True, groups=aile_no)`. Aynı aileden bireyler aynı anda hem eğitimde hem testte bulunmaz. Ara Rapor'daki "tabakalı 5 kat" ifadesinden **bilinçli sapmadır**. | Tüm koşularda ölçülen aile çakışması 0 (`degerlendirme_ek.json: toplam_aile_cakismasi`) |
| **Hedef tanısı girdi dışı** | `kendi_<hedef>` göstergesi ve ondan türeyen kurallar hedef için çıkarılır; eğitimde `assert` ile denetlenir. | `ml/egitim.py`, `ml/yapilandirma.py` |
| **Tahlil ve ilaç girdi değil** | Üreticide tahlil değerleri hastalıktan türetildiği için girdi olarak kullanılmaz. Ablasyon bunu doğrular: diyabette tahlilli model AUC 0,998 (tahlilsiz 0,841). Bu tahlilli sonuçlar başarım olarak **sunulamaz**. | `model-degerlendirme-ek.md` §6 |
| **Ön işleme yalnızca eğitim katında** | Medyan imputer ve (yalnızca LR için) standartlaştırma her katta eğitim kısmına fit edilir. | `ml/egitim.py` |
| **Eşik yalnızca eğitim kısmından** | Karar eşiği, eğitim kısmındaki 3 katlı iç doğrulamada pozitiflerin ≥ %80'ini yakalayan en yüksek eşiktir; test katı eşik seçiminde kullanılmaz. | `ml/egitim.py: esik_sec, ic_esik` |
| **Yetersiz örnekte metrik üretmeme** | Toplam pozitif < 50 veya bir test katında pozitif < 5 ise doğrulama uygulanmaz ve model kaydedilmez. | `ml/yapilandirma.py: MIN_POZITIF_*` |

Sınır: bölmeler tek bir sentetik veri üretimi içindedir. Tohumlar yalnızca bölmeyi ve model rastgeleliğini değiştirir; farklı bir veri üretimine veya gerçek popülasyona genelleme ölçülmemiştir.

## 3. Hangi metrikler gerçekten hesaplandı?
Yalnızca mevcut raporlarda bulunanlar:

| Metrik | Nerede | Not |
|---|---|---|
| Recall, Precision, Accuracy, ROC-AUC (5 kat ortalama ± std) | `model-sonuclari.md` | Tek tohum (2026) |
| ROC-AUC için tohumlar arası ≈ %95 t-aralığı, kat bazında değerler | `model-degerlendirme-ek.md` §2, §4, §5 | 5 tohum × 5 kat; katlar eğitim verisini paylaştığı için aralıklar dar kalabilir |
| PR-AUC (Average Precision) | `model-degerlendirme-ek.md` §2 | |
| Brier skoru ve sınıf-oranı referansı p̄(1−p̄) | `model-degerlendirme-ek.md` §2 | |
| Kalibrasyon tablosu, kalibrasyon eğimi ve kesişimi | `model-degerlendirme-ek.md` §9 | İlk tohum, kat-dışı tahminler; grafik üretilmedi |
| Eşik süpürmesi (precision/recall) | `model-degerlendirme-ek.md` §7 | Yalnızca raporlama |
| Karar eğrisi (net fayda) | `model-degerlendirme-ek.md` §8 | Yalnızca raporlama; klinik eşik önerisi değildir |
| Aile-kümeli bootstrap (500 tekrar), XGBoost−LR AUC farkı | `model-degerlendirme-ek.md` §3 | |
| Yaş+cinsiyet baseline'ı, tahlilli/tahlilsiz ablasyon | `model-degerlendirme-ek.md` §6 | |

**Hesaplanmayanlar** (hesaplanmış gibi yazılmamalıdır): alt grup (yaş, cinsiyet vb.) performansı, dış veya zamansal doğrulama, kalibrasyon düzeltmesi uygulanmış model, recall ve precision için güven aralığı, kalibrasyon grafikleri.

## 4. XGBoost, LogisticRegression'a anlamlı bir üstünlük göstermemiştir
Aile-kümeli bootstrap ile AUC farkı (XGBoost − LR, %95 aralık; `model-degerlendirme-ek.md` §3):

| Hedef | ΔAUC | Aralık | Yorum |
|---|---|---|---|
| Kardiyovasküler olay | −0,010 | [−0,021; +0,002] | 0'ı içerir: ayırt edilemez |
| Tip 2 diyabet | +0,007 | [+0,004; +0,011] | XGBoost lehine **küçük** fark |
| Astım | −0,021 | [−0,037; −0,005] | **LR lehine** fark |
| Hipotiroidi | −0,002 | [−0,027; +0,025] | 0'ı içerir: ayırt edilemez |
| Hipertansiyon | +0,001 | [−0,001; +0,004] | 0'ı içerir: ayırt edilemez |
| Hiperlipidemi | +0,013 | [+0,007; +0,020] | XGBoost lehine **küçük** fark |

Altı hedefin üçünde fark ayırt edilemez, ikisinde XGBoost lehine küçük, birinde LR lehine bir fark vardır. Bu veri ve özellik kümesinde XGBoost'un lineer bir temel modele göre belirgin üstünlüğü **kanıtlanmamıştır**. Yaş+cinsiyet baseline'ı da güçlüdür: kardiyovasküler olayda XGBoost'tan yalnızca 0,002 AUC geridedir; astım ve hipotiroidide baseline XGBoost'tan *daha iyidir* (−0,025 ve −0,021). Dolayısıyla G, P, C alt skorlarının bu iki hedefte ek katkısı gösterilememiştir. XGBoost'un projede kullanılma gerekçesi başarım üstünlüğü değil; SHAP ile hasta özelinde açıklama ve doğrusal olmayan etkileşimlere açıklıktır (Ara Rapor yöntemi).

## 5. Zayıf modeller ve yetersiz örnek
| Hedef | Durum | Kanıt |
|---|---|---|
| **Astım** | ROC-AUC ≈ 0,58 (XGB) / 0,60 (LR). XGBoost'un Brier skoru (0,0650) sınıf-oranı referansından (0,0651) ayırt edilemez. Beş kattan yalnızca ikisinde Brier referanstan iyidir. Olasılıklar bilgi taşımıyor sayılmalıdır. Nedeni: üreticide astım yalnızca yaş bandı × cinsiyet tabanına ve ebeveyn astımına bağlıdır; BKİ, sigara ve diğer hastalıklar etkilemez, dolayısıyla öğrenilecek sinyal zayıftır. Ağaç derinliği arttıkça AUC düşer (aşırı uyum). | `astim-model-incelemesi.md`, `model-degerlendirme-ek.md` §2 |
| **Hipotiroidi** | ROC-AUC ≈ 0,73. Brier (0,0160) referanstan (0,0160) ayırt edilemez (beş kattan yalnızca üçünde referanstan iyidir). Pozitif oranı %1,63, test katı başına yalnızca 32–34 pozitif; kararsızlık yüksektir (tohum std 0,010). Precision ≈ 0,03. | `model-degerlendirme-ek.md` §2, §4; `model-sonuclari.md` |
| **Kolorektal kanser** | Yalnızca **9 pozitif örnek** vardır (en az 50 gerekir; test katı başına ≥ 5 koşulu da sağlanamaz). ML modeli eğitilmedi, başarım değeri üretilmedi. Arayüzde kural tabanlı gösterge olarak sunulur ve ML çıktısı gibi etiketlenmez. | `model-sonuclari.md`, `degerlendirme_ek.json: kolon` |

Uygulamada zayıf model uyarısı keyfî bir AUC eşiğine değil, mevcut değerlendirme kanıtına dayanır: XGBoost'un Brier skoru, beş katın tamamında sınıf-oranı referansından daha iyi değilse model "olasılık bilgisi kanıtlanmadı" olarak işaretlenir (`ml/tahmin.py: _degerlendirme_kaniti`). Bu kural şu an astım ve hipotiroidiyi işaretler. Eski `ayirt_edicilik` alanı (AUC < 0,65 ise "zayıf", `ZAYIF_AUC_ESIGI`) geriye dönük uyumluluk için durmaktadır; bu eşik keyfîdir ve bilimsel bir sınır değildir.

## 6. Sentetik veri üretim kuralları ve etiketler ilişkisi: değerlendirmeye etkisi
- Etiketler, üreticinin kurallarıyla (yaş bandı, cinsiyet, ebeveyn hastalığı, BKİ, sigara, eşlik eden hastalıklar) üretilmiştir. G, P, C alt skorları da bu kuralların elle yazılmış karşılığıdır. Model bu nedenle kısmen **kendi girdisinin üreticisini öğrenir** (döngüsellik). Yüksek AUC gerçek dünya başarısını göstermez; tersine, üretici kuralı girdilerde yoksa AUC düşer (astım örneği).
- Ailesel etki üretici çarpanlarıyla sınırlıdır; G = 0 olan kişi oranı %58–95 arasındadır. Bu nedenle ailesel yatkınlığın model katkısı küçüktür (|SHAP| grup payı %0,2–6,7). Bu bir sentetik veri **bulgusudur**, güçlü bir klinik sonuç değildir.
- M (mevsimsel) bileşeni kohortta sabittir (tek referans ay, akut kayıt yok); model M'den öğrenemez. M yalnızca kural tabanlı bir göstergedir.
- G'deki genetik geçiş oranı `g` için belgelenmiş değer yoktur; 1,0 varsayılmıştır. C kuralları, P ağırlıkları ve eşikler "doğrulanmamış prototip varsayımıdır" (`ml/yapilandirma.py`).
- Etiket kuralları ve katsayılar hekim veya eczacı tarafından incelenmemiştir (bkz. `ara-rapor-farklari.md` #3).
- Tahlil değerleri üreticide hastalıktan türetildiği için tahlilli modeller etiket sızıntısı içerir (§2) ve başarım olarak raporlanamaz.

## 7. Olasılıkların yorumu
Modeller **kalibre edilmemiştir**. Kalibrasyon eğimi/kesişimi (ideal 1/0) örnekleri: astım XGB 0,49 / −1,29; hipotiroidi XGB 0,66 / −1,24; kardiyovasküler XGB 0,80 / −0,58; diyabet ve hipertansiyonda ≈ 0,97–0,99 / ≈ 0. Bu nedenle çıktılar kalibre edilmiş "%X olasılık" olarak değil, **sıralama göstergesi** olarak okunmalıdır; zayıf bulunan modellerde (astım, hipotiroidi) olasılık, arayüzde açıklayıcı bir uyarıyla birlikte sunulur. Karar eğrisi ve eşik tabloları raporlama amaçlıdır, klinik eşik önerisi değildir.

## 8. Açıklanabilirlik (SHAP) ve nedensellik
SHAP (TreeExplainer), modelin bu kişi için çıktısını log-odds ölçeğinde girdi gruplarına ve tek tek faktörlere böler (taban + Σ katkı = ham model çıktısı). Bu katkılar **modelin sentetik veriden öğrendiği örüntüyü** açıklar; nedensel etkiyi veya klinik kuralı göstermez. İlişkili girdiler arasında katkı bölüşülür; beklenmedik yönler (ör. sigaranın bir hastalıkta koruyucu görünmesi) sentetik veri örüntüsünden kaynaklanabilir. Arayüzde bu uyarı görünür biçimde yer alır.

## 9. Sonuç
Sentetik veride, aile bazlı sızıntı önlenerek yapılan iç doğrulamada, hipertansiyon, diyabet, hiperlipidemi ve kardiyovasküler hedeflerde modeller yaş+cinsiyet baseline'ının üzerinde veya yakınında ayırt edicilik göstermiştir; astım ve hipotiroidide bilgi taşıyan bir olasılık çıktısı kanıtlanamamıştır; kolorektal kanser için model kurulamamıştır. XGBoost, LogisticRegression'a göre anlamlı bir üstünlük göstermemiştir. Hiçbir sonuç klinik doğrulama değildir.
