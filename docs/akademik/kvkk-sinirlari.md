# KVKK: teknik ve hukuki sınırlılıklar

> Bu belge hukuki görüş değildir. Proje **yalnızca sentetik veri** işler; gerçek kişisel veri işlenmediği sürece KVKK yükümlülükleri doğmaz. Aşağıdakiler, sistem **gerçek veriyle** kullanılsaydı geçerli olacak sınırlılıklardır.

## Hukuki çerçeve
- Sağlık ve genetik veriler **özel nitelikli kişisel veridir** (6698 s. KVKK md. 6). İşleme, açık rıza veya md. 6/3'teki istisnalardan birine dayanmalıdır; sağlık hizmeti sunumu istisnası yalnızca sır saklama yükümlülüğü altındaki kişi/kurumlar için geçerlidir (`docs/veri-kaynaklari.md`'deki gerekçe tartışmaya açık, doğrulanmamıştır).
- Aile sağlık öyküsü **üçüncü kişilerin** (akrabaların) verisidir: onay modeli (çift taraflı) teknik bir önlemdir, akrabanın KVKK anlamında açık rızasının yerine geçtiği **kanıtlanmamıştır**.
- Veri sorumlusu/işleyen rolleri, VERBİS kaydı, aydınlatma metni, saklama-imha politikası, veri aktarımı (yurt dışı bulut) ve ilgili kişi başvuru süreçleri tanımlanmamıştır.
- Karar destek yazılımı, teşhis/tedavi amacıyla pazarlanırsa **tıbbi cihaz yazılımı** sayılabilir (Tıbbi Cihaz Yönetmeliği); klinik değerlendirme ve CE/TİTCK süreçleri gerekir. "Tanı koymaz" konumlandırması bu yüzden korunmalıdır.
- Otomatik karar/profilleme: modelin çıktıları hekim değerlendirmesine yardımcıdır; tek başına hukuki sonuç doğuran karar olarak kullanılmamalıdır.

## Teknik sınırlılıklar
| KVKK gereği | Prototipteki durum |
|---|---|
| Veri güvenliği (md. 12): aktarımda şifreleme | Yok (HTTP) |
| Veri güvenliği: depolamada şifreleme, anahtar yönetimi | Yok (düz metin sütunlar) |
| Erişim kayıtları | Var (hekim işlemleri, engellenen deneme, onay değişiklikleri); değiştirilemezlik garantisi yok |
| İlgili kişi hakları (md. 11): erişim, silme, düzeltme, taşınabilirlik | Birey kendi verisini görür ve onayı değiştirir; **sunucu tarafı silme/düzeltme/taşıma yok** |
| Rıza/onay yönetimi | Aile onayı ve tedavi paylaşımı ayrı; `onay_gecmisi` metin sürümü (`v1-prototip`), aktör, kaynak ve kapsam taşır, ilk durum sanal/`legacy-sentetik` olarak temsil edilir. **Gerçek aydınlatma/onay metni yoktur**: `v1-prototip` yalnızca bir prototip etiketidir, KVKK'ya uygun metin değildir; eski onaylarda sürüm/aktör `legacy-unknown`, zaman boştur |
| Veri minimizasyonu | API'de akraba kimliği/adı yok; hekim, sentetik tedavi ilişkisi olan hastanın tüm kaydını görür (P5-01; ilişki gerçek yetki değildir). Sentetik acil erişim beyanı (Yönetmelik md. 6/2 ç/d) ilişki ve engel olmadan da 12 saate kadar erişim verir; hastaya görünür, denetimde `neden = acil_erisim` (21.12) |
| Saklama/imha | Politika yok |
| Kimlik özetleme | `kisi.tc` düz metin (sentetik) |
| Veri ihlali bildirimi | Süreç yok |

Sentetik veri uyarısı arayüzde korunmalı; demo ortamına gerçek T.C. numarası girilmemelidir (arayüz uyarısı mevcuttur).
