# Model sınırlılıkları, sentetik veri kısıtları ve klinik doğrulama beyanı

## Klinik doğrulama yapılmamıştır
Sağlık İzi'nin hiçbir modeli, kuralı veya çıktısı gerçek hastalarda ya da hekimlerce klinik olarak doğrulanmamıştır. Sentetik veride ölçülen başarım **klinik başarım değildir**. Sistem tanı koymaz, tedavi veya ilaç önermez; riskler "tahmin/gösterge"dir.

## Sentetik veri kısıtları
- Etiketler, veri üreticisinin kurallarıyla (yaş, cinsiyet, ebeveyn hastalığı, BKİ, sigara, eşlik eden hastalık) üretilmiştir; G, P, C alt skorları bu kuralların elle yazılmış karşılığıdır. Model, kısmen kendi girdisinin üreticisini "öğrenir" (döngüsellik). Yüksek AUC gerçek dünya başarısı değildir.
- Ailesel etki üretici çarpanlarıyla sınırlıdır (`AILE_CARPANI`); G=0 olan kişi oranı yüksektir (%58–95); G'nin model katkısı düşüktür. Ailesel yatkınlık modelde zayıf etkilidir; bu bir **bulgu** olarak raporlanmalıdır, güçlü bir klinik sonuç olarak değil.
- Tek sentetik kohort; farklı veri üretimlerine ve gerçek popülasyona genelleme ölçülmedi. Dış ve zamansal doğrulama yoktur.
- Etiket gelecekteki olay değil, *mevcut/teşhis edilmemiş sentetik durumdur*. "Kardiyovasküler olay" hedefi geçirilmiş MI öyküsüdür (I25.2 vb.).
- Tahlil değerleri üreticide hastalıktan türetilir; bu nedenle modele **girmez** (sızıntı). Tahlilli ablasyon yalnızca tanı testidir.
- g (genetik geçiş oranı) için belgelenmiş değer yoktur; 1,0 varsayılmıştır. C kuralları, P ağırlıkları, eşikler "doğrulanmamış prototip varsayımı"dır.

## Model sınırlılıkları
- XGBoost ve LogisticRegression sonuçları birbirine yakındır; ek analizde (`model-degerlendirme-ek.md`) XGBoost'un üstünlüğü kanıtlanmamıştır. Yaş+cinsiyet baseline'ı bazı hedeflerde yakın performans verir.
- Düşük precision (nadir hedeflerde), recall ≥ %80 eşiğinin sonucudur; uyarı yorgunluğu riski vardır.
- Olasılıklar kalibre edilmemiştir; "%X risk" ifadesi sıralama göstergesidir, kesin olasılık değildir.
- **M (mevsimsel) bileşeni öğrenilmemiştir**: kohortta sabit; kural tabanlı gösterge.
- Kolorektal kanser: yetersiz pozitif örnek → ML yok.
- SHAP katkıları modelin çıktısını açıklar, nedensel etki değildir; ilişkili girdiler arasında katkı bölüşülür.
- Alt grup (adalet) analizi yoktur. Model sürümü XGBoost sürümüne duyarlıdır (`requirements.txt` sürümsüzdür; `backend/requirements-kilit.txt` 17 paketin sabit sürümünü listeler, ancak hash/geçişli kilit veya tam yeniden üretilebilirlik garantisi değildir).
- Aile bireylerinin tedavi sonuçlarının karşılaştırılması gözlemseldir; bir ilacın etkili olduğunu **kanıtlamaz** ve öneri üretmez.

## Ek değerlendirmenin (5 tohum × 5 kat, `model-degerlendirme-ek.md`) başlıca bulguları
- **XGBoost üstünlüğü kanıtlanmadı:** altı hedefin üçünde (kardiyovasküler, hipotiroidi, hipertansiyon) XGB−LR AUC farkının %95 aralığı 0'ı içerir; diyabet ve hiperlipidemide XGB lehine küçük (+0,007 / +0,013), astımda LR lehine (−0,021) fark vardır.
- **Yaş+cinsiyet baseline'ı güçlüdür:** kardiyovasküler olayda XGB'den yalnızca +0,002 AUC geridedir; astım ve hipotiroidide baseline XGB'den *daha iyidir* (−0,025 / −0,021). G, P, C alt skorlarının bu hedeflerde katkısı gösterilememiştir.
- **Astım** (AUC ≈ 0,58–0,60) ve **hipotiroidi** için Brier skoru sınıf-oranı referansından ayırt edilemez: olasılıklar bilgi taşımıyor sayılmalıdır.
- **Tahlilli ablasyon** sızıntıyı doğrular (diyabet AUC 0,84 → 0,998): tahlilsiz tasarım doğrudur; tahlilli sonuçlar başarım olarak sunulamaz.
