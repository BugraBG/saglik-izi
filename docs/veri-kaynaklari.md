# Sentetik veri: kaynaklar, yöntem ve varsayımlar

Bu projede **gerçek kişi verisi kullanılmaz.** Resmi kurumların yayımladığı **toplu oranlar** alınır;
veri fabrikasının (`backend/veri/`) ürettiği sentetik kişilere bu oranlar uygulanır.
Son güncelleme: 14.12.2026.

**Güven düzeyleri** (her satırda belirtilir):
- **Birincil:** Rakam, kaynağın kendisinden (rapor/PDF/resmi portal) okundu.
- **İkincil:** Rakam, kaynağı alıntılayan başka yayınlardan okundu; asıl metne erişilemedi. Rapora yazmadan önce asıl metinden doğrulanmalı.
- **Haber:** Resmi kurumun açıkladığı rakam, haber sitesinden okundu.
- **Türetilmiş:** Kaynaktaki rakamlardan hesaplandı (yöntem yazılı).
- **Varsayım:** Kaynak bulunamadı; makul bir değer seçildi. Raporda varsayım olarak belirtilmeli.

---

## 1. Nüfus

### 1.1 Yaş ve cinsiyet — TÜİK ADNKS 2025 (31.12.2025) — *Haber*
| Değer | Oran |
|---|---|
| Toplam nüfus | 86.092.168 |
| Erkek / kadın | %50,02 / %49,98 |
| Ortanca yaş | 34,9 (E 34,2 / K 35,7) |
| 0-14 yaş | %20,4 |
| 65+ yaş | %11,1 |

### 1.2 Hayatta kalma — TÜİK Hayat Tabloları 2022-2024 — *Haber + Türetilmiş*
Kalan ömür: 30 yaşında E 47,5 / K 52,3 yıl; 65 yaşında E 16,3 / K 19,6 yıl; doğuşta E 75,5 / K 80,7.
Yaş yaş tablo bulunamadığı için **Gompertz ölüm yasası** S(x) = exp(−a/b·(e^{bx}−1)) bu iki yaşın kalan
ömrünü birebir verecek şekilde ayarlandı: E a=2,525e-5 b=0,0998 · K a=8,188e-6 b=0,1085. Doğuşta ~1,5 yıl
fazla verir (bebek/genç ölümleri modelde yok); bu yüzden yalnızca 30 yaş üstüne uygulanır.
Vefat edenler soy ağacında kalır (`kisi.vefat`, FHIR `deceasedBoolean`); nüfus istatistikleri ve kalibrasyon
yalnızca yaşayanlarla yapılır.

### 1.3 Sonuç: üretilen nüfus
| | Üretilen (yaşayan ~10.000) | TÜİK 2025 |
|---|---|---|
| 0-14 | %21,4 | %20,4 |
| 15-64 | %65,7 | %68,5 |
| 65+ | %12,9 | %11,1 |
| Ortanca yaş | 36 | 34,9 |

Kalan 2-3 puanlık fark yapısaldır: 3 kuşaklık ailelerde genç ve yaşlı uçlar ağır basar.
Sonuç: 15+ yaş **toplam** hastalık oranları, kaynaklardaki toplamlardan biraz yüksek çıkar (ör. tansiyon);
**yaş grubu × cinsiyet** oranları ise kaynaklarla örtüşür (bkz. 3).

### 1.4 İsim ve soyadı — TÜİK Nüfus İstatistikleri Portalı 2025 — *Birincil*
Kaynak: https://nip.tuik.gov.tr (En Çok Kullanılan Soyisimler / En Çok Verilen Bebek İsimleri).
| Değer | Kullanımı |
|---|---|
| İlk 30 soyadı ve kişi sayıları (Yılmaz 1.177.896 … Aktaş 222.711) | Soyadı seçim ağırlığı |
| 2025 bebek isimleri, ilk 20 (E: Alparslan, Göktuğ, Metehan… / K: Alya, Defne, Gökçe…) | 2010 sonrası doğanlar |
| Daha eski kuşakların isimleri | *Varsayım:* portal yıl bazında tabloyu 2018'den beri veriyor; dönemin yaygın isimlerinden derlendi |
| İlk 30 dışındaki 30 yaygın soyadı | *Varsayım:* TÜİK sayısı alınmadı; 30. sıranın altında sabit ağırlık |

Kod: `backend/veri/isimler.py`.

---

## 2. Risk etkenleri — TÜİK Türkiye Sağlık Araştırması 2025 — *Haber*
| Değer | Oran | Not |
|---|---|---|
| Obezite (15+) | %21,8 (K %24,8 / E %18,7) | BKİ ≥ 30 |
| Her gün tütün kullanımı (15+) | %30,1 (E %42,9 / K %17,5) | |
| Hipertansiyon (son 12 ayda bildirilen) | %16,9 | Kişinin kendi beyanı; tanı/ölçüm oranı değil |
| Diyabet (son 12 ayda bildirilen) | %11,9 | Kendi beyanı |

Fabrikada sigara ve obezite bu oranlarla üretilir (üretilen: sigara %30,0, obezite %21,8).

---

## 3. Hastalık oranları (yaş grubu × cinsiyet)

### 3.1 STEPS 2017 — *Birincil*
"Türkiye Hanehalkı Sağlık Araştırması: Bulaşıcı Olmayan Hastalıkların Risk Faktörleri Prevalansı, 2017"
(T.C. Sağlık Bakanlığı + Dünya Sağlık Örgütü, STEPS yöntemi; 15+ yaş; tansiyon, HbA1c, kolesterol **ölçülerek**).
PDF: https://cdn.who.int/media/docs/default-source/ncds/ncd-surveillance/data-reporting/turkey/who-turkey-risk-factors-a4_tr.08_10_2018.pdf
PDF metni pdftotext ile çıkarıldı; grafik değerleri metin akışından okundu ve rapordaki toplamlarla karşılaştırıldı.
(2023 turu: hsgm.saglik.gov.tr/.../turkiye-hanehalki-saglik-arastirmasi-2023.pdf — 14.12.2026'da sunucu bağlantıyı kesti.)

| Hastalık (tanım) | 15-29 | 30-44 | 45-59 | 60-69 | 70+ | Toplam (E / K) | Kaynak |
|---|---|---|---|---|---|---|---|
| Diyabet (HbA1c ≥%6,5 veya AKŞ ≥126 veya ilaç) E / K | 4,0 / 1,6 | 10,9 / 10,9 | 26,8 / 30,4 | 38,2 / 44,3 | 38,9 / 45,9 | 17,3 (16,3 / 18,3) | Grafik 44 |
| Hipertansiyon, ilaçsız ölçülen ≥140/90 | 10,0 | 13,3 | 26,0 | 36,7 | 50,0 | 18,0 | Grafik 37 |
| Hipertansiyon, ölçülen ≥140/90 **veya ilaç** | 11,2 | *16,0* | *33,5* | *50,5* | 73,0 | 27,7 (26,1 / 29,3) | Grafik 36 + metin |
| Astım (doktor tanısı, ömür boyu) E / K | 4,1 / 5,4 | 4,2 / 7,0 | 5,7 / 12,0 | 6,8 / 11,7 | 8,5 / 15,5 | 6,9 (5,0 / 8,7) | Grafik 23 |
| Kalp krizi / kalp kaynaklı göğüs ağrısı / inme E / K | 1,2 / 1,4 | 1,4 / 1,0 | 6,6 / 7,2 | 20,1 / 10,6 | 19,5 / 18,3 | 5,0 (5,2 / 4,8) | Grafik 20 |
| KOAH (doktor tanısı) | 1,8 | | | | 8,6 | 3,6 (3,1 / 4,1) | Grafik 24 metni |
| Total kolesterol ≥190 veya ilaç | | | | | | 24,7 (20,9 / 28,5) | Grafik 45 |
| Ortalama total kolesterol (mg/dl) E / K | 137,8 / 141,8 | 160,4 / 163,4 | 168,1 / 189,5 | 164,4 / 191,2 | 156,9 / 192,0 | 154,9 / 167,3 | Tablo 53 |
| Ortalama açlık trigliserid (mg/dl) E / K | 109,9 / 87,7 | 137,1 / 112,2 | 143,1 / 145,8 | 144,0 / 141,4 | 116,4 / 135,6 | 129,0 / 116,7 | Tablo 55 |
| Ortalama HbA1c (%) E / K | 5,5 / 5,4 | 5,7 / 5,7 | 6,3 / 6,3 | 6,8 / 6,5 | 6,4 / 6,6 | 5,9 (her iki cinsiyet: 5,5 · 5,7 · 6,3 · 6,7 · 6,5) | Tablo 51 |
| Açlık kan şekeri | Ortalama 97,8 mg/dl (E 96,2 / K 99,3); %7,9'unda 110–126 | | | | | | Bulgular metni |

*Türetilmiş:* İlaç dahil hipertansiyonun ara yaş grupları (italik). Raporda yalnızca uçlar ve toplam var. Yöntem:
oran = ilaç dahil / ilaçsız; uçlarda 1,12 ve 1,46, arada doğrusal. Sağlama: TÜİK 15+ yaş paylarıyla
(yaklaşık %27/30/23/11/9) ağırlıklı toplam %27,7 = raporun toplamı. Kod: `backend/veri/hedefler.py`.

### 3.2 Diğer kaynaklar
| Hastalık | Değer | Kaynak | Güven |
|---|---|---|---|
| Kolorektal kanser | 2024: 21.172 yeni vaka (E 12.463 / K 8.709); 5 yıllık prevalans 63.009 kişi = yüz binde 72,0 | GLOBOCAN 2024 Türkiye bilgi kartı (gco.iarc.who.int, 792-turkiye-fact-sheet.pdf) | Birincil |
| Kolorektal kanser yaş dağılımı | 65-75 yaşta tepe; vakaların çoğu 50+ | Sağlık Bakanlığı sunumu (N. Özgül, kanser.org) | İkincil |
| Osteoporoz (50+) | E %7,5 / K %12,9 | TEMD Osteoporoz ve Metabolik Kemik Hastalıkları Kılavuzu 2025, bölüm 1.1: "FRAKTÜRK çalışmasına göre ... osteoporoz prevalansı kadınlarda %12,9, erkeklerde ise %7,5". **Çelişki:** FRACTURK'ün özgün yayını (Tüzün ve ark., Osteoporos Int 2012; 26.424 kişi) ve IOF Türkiye profili kadınlarda femur boynu için ~%33 bildirir; erkek rakamı (~%7,5–8) uyumludur. Sentetik veride TEMD rakamı kullanıldı; osteoporoz model hedefi değildir, yalnızca aile öyküsü kodu (M80/M81) olarak girer | İkincil (çelişkili) |
| 50 yaşında kalan ömür boyu kalça kırığı riski | E %3,5 / K %14,6 | FRACTURK özeti | İkincil |
| Aşikar hipotiroidi | %0,1–2 | TEMD Tiroid Kılavuzu (alıntı) | İkincil |
| Subklinik hipotiroidi | %4–8,5; 60 yaş üstü kadınlarda ~%20 | TEMD (alıntı) | İkincil |

Erişilemeyen asıl metinler (14.12.2026): TEMD tiroit kılavuzu PDF (>10 MB), Springer (giriş gerekli),
PubMed (robot doğrulaması), Sağlık Bakanlığı Türkiye Kanser İstatistikleri PDF (sunucu bağlantıyı kesti).

### 3.3 Fabrikada kullanılan hedefler ve varsayımlar
Kod: `backend/veri/hedefler.py`. Fabrika, yaşayan nüfusta her yaş grubu × cinsiyet hücresini bu hedeflere
yinelemeli oransal kalibrasyonla oturtur (aile, obezite ve sigara çarpanları oranları kaydırdığı için).
| Hastalık (ICD-10) | Hedef | Varsayım |
|---|---|---|
| Hipertansiyon (I10) | STEPS ilaç dahil, yaş × cinsiyet | Ara yaş grupları türetilmiş (3.1) |
| Tip 2 diyabet (E11) | STEPS Grafik 44 | — |
| Astım (J45.9) | STEPS Grafik 23 | 15 yaş altı %5 (*varsayım*: STEPS 15 yaş altını kapsamaz) |
| Hiperlipidemi (E78.5) | Toplam STEPS (E 20,9 / K 28,5); yaş şekli Tablo 53 ortalamalarından (ortalama − 120) | Yaş şekli *türetilmiş* |
| Geçirilmiş kalp krizi (I25.2) | STEPS Grafik 20 × 0,5 | *Varsayım:* STEPS kalp krizi + göğüs ağrısı + inmeyi birlikte sayar |
| Kolon kanseri (C18) | Tüm nüfusta yüz binde 72; E/K oranı yeni vakalardan | Yaş şekli *varsayım* |
| Osteoporoz (M81) | 50+ E %7,5 / K %12,9 (TEMD 2025; kadın rakamı özgün FRACTURK yayınıyla çelişir, bkz. yukarı) | Yaş şekli *varsayım* |
| Hipotiroidi (E03.9) | Yalnızca aşikar (ilaç başlanan): 15+ E %0,8 / K %3,2 (~%2) | Kadın/erkek oranı ve yaş şekli *varsayım* |
| Aile etkisi | Anne/babada aynı hastalık varsa olasılık × 1,5–2,2 | *Varsayım* |
| Obezite / sigara etkisi | Obez: diyabet ve tansiyon × 2, kolesterol × 1,3; sigara: kalp krizi × 2 | *Varsayım* |

Nadir hastalıklarda (kolon kanseri ~10 kişi) küçük yaş gruplarında sapma rastlantısaldır; toplam hedefe yakındır.

### 3.4 Teşhis edilmemiş hastalık — STEPS 2017 — *Birincil + Türetilmiş*
Yukarıdaki hipertansiyon ve diyabet hedefleri **gerçek** hastalığı (ölçüm VEYA ilaç) temsil eder. Bu kişilerin
yalnızca bir kısmı doktordan tanı almıştır:
| | Tanı almış (beyan) | Gerçek (ölçüm/ilaç) | Teşhis oranı | Kaynak |
|---|---|---|---|---|
| Hipertansiyon E / K | %12,3 / %20,0 | %26,1 / %29,3 | %47 / %68 | Grafik 16 + 36 |
| Diyabet E / K | %7,6 / %10,6 | %16,3 / %18,3 | %47 / %58 | Grafik 17 + 44 |

Teşhis edilmemiş kişinin tanı kaydı ve ilacı yoktur; tahlilleri tedavisiz hastalığı gösterir (diyabette HbA1c ≥6,5
ve açlık şekeri ≥126; tansiyonda ≥140/90). "Gerçekte kim hasta" bilgisi `gizli_hastalik` tablosunda tutulur;
**hiçbir API uç noktası bu tabloyu döndürmez** (yalnızca yapay zekâ modelinin değerlendirilmesi için).
*Varsayım:* teşhis oranı yaştan bağımsız alındı (raporda yaş kırılımı yok).
Üretilen teşhis oranları: tansiyon E %47,0 / K %70,0; diyabet E %48,4 / K %58,2.

---

## 4. Tahliller
Kod: `backend/veri/tahliller.py`, tanımlar `backend/app/testler.py` (LOINC kodları loinc.org kayıtlarıyla
karşılaştırıldı; birimler UCUM).
| Kural | Dayanak |
|---|---|
| Tahliller **gerçek** hastalığa göre üretilir (teşhis edilmemiş olanlar dahil; ilaçları olmadığı için değerleri yüksek kalır) | 3.4 |
| Tansiyon hastası tedavisiz ≥140/90, ilaçla düşer; hastalığı yoksa <140/90 | Tanı eşiği |
| Diyabet: HbA1c ≥6,5, ilaçla ~7; diyabeti yoksa <6,5 | Tanı eşiği; ortalamalar STEPS Tablo 51 |
| Açlık şekeri: diyabeti yoksa <126 (ortalama ~93); diyabette ortalama şekerin (ADAG: 28,7×HbA1c − 46,7) 15 mg/dl altı | Tanı eşiği; −15 mg/dl *varsayım* |
| Total kolesterol: hiperlipidemide ≥190, statinle düşer; yoksa <190, ortalama STEPS Tablo 53 | Tanı eşiği (STEPS ile aynı) |
| Trigliserid ortalaması | STEPS Tablo 55 |
| LDL = TK − HDL − TG/5 | Friedewald formülü (LOINC 13457-7 "hesaplanan LDL") |
| HDL ortalaması E 41 / K 51 | STEPS (E 40,5 / K 51,2) |
| TSH: hipotiroidide yüksek, levotiroksinle normale iner | Klinik bilgi |
| Ramipril/valsartan potasyumu, statin ALT'yi hafif yükseltir | Bilinen yan etkiler; büyüklükler *varsayım* |
| D vitamini ortalaması 16-18 ng/ml | *Varsayım* (kaynaklı Türkiye dağılımı eklenmedi) |

Üretilen değerlerin kontrolü (14.12.2026): gerçekte diyabeti olmayanlarda açlık şekeri ≥126 oranı %0;
teşhis edilmemiş diyabetlilerin %97'sinde HbA1c ≥6,5 ve hepsinde açlık şekeri ≥126; teşhis edilmemiş tansiyon
hastalarının %91'inde ilk ölçüm ≥140 (kalanı ölçüm dalgalanması); 110–126 arası %6,4
(STEPS %7,9); trigliserid yaş × cinsiyet ortalamaları STEPS'ten en çok 7,3 mg/dl farklı; HbA1c yaş grubu
ortalamaları STEPS'ten en çok 0,28 puan farklı (en büyük fark 70+ grubunda); HDL E 41,1 / K 51,1 (STEPS 40,5 / 51,2).

---

## 5. Hukuki not — KVKK
KVKK md. 6/3-(e) (2/3/2024 tarih ve 7499 sayılı Kanun ile değişik): sağlık verileri; kamu sağlığının korunması,
koruyucu hekimlik, tıbbi teşhis, tedavi ve bakım hizmetleri ile sağlık hizmetlerinin planlanması, yönetimi ve
finansmanı amacıyla, **sır saklama yükümlülüğü altındaki kişiler veya yetkili kurum ve kuruluşlar tarafından**
işlenebilir (açık rıza md. 6/3-(a)'daki ayrı bir işleme şartıdır). Kaynak: mevzuat.gov.tr (6698 sayılı Kanun).
Projede tüm veri sentetik olduğundan kişisel veri işlenmez; bu not, hekim erişimi tasarımının gerekçesi içindir.
Uygulanan tasarım (ekip kararı, 14.12.2026): e-Nabız modeli — hekim hastanın kaydını onay beklemeden açar,
her açış hastanın "kayıtlarıma bakan doktorlar" listesine yazılır, hasta istediği hekimi engelleyebilir.
> **Tarihsel not:** Yukarıdaki karar 14.12.2026 tarihlidir ve o günkü tasarımı anlatır. Sonraki pakette (P5-01) hekim erişimi hastayla **aktif sentetik tedavi ilişkisine** bağlandı (ilişki yoksa 403; hasta engeli ilişkiye üstündür). Güncel davranış için `README.md` ve `frontend/API-SOZLESMESI.md` esas alınmalıdır.

---

## Kaynak bağlantıları
- STEPS 2017 (Sağlık Bakanlığı / DSÖ): https://cdn.who.int/media/docs/default-source/ncds/ncd-surveillance/data-reporting/turkey/who-turkey-risk-factors-a4_tr.08_10_2018.pdf
- GLOBOCAN 2024 Türkiye: https://gco.iarc.who.int/media/globocan/factsheets/populations/792-turkiye-fact-sheet.pdf
- TÜİK Nüfus İstatistikleri Portalı: https://nip.tuik.gov.tr
- TÜİK Hayat Tabloları 2022-2024 (bülten özeti): https://raporbulteni.substack.com/p/127-tuik-hayat-tablolar-2022-2024
- TÜİK Türkiye Sağlık Araştırması 2025 (haber): https://www.saglikaktuel.com/haber/tuik-arastirmasi-turkiyede-obezite-ve-sigara-kullanimi-artista-107472.htm
- ADNKS 2025 (haber): https://www.ekonomigazetesi.com/ekonomi/turkiyenin-nufusu-86-milyon-92-bin-168-72084
- TURDEP-II (karşılaştırma için): https://link.springer.com/article/10.1007/s10654-013-9771-5
- FRACTURK: https://pubmed.ncbi.nlm.nih.gov/21594756/
- KVKK (6698): https://www.mevzuat.gov.tr/mevzuat?MevzuatNo=6698&MevzuatTur=1&MevzuatTertip=5
- FHIR history-absent-reason: https://hl7.org/fhir/R4/valueset-history-absent-reason.html
