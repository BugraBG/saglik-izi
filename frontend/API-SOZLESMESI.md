# Frontend ↔ FastAPI sözleşmesi

Bu belge gerçek uç noktalarla `backend/tests/test_api_analiz.py::test_api_dokumani_gercek_uclarla_uyusuyor` testiyle karşılaştırılır; yeni uç nokta eklenince buraya da yazılmalıdır. Tüm veriler sentetiktir, hiçbir yanıt tanı veya tedavi önerisi değildir.

Canlı moda geçiş: `js/api-service.js` içinde `USE_MOCK_DATA = false`. Adres: `http://localhost:8000`.

## CORS (zorunlu)
Frontend başka porttan sunulduğu için FastAPI izin vermeli:

Backend'de zaten tanımlıdır (`backend/app/main.py`): `allow_origins=["http://localhost:8765","http://127.0.0.1:8765"]`,
`allow_methods=["GET","PUT","POST","DELETE"]`, `allow_headers=["Authorization","Accept","Content-Type"]`.
Frontend: `cd frontend && python -m http.server 8765` (dosyaya çift tıklayarak açmayın).

## Uç noktalar
`{id}` değerleri: `SNT-0045`, `SNT-0082`, aile üyeleri `SNT-0101`…`SNT-0113`, `SNT-0201`…`SNT-0208`.

| Uç nokta | Yanıt | Okunan alanlar |
|---|---|---|
| `GET /mock/enabiz/fhir/Patient/{id}` | Patient | `name[0].text` veya `given`+`family`, `gender`, `birthDate` |
| `GET /mock/enabiz/fhir/Condition?patient={id}` | Bundle | `code.coding[].system/code` (ICD-10), `code.text`, `clinicalStatus`, `verificationStatus` |
| `GET /mock/enabiz/fhir/MedicationStatement?patient={id}` | Bundle | `medicationCodeableConcept.text`, `dosage[0].text`, `status` |
| `GET /mock/enabiz/fhir/AllergyIntolerance?patient={id}` | Bundle | `code.text` |
| `GET /mock/edevlet/soyagaci?patient={id}` | Bundle (FamilyMemberHistory) | aşağıda |
| `GET /mock/enabiz/fhir/Observation?patient={id}` | Bundle | aşağıda (Tahliller) |
| `GET /mock/enabiz/fhir/RiskAssessment?patient={id}` | Bundle (RiskAssessment) | aşağıda (FHIR iyileştirmeleri, 21.12) |

Kayıt yoksa boş Bundle dönün: `{"resourceType":"Bundle","type":"searchset","entry":[]}`.

## Soy ağacı
Akraba adı ve yakınlık adı **göndermeyin**. Onayı olmayan akrabanın tanılarını **göndermeyin**.

```json
{"resourceType":"FamilyMemberHistory","status":"completed",
 "relationship":{"coding":[{"code":"FAMMEMB"}]},
 "extension":[{"url":"https://saglikizi.demo/akrabalik-derecesi","valueInteger":1}],
 "condition":[{"code":{"coding":[{"system":"http://hl7.org/fhir/sid/icd-10","code":"I10"}]}}]}
```
Akraba tanısı yalnızca **aktif + onaylı (`verificationStatus=confirmed`)** ise sayılır; bu kural risk modeliyle (`ml/ozellikler.py`) ve ailevi tedavi analiziyle AYNIDIR (`tests/test_gecmis.py::test_soy_agaci_ve_model_ayni_akraba_hastaligi_kuralini_kullanir`).
Ailede bir hastalığın bulunması genetik yatkınlığın kanıtı değildir; yalnızca aile öyküsü göstergesidir.
Onay yoksa `condition` yerine:
`"dataAbsentReason":{"coding":[{"code":"withheld"}]}`

Derece genetik yakınlıktır: anne, baba, kardeş, çocuk = 1; dede, nine, amca, hala, teyze, dayı = 2; kuzen = 3.

## Tahliller (FHIR Observation)
`GET /mock/enabiz/fhir/Observation?patient={id}[&code=sbp|4548-4…]` — eskiden yeniye. Okunan alanlar: `code.coding[]`
(LOINC + `https://saglikizi.demo/test` sistemindeki kısa kod: `sbp, ldl, k, kre, alt, pef, dvit, hba1c, glukoz, tk, hdl, tg, dbp, tsh`),
`code.text`, `valueQuantity.value/unit`, `effectiveDateTime`, `referenceRange[0].low/high`. Canlı modda tahliller buradan gelir.
Tahliller hastalıktan türetildiği için **model girdisi değildir**; yalnızca gösterim, kural tabanlı uyarı ve hekim özetinde kullanılır.

## Risk analizi — `GET /api/analiz/{kisi_id}` (XGBoost + SHAP + kural tabanlı karar destek)
Bearer bilet gerekir. Yetki: kişinin kendisi ya da (hasta tarafından engellenmemiş) hekim. Hatalar: `401` giriş yok,
`403` yetki yok / tedavi ilişkisi yok / hekim engellenmiş, `404` hasta yok, `422` bilinmeyen `ek_ilac`, `503` model dosyası yok (`python -m ml.egitim`).
Aile onayı **URL'den değil veritabanından** okunur (hasta VE akraba `aile_katilimi`); onay yoksa ailesel katkı `G = 0`.
Akraba kimliği/adı ve teşhis edilmemiş (gizli) hastalık bilgisi yanıtta **yoktur**. İsteğe bağlı: `?ek_ilac=ibuprofen,amoksisilin`
("İlaçlarım" simülasyonu; yalnızca ilaç uyarılarını/özeti etkiler).

```json
{
  "kisi_id": "SNT-0045", "model_surumu": "1.0.0", "referans_tarihi": "2026-12-14", "uyari": "Sentetik veriyle çalışan ...",
  "aile": {"katiliyor": false, "onayli_akraba_sayisi": 0, "toplam_akraba_sayisi": 13, "g_durumu": "yok|kismi|tam"},
  "saglik_izi_skoru": {"deger": 96, "yuksek_iyi": true, "formul": "100 − (0.5·en yüksek sistem riski + 0.5·ortalama)", "etiket": "doğrulanmamış prototip varsayımı"},
  "sistemler": [{"anahtar": "kalpDamar|solunum|bagisiklik|sindirim", "ad": "Kalp-damar", "hedef": "kardiyovaskuler", "risk": 3, "duzey": "Düşük|Orta|Yüksek",
                 "yontem": "xgboost|kural", "aileselKatki": 0.0, "tani_kaydi_var": false, "aciklama": "...",
                 "belirleyen_ad": "Hipertansiyon", "hedefler": [{"anahtar": "hipertansiyon", "sade_ad": "...", "risk": 27, "duzey": "Orta", "tani_kaydi_var": true}]}],
  "hastalik_riskleri": [{"anahtar": "diyabet", "ad": "Tip 2 diyabet", "sade_ad": "...", "risk": 21, "risk_ondalik": 21.4, "duzey": "Düşük",
                         "yontem": "xgboost|kural", "ml_modeli": true, "tani_kaydi_var": false, "ailesel_katki": 0.0, "esik_ustu": true,
                         "alt_skorlar": {"G": {"deger": 0.0, "durum": "onay_yok"}, "P": {...}, "C": {...}, "M": {...}}}],
  "faktorler": [{"grup": "G|P|C|M", "ad": "Aileden gelen risk", "ad_klinik": "Ailesel yatkınlık", "oran": 4}],   // SHAP, toplam 100
  "faktor_notu": "...", "m_ogrenildi": false, "mevsimsel_gosterge": {...},
  "ilac_uyarilari": [{"id": "ace-k", "duzey": "Orta", "baslik": "...", "metin": "...", "klinikBaslik": "...", "klinikMetin": "...", "etkilesim": {...}}],
  "tahlil_uyarilari": [...], "tarama_takvimi": [{"ad": "Grip aşısı", "tarih": "2026-12", "gerekce": "...", "aralik": "...", "kaynak": "...", "durum": "planli|zamani_geldi|kayit_yok", "son_olcum": "2026-06-10|null", "etiket": "doğrulanmamış prototip varsayımı"}],
  "hekim_ozeti": "şablon tabanlı Türkçe özet", "kapsam_notu": "...",
  "trend": {"yeterli_gecmis": false, "etiketler": [], "degerler": [], "mesaj": "..."}
}
```
Notlar:
- `risk` = modelin, kişide MEVCUT / teşhis edilmemiş sentetik hastalık bulunma tahmini (%); gelecekteki olay insidansı değildir.
  `tani_kaydi_var: true` ise kişide zaten tanı vardır (model tanıyı girdi olarak kullanmaz).
- `yontem: "kural"` (kolorektal kanser / sindirim): sentetik kohortta yeterli pozitif örnek olmadığından ML modeli yoktur; değer kural tabanlı göstergedir.
- `faktorler`: model katkı dağılımıdır (nedensel klinik risk değil). Mevsimsel (M) pay eğitim verisinde değişkenlik olmadığından 0'dır.
- `trend`: veritabanında geçmiş skor kaydı olmadığından boştur; arayüz sahte trend çizmez.
- İlaç/alerji kuralları küçük bir demo kural setidir; uyarı çıkmaması ilacın güvenli olduğu anlamına gelmez.

## Frontend tarafı
`js/api-service.js` → `hastaYukle(id)` FHIR kayıtlarını, `Observation` tahlillerini ve `/api/analiz/{id}` yanıtını yükler;
`js/mock-data.js` canlı analiz varsa `skorHesapla()`, `hastalikRiskleri()`, `ilacUyarilari()`, `tahliller()`, `taramaListesi()`
yöntemlerinde bunu döndürür (arayüz sözleşmesi aynı). Analiz alınamazsa ekran hata gösterir; **simülasyon sonucu canlı gibi gösterilmez**.
`USE_MOCK_DATA = true` ise tüm veri tarayıcıdaki simülasyondan gelir (eski davranış).

## Giriş ve yetki
- `POST /mock/edevlet/authorize` gövde `{"tc": "...", "client_id": "saglik-izi"}` → `{"code", "expires_in"}`; `POST /mock/edevlet/token` gövde `{"grant_type":"authorization_code","code","client_id"}` → `{"access_token","token_type":"Bearer","expires_in","patient"}`.
- `POST /api/hekim/giris` gövde `{"sicil","parola"}` → `{"access_token",...,"doktor"}` (demo hekim; gerçek hekim doğrulaması yoktur).
- `POST /api/hekim/hasta-ara` gövde `{"tc": "00000000045"}` (yalnızca hekim) → `{"id"}`; tıbbi veri dönmez. **T.C. yalnızca gövdede gider**; eski `GET /api/hekim/hasta-ara?tc=` **KALDIRILDI** (GET artık arama yapmaz: `405`). Her yanıta `Cache-Control: no-store` eklenir. Yanıtlar:
  `200 {"id"}` · `401` bilet geçersiz · `403` hekim girişi yok / hasta bu hekimi engellemiş / vefat (yalnızca ilişkili hekime) · `422` T.C. 11 hane değil (sabit mesaj; gönderilen değer YANSITILMAZ) ·
  `404` **tek sabit mesaj** (`"Bu numara için erişilebilir sentetik kayıt bulunamadı. Gerçek T.C. kimlik numarası girmeyin."`): numara kayıtlı değil **ya da** hekimin hastayla aktif tedavi ilişkisi yok — ikisi ayırt edilemez.
  `GET /api/ben` → `{"rol","kisi_id","ad"}`.
- **Tedavi ilişkisi (P5-01):** hekim, hasta verisine yalnızca hastayla **aktif tedavi ilişkisi** varsa erişir; ilişki yoksa `403` ("Bu hasta için aktif bir tedavi ilişkiniz bulunmuyor…", denetimde `neden = iliski_yok`). Aktif: `durum='aktif'` ve `baslangic <= bugün` ve (`bitis` boş ya da `bitis >= bugün`; bitiş günü dahil; "bugün" = sunucu yerel tarihi). Pasif / sonlanmış / gelecekte başlayacak / süresi bitmiş ilişki erişim vermez. İlişki bulunamazsa otomatik izin YOKTUR. Hasta engeli aktif ilişkiye rağmen engeller (`403`). Kişinin kendi verisine erişimi ve aile onayı / G = 0 kuralları değişmez.
  **İlişkiler SENTETİKTİR** (`kaynak='sentetik-demo'`): gerçek hekim–hasta ilişkisi ya da klinik yetki değildir. Demo hekim DR-1001 tüm demo kişilerin ve kohortun %22,9'unun (%20 birincil dağılım + ~%2,9 ikinci hekim sarmalı; 2.442 kişi) sentetik hekimidir; DR-1002…1005 için giriş hesabı yoktur.
- Tüm sağlık verisi uçları `Authorization: Bearer <bilet>` ister. Kişi yalnızca kendi verisini görür; hekim yalnızca hastayla aktif (sentetik) tedavi ilişkisi varsa görür (ilişki yoksa `403`, `neden = iliski_yok`; hasta engeli ilişkiye üstündür; hasta onayı beklenmez). Hatalar: `401` bilet yok/geçersiz, `403` yetki yok / ilişki yok / hekim engellenmiş, `404` kayıt yok (T.C. aramasında olmayan numara ile ilişkisiz hasta aynı `404`).

## Aile analizi onayı ve erişim kayıtları
| Uç nokta | Açıklama |
|---|---|
| `GET /api/onay/aile/{hasta_id}` → `{"katiliyor": bool}` | Aile analizi onayı (kişi ya da hekim okur) |
| `PUT /api/onay/aile/{hasta_id}` gövde `{"katiliyor": bool}` | **Yalnızca kişinin kendisi.** Değişiklik `onay_gecmisi` tablosuna eklenir (silinmez/güncellenmez) |
| `GET /api/erisim/{hasta_id}` → `{"kayitlar":[{"sicil","doktor","zaman"}],"engeller":[...]}` | Hastanın kendisi: kayıtlarını açan hekimler (son 50) ve engellenenler |
| `PUT /api/erisim/{hasta_id}/engel/{sicil}` → `{"sicil","doktor","zaman"}` | Hasta, kayıtlarına bakmış bir hekimi engeller |
| `DELETE /api/erisim/{hasta_id}/engel/{sicil}` → 204 | Engeli kaldırır |
| `GET /api/denetim/{kisi_id}` → `{"hekim_islemleri":[{"sicil","doktor","islem","zaman"}],"onay_degisiklikleri":[{"onay_turu","onay","zaman"}]}` | **Yalnızca kişinin kendisi.** Hekimin `gecmis / aile_gecmisi / karar_destek / analiz` işlemleri (son 100) ve onay değişiklikleri (`aile_analizi`, `aile_tedavi`) |

Denetim kaydı **backend'de**, yetki kontrolü geçtikten SONRA yazılır; reddedilen (403) istek başarılı erişim gibi kaydedilmez. Yalnızca işlem türü ve zaman tutulur, sağlık verisi içeriği kayda yazılmaz.

## Sağlık geçmişi — `GET /api/gecmis/{kisi_id}`
Kişinin kendisi ya da aktif sentetik tedavi ilişkisi olan ve hasta tarafından engellenmemiş hekim. Hekim ise `gecmis` işlemi denetim kaydına yazılır.
```json
{"kisi_id":"SNT-0045","referans_tarihi":"2026-12-14","sentetik":true,"kaynak_notu":"...","ayrim_notu":"...",
 "tanilar":[{"icd":"I10","ad":"Esansiyel hipertansiyon","durum":"Aktif hastalık","kayit_durumu":"active","dogrulama":"confirmed",
   "kayit_turu":"Hekim tanısı (sentetik kayıt)","kaydeden":"Dahiliye/Kardiyoloji hekimi (sentetik)","kayit_kurumu":"Sentetik Devlet Hastanesi",
   "kesinlik":"Kesin tanı","kesinlik_kodu":"kesin|on_tani|belirtilmemis","ilk_kayit_tarihi":"2019-03-12",
   "seyir_sinifi":"kronik|akut|belirsiz","seyir_etiketi":"Kronik (katalog sınıflaması)","seyir_kaynagi":"...","kaynak":"..."}],
 "zaman_cizelgesi":[{"tarih","tur":"tani|ilac_basladi|ilac_bitti|basvuru|ameliyat|rapor|olcum","baslik","ayrinti","icd"}],
 "ilac_gecmisi":[{"ilac","doz","baslangic","bitis","durum","bitis_nedeni","icd","kaynak"}],
 "basvurular":[...], "ameliyatlar":[...], "raporlar":[...],
 "tedavi_analizi":[{"icd","ad","ilk_kayit_tarihi","seyir_sinifi","izlem_testi":{"kod","ad","birim","yon","esik","esik_notu"}|null,
   "donemler":[{"ilac","doz","baslangic","bitis","durum","sure_gun","sonuc":"olumlu|olumsuz|yok|yetersiz","sonuc_etiketi","neden",
                "once":{"tarih","deger"},"son":{"tarih","deger"},"delta","uyarilar":[...],"kaynak"}],
   "seyir":{"durum","etiket","olcum_sayisi"},"olcumler":[{"tarih","deger"}]}],
 "eksik_veriler":[...], "tedavi_notu":"..."}
```
- **Tanı modeli:** hekim tanısı (kayıt) ile sistemin risk tahmini ayrı kavramlardır; risk tahminleri `/api/analiz` çıktısındadır ve `tani_kaydi`'na yazılmaz. `kesinlik_kodu`: `kesin` / `on_tani` (ön tanı). `kayit_turu`: hekim / hastane / aile hekimi tanısı. `kaydeden` ve `kayit_kurumu` sentetiktir; gerçek hekim işlemi değildir.
- **Kronik/akut sınıfı** ICD harfinden değil, `app/hastalik_katalogu.py` içindeki katalogdan gelir; katalogda yoksa `belirsiz` ("Sınıflandırılmadı").
- **Tedavi analizi:** ölçüm yoksa/yetersizse `sonuc: "yetersiz"` ("Değerlendirme için yeterli veri bulunmuyor"); sonuç uydurulmaz. Eşikler demo değerleridir. Gözlenen değişim nedensellik kanıtı değildir.
- **FHIR eşlemesi:** `/mock/enabiz/fhir/Condition` → `clinicalStatus` (`active`/`resolved`), `verificationStatus` (`confirmed`…); geçmiş uçları FHIR olmayan, projeye özgü JSON'dur.

## Ailevi hastalık ve tedavi geçmişi — `GET /api/aile-gecmisi/{kisi_id}` (yalnızca hekim)
`403` hekim değilse (hasta kendi ekranında da). Akraba verisi yalnızca **üç onay birlikte** varsa gelir: hasta `aile_katilimi` + akraba `aile_katilimi` + akrabanın ayrı **aile tedavi paylaşımı** onayı (`aile_tedavi_onayi`, kayıt yoksa onay yoktur); vefat edenler dahil edilmez. Akrabalık tek başına erişim hakkı vermez. Hasta katılmıyorsa `gruplar: []` (ailesel katkı G = 0).
```json
{"izin":{"hasta_aile_analizine_katiliyor":true,"tedavi_paylasimina_onay_veren":4,"mesaj":"..."},
 "uyari":"...","nedensellik_notu":"...","esik_notu":"...","kaynak_notu":"...",
 "gruplar":[{"icd":"I10","ad":"...","hastada_var":true,"hasta":{<tedavi_analizi bloğu>},
   "akrabalar":[{"akraba_no":1,"derece":1,"yas_araligi":"60-69","tani_yasi":52,"ilk_kayit_tarihi":"2001","durum","seyir":{...},
     "tedaviler":[{<dönem>; tarihler yalnızca YIL, sure_gun 30 güne yuvarlı}],"olcumler":[{"tarih":"YYYY","deger"}],"izlem_testi":{...},
     "son_bilinen_durum","eslik_eden_kronik_hastalik_sayisi":0,"kayit_tarihleri":{"tani":"2001","son_olcum":"2026"},"kaynak"}],
   "ozet":{"akraba_sayisi","tedavi_donemi_sayisi","olumlu","olumsuz","yok","yetersiz","etiketler":{...}}}]}
```
**Gizlilik (yeniden tanımlanabilirliği azaltma):** akraba kimliği/adı/doğum tarihi/sistem kimliği yoktur; yalnızca derece, "Akraba N", yaş aralığı (10 yıl). Akraba bloklarında **tam tarih yoktur** (yıl). Grupta 3'ten az akraba varsa (ya da onaylı akraba sayısı 3'ten azsa) yaş aralığı 20 yıla, tanı yaşı 10 yıla genişler, eşlik eden hastalık sayısı `"0"/"1+"` olur ve `genellestirildi: true` döner. "Katılan/gösterilmeyen akraba" sayıları verilmez (kimin onay vermediği ima edilmez). Tam tarihler yalnızca hastanın KENDİ bloğunda (`hasta`) ve `/api/gecmis` içindedir.

## Aile tedavi paylaşımı onayı — `/api/onay/aile-tedavi/{kisi_id}`
`GET` → `{"onay": bool}` (kişinin kendisi ya da hekim); `PUT` gövde `{"onay": bool}` (**yalnızca kişinin kendisi**; `onay_gecmisi`'ne yazılır). Genel aile analizi onayından ayrıdır.

## Karar destek özeti — `GET /api/karar-destek/{kisi_id}` (yalnızca hekim; `503` model yoksa)
`{"sentetik","yontem","ayrim","bolumler":{"kronik_riskler","akut_bulgular","bulasici_degerlendirme","kalitsal_riskler","tedavi_gecmisi_bulgulari","eksik_veriler","dikkat_noktalari"}}`; her öğe `{"metin": ...}` (+ ek alanlar). `/api/analiz` çıktısı + kayıtlı geçmiş + (onay varsa) ailevi tedavi gözlemlerinden üretilir; risk tahmini ile kayıtlı tanı ayrı bölümlerdedir; **tanı koymaz, tedavi seçmez**. Aile onayı kalkınca "Ailede …" satırları ve `aile-gecmisi` içeriği kaybolur. Ön tanılar "kesinleştirilmemiş" olarak dikkat noktalarında listelenir; ayırt ediciliği zayıf bir modelin riski metinde belirtilir.

## Ortak analiz uçları (birey ve hekim ekranı AYNI sonucu kullanır)
`GET /api/analiz/{kisi_id}` hem birey `dashboard.html` hem hekim `hekim.html` tarafından çağrılır; kişinin kendisi ya da aktif sentetik tedavi ilişkisi olan ve engellenmemiş hekim erişir; hekim erişimi `analiz` olarak denetim kaydına yazılır. Hastalık riskleri: `kardiyovaskuler, hipertansiyon, diyabet, kolon, hipotiroidi, hiperlipidemi, astim` (hipertansiyon modeli eğitilmemişse listeden çıkar). Her hastalık riski `ayirt_edicilik` taşır:
`{"roc_auc": 0.572, "duzey": "zayif|orta_veya_iyi", "not": "..."}` (sentetik veride 5 kat ROC-AUC; eşik 0,65; kural tabanlı gösterge için `null`). `GET /` sağlık kontrolü model dosyalarının durumunu da döndürür: `{"durum","not","modeller":{"hedefler":{...},"eksik":[],"tamam":true}}`.

## Henüz frontend'de simüle olanlar
Tedavi yanıtı takibi (tedavi başlangıç tarihleri yalnızca demo hastalar için tanımlıdır), giriş (OAuth `/authorize`, `/token`) ve
hekim erişim onayı akışının demo yüzü. Gerçek yetki kontrolü sunucuda yapılmalıdır.

## Ek alanlar (2. denetim sonrası; hepsi geriye uyumlu, eski alanlar değişmedi)
- `GET /mock/enabiz/fhir/Condition`: varsa `recordedDate` (ilk kayıt tarihi; başlangıç tarihi DEĞİL), `recorder.display` (sentetik kaydeden birim; gerçek hekim kimliği değil), `extension` (kayıt türü/kurumu). `verificationStatus`: ön tanı (`on_tani`) kaydı `provisional` döner. `onsetDateTime` ve `category` veri olmadığından üretilmez.
- `GET /mock/enabiz/fhir/MedicationStatement`: eşleşen `ilac_donemi` varsa `effectivePeriod` (`start`; tüm dönemler kapandıysa `end`, sürüyorsa `end` yok). Dönem yoksa alan yoktur.
- `GET /api/analiz/{id}`: ML modeli olan her `hastalik_riskleri[]` öğesinde `shap_faktorleri` (`ilk_faktorler`: ozellik, ad, grup, deger, yon = artirir/azaltir/etkisiz, katki_logit, buyukluk, goreli_pay; `taban_logit`, `toplam_logit`, `sinir_notu`). SHAP nedensel değildir.

**Ek alanlar (geriye uyumlu, Paket 1):** `shap_faktorleri` içinde `artiranlar` ve `azaltanlar` (her biri en çok 3 faktör, `ilk_faktorler` ile aynı alanlar, büyüklüğe göre sıralı), `artiran_toplam_logit` ve `azaltan_toplam_logit` (tüm faktörlerin işarete göre toplamı; `taban_logit + artiran_toplam_logit + azaltan_toplam_logit = toplam_logit`). ML modeli olan her `hastalik_riskleri[]` öğesinde ayrıca `degerlendirme_kanit` (kural tabanlı gösterge ve değerlendirme dosyası yoksa `null`): `olasilik_bilgisi_kanitlanmadi` (bool), `brier`, `brier_referans` (sınıf oranı sabit tahmini p̄(1−p̄); 5 ondalık basamak), `iyi_kat_sayisi`/`kat_sayisi`, `kaynak`, `not`. Keyfî eşik yoktur: model Brier skoru, değerlendirmenin 5 katının tamamında referanstan iyi değilse `olasilik_bilgisi_kanitlanmadi=true`. Kaynak: `ml/degerlendirme/degerlendirme_ek.json` (`docs/model-degerlendirme-ek.md`). Model çıktısı hiçbir durumda kalibre edilmiş olasılık olarak sunulmaz. Mevcut `ayirt_edicilik` alanı değişmedi.
- `GET /api/denetim/{id}`: `hekim_islemleri[].islem` yeni değerler: `fhir_hasta, fhir_condition, fhir_ilac, fhir_alerji, fhir_gozlem, fhir_risk, soyagaci` ve engellenen denemeler için `engellendi_<tür>` (`fhir_risk` 21.12'de eklendi).
- `POST /api/hekim/giris`, `POST /mock/edevlet/authorize`: art arda başarısız denemede `429` + `Retry-After`.

**Tarama takvimi (21.12; geriye uyumlu):** her öğede ek alanlar `aralik` (metin), `kaynak`, `durum` ve `son_olcum`. HbA1c testi ve tansiyon ölçümünde bir sonraki tarih kişinin son ölçümünden + aralıktan hesaplanır (`planli`); aralık dolmuşsa `zamani_geldi` ve bu ay; kayıt yoksa `kayit_yok` ve planlama ayı (önceki davranış). Yeni öğeler: `Tansiyon ölçümü`, `Gaitada gizli kan testi`, `Kemik yoğunluğu ölçümü`, `Pnömokok aşısı`. Grip aşısı sezonu Ekim–Mart. Kolonoskopi ve gaitada gizli kan 70 yaşında biter. Rutin TSH hatırlatıcısı yoktur. Kaynaklar: `docs/karar-destek-kurallari.md`.

**Böbrek ve ilaç (21.12; geriye uyumlu):** yeni üst alan `bobrek_islevi`: son kreatininden CKD-EPI 2021 eGFR `{"egfr": 52, "kategori": "G3a", "kreatinin": 1.4, "tarih": "2026-..", "yontem": "CKD-EPI 2021 (ırk katsayısız)", "loinc": "98979-8", "birim": "mL/dk/1,73 m²"}`; kreatinin yoksa ya da kişi 18 yaşından küçükse `null`. `ilac_uyarilari[].id` yeni değerler: `arb-k`, `cift-ras`, `uclu-bobrek`, `asa-nsaii`, `metformin-bobrek`, `metformin-egfr-izlem`; `duzey` artık `Düşük` de olabilir. `bobrek` ve `nsaii-tansiyon` ARB'yi de kapsar; `bobrek` klinik başlığı "Renal izlem: ...". eGFR <60 ise hekim özetine not düşülür. Kurallar ve kaynakları: `docs/karar-destek-kurallari.md`.

**Risk haritası (21.12; geriye uyumlu, alan silinmedi):** `sistemler[].hedefler` sistem kutusunun baktığı hastalıklardır (kalpDamar: kardiyovaskuler, hipertansiyon, hiperlipidemi; diğerleri tek hedef). Kutuyu bunlardan gösterim düzeyi en yüksek olan belirler; `hedef`, `risk`, `yontem` ve `belirleyen_ad` onundur. Tanısı kayıtlı hastalık kutuda en az `Orta` görünür (model hedefin kendi tanısını girdi olarak görmediği için olasılık düşük çıkabilir); `hastalik_riskleri[].duzey` değişmez. `aciklama` olasılığı doğal sıklıkla yazar ("benzer özellikteki 100 kişiden yaklaşık X kişi"), kural tabanlı göstergede "100 üzerinden X". `aileselKatki` bileşenlerin en yükseğidir. Sağlık İzi Skoru yeni sistem riskleriyle hesaplanır.

## FHIR iyileştirmeleri (Paket 4; hepsi geriye uyumlu EK alanlardır, mevcut alanlar silinmedi)
**CapabilityStatement — `GET /mock/enabiz/fhir/metadata`:** bilet İSTEMEZ, hasta verisi içermez, içerik türü `application/fhir+json`. Yalnızca gerçekten sunulanları bildirir: Patient (`read`); Condition, MedicationStatement, AllergyIntolerance, Observation, RiskAssessment (`search-type`; `patient` parametresi, Observation için ayrıca `code`). Yazma, güncelleme, silme, sürüm geçmişi, `_include`, sayfalama, transaction/batch ve profil doğrulaması DESTEKLENMEZ. `fhirVersion` 4.0.1'e yaklaşır; resmî doğrulayıcı veya TR Core ile doğrulanmamıştır.

**Bundle:** her `entry` için `fullUrl` (Patient için taban adres + `/Patient/{id}`; diğerleri id ile okuma ucu olmadığından kararlı `urn:uuid:`) ve `search.mode="match"`; `Bundle.link` (`self`); kaynaklara `meta.tag` (sentetik veri etiketi). Sonuç boşsa `entry` hiç yazılmaz (`total` 0). `meta.profile` EKLENMEZ. Soy ağacındaki `FamilyMemberHistory` için konum tabanlı `id` (`aile-{hasta}-{n}`; akraba kimliği içermez).

**MedicationStatement:** `status` dönemden türetilir: sürüyorsa `active` ve `effectivePeriod.end` YOK; tüm dönemler kapalıysa `completed` ve `end` VAR; dönem kaydı yoksa kayıtlı durum korunur. Tarihi çelişkili dönem (bitiş < başlangıç) yok sayılır. Birden fazla dönemde her dönem `https://saglikizi.demo/ilac-kullanim-donemi` uzantısıyla (`valuePeriod`), dönem sayısı eski uzantıyla verilir. Endikasyon varsa `reasonCode` (ICD-10); tamamlanmış kullanımda bitiş nedeni `note`. Kayıtlı ilaç satırı olmayıp yalnızca dönem kaydında bulunan (çoğunlukla geçmiş) ilaçlar `ilac-gecmis-{dönem id}` kimliğiyle ayrı MedicationStatement olarak gelir (`completed`; dönem sürüyorsa `active`).

**AllergyIntolerance:** `verificationStatus` artık sabit `confirmed` DEĞİLDİR. `confirmed` yalnızca `alerji_kaydi` tablosunda `dogrulama='confirmed'` ve dolu `kanit` olan kayıtlar için üretilir (`https://saglikizi.demo/alerji-dogrulama-kaniti` uzantısı kanıt metnini taşır); aksi hâlde `unconfirmed`. Mevcut sentetik alerjilerin hiçbirinde doğrulama kanıtı olmadığından şu an hepsi `unconfirmed` döner. Alerji alanı ve işlevleri korunur. **21.12:** R4 ait-1 gereği `clinicalStatus` eklendi (`http://terminology.hl7.org/CodeSystem/allergyintolerance-clinical`, her zaman `active`: tabloda geçmişe dönük alerji durumu yok).

**İçerik türü ve hatalar (21.12):** FHIR kaynağı döndüren tüm uçlar (Patient, dört arama ucu, metadata ve soy ağacı Bundle'ı) `application/fhir+json` döndürür. `/mock/enabiz/fhir/*` altında istek `Accept: application/fhir+json` içeriyorsa hata gövdesi **OperationOutcome**'dur: `issue[0].severity="error"`, `issue[0].code` = `login` (401), `forbidden` (403), `not-found` (404), `invalid` (422, eksik/geçersiz parametre; yalnızca parametre adı yazılır), Türkçe açıklama `issue[0].details.text`'te. Accept FHIR istemiyorsa eski `{"detail": "..."}` biçimi aynen döner. `api-service.js` iki biçimi de okur (önce `detail`, sonra `issue[0].details.text`).

**RiskAssessment (21.12):** `GET /mock/enabiz/fhir/RiskAssessment?patient={id}` (yetki `/api/analiz` ile aynı; denetim kategorisi `fhir_risk`, hastanın erişim geçmişinde "Bir hekim risk değerlendirmenizi görüntüledi."). Analizdeki her hastalık riski için bir kaynak: `id` `risk-{id}-{hedef}`, `status` `preliminary` (doğrulanmamış prototip çıktısı), `subject`, `occurrenceDateTime` (analiz referans tarihi), `method` (`https://saglikizi.demo/risk-yontemi`: `xgboost` | `kural`), `prediction[0].outcome` (ICD-10 kodları + ad), `probabilityDecimal` **yüzde** olarak (R4 öğe açıklaması: "Decimal values are expressed as percentages as well (max = 100)"; ras-2), `qualitativeRisk` (`http://terminology.hl7.org/CodeSystem/risk-probability`: low/moderate/high), `note` (sentetik, kalibre değil; tanı kaydı; Brier kanıtı yoksa uyarı). Model bir zaman ufku için eğitilmediğinden `whenPeriod`/`whenRange` YAZILMAZ; `basis` ve `relativeRisk` yoktur. CapabilityStatement'ta `search-type` olarak bildirilir.

## Erişim kayıtları ve onay geçmişi (Paket 5; yalnızca EKLEMELER, mevcut alanlar değişmedi)
**`GET /api/denetim/{kisi_id}`** (yalnızca kişinin kendisi) — yeni alanlar:
- `hekim_islemleri[]`: `sonuc` (`izin` / `ret` / `hata`) ve `neden` (ör. `hasta_engelledi`). Eski satırlarda bu alanlar saklanmaz; `engellendi_` önekli → `ret/hasta_engelledi`, diğerleri → `izin` olarak YORUMLANIR. Listede yalnızca hekim (sicil dolu) satırları vardır.
- `onay_degisiklikleri[]`: `zaman` artık `null` olabilir; ek alanlar `metin_surumu`, `aktor` (`kendisi` / `legacy-unknown`), `kaynak` (`api` / `legacy-sentetik` / `legacy-unknown`), `kapsam` (`aile_analizi` / `aile_tedavi_gosterimi`), `sanal_ilk_durum` (bool). Geçmişi hiç olmayan onay türü için mevcut durum `sanal_ilk_durum=true`, `zaman=null`, `kaynak=legacy-sentetik` olarak SUNULUR (veritabanına yazılmaz; tarih uydurulmaz). Eski satırların bilinmeyen alanları `legacy-unknown` görünür. `metin_surumu` değeri (`v1-prototip`) gerçek bir hukuki metni temsil etmez.
- `engel_gecmisi[]`: `{eylem: engel_konuldu|engel_kaldirildi, zaman, hekim_kodu}` — `hekim_kodu` sicilin SHA-256 önekidir (ham sicil yok). Engel işlemleri `onay_degisiklikleri` listesine KARIŞMAZ.
- `yetkisiz_deneme_sayisi`: hekim olmayan / kimliksiz / başka birey denemelerinin sayısı (kimlik bilgisi içermez).
- `acil_erisimler[]` (21.12): acil erişim beyanları, yeniden eskiye: `{doktor, sicil, gerekce, gerekce_metni, amac, politika_asimi, baslangic, bitis, sonlandirma}`. Bkz. aşağıdaki "Acil erişim" bölümü.

**Kapsam:** başarılı ve reddedilen (401/403/404) erişimler kaydedilir: FHIR uçları, soy ağacı, `gecmis`, `aile-gecmisi`, `karar-destek`, `analiz`, `GET /api/onay/aile*`, `POST /api/hekim/hasta-ara` (başarılı: `hasta_ara`; başarısız: hasta kimliği ve T.C. YAZILMADAN `reddedildi_hasta_ara`), onay yazma ve engel işlemleri. Yeni `islem` değerleri: `hasta_ara`, `onay_oku_aile`, `onay_oku_tedavi` ve ret için `reddedildi_<işlem>` (`neden`: `kimlik_yok`, `rol_hekim_degil`, `rol_birey_degil`, `baska_birey`, `hasta_bulunamadi`, `tc_gecersiz`, `tc_bulunamadi`, `vefat`, `hekim_bakmamis`, `hasta_engelledi`). Kimliksiz (401) denemeler aynı (hasta, işlem, neden) için dakikada en çok bir kez kaydedilir. HTTP yanıtları ve durum kodları DEĞİŞMEDİ.

**Atomiklik:** `PUT /api/onay/aile/*`, `PUT /api/onay/aile-tedavi/*` ve engel koyma/kaldırma, asıl değişiklik ile geçmiş satırını TEK transaction'da yazar; geçmiş yazılamazsa değişiklik de geri alınır (500).

## Acil erişim (break-glass) — `/api/hekim/acil-erisim` (21.12; yalnızca EKLEME)
Dayanak: Kişisel Sağlık Verileri Hakkında Yönetmelik md. 6/2 (ç) yatış ve (d) acil servis halleri; md. 6/3'e göre bu iki halde hastanın güvenlik ayarı (engel) uygulanmaz. Beyan süresince hekim, tedavi ilişkisi olmayan ya da kendisini engellemiş hastanın kaydını görür. **Sentetik akademik modeldir; gerçek acil erişim yetkisi değildir.**
- `POST /api/hekim/acil-erisim` gövde `{"tc": "...", "gerekce": "acil_servis" | "yatis"}` (yalnızca hekim; T.C. yalnızca gövdede, serbest metin gerekçe ALINMAZ) → `200 {id, hasta_id, doktor, sicil, gerekce, gerekce_metni, amac, politika_asimi, baslangic, bitis, sonlandirma, uyari}`. `amac` HL7 v3 ActReason (`acil_servis` → `ETREAT`, `yatis` → `TREAT`), `politika_asimi` = `BTG`. Süre üst sınırı 12 saat (taburcu bilgisi tutulmadığı için prototip varsayımı). Aynı hasta için açık beyan varsa AYNI beyan döner, süre uzamaz. Tıbbi veri dönmez.
  Hatalar: `403` hekim girişi yok / vefat · `404` numara kayıtlı değil · `422` T.C. 11 hane değil ya da gerekçe listede yok · `429` aynı hekim bir saatte 10 deneme (bulunamayan numaralar dahil; `Retry-After: 3600`).
- `GET /api/hekim/acil-erisim` → hekimin şu an açık beyanları (aynı alanlar).
- `DELETE /api/hekim/acil-erisim/{hasta_id}` → `204`; hekim beyanı süresi dolmadan kapatır. Açık beyan yoksa `404`.
- **Etkisi:** açık beyan varken `veri_yetkisi` ilişki ve engel kontrolünü atlar; `POST /api/hekim/hasta-ara` de hastayı bulur. Beyan kapanınca ya da süresi dolunca eski kurallar geri gelir.
- **Denetim:** beyan süresindeki her başarılı erişim `hekim_islem_kaydi`'na `neden = acil_erisim` ile yazılır (`acil_erisim_baslat`, `acil_erisim_bitir` dahil). Reddedilen beyan denemeleri hasta kimliği OLMADAN `reddedildi_acil_erisim_baslat` olarak yazılır. Hasta, `GET /api/denetim/{kisi_id}` içindeki `acil_erisimler[]` ve `neden` alanıyla görür; arayüz bu bakışları "acil durum gerekçesiyle" diye işaretler.
