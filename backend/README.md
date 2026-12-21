# Sağlık İzi — Backend (FastAPI + PostgreSQL)

Simüle e-Nabız (FHIR R4) ve e-Devlet servisleri. **Tüm kişiler sentetiktir** (gerçek kişi verisi yok).

## Kurulum (bir kez)

1. **Python 3.12 ya da üstü** (3.13 ile test edildi) ve **PostgreSQL 16 ya da üstü** kurulu olmalı.
   - Türkçe Windows'ta PostgreSQL kurulumu `initdb: locale "Turkish_Türkiye.1254" contains non-ASCII characters`
     hatası verebilir → kurulumda yerel ayarı **C** seçin (komut satırından: `--locale C`). Türkçe karakterler yine sorunsuzdur (UTF-8).
2. Veritabanını oluşturun: `CREATE DATABASE saglik_izi ENCODING 'UTF8';`
   (Yerel geliştirmede `saglik_izi_dev` kullanılıyor; her komut `backend/.env` içindeki `DATABASE_URL` neyi gösteriyorsa onu esas alır, `.env` değiştirilmez.)
3. `backend/.env.example` dosyasını `backend/.env` olarak kopyalayıp kendi PostgreSQL şifrenizi yazın.
   `.env` GitHub'a gönderilmez.
4. Paketler: `pip install -r backend/requirements.txt`

## Veriyi üretmek

> **DİKKAT — tablolar SİLİNİR.** `veri/fabrika.py` `drop_all` ile tüm tabloları sıfırdan kurar. Yanlışlıkla ana/demo veritabanını
> silmemek için yalnızca adı `_dev` ile biten bir veritabanında çalışır (ör. `saglik_izi_dev`; `.env` içindeki `DATABASE_URL`).
> Ana veritabanını bilerek sıfırlamak için `SAGLIK_IZI_SIFIRLA_ONAYI=evet` ortam değişkeni gerekir.

```
cd backend
python -m veri.fabrika
```
~10 saniyede tabloları sıfırdan kurar: 23 demo kişi (frontend'deki `mock-data.js` ile birebir) + ~10.000 yaşayan
sentetik kişi ve soy ağacında ~670 vefat etmiş kişi (aileler, tanılar, ilaçlar, alerjiler, ~220.000 tahlil).
Tansiyon ve diyabet hastalarının bir kısmı STEPS oranlarına göre **teşhis edilmemiştir** (tanı/ilaç yok, tahlilleri
yüksek); bu "gerçek" bilgi `gizli_hastalik` tablosundadır ve API'den dönmez (yapay zekâ değerlendirmesi için). Sabit tohum: her seferinde aynı kişiler.
Sonunda üretilen oranları resmi kaynaklarla yan yana yazdırır (kaynaklar: `docs/veri-kaynaklari.md`).

## Sunucuyu çalıştırmak

```
cd backend
python -m uvicorn app.main:app --port 8000
```
- Deneme ekranı (Swagger): http://localhost:8000/docs
- Frontend: `cd frontend && python -m http.server 8765`, `js/api-service.js` içinde `USE_MOCK_DATA = false`.
- Windows'ta `--reload` takılabiliyor; kod değişince sunucuyu elle yeniden başlatın.

## Uç noktalar

| Uç nokta | Ne yapar |
|---|---|
| `GET /mock/enabiz/fhir/Patient/{id}` | Hasta kartı (`deceasedBoolean` dahil) |
| `GET /mock/enabiz/fhir/Condition?patient=` | Tanılar (ICD-10) |
| `GET /mock/enabiz/fhir/MedicationStatement?patient=` | İlaçlar |
| `GET /mock/enabiz/fhir/AllergyIntolerance?patient=` | Alerjiler |
| `GET /mock/enabiz/fhir/Observation?patient=&code=` | **Tahliller** (LOINC; `code` = LOINC ya da kısa kod: `sbp`, `ldl`, `hba1c`…) |
| `GET /mock/edevlet/soyagaci?patient=` | Aile öyküsü: isimsiz, yalnızca derece; onaysız akraba `withheld`; hasta katılmıyorsa hiçbiri görünmez |
| `POST /mock/edevlet/authorize` → `POST /mock/edevlet/token` | Simüle e-Devlet girişi (OAuth 2.0 kod akışı) → Bearer bilet |
| `POST /api/hekim/giris` | Demo hekim girişi (DR-1001) → Bearer bilet |
| `POST /api/hekim/hasta-ara` (gövde `{"tc"}`) | Hekim T.C. ile hastayı bulur (**yalnızca hekim bileti ile**; T.C. artık URL'de değil POST gövdesinde; eski GET kaldırıldı). İlişkisiz hasta ile olmayan numara aynı 404'ü alır |
| `GET/PUT /api/onay/aile/{id}` | Aile analizine katılım onayı (okuma: kişinin kendisi ya da hekim; **değiştirme: yalnızca kişinin kendisi**) |
| `GET /api/erisim/{id}` | Hastanın kayıtlarına bakan hekimler (son 50 açış) ve engellediği hekimler — yalnızca hastanın kendisi |
| `PUT/DELETE /api/erisim/{id}/engel/{sicil}` | Hasta, kayıtlarına bakmış bir hekimi engeller / engeli kaldırır |
| `GET /api/ben` | Biletin sahibi |
| `GET /api/gecmis/{id}` | Sağlık geçmişi: tanılar (kaynak/kesinlik/kaydeden), zaman çizelgesi, ilaç dönemleri, tedavi sonuç analizi — kişinin kendisi ya da hekim |
| `GET /api/aile-gecmisi/{id}` | Ailevi hastalık ve tedavi geçmişi analizi — **yalnızca hekim**; üçlü onay, kimliksiz, yıl/aralık genelleştirmeli |
| `GET/PUT /api/onay/aile-tedavi/{id}` | Aile tedavi paylaşımı onayı (PUT yalnızca kişinin kendisi) |
| `GET /api/karar-destek/{id}` | Hekim için yapılandırılmış karar destek özeti — yalnızca hekim |
| `GET /api/denetim/{id}` | Hekim işlemleri (sonuç/neden dahil), onay ve engel geçmişi — yalnızca kişinin kendisi (Paket 5: bkz. `frontend/API-SOZLESMESI.md`) |
| `GET /api/analiz/{id}` | **Yapay zekâ risk analizi** (XGBoost + SHAP): Sağlık İzi Skoru, sistem/hastalık riskleri, faktör payları, ilaç/alerji uyarıları, tarama takvimi, hekim özeti. Kişinin kendisi ya da hekim; aile onayı veritabanından. Ayrıntı: `frontend/API-SOZLESMESI.md` |

Biletler sunucu belleğinde tutulur: sunucu yeniden başlarsa kullanıcılar yeniden giriş yapar (frontend bunu algılayıp giriş ekranına yönlendirir).

**Yetki (simüle e-Nabız):** tüm sağlık verisi uç noktaları (`/mock/enabiz/...`, `/mock/edevlet/soyagaci`) bilet ister.
Kişi kendi verisini görür; hekim yalnızca hastayla **aktif sentetik tedavi ilişkisi** (`tedavi_iliskisi`; gerçek klinik yetki değildir) varsa görür,
ilişki yoksa `403` (denetimde `neden = iliski_yok`); hasta engeli ilişkiye üstündür. Hasta onayı beklenmez (onay akışı yoktur; erişim ilişkiye bağlıdır).
T.C. ile hasta arama `POST /api/hekim/hasta-ara` (gövde `{"tc"}`) ile yapılır; eski `GET` yolu `405` döner; olmayan hasta ile ilişkisiz hasta aynı `404`'ü alır.
Hekimin her hasta açışı (`Patient` okuması) hastanın "kim baktı" listesine yazılır; hasta istediği hekimi engelleyebilir.
Gerekçe: KVKK md. 6/3-(e) — bkz. `docs/veri-kaynaklari.md`.

## Yapay zekâ risk motoru (`../ml/`)

Sentetik veriyle çalışan karar destek prototipidir; tanı/tedavi önerisi vermez, başarımı klinik doğrulama değildir.
- `ml/ozellikler.py` veritabanından girdiler (aile onayı çift taraflı: hasta VE akraba `aile_katilimi`), `ml/alt_skorlar.py` G/P/C/M alt skorları,
  `ml/yapilandirma.py` tüm ayarlanabilir katsayılar ("doğrulanmamış prototip varsayımı"), `ml/egitim.py` eğitim ve değerlendirme,
  `ml/tahmin.py` + `ml/karar_destek.py` canlı tahmin, SHAP, ilaç/alerji kuralları, tarama takvimi, hekim özeti.
- Eğitilmiş modeller `ml/modeller/*.joblib` **depoda tutulur** (≈45 KB/dosya; bkz. `docs/model-dagitimi.md`); sonuçlar `docs/model-sonuclari.md`. Hedefler: kardiyovasküler, **hipertansiyon**, diyabet, hipotiroidi, hiperlipidemi, astım (kolorektal kanser: yetersiz örnek → kural tabanlı gösterge). Zayıf ayırt edicili modeller `ayirt_edicilik` ile etiketlenir (astım için bkz. `docs/astim-model-incelemesi.md`).
- Eğitim yalnızca `_dev` veritabanından okur: `cd .. && python -m ml.egitim` (proje kökünde).

## Testler

- Birim/entegrasyon (pytest): `.\test_calistir.ps1` (backend klasöründe). Testler **yalnızca** `SAGLIK_IZI_TEST_DATABASE_URL` ile açıkça tanımlanan, adı `_test_dev` ile biten ve yerel makinedeki veritabanında (ör. `saglik_izi_test_dev`) çalışır; betik bu adresi `.env`'deki geliştirme adresinden bellekte türetir (parola yazdırılmaz, `DATABASE_URL` ayarlanmaz). Değişken tanımsızsa ya da ad `saglik_izi_dev`/`saglik_izi` ise test hiç bağlanmadan `DURDURULDU` ile çıkar; geliştirme veritabanına asla bağlanılmaz, `DATABASE_URL`'ye geri düşülmez.
- Son durum (21.12, acil erişim dahil): 325/325 geçti, 0 başarısız, 0 atlanan (`saglik_izi_test_dev`, `test_calistir.ps1`); frontend: mock testi 9/9, `hasta_ara_testi.js` 4/4, `ilac_uyari_testi.js` 4/4, `tedavi_denetim_testi.js` 5/5.
- Tedavi ilişkisi (P5-01): DR-1001 tüm 23 demo kişiye ve kohortun %22,9'una (2.442 kişi) sentetik ilişkiyle bağlıdır: %20'si (2.137 kişi) birincil dağılımdan, kalan ~%2,9'u (~305 kişi) DR-1005'in ikinci hekim ilişkilerinin sarmal kuralla DR-1001'e düşmesinden gelir. Bu bilinçli bir tasarım kararıdır, sarmal değiştirilmedi. Bu erişim GERÇEK klinik yetki değil, tamamen sentetik ilişkidir. Toplam tohum: 12.231 ilişki; DR-1001 2.465 (23 demo + 2.442 kohort), DR-1002 2.442, DR-1003 2.441, DR-1004 2.441, DR-1005 2.442; hasta 10.705, ilişkisiz 0, iki hekimli 1.526 (%14,3). Bu sayılar `saglik_izi_test_dev` (test veritabanı) ölçümüdür; geliştirme veritabanına bağlanılmamıştır, sayılar sunucu yeniden başlayınca aynı kuralla oluşur. P5-02 Acil erişim (break-glass, 21.12): `app/acil.py`; beyan varken ilişki ve engel kontrolü atlanır, erişimler `neden = acil_erisim` ile kaydedilir (sınırları: `docs/akademik/etik-guvenlik-ve-sinirliliklar.md` §6).
- Duman testi (çalışan sunucuya gerçek istekler): `python -m tests.duman_testi`.
- Geliştirme ortamı: `pytest` ve `httpx` `requirements.txt` içindedir. Testler geçmiş verisi yoksa `veri.gecmis_uret.eksikse_uret` ile üretir (yalnızca test DB'sindeki yeni tablolar).
- Test sonrası temizlik: oturum sonunda testlerin eklediği denetim kayıtları (`hekim_islem_kaydi`, `onay_gecmisi`, `erisim_kaydi`) yalnızca test DB'sinde silinir ve onay/doğrulama durumunun değişmediği doğrulanır (`SAGLIK_IZI_TEST_TEMIZLE=0` ile atlanır). Testler ortak DB durumunu değiştirdiği için **paralel (xdist) çalıştırılamaz**.

## Klasörler

- `app/` — API: `main.py` (uç noktalar), `kimlik.py` (giriş), `fhir.py` (FHIR çevirici), `modeller.py` (tablolar),
  `akrabalik.py` (akrabalık derecesi), `testler.py` (tahlil tanımları/LOINC), `veritabani.py`
- `../ml/` — yapay zekâ risk motoru (yukarıya bakın)
- `veri/` — veri fabrikası: `fabrika.py`, `hedefler.py` (resmi oranlar), `demo_kisiler.py`, `isimler.py` (TÜİK isimleri), `tahliller.py`
