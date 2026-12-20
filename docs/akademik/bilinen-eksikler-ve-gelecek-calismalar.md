# Bilinen eksikler ve gelecek çalışmalar

Bu liste, mevcut belgelerdeki ve denetim bulgularındaki açık maddeleri bir araya getirir. Kapsam dışı olanlar ([proje-amaci-ve-kapsami.md](proje-amaci-ve-kapsami.md) §3) eksiklik olarak değil, prototipin sınırı olarak ayrıca belirtilir.

## 1. Bu çalışmada bilinçli olarak yapılmayanlar (kapsam sınırı)
Gerçek hasta verisi, gerçek hastane/e-Devlet/e-Nabız bağlantısı, klinik doğrulama, TLS ve merkezi oturum yönetimi, KVKK uyum çalışması, tıbbi cihaz değerlendirmesi.

## 2. Model ve değerlendirme eksikleri
| Eksik | Not |
|---|---|
| Dış ve zamansal doğrulama yok | Tek sentetik kohort; farklı veri üretimine genelleme ölçülmedi |
| Alt grup (adalet) analizi yok | TRIPOD+AI madde 14, 23a |
| Recall/precision için güven aralığı, kalibrasyon grafikleri yok | Tablolar var, grafik yok |
| Eksiklik oranı raporlanmadı | Madde 11, 20b |
| Resmî örneklem büyüklüğü hesabı yok | Madde 10 |
| Hiperparametre araması yapılmadı | Sabit parametreler; astımda yalnızca tanı amaçlı derinlik denemesi |
| Astım ve hipotiroidide bilgi taşıyan olasılık çıktısı kanıtlanamadı | Üreticide sinyal zayıf; yapay ilişki eklenmedi |
| Kolorektal kanser için ML modeli yok | 9 pozitif örnek; yeni, kaynaklı ve belgelenmiş üretici kuralı ve yeniden değerlendirme gerekir |
| M (mevsimsel) bileşeni öğrenilmiyor | Kohortta sabit; zamanla değişen veya çok aylı sentetik veri gerekir |
| `g` (genetik geçiş oranı) değerleri belgesiz | Tüm hedeflerde 1,0 varsayımı |
| Eski `ayirt_edicilik` alanı keyfî AUC eşiği (0,65) kullanır | Kanıta dayalı bayrak (`degerlendirme_kanit`) ile birlikte durur; eşik emekli edilebilir |
| Etiket ve kural katsayıları için hekim/eczacı incelemesi yok | Ara Rapor'da vaat edilen adım |

## 3. Sistem ve veri eksikleri (denetim bulgularından)
- FHIR çıktısı (Paket 4) **yapıldı; kapsamı sınırlıdır**: geçmiş ilaç dönemleri MedicationStatement'a yansıtıldı; AllergyIntolerance `verificationStatus` varsayılan `unconfirmed`, `confirmed` yalnızca `alerji_kaydi`'nda `dogrulama='confirmed'` ve dolu (sentetik) kanıt varsa üretilir; Bundle girişlerinde `fullUrl`, `search.mode` ve `self` bağlantısı vardır; kimlik doğrulamasız `GET /mock/enabiz/fhir/metadata` yalnızca gerçekten sunulan etkileşimleri bildiren bir CapabilityStatement döner. **Yapılmayanlar:** `meta.profile` bilerek eklenmez (doğrulanmamış profil iddiası olmasın); resmî HL7 doğrulayıcı veya TR Core profiliyle doğrulama yapılmamıştır; CapabilityStatement gerçek e-Nabız'ın bildirimi değildir; `alerji_kaydi` tablosundaki doğrulama alanı sentetik kayıttır, gerçek klinik doğrulama değildir ve mevcut sentetik alerjilerin hiçbirinde `confirmed` yoktur. Arayüzde alerji doğrulama durumunun gösterilmemesi açık eksiktir. **21.12 ekleri:** AllergyIntolerance `clinicalStatus` (R4 ait-1), FHIR kaynağı döndüren her uçta `application/fhir+json`, FHIR isteyen istemciye hata gövdesi olarak OperationOutcome, `RiskAssessment` araması (`status` `preliminary`, olasılık yüzde olarak, zaman ufku yazılmaz çünkü modeller bir zaman ufku için eğitilmedi). Bunlar da resmî doğrulayıcıyla denenmedi.
- Hekim erişim kayıtları ve onay geçmişi (Paket 5) **kısmen yapıldı**: `onay_gecmisi` artık `metin_surumu`, `aktor`, `kaynak`, `kapsam`, `hedef` sütunlarını taşır; okuma sırasında sanal ilk durum üretilir, ilk değişiklikte tek seferlik `legacy-sentetik` satırı yazılır; eski onaylarda sürüm/aktör `legacy-unknown`, zaman boştur ve geriye dönük UYDURULMAZ. **Yapılmayanlar:** `metin_surumu='v1-prototip'` gerçek bir hukuki/KVKK aydınlatma veya onay metnini temsil etmez, yalnızca prototip etiketidir; gerçek onay metni yoktur.
- Tedavi ilişkisi (P5-01) sentetik ilişkiyle uygulandı; break-glass (P5-02) 21.12'de sentetik olarak eklendi: kodlu gerekçe, 12 saat üst sınır, denetimde `neden = acil_erisim`, hastaya görünür (`etik-guvenlik-ve-sinirliliklar.md` §6). Eksik kalan: acil başvurunun ya da yatışın HBYS kaydıyla teyidi, kurumsal sonradan inceleme, taburcuyla otomatik bitiş ve hekim ekranında düğme.
- P5-11: hekim giriş denemeleri yalnızca Python günlüğünde; veritabanı denetim kaydı yok.
- Kimlikle çağrılan uçlarda olmayan hasta (404) ile ilişkisiz hasta (403) ayırt edilebilir; T.C. aramasında fark yoktur.
- İlişkinin "bugün" değerlendirmesi sunucunun yerel tarihine dayanır (saat dilimi/UTC sorunu tam ele alınmadı).
- İlişki kapatma satır silmekle değil `durum`/`bitis` güncellemesiyle yapılmalıdır; silinen tohum satırı yeniden eklenir, elle pasif yapılan yeniden açılmaz.
- Sunucu tarafı veri silme/düzeltme/taşıma yok.
- `ilac_donemi ↔ ilac` eşleşmesi metne dayalıdır; veritabanı düzeyi FK/CHECK kısıtları yok.
- Kullanılabilirlik çalışması (SUS) ve uçtan uca (E2E) arayüz testi yok.
- Not: yönlü SHAP arayüzde gösterimi (Paket 1) ve test veritabanı izolasyonu (Paket 2) tamamlanmıştır; eski `teslim-raporu-2.md` içindeki ilgili "kalan eksik" satırları o tarihteki durumu yansıtır.

## 4. Raporlama eksikleri (TRIPOD+AI)
Başlık, özet, finansman, çıkar çatışması, protokol/kayıt beyanı, hasta-kamu katılımı, veri/kod erişim beyanı ve etik beyan maddeleri bitirme raporunda yazılmalıdır; ayrıntı [tripod-ai-kontrol-listesi.md](tripod-ai-kontrol-listesi.md).

## 5. Gelecek çalışma önerileri
1. Gerçek veriye geçiş yapılacaksa önce etik kurul/yasal süreç, ardından dış ve zamansal doğrulama, kalibrasyon, alt grup analizi, izleme ve değişiklik yönetimi.
2. Etiket kurallarının ve P/C katsayılarının hekim paneliyle doğrulanması; üretici ile model arasındaki döngüselliğin farklı ve bağımsız üretici varyantlarıyla sınanması.
3. Farklı sentetik veri üretimleriyle (farklı tohum ve parametreler) değerlendirmenin tekrarı.
4. Üretim güvenliği: TLS, merkezi oturum, MFA, değiştirilemez denetim günlüğü, KVKK haklarının sunucu tarafı akışları.
5. FHIR profil uyumu ve doğrulayıcı testleri; gerçek e-Nabız/e-Devlet entegrasyonu ancak resmî izin ve yasal çerçeveyle.
6. Kullanılabilirlik çalışması (hekim ve birey) ve açıklamaların (SHAP) anlaşılırlık değerlendirmesi.
