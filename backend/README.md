# Sağlık İzi — Backend (FastAPI + PostgreSQL)

Simüle e-Nabız (FHIR R4) ve e-Devlet servisleri. **Tüm kişiler sentetiktir** (gerçek kişi verisi yok).

## Kurulum (bir kez)

1. **Python 3.12** ve **PostgreSQL 17** kurulu olmalı.
   - Türkçe Windows'ta PostgreSQL kurulumu `initdb: locale "Turkish_Türkiye.1254" contains non-ASCII characters`
     hatası verebilir → kurulumda yerel ayarı **C** seçin (komut satırından: `--locale C`). Türkçe karakterler yine sorunsuzdur (UTF-8).
2. Veritabanını oluşturun: `CREATE DATABASE saglik_izi ENCODING 'UTF8';`
3. `backend/.env.example` dosyasını `backend/.env` olarak kopyalayıp kendi PostgreSQL şifrenizi yazın.
   `.env` GitHub'a gönderilmez.
4. Paketler: `pip install -r backend/requirements.txt`

## Veriyi üretmek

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
| `GET /api/hekim/hasta-ara?tc=` | Hekim T.C. ile hastayı bulur (**yalnızca hekim bileti ile**) |
| `GET/PUT /api/onay/aile/{id}` | Aile analizine katılım onayı (okuma: kişinin kendisi ya da hekim; **değiştirme: yalnızca kişinin kendisi**) |
| `GET /api/erisim/{id}` | Hastanın kayıtlarına bakan hekimler (son 50 açış) ve engellediği hekimler — yalnızca hastanın kendisi |
| `PUT/DELETE /api/erisim/{id}/engel/{sicil}` | Hasta, kayıtlarına bakmış bir hekimi engeller / engeli kaldırır |
| `GET /api/ben` | Biletin sahibi |

Biletler sunucu belleğinde tutulur: sunucu yeniden başlarsa kullanıcılar yeniden giriş yapar (frontend bunu algılayıp giriş ekranına yönlendirir).

**Yetki (e-Nabız modeli):** tüm sağlık verisi uç noktaları (`/mock/enabiz/...`, `/mock/edevlet/soyagaci`) bilet ister.
Kişi kendi verisini görür; hekim, hasta onu engellemediyse görür (onay beklemez). Hekimin her hasta açışı
(`Patient` okuması) hastanın "kim baktı" listesine yazılır; hasta istediği hekimi engelleyebilir.
Gerekçe: KVKK md. 6/3-(e) — bkz. `docs/veri-kaynaklari.md`.

## Testler

Veri üretilmiş ve sunucu çalışıyorken: `python -m tests.duman_testi` (backend klasöründe).

## Klasörler

- `app/` — API: `main.py` (uç noktalar), `kimlik.py` (giriş), `fhir.py` (FHIR çevirici), `modeller.py` (tablolar),
  `akrabalik.py` (akrabalık derecesi), `testler.py` (tahlil tanımları/LOINC), `veritabani.py`
- `veri/` — veri fabrikası: `fabrika.py`, `hedefler.py` (resmi oranlar), `demo_kisiler.py`, `isimler.py` (TÜİK isimleri), `tahliller.py`
