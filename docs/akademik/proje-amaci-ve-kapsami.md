# Proje amacı, kapsamı ve simülasyon sınırları

> Tüm sağlık verileri **sentetiktir**. Sağlık İzi, klinik olarak doğrulanmamış bir **akademik simülasyon prototipidir**; tanı koymaz, tedavi veya ilaç önermez.

## 1. Amaç
Sağlık İzi (Health Track), İstanbul Nişantaşı Üniversitesi Bilgisayar Mühendisliği bitirme projesi olarak geliştirilen, sentetik veri üzerinde çalışan bir sağlık takip ve risk analizi prototipidir. Projenin amacı, bir kişinin kendi sağlık geçmişini, aile sağlık öyküsünü ve yaşam tarzı bilgilerini bir araya getiren bir karar destek akışının **teknik olarak mümkün olduğunu göstermektir**:

- **Birey** kendi geçmişini, risk göstergelerini ve onay tercihlerini sade bir dille izler.
- **Hekim**, hastanın geçmişini ve (onay varsa) ailesindeki benzer hastalıkların seyrini tek ekranda inceler; sistem yalnızca hekimin klinik değerlendirmesine **yardımcı bilgi** sunar.
- Risk göstergeleri dört alt skordan (G: ailesel yatkınlık, P: kişisel geçmiş ve yaşam tarzı, C: çapraz etkiler, M: mevsimsel/bulaşıcı) ve XGBoost ile LogisticRegression modellerinden türetilir; hasta özelindeki açıklama SHAP ile verilir.

## 2. Simüle edilen bileşenler ve ne anlama geldikleri
| Bileşen | Bu projede ne **yapar** | Ne **değildir** |
|---|---|---|
| **Simüle e-Devlet** | Kimlik doğrulama ve yetkilendirme akışının (OAuth 2.0 benzeri yetki kodu → erişim belirteci) prototipidir. Sentetik T.C. numarasıyla oturum açılır; belirteçler bellekte tutulur. | Gerçek e-Devlet Kapısı, gerçek kimlik doğrulaması veya devlet altyapısıyla herhangi bir bağlantı değildir. |
| **Simüle e-Nabız** | Sentetik sağlık verilerini FHIR R4 yaklaşımıyla (Patient, Condition, MedicationStatement, AllergyIntolerance, Observation vb.) sunan bir servistir. Hekim erişimi kaydedilir, hasta erişimi engelleyebilir. | Gerçek e-Nabız API'sine bağlantı değildir; FHIR sunumu "R4 benzeri"dir, resmî profil (ör. TR Core) uyumu doğrulanmamıştır. |
| **Sağlık İzi** | Bu veriler üzerinde risk analizi, sağlık geçmişi zaman çizelgesi, aile onayı ve hekim karar destek işlevlerini gösteren akademik simülasyondur. | Tıbbi cihaz, tanı aracı veya klinik karar verici değildir. |

## 3. Kapsam dışı olanlar (sınırlılık olarak)
Aşağıdakiler projenin **bilinçli kapsam sınırlarıdır**; eksiklik değil, bir bitirme projesi prototipinin tanımı gereğidir. Üretime taşınmak istenirse ayrı çalışma gerektirir:

1. Gerçek hasta verisi kullanımı.
2. Gerçek hastane/HBYS bağlantısı.
3. Gerçek e-Devlet ve e-Nabız API bağlantısı.
4. Klinik doğrulama (hekim incelemesi, prospektif veya retrospektif gerçek veri çalışması).
5. Üretim düzeyi güvenlik (TLS, merkezi oturum yönetimi, MFA, değiştirilemez denetim günlüğü).
6. Mevzuat süreçleri (KVKK uyum çalışması, tıbbi cihaz yazılımı değerlendirmesi). Bu konularda **hukuki kesinlik iddia edilmez**; yalnızca değerlendirilmesi gereken konular olarak listelenir (bkz. `kvkk-sinirlari.md`).

## 4. Ana tasarım ilkeleri (kodda ve testlerde karşılığı olanlar)
- Akraba verisi yalnızca **çift taraflı geçerli aile onayıyla** kullanılır; onay yoksa ailesel katkı `G = 0`. Onay veritabanından okunur, URL parametresinden değil. Aile ağacı bilgisi, akrabanın sağlık verisine erişim yetkisi vermez.
- Hekim tarafından kaydedilen tanı ile sistemin ürettiği risk göstergesi ayrı gösterilir.
- Hekimin hasta verisine her erişimi `hekim_islem_kaydi` tablosuna yazılır; hasta bunu görebilir.
- Birey ve hekim ekranları aynı backend analizini (`ml/tahmin.py`) kullanır.
- Zayıf ayırt ediciliği olan modeller kanıta dayalı biçimde işaretlenir ve olasılıklar kalibre edilmiş yüzde risk olarak sunulmaz (bkz. `model-gelistirme-ve-degerlendirme.md`).

## 5. Belge haritası
| Konu | Belge |
|---|---|
| Sistem mimarisi ve prototip ↔ üretim farkları | [mimari-ve-uretim-farki.md](mimari-ve-uretim-farki.md) |
| Veri kaynakları ve sentetik veri üretimi | [../veri-kaynaklari.md](../veri-kaynaklari.md), [veri-sozlugu-ve-er.md](veri-sozlugu-ve-er.md) |
| Model geliştirme ve değerlendirme yöntemi | [model-gelistirme-ve-degerlendirme.md](model-gelistirme-ve-degerlendirme.md) |
| TRIPOD+AI eşleştirme tablosu | [tripod-ai-kontrol-listesi.md](tripod-ai-kontrol-listesi.md) |
| Etik, güvenlik ve sınırlılıklar | [etik-guvenlik-ve-sinirliliklar.md](etik-guvenlik-ve-sinirliliklar.md) |
| Bilinen eksikler ve gelecek çalışmalar | [bilinen-eksikler-ve-gelecek-calismalar.md](bilinen-eksikler-ve-gelecek-calismalar.md) |
