# Karar destek kuralları ve kaynakları

Kod: `ml/karar_destek.py` (backend, canlı mod) ve `frontend/js/mock-data.js` (çevrimdışı demo; yalnızca ilaç birliktelikleri). Küçük bir demo kural setidir: uyarı çıkmaması ilacın güvenli olduğu anlamına gelmez. Kurallar klinik olarak doğrulanmamıştır; tanı ya da tedavi önerisi değildir.

## Böbrek işlevi (eGFR)

- **Eşitlik:** CKD-EPI 2021, ırk katsayısız (Inker ve ark., N Engl J Med 2021;385:1737; NKF-ASN önerisi): eGFR = 142 × min(Kr/κ, 1)^α × max(Kr/κ, 1)^−1,200 × 0,9938^yaş × 1,012 [kadın]; κ = 0,7 (kadın) / 0,9 (erkek), α = −0,241 (kadın) / −0,302 (erkek). Kreatinin mg/dL.
- **Kod ve birim:** LOINC 98979-8, mL/dk/1,73 m². Kategoriler KDIGO G1 (≥90), G2 (60–89), G3a (45–59), G3b (30–44), G4 (15–29), G5 (<15); kategori yuvarlanmış değerden verilir.
- **Sınırlar:** Son kreatinin ölçümü ve **analiz tarihindeki yaş** kullanılır (bir yıllık fark eGFR'yi yaklaşık %0,6 değiştirir). 18 yaş altında, yaş ya da cinsiyet bilinmiyorsa hesaplanmaz. Tek ölçümdür; KBH tanısı için 3 aydan uzun süren bozukluk ve albüminüri gerekir, bu ikisi değerlendirilmez.
- **Veri notu:** Sentetik veride kreatinin 0,4–1,52 mg/dL aralığındadır; yaşayan 7.871 kişide eGFR en düşük G3a'dır (G1 5.039, G2 2.715, G3a 117). eGFR <45 kuralları bu yüzden yalnızca birim testleriyle sınanır (`backend/tests/test_ilac_bobrek.py`); veri bu kurallar tetiklensin diye değiştirilmedi.

## İlaç kuralları

| id | Koşul | Düzey | Kaynak |
|---|---|---|---|
| `ace-k`, `arb-k` | ACE inhibitörü ya da ARB + potasyum takviyesi | Orta | ACEi: önceki demo kuralı; ARB: valsartan prospektüsü (Novartis, 4/2021) 7.1 |
| `cift-ras` | ACE inhibitörü + ARB | Yüksek | Valsartan prospektüsü 7.3: hipotansiyon, hiperkalemi, böbrek işlevinde bozulma; kaçının |
| `bobrek` | ACE inhibitörü ya da ARB | Orta | Kreatinin, eGFR, K+ izlemi; eGFR biliniyorsa klinik metne eklenir |
| `nsaii-tansiyon` | NSAİİ + (ACEi/ARB ya da I10) | Yüksek | Valsartan prospektüsü 7.2 (ARB için); ACEi için önceki demo kuralı |
| `uclu-bobrek` | NSAİİ + ACEi/ARB + diüretik (tiyazid, kıvrım ya da spironolakton) | Yüksek | Lapi ve ark., BMJ 2013;346:e8525: akut böbrek hasarı hız oranı 1,31 (1,12–1,53); ilk 30 gün 1,82 (1,35–2,46); ikili birlikteliklerde artış yok (diüretik + NSAİİ 1,02; ACEi/ARB + NSAİİ 0,89). Çalışma diüretikleri alt sınıflara ayırmaz; **spironolaktonun dahil edilmesi varsayımdır** ve metinde yazılır |
| `asa-nsaii` | NSAİİ + asetilsalisilik asit | Orta | FDA: ibuprofen düşük doz aspirinin antiplatelet etkisini azaltabilir; hızlı salımlı aspirinden en az 30 dk sonra ya da 8 saat önce. Zamanlama yalnızca ibuprofen ve ≤325 mg aspirin için yazılır; kanama riski hepsinde |
| `k-tutucu` | Spironolakton + (ACEi, ARB, K+ takviyesi, NSAİİ) → Yüksek; yalnızca eGFR ≤50 → Orta | Yüksek/Orta | Aldactone prospektüsü (Pfizer, 9/2023): bu ilaçlarla ve böbrek işlevi bozukluğunda hiperkalemi; eGFR 30–50'de 25 mg gün aşırı başlamak düşünülmeli |
| `metformin-bobrek` | Metformin + eGFR <30 | Yüksek | FDA 2016 (kontrendike); ADA–KDIGO 2022 Tablo 4 |
| `metformin-bobrek` | Metformin + eGFR 30–44 | Orta | ADA–KDIGO 2022 uzlaşı raporu (Kidney Int 2022;102:974): doz en çok 1000 mg/gün; KDIGO uygulama noktası 4.1.3; FDA 2016: bu aralıkta yeni başlanması önerilmez |
| `metformin-bobrek` | Metformin + eGFR 45–59 | Düşük | ADA–KDIGO 2022: eGFR <60 olunca izlem 3–6 ayda bir; hipoperfüzyon/hipoksemi riski olanlarda doz azaltmayı düşünün |
| `metformin-egfr-izlem` | Metformin + kreatinin kaydı yok ya da son ölçüm 12 aydan eski | Düşük | ADA–KDIGO 2022: KBH'de eGFR en az yılda bir |
| `alerji`, `alerji-cakisma`, `antibiyotik`, `nsaii-astim`, `beta-astim` | (değişmedi) | | Önceki demo kural seti |

İlaç grupları ad desenleriyle bulunur (`ILAC_GRUPLARI`): `-pril` ACEi, `-sartan` ARB, tiyazid/furosemid/torasemid/indapamid/klortalidon diüretik, spironolakton potasyum tutucu, asetilsalisilik asit/aspirin ASA, metformin. Kombinasyon tabletler (ör. valsartan + hidroklorotiyazid) tek gruba düşer; bu bir sınırlılıktır.

Çevrimdışı demo (`mock-data.js`) eGFR hesaplamaz; ARB, üçlü kombinasyon ve spironolakton + NSAİİ kurallarını backend ile aynı metinle uygular (`frontend/tests/ilac_uyari_testi.js`).
