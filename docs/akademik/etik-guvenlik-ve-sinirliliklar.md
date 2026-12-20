# Etik, güvenlik ve sınırlılıklar

> Bu belge hukuki görüş değildir. KVKK ve tıbbi cihaz yazılımı konularında hukuki kesinlik iddia edilmez; yalnızca **değerlendirilmesi gereken konular** olarak listelenir.

Ayrıntılı belgeler: [kvkk-sinirlari.md](kvkk-sinirlari.md), [guvenlik-tehdit-modeli.md](guvenlik-tehdit-modeli.md), [mimari-ve-uretim-farki.md](mimari-ve-uretim-farki.md), [../oturum-guvenligi.md](../oturum-guvenligi.md), [model-sinirliliklari.md](model-sinirliliklari.md).

## 1. Sentetik veri kullanımı
- Projedeki tüm kişiler, aileler, tanılar, ilaçlar, tahliller ve ölümler `backend/veri/fabrika.py` ile üretilmiş **sentetik** kayıtlardır; gerçek kişiye ait sağlık verisi kullanılmamıştır.
- Oranlar resmî toplu istatistiklerden alınmıştır; hangi oranın birincil, ikincil, türetilmiş veya varsayım olduğu `docs/veri-kaynaklari.md`'de satır satır belirtilir.
- Sentetik veride ölçülen başarım, gerçek hastalarda başarım **değildir** (etiketler üretici kurallarıyla oluşur; bkz. `model-gelistirme-ve-degerlendirme.md` §6).
- Arayüzde sentetik veri uyarısı korunur; demo ortamına gerçek T.C. kimlik numarası girilmemelidir.

## 2. Klinik doğrulamanın bulunmaması
- Hiçbir model, kural, eşik veya çıktı gerçek hastalarda ya da hekimlerce klinik olarak doğrulanmamıştır.
- G, P, C kuralları, ağırlıklar ve eşikler "doğrulanmamış prototip varsayımı"dır (`ml/yapilandirma.py`); etiket kuralları hekim/eczacı incelemesinden geçmemiştir.
- Dış ve zamansal doğrulama yoktur; tek sentetik kohort kullanılmıştır.

## 3. Hekim karar desteği: tanı veya tedavi önerisi değildir
- Sistem kesin teşhis koymaz, ilaç veya tedavi seçmez. Riskler "gösterge"dir; olasılıklar kalibre edilmemiştir.
- Hekim tarafından kaydedilen tanı ile sistemin ürettiği risk/öneri ayrı gösterilir; doğrulanmamış tanı kesinleşmiş gibi gösterilmez.
- Ailevi tedavi karşılaştırması **gözlemseldir**: bir tedavi döneminde ölçümlerin olumlu değişmesi, değişimin ilaçtan kaynaklandığını kanıtlamaz; veri yetersizse "Değerlendirme yapılamadı" denir ve sonuç tahmin edilmez. Bu analiz öneri üretmez.
- İlaç etkileşimi ve alerji kontrolleri kural tabanlıdır; bu kuralların klinik doğrulaması yapılmamıştır.

## 4. Model açıklamalarının nedensellik göstermemesi
SHAP katkıları, modelin sentetik veriden öğrendiği örüntüyü açıklar; nedensel etki, klinik kural veya müdahale önerisi değildir. İlişkili girdiler arasında katkı bölüşülür; beklenmedik yönler sentetik veri örüntüsünden kaynaklanabilir. Arayüzdeki SHAP bölümü varsayılan olarak kapalıdır ve bu uyarıyı görünür biçimde içerir.

## 5. Simüle kimlik doğrulama ve yetkilendirme
- Simüle e-Devlet: sentetik T.C. numarasını bilen herkes ilgili kişi olarak oturum açar; gerçek kimlik doğrulaması yoktur. Belirteçler bellektedir ve sunucu yeniden başlayınca düşer.
- Hekim girişi demo hesaptır; parola ortam değişkeninden okunan PBKDF2 özetiyle doğrulanır, başarısız giriş sınırı (HTTP 429) vardır, MFA yoktur (`docs/oturum-guvenligi.md`).
- Yetki kontrolleri uç noktalarda tek tek çağrılır; merkezi bir politika motoru yoktur (unutma riski).

## 6. Demo ortamındaki güvenlik sınırlılıkları
- Aktarımda TLS yoktur (HTTP), alan/disk şifrelemesi yoktur; `kisi.tc` sentetik olsa da düz metin saklanır.
- Denetim tabloları uygulama düzeyinde yalnızca eklemelidir; veritabanı düzeyinde değiştirilemezlik garantisi yoktur. Paket 5: reddedilen erişimler (kimliksiz, hekim olmayan, başka birey, hasta engeli) `sonuc`/`neden` ile kaydedilir; onay değişikliği ve geçmiş satırı tek transaction'dadır. Paket 5 öncesi onay satırlarında metin sürümü, aktör ve gerçek tarih bilinmez; bu alanlar `legacy-unknown`/boş bırakılır ve geriye dönük UYDURULMAZ. `metin_surumu='v1-prototip'` gerçek bir aydınlatma/KVKK metnini temsil etmez. T.C. ile hasta arama P5-01'de `POST /api/hekim/hasta-ara` gövdesine taşındı (eski GET kaldırıldı, yanıtlar `no-store`); T.C. günlüklere ve denetim satırlarına yazılmaz.
- P5-01: hekim yalnızca hastayla aktif **tedavi ilişkisi** (`tedavi_iliskisi`) varsa veri görür; hasta engeli ilişkiye üstündür. İlişkiler tamamen **sentetiktir** (`sentetik-demo`), gerçek klinik yetki değildir. DR-1001 tüm 23 demo kişiye ve kohortun %22,9'una (2.442 kişi) sentetik ilişkiyle bağlıdır: %20'si (2.137 kişi) birincil dağılımdan, kalan ~%2,9'u (~305 kişi) DR-1005'in ikinci hekim ilişkilerinin sarmal kuralla DR-1001'e düşmesinden gelir. Bu bilinçli bir tasarım kararıdır, sarmal değiştirilmedi. Bu erişim GERÇEK klinik yetki değil, tamamen sentetik ilişkidir. Toplam tohum: 12.231 ilişki; DR-1001 2.465 (23 demo + 2.442 kohort), DR-1002 2.442, DR-1003 2.441, DR-1004 2.441, DR-1005 2.442; hasta 10.705, ilişkisiz 0, iki hekimli 1.526 (%14,3). Bu sayılar `saglik_izi_test_dev` (test veritabanı) ölçümüdür; geliştirme veritabanına bağlanılmamıştır, sayılar sunucu yeniden başlayınca aynı kuralla oluşur.
- P5-02 break-glass (acil erişim): **21.12'de sentetik model olarak uygulandı** (`app/acil.py`, `/api/hekim/acil-erisim`). Dayanak: Kişisel Sağlık Verileri Hakkında Yönetmelik md. 6/2 (ç) yatış yapılan tesisteki hekimler taburcu olana kadar, (d) acil serviste o tesisin hekimleri ilgili hizmetle sınırlı olarak erişir; md. 6/3'e göre bu iki halde hastanın güvenlik ayarı uygulanmaz. Uygulananlar: gerekçe yalnızca kod olarak alınır (`acil_servis` / `yatis`; serbest metin, dolayısıyla denetime sağlık bilgisi girmez); beyan en çok 12 saat sürer, hekim erken kapatabilir, süre uzatılamaz; beyan süresindeki her erişim denetime `neden = acil_erisim` ile yazılır; hasta beyanı ve bu erişimleri kendi denetim özetinde görür; hekim başına saatte 10 deneme sınırı vardır; reddedilen denemeler hasta kimliği olmadan kaydedilir; 422 yanıtı T.C.'yi geri yazmaz. Uygulanmayanlar (önceki gerekçe bu kısım için geçerlidir): gerçek hekim kimlik doğrulaması, acil başvurunun ya da yatışın hastane kaydıyla (HBYS) teyidi, kurumsal sonradan inceleme ve taburcuyla otomatik bitiş yoktur; 12 saat doğrulanmamış bir varsayımdır. Sentetik veride acil erişim gerçek bir klinik ihtiyacı temsil etmez; API yanıtı bunu `uyari` alanında söyler.
- Sayaç ve kilitler bellekte, tek süreçlidir; genel API oran sınırı yoktur; `/docs` açıktır.
- Sunucu tarafında veri silme/düzeltme/taşıma uç noktası yoktur (arayüzdeki ilgili düğme sunucuda karşılığı olmayan bir simülasyondur).
- Bağımlılık taraması ve model dosyası bütünlük imzası yoktur.
- Testler yalnızca açıkça tanımlanmış `_test_dev` veritabanında çalışır; geliştirme veritabanına bağlanma teknik olarak engellenmiştir (Paket 2).

## 7. Aile verisi ve onay mekanizmasının sınırları
- Akraba verisi yalnızca **hem hastanın hem akrabanın** geçerli aile katılım onayıyla kullanılır; onay yoksa `G = 0`. Onay veritabanından okunur, URL parametresinden değil; soy ağacı ile sağlık verisine erişim ayrıdır; yanıtlarda akraba kimliği/adı yer almaz.
- Bu **teknik** bir önlemdir; akrabanın KVKK anlamında açık rızasının yerine geçtiği kanıtlanmamıştır.
- Onay değişiklikleri `onay_gecmisi` tablosuna yazılır; kayıt `metin_surumu`, `aktor`, `kaynak`, `kapsam` taşır ve ilk onay durumu sanal ilk durum / tek seferlik `legacy-sentetik` satırıyla temsil edilir (§6). Ancak `metin_surumu='v1-prototip'` yalnızca prototip etiketidir: **gerçek bir hukuki/KVKK onay veya aydınlatma metni yoktur**; eski onaylarda sürüm ve aktör bilinmez (`legacy-unknown`), tarih uydurulmaz.
- Küçük gruplar genelleştirilerek gösterilir, ancak çok küçük ailelerde kişi yeniden tanımlanabilirliği resmî bir yöntemle (ör. k-anonimlik) analiz edilmemiştir.
- Bu veriler sentetik olduğundan gerçek aile ilişkileri/ortaklıkları temsil etmez.

## 8. Değerlendirilmesi gereken hukuki konular (kesinlik iddiası yoktur)
- Sağlık ve genetik veriler özel nitelikli kişisel veridir; gerçek veriyle kullanım halinde işleme şartı, açık rıza, aydınlatma, VERBİS, saklama/imha, aktarım ve ilgili kişi hakları konularının uzman hukuki değerlendirmesi gerekir.
- Yazılım teşhis/tedavi amaçlı sunulursa tıbbi cihaz yazılımı sayılıp sayılmayacağı ve gerekli klinik değerlendirme süreçleri ayrıca değerlendirilmelidir. "Tanı koymaz" konumlandırması bu yüzden korunmalıdır.
- Aile sağlık öyküsünün üçüncü kişilere ait veri olması nedeniyle onay modelinin hukuki yeterliliği ayrıca incelenmelidir.
