# Sentetik veri için gerçek istatistik kaynakları

Bu projede **gerçek kişi verisi kullanılmaz.** Resmi kurumların yayımladığı
**toplu oranlar** alınır; Faker ile üretilen 10.000 sahte kişiye bu oranlar
uygulanır. (Araştırma tarihi: 10 Aralık 2026)

> ⚠️ Rakamların çoğu haber sitelerinden geldi. Rapora yazmadan önce resmi
> bültenden (data.tuik.gov.tr, veriportali.tuik.gov.tr) doğrulanmalı.

## 1. Nüfus — TÜİK ADNKS 2025 (31.12.2025)
| Değer | Oran | Fabrikada kullanımı |
|---|---|---|
| Toplam nüfus | 86.092.168 | — |
| Erkek / kadın | %50,02 / %49,98 | cinsiyet dağılımı |
| Ortanca yaş | 34,9 (E 34,2 / K 35,7) | yaş dağılımının ortası |
| 0-14 yaş | %20,4 | çocuk oranı (aile üyeleri) |
| 65+ yaş | %11,1 | yaşlı oranı |

## 2. Sağlık davranışları — TÜİK Türkiye Sağlık Araştırması 2025
| Değer | Oran | Not |
|---|---|---|
| Obezite (15+) | %21,8 (K %24,8 / E %18,7) | BKİ ≥ 30 |
| Her gün tütün kullanımı (15+) | %30,1 (E %42,9 / K %17,5) | |
| Hipertansiyon (son 12 ayda bildirilen) | %16,9 | **kişinin kendi beyanı**, tanı oranı değil |
| Diyabet (son 12 ayda bildirilen) | %11,9 | kendi beyanı |
| Fiziksel aktivite yapmayan | %86,6 | |

## 3. Hastalık sıklığı — TURDEP-II (2010, 26.499 yetişkin, 20+ yaş)
| Değer | Oran | Not |
|---|---|---|
| Diyabet | %13,7 (yaşa göre düzeltilmiş) / %16,5 (ham) | iki farklı hesap yöntemi |
| Hipertansiyon | %31,4 | ölçüme dayalı, beyandan yüksek |
| Obezite | %36 | |

**Karar önerisi:** Tanı oranı olarak TURDEP-II'yi (ölçüme dayalı), yaş/cinsiyet
ve sigara için TÜİK 2025'i kullan. Hipertansiyonun TÜİK'te %16,9, TURDEP'te
%31,4 olması çelişki değil: birçok kişi hastalığını bilmiyor → "teşhis
edilmemiş" grubu da simüle edilebilir.

## 3a. Yaş grubuna göre hastalık oranları — Sağlık Bakanlığı / DSÖ STEPS 2017 ✅ resmi rapor
"Türkiye Hanehalkı Sağlık Araştırması: Bulaşıcı Olmayan Hastalıkların Risk Faktörleri Prevalansı, 2017"
(T.C. Sağlık Bakanlığı + Dünya Sağlık Örgütü, STEPS yöntemi; 15+ yaş; tansiyon, HbA1c, kolesterol **ölçülerek**).
PDF: https://cdn.who.int/media/docs/default-source/ncds/ncd-surveillance/data-reporting/turkey/who-turkey-risk-factors-a4_tr.08_10_2018.pdf
(2023 turu da var: hsgm.saglik.gov.tr/.../turkiye-hanehalki-saglik-arastirmasi-2023.pdf — 14.12.2026'da sunucu bağlantıyı kesti, sonra tekrar denenecek.)

| Hastalık (tanım) | 15-29 | 30-44 | 45-59 | 60-69 | 70+ | Toplam (E / K) | Kaynak |
|---|---|---|---|---|---|---|---|
| Diyabet (HbA1c ≥%6,5 veya AKŞ ≥126 veya ilaç) | 2,8 | 10,9 | 28,6 | 41,3 | 43,0 | 17,3 (16,3 / 18,3) | Grafik 44 |
| — erkek / kadın | 4,0 / 1,6 | 10,9 / 10,9 | 26,8 / 30,4 | 38,2 / 44,3 | 38,9 / 45,9 | | |
| Hipertansiyon (≥140/90 **veya ilaç**) | 11,2 | ~17* | ~38* | ~57* | 73,0 | 27,7 (26,1 / 29,3) | Grafik 36 + metin |
| Hipertansiyon, ilaçsız ölçülen yükseklik | 10,0 | 13,3 | 26,0 | 36,7 | 50,0 | 18,0 | Grafik 37 |
| Astım (doktor tanısı, ömür boyu) | 4,7 | 5,6 | 8,8 | 9,3 | 12,5 | 6,9 (5,0 / 8,7) | Grafik 23 |
| — erkek / kadın | 4,1 / 5,4 | 4,2 / 7,0 | 5,7 / 12,0 | 6,8 / 11,7 | 8,5 / 15,5 | | |
| Kalp krizi / kalp kaynaklı göğüs ağrısı / inme geçirmiş | 1,3 | 1,2 | 6,9 | 15,2 | 18,8 | 5,0 (5,2 / 4,8) | Grafik 20 |
| — erkek / kadın | 1,2 / 1,4 | 1,4 / 1,0 | 6,6 / 7,2 | 20,1 / 10,6 | 19,5 / 18,3 | | |
| KOAH (doktor tanısı) | 1,8 | | | | 8,6 | 3,6 (3,1 / 4,1) | Grafik 24 metni |
| Total kolesterol ≥190 **veya ilaç** | | | | | | 24,7 (20,9 / 28,5) | Grafik 45 |
| Total kolesterol ≥240 veya ilaç | | | | | | 8,0 (6,5 / 9,5) | Grafik 45 |
| Ortalama total kolesterol (mg/dl) E / K | 137,8 / 141,8 | 160,4 / 163,4 | 168,1 / 189,5 | 164,4 / 191,2 | 156,9 / 192,0 | 154,9 / 167,3 | Tablo 53 |

\* Raporda ilaç dahil tansiyonun yalnızca uç yaş grupları (11,2 → 73,0) ve toplamı (27,7) yazılı; ara değerler
ilaçsız eğriyle (Grafik 37) aynı şekilde artacak biçimde **türetildi**. Kolesterolün yaş dağılımı da yaş
ortalamalarından (Tablo 53) türetilecek. Rapora "türetilmiş" diye yazılmalı.

Notlar:
- STEPS 2017, TURDEP-II (2010) ile uyumlu: diyabet 17,3 vs 16,5 (ham). Tansiyon 27,7 (15+) vs 31,4 (20+).
- PDF metni pdftotext ile çıkarıldı; grafik değerleri metin akışından okundu (rakamlar rapor metnindeki toplamlarla tutarlı).

## 3c. Kolon kanseri, tiroit, kemik erimesi
| Hastalık | Değer | Kaynak | Güven |
|---|---|---|---|
| Kolorektal kanser | 2024'te 21.172 yeni vaka (E 12.463 / K 8.709); **5 yıllık prevalans 63.009 kişi = yüz binde 72,0** | GLOBOCAN 2024 Türkiye bilgi kartı (gco.iarc.who.int, 792-turkiye-fact-sheet.pdf) — PDF'ten okundu | ✅ birincil |
| Kolorektal kanser yaş dağılımı | Sıklık 65-75 yaşta tepe yapar; vakaların büyük kısmı 50+ | Sağlık Bakanlığı sunumu (N. Özgül, kanser.org) — arama özetinden | ⚠️ ikincil |
| Hipotiroidi (aşikar) | %0,1–2 | TEMD Tiroid Kılavuzu (Turkish J Fam Phys 2017 makalesinde alıntı) — arama özetinden | ⚠️ ikincil |
| Subklinik hipotiroidi | %4–8,5 (genel); 60 yaş üstü kadınlarda ~%20 | TEMD (aynı alıntı) + AYBÜ/Ankara Şehir Hst. yayını — arama özetinden | ⚠️ ikincil |
| Klinik hipotiroidi | Genel toplumda %1,4 | İstanbul Üniv. yayını — arama özetinden | ⚠️ ikincil |
| Osteoporoz (50+ yaş) | **Erkek %7,5 / Kadın %12,9** | FRACTURK (Tüzün ve ark., Osteoporos Int 2012; 26.424 kişi, 50+) — TEMD Osteoporoz Kılavuzu 2025 ve 3 ayrı yayında aynı rakam | ⚠️ ikincil ama tutarlı |
| 50 yaşında kalan ömür boyu kalça kırığı riski | Erkek %3,5 / Kadın %14,6 | FRACTURK özeti (Springer/PubMed arama özeti) | ⚠️ ikincil |

Erişilemeyenler (14.12.2026): TEMD tiroit kılavuzu PDF'i (>10 MB), Springer (giriş istiyor), PubMed
(robot doğrulaması), Sağlık Bakanlığı kanser istatistikleri PDF'i (sunucu bağlantıyı kesti).
Raporda ⚠️ satırlar kullanılacaksa asıl makaleden (üniversite kütüphanesi erişimiyle) kontrol edilmeli.

## 3d. Hayatta kalma ve yaş yapısı — TÜİK Hayat Tabloları 2022-2024
Kalan ömür (TÜİK, bülten özeti): 30 yaş E 47,5 / K 52,3 yıl; 65 yaş E 16,3 / K 19,6 yıl; doğuşta E 75,5 / K 80,7.
Yaş yaş tablo bulunamadığı için **Gompertz ölüm yasası** (S(x) = exp(−a/b·(e^{bx}−1))) bu iki yaşın
değerlerini birebir verecek şekilde ayarlandı: E a=2,525e-5 b=0,0998 · K a=8,188e-6 b=0,1085
(30 ve 65 yaş birebir; doğuşta ~1,5 yıl fazla çünkü bebek/genç ölümleri modelde yok → yalnızca 30+ yaşa uygulanır).
Vefat edenler soy ağacında kalır (`kisi.vefat`, FHIR `deceasedBoolean`), nüfus ve kalibrasyon yalnızca yaşayanlarla yapılır.

Sonuç (yaşayan ~10.000 kişi): 0-14 %21,4 (TÜİK %20,4) · 15-64 %65,7 (%68,5) · 65+ %12,9 (%11,1) · ortanca 36 (34,9).
Kalan ~3 puanlık fark yapısal: 3 kuşaklık ailelerde genç ve yaşlı uçlar ağır basıyor. İstenirse ağırlıklandırma ile kapatılabilir.

## 3b. İsim ve soyadları — TÜİK Nüfus İstatistikleri Portalı 2025 ✅ resmi kaynaktan
Kaynak: https://nip.tuik.gov.tr (En Çok Kullanılan Soyisimler / En Çok Verilen Bebek İsimleri), 14.12.2026'da bakıldı.
| Değer | Kullanımı |
|---|---|
| İlk 30 soyadı ve kişi sayıları (Yılmaz 1.177.896 … Aktaş 222.711) | soyadı seçim ağırlığı |
| 2025 bebek isimleri ilk 20 (E: Alparslan, Göktuğ, Metehan… / K: Alya, Defne, Gökçe…) | 2010 sonrası doğanlar |
| Eski kuşaklar | Portal yıl bazında isim tablosunu 2018'den beri veriyor → dönem eğilimiyle derlendi |
Kod: `backend/veri/isimler.py`. İsimler doğum dönemine göre seçilir (90 yaşında "Defne" çıkmaz).

## 4. Yapılacaklar (veri fabrikası)
- [ ] Yaş, cinsiyet → TÜİK 2025 oranları
- [ ] Hastalık olasılığı yaşa göre artsın (yaş grubu kırılımlı oran bulunursa onu kullan)
- [ ] Hastalıklar birbirini etkilesin: obezite → diyabet ve tansiyon olasılığı ↑
- [ ] Aile: 1. derece akrabada hastalık varsa olasılık ↑
- [ ] Demo kişiler (SNT-0045, SNT-0082, SNT-0101…0113, SNT-0201…0208) sabit kalsın
- [ ] Eksik: yaş grubuna göre ayrıntılı oranlar, kolesterol, astım → bulunacak

## Kaynaklar
- TÜİK Türkiye Sağlık Araştırması 2025 (haber özeti): https://www.saglikaktuel.com/haber/tuik-arastirmasi-turkiyede-obezite-ve-sigara-kullanimi-artista-107472.htm
- TÜİK sağlık verileri yorumu: https://medimagazin.com.tr/guncel/tuikin-saglik-verileri-ne-anlatiyor-120532
- TURDEP-II sonuçları (İstanbul Tıp Fakültesi): https://cdn.istanbul.edu.tr/statics/istanbultip.istanbul.edu.tr/wp-content/uploads/attachments/021_turdep.2.sonuclarinin.aciklamasi.pdf
- TURDEP-II makale (Eur J Epidemiol 2013): https://link.springer.com/article/10.1007/s10654-013-9771-5
- TÜSEB bulaşıcı olmayan hastalıklar: https://files.tuseb.gov.tr/tuhke/files/yayinlar/2024-11-29-07-03-06.pdf
- ADNKS 2025 nüfus: https://www.cnbce.com/veriler/turkiyenin-nufusu-belli-oldu-kentlesme-derinlesti-ortanca-yas-yukseldi-turkiyenin-nufusu-ne-kadar-turkiye-ortalama-yas-kac-h24622
- ADNKS 2025 nüfus: https://www.ekonomigazetesi.com/ekonomi/turkiyenin-nufusu-86-milyon-92-bin-168-72084
