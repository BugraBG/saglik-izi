# Teslim raporu — 2. denetim sonrası iyileştirme (18.12.2026)

> ## ⚠ TARİHSEL BELGE — güncel durumu yansıtmaz
> Bu rapor **önceki bir proje aşamasına** aittir ve aşağıdaki içerik **yazıldığı tarihte (18.12.2026)** geçerliydi; sonradan güncellenmemiştir.
> - İçindeki test sayıları (ör. 156 geçti / 1 atlandı) ve özellik/eksik durumları o tarihteki durumdur. Sonraki paketlerle (SHAP arayüzü, test izolasyonu, akademik belgeler, FHIR iyileştirmeleri, erişim kayıtları/onay geçmişi, hekim–hasta tedavi ilişkisi, T.C. aramasının POST'a taşınması) değişmiştir.
> - Güncel durum için ana `README.md` ve `docs/akademik/` belgeleri esas alınmalıdır; nihai değerlendirme raporu proje sahibi tarafından ayrıca sunulmuştur.
> - Aşağıda geçen yedek konumları o günkü yerleşimdir; yedeklerin güncel klasörü masaüstündeki `yedekler\Saglik-Izi-Yedekler` yoludur.
> - Eski teknik anlatım ve tarihsel bulgular bilerek olduğu gibi korunmuştur.

> Tüm veriler sentetiktir; sistem klinik olarak doğrulanmamış bir prototiptir. Orijinal klasöre dokunulmadı; `.env`, `.joblib`, `ozet.json`, `docs/model-sonuclari.md` değişmedi (sha256 doğrulandı).

## Veritabanı ve yedekler
- `Saglik-Izi-Yedekler` (masaüstü; klasör yoktu, oluşturuldu): `asama1_saglik_izi_dev_*.dump` (pg_dump -Fc, 2,3 MB, `pg_restore -l` ile okunabildiği doğrulandı), `asama2_kod_*.zip`, `asama8_kod_*.zip`. **Eksik:** Aşama 3–7 için ayrı ayrı tarihli kod yedeği alınmadı (kod yedeği yalnızca Aşama 2 başı ve sonda).
- Testlerin yazdığı tablolar: `hekim_islem_kaydi`, `onay_gecmisi`, `erisim_kaydi` (ekleme), `aile_katilimi`/`aile_tedavi_onayi`/`erisim_engeli`/`tani.dogrulama` (geçici, geri alınır).
- `saglik_izi_dev`'de 5 açık oturum olduğundan `CREATE DATABASE ... TEMPLATE` reddedildi; **dump'tan `pg_restore` ile `saglik_izi_test_dev`** oluşturuldu (ad `_dev` ile bitmeli kuralı için). Tüm testler, ML değerlendirmesi ve canlı duman testi **yalnızca bu kopyada** çalıştı. `saglik_izi_dev` sayıları: hekim_islem_kaydi 133, onay_gecmisi 34, erisim_kaydi 12 → test öncesiyle aynı (kalıcı değişiklik yok).
- Test kopyasında kalıcı fark: hekim_islem_kaydi 133→319, onay_gecmisi 34→55, erisim_kaydi 12→22 ve **SNT-0045 `aile_katilimi` = false** (canlı duman testi bunu bırakıyor; dev'de etkisi yok).
- Çalıştırma: `backend\test_calistir.ps1` (UTF-8, DATABASE_URL yalnızca süreçte değişir).

## Aşama özeti
| Aşama | Değişen dosyalar | Değişiklik / gerekçe | Test | Kalan |
|---|---|---|---|---|
| 1 | `backend/test_calistir.ps1` (yeni) | Yedek + ayrı test DB, UTF-8 koşucu | pg_dump/restore doğrulandı | — |
| 2 Y1 | `app/denetim.py`, `kimlik.py`, `main.py`, `gecmis_api.py`, `frontend/js/gecmis-ui.js`, `tests/test_erisim_kaydi.py` (yeni), `test_gecmis.py` | FHIR Condition/Medication/Allergy/Observation/Patient + soyağacı okumaları `hekim_islem_kaydi`'na (`fhir_*`, `soyagaci`); engelli hekim denemesi `engellendi_*`. **Şema değişmedi** (`islem` serbest metin). Yetkisiz/401/başka birey kaydedilmez; içerik ve `code` parametresi yazılmaz. Mevcut `test_gecmis` “reddedilen kayıt yok” iddiası, yeni gerekliliğe göre “yalnızca engellendi_* yazılır” olarak güncellendi | 6+ yeni test | Hekim erişim gerekçesi alanı yok; Patient ayrıca `erisim_kaydi`'na yazılır (hasta listesi için, ayrı tablo) |
| 3 Y2 | `ml/degerlendirme_ek.py`, `docs/model-degerlendirme-ek.md`, `ml/degerlendirme/degerlendirme_ek.json` (yeni), `tests/test_degerlendirme_ek.py` | PR-AUC, Brier, kalibrasyon, 5 tohum, kat/tohum aralıkları + aile-kümeli bootstrap, tahlilli/tahlilsiz ablasyon, yaş+cinsiyet baseline, eşik tablosu, karar eğrisi. Modellere dokunmaz; betik sonunda korunan dosyaların sha256'sını doğrular | Tam koşu başarılı; 5 test | Bulgular aşağıda |
| 4 SHAP | `ml/tahmin.py`, `tests/test_shap_yonlu.py` | `hastalik_riskleri[].shap_faktorleri` (ilk 3 faktör: yön, log-odds katkı, büyüklük, pay, sınır notu). İşaret shap çıktısından; taban+Σ SHAP = ham model çıktısı ve XGBoost `pred_contribs` ile bağımsız doğrulandı | 8 test | Arayüzde gösterim eklenmedi (yalnızca API) |
| 5 FHIR | `app/fhir.py`, `main.py`, `tests/test_fhir_alanlari.py` | Condition: `recordedDate`, `recorder.display`, uzantılar; ön tanı → `provisional`. MedicationStatement: `effectivePeriod`. Veri yoksa alan yok | 15 test (1 atlandı: ilaç kaydı olmayan kişi) | `onsetDateTime`/`category` kaynakta veri olmadığı için **üretilmedi**; `differential` üretilmez; bundle `fullUrl`/profil yok |
| 6 Oturum | `app/kimlik.py`, `app/parola.py` (yeni), `tests/conftest.py`, `tests/test_oturum_guvenligi.py`, `docs/oturum-guvenligi.md` | Parola düz metin değil (PBKDF2, ortam değişkeni, üretim kipinde kapalı), başarısız giriş kilidi (429), sicil sızdırmama, güvenli log | 15 test | Bellek içi sayaç/belirteç; MFA yok; demo parola özeti kodda duruyor |
| 7 Dok. | `docs/akademik/*` (8 dosya), `frontend/API-SOZLESMESI.md`, `README.md`, `backend/requirements-kilit.txt` | Ara Rapor farkları, ER+veri sözlüğü, mimari, üretim farkı, TRIPOD+AI, sınırlılıklar, tehdit modeli, KVKK | — | TRIPOD+AI maddeleri resmî listeyle birebir eşlenmedi (bölüm bazlı) |

## Aşama 3 bulguları (dürüst özet)
- 6 hedefin 3'ünde XGB−LR farkı ayırt edilemez; diyabet (+0,007) ve hiperlipidemide (+0,013) XGB lehine küçük, astımda (−0,021) LR lehine. XGBoost üstünlüğü kanıtlanmadı.
- Yaş+cinsiyet baseline: kardiyovasküler olayda XGB'den yalnızca 0,002 AUC geride; **astım ve hipotiroidide baseline XGB'den daha iyi**. Astım AUC ≈ 0,58–0,60, Brier referanstan ayırt edilemez.
- Tahlilli ablasyon sızıntıyı doğruluyor (diyabet 0,84 → 0,998); tahlilsiz tasarım doğru.
- Tohum kararlılığı yüksek (AUC std ≤ 0,01). Kalibrasyon ve karar eğrisi ayrıntıları `docs/model-degerlendirme-ek.md` §7–9.
- Ara Rapor “tabakalı 5 kat” ↔ uygulama StratifiedGroupKFold (aile çakışması ölçülen 0) ve M'nin öğrenilmemesi belgelendi.

## Bütünleşik doğrulama (hepsi `saglik_izi_test_dev` üzerinde)
| Kontrol | Sonuç |
|---|---|
| Backend tam paket (`pytest`, son koşu) | **156 geçti, 1 atlandı, 0 başarısız** (44 sn) |
| FHIR / SHAP / erişim kaydı / oturum testleri | tamamı yukarıdaki paketin içinde geçti |
| ML değerlendirme betiği | tam koşu başarılı; korunan 7 dosya sha256 aynı |
| Frontend mock testi (`node frontend/tests/mock_gecmis_testi.js`) | 9/9 geçti; `gecmis-ui.js` sözdizimi OK |
| Canlı mod duman testi (uvicorn:8011 + test DB, `duman_testi`) | 49/49 geçti; yeni alanlar canlı doğrulandı (recordedDate, effectivePeriod, shap_faktorleri, denetim işlemleri) |
| Geriye dönük uyumluluk | Eski alanlar testle korunuyor (Condition/Medication eski alan kümeleri, `/api/analiz` mevcut alanları) |
| Başarısız test | Yok. Yol boyunca düzelttiğim hatalar: test DB adının `_dev` ile bitmesi gerekmesi (yeniden adlandırıldı), bir testin boş ilaç listesi varsayımı |

## Kalan eksikler (öncelik)
**P0**
- Yok (bilinen bloklayıcı hata yok).

**P1**
- Gerçek e-Devlet/hekim kimlik doğrulaması, TLS, kalıcı/merkezi oturum yok (yalnızca belgelendi).
- Sunucu tarafı veri silme/düzeltme (Ara Rapor “tek dokunuşla silme” iddiası) uygulanmadı.
- Hekim erişim gerekçesi / tedavi ilişkisi (break-glass) yok.
- Etiket ve kural katsayıları için hekim/eczacı incelemesi yapılmadı (Ara Rapor'da vaat ediliyor).

**P2**
- Yönlü SHAP arayüzde gösterilmiyor (yalnızca API).
- Veri tutarsızlığı: bir tanıda `tani.dogrulama=confirmed` iken `tani_kaydi.kesinlik=on_tani`; FHIR artık `provisional` döner, ancak ML/soyağacı kuralları hâlâ `tani.dogrulama`'ya bakar (tek kayıt, fark küçük).
- İlk onay durumu `onay_gecmisi`'nde yok; onay metni sürümü yok (O2).
- `ilac_donemi ↔ ilac` metin eşleşmesi (641 ilaç satırında dönem eşleşmesi yok → `effectivePeriod` verilmedi), DB düzeyi FK/CHECK yok.
- TRIPOD+AI listesi resmî madde numaralarıyla eşlenmeli; alt grup (adalet) analizi, dış doğrulama yok.
- `duman_testi` SNT-0045 onayını kapalı bırakıyor; sabit portta çalışıyor.
- Kod yedeği her aşamada alınmadı (yalnızca Aşama 2 ve 8).

**P3**
- Bundle `fullUrl`, CapabilityStatement, `application/fhir+json` içerik türü; `/docs` kapatma; `requirements.txt` kilidi yalnızca `requirements-kilit.txt` olarak eklendi (asıl dosya değişmedi).
- Uçtan uca (Playwright) frontend testi, kullanılabilirlik (SUS) çalışması.
