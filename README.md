# Sağlık İzi (Health Track)

Yapay zekâ destekli bütüncül sağlık takip ve risk analiz platformu (İstanbul Nişantaşı Üniversitesi, Bilgisayar Mühendisliği bitirme projesi).
**Tüm veriler sentetiktir.** Karar destek prototipidir: kesin tanı veya tedavi önerisi vermez, sentetik veride ölçülen model başarımı klinik doğrulama değildir.

| Klasör | İçerik |
|---|---|
| `backend/` | FastAPI + PostgreSQL + SQLAlchemy: simüle e-Nabız (FHIR R4), simüle e-Devlet OAuth, sağlık geçmişi, tedavi analizi, aile analizi, denetim kayıtları |
| `ml/` | XGBoost + SHAP risk motoru (G, P, C, M alt skorları), eğitim, karar destek kuralları. Eğitilmiş modeller `ml/modeller/` (depoda tutulur) |
| `frontend/` | Birey paneli ve hekim paneli (HTML/CSS/JS). `js/api-service.js` içindeki `USE_MOCK_DATA` ile simülasyon ↔ canlı API |
| `docs/` | Model sonuçları, veri kaynakları, sağlık geçmişi modeli, astım incelemesi, model dağıtımı |

## Hızlı kurulum (geliştirme)
Gereksinimler: Python 3.12+ ve PostgreSQL 16+ (bkz. `backend/README.md`; Türkçe Windows'ta kurulumda yerel ayarı `C` seçin).

```
python -m venv .venv && .venv\Scripts\activate        # Linux/macOS: source .venv/bin/activate
pip install -r backend/requirements.txt
createdb saglik_izi_dev                                # ya da: CREATE DATABASE saglik_izi_dev ENCODING 'UTF8';
copy backend\.env.example backend\.env                 # DATABASE_URL'yi saglik_izi_dev gösterecek şekilde düzenleyin
cd backend
python -m veri.fabrika                                 # ~10 sn: sentetik kişiler (YALNIZCA _dev veritabanında; tabloları SİLER)
python -m veri.gecmis_uret                             # sağlık geçmişi tabloları (yalnızca eksik/yeni tabloları yazar)
backend\test_calistir.ps1                               # testler (yalnızca saglik_izi_test_dev; bkz. 'Testleri güvenle çalıştırma')
python -m uvicorn app.main:app --port 8000             # API: http://localhost:8000/docs
cd ../frontend && python -m http.server 8765           # arayüz: http://localhost:8765  (USE_MOCK_DATA=false)
```
Modeller depoda hazır gelir; yeniden eğitmek için (proje kökünde, `_dev` veritabanında): `python -m ml.egitim`.
Model eksikse sunucu açılışta uyarı yazar, `GET /` eksikleri gösterir, `/api/analiz` açık bir 503 mesajı döner (bkz. `docs/model-dagitimi.md`).

## Mevcut bir veritabanını güncellemek (yıkıcı değil)
Sağlık geçmişi özellikleri YENİ tablolar kullanır (`tani_kaydi`, `ilac_donemi`, `basvuru`, `ameliyat`, `goruntuleme_raporu`, `tahlil_gecmisi`, `aile_tedavi_onayi`, `alerji_kaydi`, `hekim_islem_kaydi`, `onay_gecmisi`). Sunucu açılışında eksik tablolar otomatik oluşturulur; eski bir `tani_kaydi` tablosuna eksik sütunlar `ALTER TABLE ... ADD COLUMN IF NOT EXISTS` ile eklenir. Mevcut tablolar ve kayıtlar değiştirilmez.
Geçmiş verisini üretmek için `python -m veri.gecmis_uret` (yalnızca `_dev`; ana veritabanında önce yedek alıp `SAGLIK_IZI_GECMIS_ONAYI=evet`).
`alerji_kaydi` (EK tablo): `alerji` tablosunda doğrulama bilgisi yoktur; bu tablo bir alerjinin doğrulama durumunu ve sentetik kanıtını tutar (`alerji_id` PK/FK, `kisi_id`, `dogrulama`, `kanit`, `kaynak`). Satır yoksa FHIR `AllergyIntolerance.verificationStatus` = `unconfirmed`; `confirmed` yalnızca `dogrulama='confirmed'` ve dolu `kanit` olan kayıtlarda üretilir (kanıt sentetiktir, gerçek klinik doğrulama değildir). Tablo boş başlar; mevcut alerji kayıtları değişmez; hiçbir API ucu bu tabloya yazmaz. Şema hazırlığı (`tablolari_olustur`) tek işlemde ve kısa `lock_timeout` (5 sn) ile çalışır; `ALTER TABLE` yalnızca sütun eksikse çalışır; başka bir oturum tabloyu kilitli tutarsa sessizce beklemez, açık bir hata verir.

## Önemli kurallar
- Akraba verisi yalnızca geçerli aile onayıyla kullanılır; onay yoksa ailesel katkı `G = 0`. Onay veritabanından okunur, URL'den değil.
- Hekimin hasta verisine her erişimi (kart, geçmiş, aile geçmişi, karar destek, analiz) backend'de kaydedilir; hasta `/api/denetim/{id}` ile görür.
- Paket 5: reddedilen denemeler (kimliksiz, hekim olmayan, başka birey, hasta engeli, bulunamayan hasta/T.C.) de `sonuc`/`neden` ile kaydedilir; T.C., arama girdisi ve sağlık içeriği kayda girmez. Onay değişikliği ile `onay_gecmisi` satırı tek transaction'dadır; eski onaylar için tarih/aktör/metin sürümü UYDURULMAZ (`legacy-unknown`). Şema ek sütunları ilk sunucu açılışında `lock_timeout` ile yalnızca eksikse eklenir.
- P5-01: hekim, yalnızca hastayla **aktif tedavi ilişkisi** (`tedavi_iliskisi`) varsa hasta verisine erişir. İlişkiler **sentetiktir** (`sentetik-demo`; deterministik ve idempotent tohumlama: `backend/veri/iliski_uret.py`) ve gerçek klinik yetki DEĞİLDİR. T.C. ile hasta arama artık `POST /api/hekim/hasta-ara` gövdesindedir (eski GET kaldırıldı). DR-1001 tüm 23 demo kişiye ve kohortun %22,9'una (2.442 kişi) sentetik ilişkiyle bağlıdır: %20'si (2.137 kişi) birincil dağılımdan, kalan ~%2,9'u (~305 kişi) DR-1005'in ikinci hekim ilişkilerinin sarmal kuralla DR-1001'e düşmesinden gelir. Bu bilinçli bir tasarım kararıdır, sarmal değiştirilmedi. Bu erişim GERÇEK klinik yetki değil, tamamen sentetik ilişkidir. Toplam tohum: 12.231 ilişki; DR-1001 2.465 (23 demo + 2.442 kohort), DR-1002 2.442, DR-1003 2.441, DR-1004 2.441, DR-1005 2.442; hasta 10.705, ilişkisiz 0, iki hekimli 1.526 (%14,3). Bu sayılar `saglik_izi_test_dev` (test veritabanı) ölçümüdür; geliştirme veritabanına bağlanılmamıştır, sayılar sunucu yeniden başlayınca aynı kuralla oluşur.
- P5-02 acil erişim (break-glass, 21.12): hekim `POST /api/hekim/acil-erisim` ile tedavi ilişkisi olmayan ya da kendisini engellemiş bir hastanın kaydını en çok 12 saat açabilir. Dayanak: Kişisel Sağlık Verileri Hakkında Yönetmelik md. 6/2 (ç) yatış, (d) acil servis ve md. 6/3 (bu iki halde hastanın engeli uygulanmaz). Gerekçe yalnızca kod olarak alınır (`acil_servis` / `yatis`, serbest metin yok); beyan süresindeki her erişim denetime `neden = acil_erisim` ile yazılır ve hasta bunu kendi denetim özetinde görür. **Sentetik modeldir:** gerçek hekim kimlik doğrulaması, acil başvurunun ya da yatışın hastane kaydıyla (HBYS) teyidi, kurumsal sonradan inceleme ve taburcuyla otomatik bitiş yoktur; 12 saat doğrulanmamış bir varsayımdır. Hekim ekranında (`hekim.html`) hasta engeliyle karşılaşınca gerekçe formu çıkar; açık erişim şeritte görünür ve oradan kapatılır.
- Test durumu (21.12, acil erişim dahil): backend 325/325 (0 başarısız, 0 atlanan; `saglik_izi_test_dev`, `backend\test_calistir.ps1`), frontend mock testi 9/9, `hasta_ara_testi.js` 4/4, `ilac_uyari_testi.js` 4/4, `tedavi_denetim_testi.js` 5/5.
- API ayrıntıları: `frontend/API-SOZLESMESI.md`. Veri modeli: `docs/saglik-gecmisi-modeli.md`. Model sonuçları: `docs/model-sonuclari.md`.


## Testleri güvenle çalıştırma
Testler denetim tablolarına satır ekler. Ana geliştirme veritabanını (`saglik_izi_dev`) kirletmemek için ayrı bir kopyada (`saglik_izi_test_dev`) çalıştırın:
`backend\test_calistir.ps1` (yalnızca `SAGLIK_IZI_TEST_DATABASE_URL` ayarlanır; `_test_dev` ile bitmeyen veya geliştirme DB'sini gösteren URL'de testler başlamadan durur; `.env`'e dokunulmaz; ayrıntı `backend/README.md`). Test veritabanı `pg_dump` yedeğinden `pg_restore` ile oluşturulur. Ek değerlendirme: `python -m ml.degerlendirme_ek`. Akademik belgeler (kapsam, model değerlendirmesi, TRIPOD+AI, etik ve sınırlılıklar): `docs/akademik/README.md`.
