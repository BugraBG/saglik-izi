# ER diyagramı ve veri sözlüğü

Kaynak: `backend/app/modeller.py` ve `backend/app/gecmis_modeller.py` (SQLAlchemy meta verisinden çıkarıldı). Tüm kayıtlar sentetiktir.
Aile ağacı (`kisi.anne_id/baba_id`) ile aile **sağlık verisi erişimi** ayrıdır: akrabalık, akrabanın sağlık kaydına erişim yetkisi vermez; erişim `kisi.aile_katilimi` (çift taraflı onay) ve oturum yetkisiyle belirlenir.

## ER diyagramı
```mermaid
erDiagram
    kisi ||--o{ kisi : "anne_id / baba_id"
    kisi ||--o{ tani : "kisi_id"
    tani ||--o| tani_kaydi : "tani_id"
    kisi ||--o{ ilac : "kisi_id"
    kisi ||--o{ ilac_donemi : "kisi_id"
    kisi ||--o{ tahlil : "kisi_id"
    kisi ||--o{ tahlil_gecmisi : "kisi_id"
    kisi ||--o{ alerji : "kisi_id"
    kisi ||--o{ basvuru : "kisi_id"
    kisi ||--o{ ameliyat : "kisi_id"
    kisi ||--o{ goruntuleme_raporu : "kisi_id"
    kisi ||--o{ gizli_hastalik : "kisi_id (yalnızca eğitim etiketi)"
    kisi ||--o| aile_tedavi_onayi : "kisi_id"
    kisi ||--o{ onay_gecmisi : "kisi_id"
    kisi ||--o{ erisim_engeli : "hasta_id"
    kisi ||--o{ erisim_kaydi : "hasta_id"
    kisi ||--o{ hekim_islem_kaydi : "hasta_id"
    kisi ||--o{ acil_erisim : "hasta_id"
    kisi { string id PK
           string tc
           string cinsiyet
           date dogum_tarihi
           string anne_id FK
           string baba_id FK
           int aile_no
           bool aile_katilimi }
    tani { int id PK
           string icd_kodu
           string klinik_durum
           string dogrulama }
    tani_kaydi { int tani_id PK
           date ilk_kayit_tarihi
           string kesinlik
           string kayit_turu
           string kaydeden }
    ilac_donemi { int id PK
           string ilac_ad
           date baslangic
           date bitis }
    hekim_islem_kaydi { int id PK
           string sicil
           string islem
           datetime zaman }
```
Not: `ilac_donemi.endikasyon_icd`, `basvuru.tani_icd`, `ameliyat.tani_icd` ve `ilac_donemi.ilac_ad ↔ ilac.ad` ilişkileri **yabancı anahtar değil, metin eşleşmesidir** (veritabanı düzeyinde bütünlük kısıtı yok; tutarlılık testlerle korunur).

## Veri sözlüğü
Tür gösterimi: PK birincil anahtar, FK yabancı anahtar, ? boş olabilir.

### Çekirdek tablolar (`modeller.py`)
| Tablo.sütun | Tür | Anlam |
|---|---|---|
| kisi.id | VARCHAR(12) PK | Sentetik kimlik (SNT-0045) |
| kisi.tc | VARCHAR(11) | Sentetik T.C. no (0 ile başlar; gerçek numara değildir). Düz metin saklanır |
| kisi.ad, soyad | VARCHAR(60) | Sentetik ad |
| kisi.cinsiyet | VARCHAR(6) | male / female (FHIR) |
| kisi.dogum_tarihi | DATE | |
| kisi.anne_id, baba_id | FK kisi.id ? | Soy ağacı bağlantısı (sağlık verisi erişimi vermez) |
| kisi.aile_no | INTEGER | Aile kümesi; çapraz doğrulamada grup anahtarı |
| kisi.aile_katilimi | BOOLEAN | Aile analizi onayı; yoksa ailesel katkı G = 0 |
| kisi.bki, sigara | FLOAT?, BOOLEAN? | Risk etkenleri (bilinmiyorsa NULL ≠ 0) |
| kisi.demo, vefat | BOOLEAN | Sabit demo kişi; vefat (soy ağacında kalır, eğitim satırı olmaz) |
| tani.icd_kodu, ad | VARCHAR | ICD-10 kodu ve adı |
| tani.klinik_durum | VARCHAR(20) | FHIR clinicalStatus: active / resolved |
| tani.dogrulama | VARCHAR(20) | FHIR verificationStatus kaynağı (confirmed / provisional / unconfirmed…) |
| ilac.ad, doz, durum | VARCHAR | İlaç listesi satırı (FHIR MedicationStatement.status) |
| tahlil.test, deger, tarih | VARCHAR(10), FLOAT, DATE | Ölçüm (kısa kod → LOINC `app/testler.py`) |
| alerji.ad | VARCHAR(120) | Alerji |
| gizli_hastalik.kisi_id, hastalik | PK(kisi_id, hastalik) | **Yalnızca eğitim etiketi**: teşhis edilmemiş sentetik hastalık. Hiçbir API döndürmez |
| erisim_engeli(hasta_id, sicil) | PK | Hastanın engellediği hekim |
| erisim_kaydi | | Hastanın "kim baktı" listesi (Patient okuması) |

### Geçmiş ve denetim tabloları (`gecmis_modeller.py`)
| Tablo.sütun | Anlam |
|---|---|
| tani_kaydi.tani_id (PK, FK tani.id) | Tanıyla 1–1 |
| tani_kaydi.ilk_kayit_tarihi | Tanının **ilk kayıt** tarihi (hastalık başlangıç tarihi DEĞİLDİR) |
| tani_kaydi.kayit_turu | hekim_tanisi / hastane_tanisi / aile_hekimi_tanisi (sentetik) |
| tani_kaydi.kesinlik | kesin / on_tani (ön tanı). Ayırıcı tanı için alan yoktur |
| tani_kaydi.durum, seyir, seyir_kaynagi | aktif/çözüldü; kronik/akut/belirsiz ve gerekçesi (ICD harfinden çıkarılmaz) |
| tani_kaydi.kaynak, kaydeden, kayit_kurumu | Sentetik kaynak etiketi; kaydı giren birim ve kurum (gerçek hekim değil) |
| ilac_donemi.ilac_ad, doz, baslangic, bitis, endikasyon_icd, bitis_nedeni | İlaç kullanım dönemleri; bitis NULL = sürüyor |
| tahlil_gecmisi | Tedavi öncesi/sonrası karşılaştırma için tarihli ölçümler |
| basvuru, ameliyat, goruntuleme_raporu | Başvuru/muayene, ameliyat, görüntüleme raporu özetleri |
| aile_tedavi_onayi.onay | Tedavi/ilaç geçmişinin yakınların hekimine gösterilmesine **ayrı** izin |
| onay_gecmisi | Onay değişiklikleri (yalnızca ekleme; ilk durum satırı yoktur) |
| hekim_islem_kaydi.islem | Erişilen veri kategorisi: gecmis, aile_gecmisi, karar_destek, analiz, fhir_hasta, fhir_condition, fhir_ilac, fhir_alerji, fhir_gozlem, fhir_risk, soyagaci, acil_erisim_baslat, acil_erisim_bitir; engellenenler `engellendi_` önekiyle. İçerik, sorgu parametresi kaydedilmez |
| acil_erisim | Acil erişim (break-glass) beyanı: hekim_sicil, doktor, hasta_id FK, gerekce (`acil_servis` / `yatis`), baslangic, bitis (en çok 12 saat sonrası), sonlandirma? (hekim erken kapattıysa). Satır silinmez, serbest metin tutulmaz; beyan süresindeki erişimler `hekim_islem_kaydi.neden = acil_erisim` ile yazılır |
