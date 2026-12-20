/* OTOMATİK ÜRETİLDİ: backend/veri/mock_gecmis_aktar.py. Elle düzenlemeyin. Tüm veriler SENTETİKTİR. */
window.SaglikIziGecmisVerisi = {
 "SNT-0045": {
  "gecmis": {
   "kisi_id": "SNT-0045",
   "referans_tarihi": "2026-12-14",
   "sentetik": true,
   "kaynak_notu": "Tüm kayıtlar sentetiktir; gerçek hasta, hekim veya tedavi sonucu değildir. Gerçek e-Nabız entegrasyonu yoktur.",
   "ayrim_notu": "Hekim tanısı (kayıt), sistemin risk tahmini ve klinik önerilerden ayrıdır; risk tahminleri /api/analiz çıktısındadır ve tanı değildir.",
   "tanilar": [
    {
     "icd": "I10",
     "ad": "Esansiyel hipertansiyon",
     "durum": "Aktif hastalık",
     "kayit_durumu": "active",
     "dogrulama": "confirmed",
     "kayit_turu": "Hekim tanısı (sentetik kayıt)",
     "kaydeden": "Dahiliye/Kardiyoloji hekimi (sentetik)",
     "kayit_kurumu": "Sentetik Devlet Hastanesi",
     "kesinlik_kodu": "kesin",
     "kesinlik": "Kesin tanı",
     "ilk_kayit_tarihi": "2019-03-12",
     "seyir_sinifi": "kronik",
     "seyir_etiketi": "Kronik (katalog sınıflaması)",
     "seyir_kaynagi": "Sağlık İzi sentetik tanı kataloğu (tam ICD kodu eşlemesi; klinik doğrulanmamış demo sınıflaması)",
     "kaynak": "Sentetik veri (Sağlık İzi üreticisi); gerçek e-Nabız/hastane kaydı değildir"
    },
    {
     "icd": "J45.9",
     "ad": "Astım",
     "durum": "Aktif hastalık",
     "kayit_durumu": "active",
     "dogrulama": "confirmed",
     "kayit_turu": "Hekim tanısı (sentetik kayıt)",
     "kaydeden": "Göğüs Hastalıkları hekimi (sentetik)",
     "kayit_kurumu": "Sentetik Devlet Hastanesi",
     "kesinlik_kodu": "kesin",
     "kesinlik": "Kesin tanı",
     "ilk_kayit_tarihi": "2011-05-20",
     "seyir_sinifi": "kronik",
     "seyir_etiketi": "Kronik (katalog sınıflaması)",
     "seyir_kaynagi": "Sağlık İzi sentetik tanı kataloğu (tam ICD kodu eşlemesi; klinik doğrulanmamış demo sınıflaması)",
     "kaynak": "Sentetik veri (Sağlık İzi üreticisi); gerçek e-Nabız/hastane kaydı değildir"
    },
    {
     "icd": "E78.0",
     "ad": "Hiperkolesterolemi",
     "durum": "Aktif hastalık",
     "kayit_durumu": "active",
     "dogrulama": "confirmed",
     "kayit_turu": "Hekim tanısı (sentetik kayıt)",
     "kaydeden": "Dahiliye hekimi (sentetik)",
     "kayit_kurumu": "Sentetik Devlet Hastanesi",
     "kesinlik_kodu": "kesin",
     "kesinlik": "Kesin tanı",
     "ilk_kayit_tarihi": "2026-02-12",
     "seyir_sinifi": "kronik",
     "seyir_etiketi": "Kronik (katalog sınıflaması)",
     "seyir_kaynagi": "Sağlık İzi sentetik tanı kataloğu (tam ICD kodu eşlemesi; klinik doğrulanmamış demo sınıflaması)",
     "kaynak": "Sentetik veri (Sağlık İzi üreticisi); gerçek e-Nabız/hastane kaydı değildir"
    },
    {
     "icd": "J06.9",
     "ad": "Üst solunum yolu enfeksiyonu",
     "durum": "Aktif hastalık",
     "kayit_durumu": "active",
     "dogrulama": "confirmed",
     "kayit_turu": "Aile hekimi tanısı (sentetik kayıt)",
     "kaydeden": "Aile Hekimliği hekimi (sentetik)",
     "kayit_kurumu": "Sentetik Aile Sağlığı Merkezi",
     "kesinlik_kodu": "on_tani",
     "kesinlik": "Ön tanı",
     "ilk_kayit_tarihi": "2026-12-10",
     "seyir_sinifi": "akut",
     "seyir_etiketi": "Akut (katalog sınıflaması)",
     "seyir_kaynagi": "Sağlık İzi sentetik tanı kataloğu (tam ICD kodu eşlemesi; klinik doğrulanmamış demo sınıflaması)",
     "kaynak": "Sentetik veri (Sağlık İzi üreticisi); gerçek e-Nabız/hastane kaydı değildir"
    }
   ],
   "zaman_cizelgesi": [
    {
     "tarih": "2011-05-20",
     "tur": "basvuru",
     "baslik": "Poliklinik muayenesi",
     "ayrinti": "Göğüs Hastalıkları",
     "icd": "J45.9"
    },
    {
     "tarih": "2011-05-20",
     "tur": "tani",
     "baslik": "Tanı kaydı: Astım",
     "ayrinti": "J45.9 · Kesin tanı · Hekim tanısı (sentetik kayıt)",
     "icd": "J45.9"
    },
    {
     "tarih": "2011-05-25",
     "tur": "rapor",
     "baslik": "Solunum fonksiyon testi",
     "ayrinti": "Sentetik özet: hava yolu daralması ile uyumlu; sayısal değer üretilmemiştir.",
     "icd": "J45.9"
    },
    {
     "tarih": "2011-06-01",
     "tur": "ilac_basladi",
     "baslik": "İlaç başladı: Salbutamol inhaler",
     "ayrinti": "Tedavi başlangıcı",
     "icd": "J45.9"
    },
    {
     "tarih": "2019-03-12",
     "tur": "basvuru",
     "baslik": "Poliklinik muayenesi",
     "ayrinti": "Dahiliye/Kardiyoloji",
     "icd": "I10"
    },
    {
     "tarih": "2019-03-12",
     "tur": "olcum",
     "baslik": "Sistolik kan basıncı: 155.0 mmHg",
     "ayrinti": "",
     "icd": "I10",
     "test": "sbp"
    },
    {
     "tarih": "2019-03-12",
     "tur": "tani",
     "baslik": "Tanı kaydı: Esansiyel hipertansiyon",
     "ayrinti": "I10 · Kesin tanı · Hekim tanısı (sentetik kayıt)",
     "icd": "I10"
    },
    {
     "tarih": "2019-03-30",
     "tur": "rapor",
     "baslik": "Elektrokardiyografi (EKG)",
     "ayrinti": "Sentetik özet: belirgin ritim bozukluğu yok.",
     "icd": "I10"
    },
    {
     "tarih": "2019-04-02",
     "tur": "basvuru",
     "baslik": "Kontrol muayenesi",
     "ayrinti": "Dahiliye/Kardiyoloji",
     "icd": "I10"
    },
    {
     "tarih": "2019-04-02",
     "tur": "ilac_basladi",
     "baslik": "İlaç başladı: Amlodipin 5 mg",
     "ayrinti": "Tedavi başlangıcı",
     "icd": "I10"
    },
    {
     "tarih": "2020-03-20",
     "tur": "olcum",
     "baslik": "Sistolik kan basıncı: 150.0 mmHg",
     "ayrinti": "",
     "icd": "I10",
     "test": "sbp"
    },
    {
     "tarih": "2021-04-02",
     "tur": "olcum",
     "baslik": "Sistolik kan basıncı: 148.0 mmHg",
     "ayrinti": "",
     "icd": "I10",
     "test": "sbp"
    },
    {
     "tarih": "2022-03-15",
     "tur": "olcum",
     "baslik": "Sistolik kan basıncı: 146.0 mmHg",
     "ayrinti": "",
     "icd": "I10",
     "test": "sbp"
    },
    {
     "tarih": "2023-05-09",
     "tur": "olcum",
     "baslik": "Sistolik kan basıncı: 149.0 mmHg",
     "ayrinti": "",
     "icd": "I10",
     "test": "sbp"
    },
    {
     "tarih": "2024-04-22",
     "tur": "olcum",
     "baslik": "Sistolik kan basıncı: 150.0 mmHg",
     "ayrinti": "",
     "icd": "I10",
     "test": "sbp"
    },
    {
     "tarih": "2025-03-11",
     "tur": "olcum",
     "baslik": "Sistolik kan basıncı: 153.0 mmHg",
     "ayrinti": "",
     "icd": "I10",
     "test": "sbp"
    },
    {
     "tarih": "2026-02-12",
     "tur": "basvuru",
     "baslik": "Poliklinik muayenesi",
     "ayrinti": "Dahiliye",
     "icd": "E78.0"
    },
    {
     "tarih": "2026-02-12",
     "tur": "tani",
     "baslik": "Tanı kaydı: Hiperkolesterolemi",
     "ayrinti": "E78.0 · Kesin tanı · Hekim tanısı (sentetik kayıt)",
     "icd": "E78.0"
    },
    {
     "tarih": "2026-02-15",
     "tur": "olcum",
     "baslik": "Sistolik kan basıncı: 152.0 mmHg",
     "ayrinti": "",
     "icd": "I10",
     "test": "sbp"
    },
    {
     "tarih": "2026-02-15",
     "tur": "olcum",
     "baslik": "LDL kolesterol: 172.0 mg/dL",
     "ayrinti": "",
     "icd": "E78.0",
     "test": "ldl"
    },
    {
     "tarih": "2026-03-05",
     "tur": "basvuru",
     "baslik": "Kontrol muayenesi",
     "ayrinti": "Dahiliye/Kardiyoloji",
     "icd": "I10"
    },
    {
     "tarih": "2026-03-05",
     "tur": "ilac_basladi",
     "baslik": "İlaç başladı: Ramipril 5 mg",
     "ayrinti": "Önceki ilacın yerine/üstüne",
     "icd": "I10"
    },
    {
     "tarih": "2026-03-05",
     "tur": "ilac_bitti",
     "baslik": "İlaç sonlandı: Amlodipin 5 mg",
     "ayrinti": "ilaç değişikliği",
     "icd": "I10"
    },
    {
     "tarih": "2026-04-08",
     "tur": "basvuru",
     "baslik": "Kontrol muayenesi",
     "ayrinti": "Dahiliye",
     "icd": "E78.0"
    },
    {
     "tarih": "2026-04-08",
     "tur": "ilac_basladi",
     "baslik": "İlaç başladı: Atorvastatin 20 mg",
     "ayrinti": "Tedavi başlangıcı",
     "icd": "E78.0"
    },
    {
     "tarih": "2026-06-15",
     "tur": "olcum",
     "baslik": "Sistolik kan basıncı: 142.0 mmHg",
     "ayrinti": "",
     "icd": "I10",
     "test": "sbp"
    },
    {
     "tarih": "2026-06-15",
     "tur": "olcum",
     "baslik": "LDL kolesterol: 128.0 mg/dL",
     "ayrinti": "",
     "icd": "E78.0",
     "test": "ldl"
    },
    {
     "tarih": "2026-07-10",
     "tur": "ilac_basladi",
     "baslik": "İlaç başladı: Potasyum takviyesi",
     "ayrinti": "Tedavi başlangıcı",
     "icd": null
    },
    {
     "tarih": "2026-09-15",
     "tur": "olcum",
     "baslik": "Sistolik kan basıncı: 134.0 mmHg",
     "ayrinti": "",
     "icd": "I10",
     "test": "sbp"
    },
    {
     "tarih": "2026-09-15",
     "tur": "olcum",
     "baslik": "LDL kolesterol: 108.0 mg/dL",
     "ayrinti": "",
     "icd": "E78.0",
     "test": "ldl"
    },
    {
     "tarih": "2026-11-15",
     "tur": "olcum",
     "baslik": "Sistolik kan basıncı: 132.0 mmHg",
     "ayrinti": "",
     "icd": "I10",
     "test": "sbp"
    },
    {
     "tarih": "2026-11-15",
     "tur": "olcum",
     "baslik": "LDL kolesterol: 104.0 mg/dL",
     "ayrinti": "",
     "icd": "E78.0",
     "test": "ldl"
    },
    {
     "tarih": "2026-12-10",
     "tur": "basvuru",
     "baslik": "Poliklinik muayenesi",
     "ayrinti": "Aile Hekimliği",
     "icd": "J06.9"
    },
    {
     "tarih": "2026-12-10",
     "tur": "tani",
     "baslik": "Tanı kaydı: Üst solunum yolu enfeksiyonu",
     "ayrinti": "J06.9 · Ön tanı · Aile hekimi tanısı (sentetik kayıt)",
     "icd": "J06.9"
    }
   ],
   "ilac_gecmisi": [
    {
     "ilac": "Salbutamol inhaler",
     "doz": null,
     "baslangic": "2011-06-01",
     "bitis": null,
     "durum": "devam ediyor",
     "bitis_nedeni": null,
     "icd": "J45.9",
     "kaynak": "Sentetik veri (Sağlık İzi üreticisi); gerçek e-Nabız/hastane kaydı değildir"
    },
    {
     "ilac": "Amlodipin",
     "doz": "5 mg",
     "baslangic": "2019-04-02",
     "bitis": "2026-03-05",
     "durum": "sonlandırıldı",
     "bitis_nedeni": "ilaç değişikliği",
     "icd": "I10",
     "kaynak": "Sentetik veri (Sağlık İzi üreticisi); gerçek e-Nabız/hastane kaydı değildir"
    },
    {
     "ilac": "Ramipril",
     "doz": "5 mg",
     "baslangic": "2026-03-05",
     "bitis": null,
     "durum": "devam ediyor",
     "bitis_nedeni": null,
     "icd": "I10",
     "kaynak": "Sentetik veri (Sağlık İzi üreticisi); gerçek e-Nabız/hastane kaydı değildir"
    },
    {
     "ilac": "Atorvastatin",
     "doz": "20 mg",
     "baslangic": "2026-04-08",
     "bitis": null,
     "durum": "devam ediyor",
     "bitis_nedeni": null,
     "icd": "E78.0",
     "kaynak": "Sentetik veri (Sağlık İzi üreticisi); gerçek e-Nabız/hastane kaydı değildir"
    },
    {
     "ilac": "Potasyum takviyesi",
     "doz": null,
     "baslangic": "2026-07-10",
     "bitis": null,
     "durum": "devam ediyor",
     "bitis_nedeni": null,
     "icd": null,
     "kaynak": "Sentetik veri (Sağlık İzi üreticisi); gerçek e-Nabız/hastane kaydı değildir"
    }
   ],
   "basvurular": [
    {
     "tarih": "2011-05-20",
     "tur": "poliklinik",
     "birim": "Göğüs Hastalıkları",
     "icd": "J45.9"
    },
    {
     "tarih": "2019-03-12",
     "tur": "poliklinik",
     "birim": "Dahiliye/Kardiyoloji",
     "icd": "I10"
    },
    {
     "tarih": "2019-04-02",
     "tur": "kontrol",
     "birim": "Dahiliye/Kardiyoloji",
     "icd": "I10"
    },
    {
     "tarih": "2026-02-12",
     "tur": "poliklinik",
     "birim": "Dahiliye",
     "icd": "E78.0"
    },
    {
     "tarih": "2026-03-05",
     "tur": "kontrol",
     "birim": "Dahiliye/Kardiyoloji",
     "icd": "I10"
    },
    {
     "tarih": "2026-04-08",
     "tur": "kontrol",
     "birim": "Dahiliye",
     "icd": "E78.0"
    },
    {
     "tarih": "2026-12-10",
     "tur": "poliklinik",
     "birim": "Aile Hekimliği",
     "icd": "J06.9"
    }
   ],
   "ameliyatlar": [],
   "raporlar": [
    {
     "tarih": "2011-05-25",
     "tur": "Solunum fonksiyon testi",
     "ozet": "Sentetik özet: hava yolu daralması ile uyumlu; sayısal değer üretilmemiştir.",
     "icd": "J45.9",
     "kaynak": "Sentetik veri (Sağlık İzi üreticisi); gerçek e-Nabız/hastane kaydı değildir"
    },
    {
     "tarih": "2019-03-30",
     "tur": "Elektrokardiyografi (EKG)",
     "ozet": "Sentetik özet: belirgin ritim bozukluğu yok.",
     "icd": "I10",
     "kaynak": "Sentetik veri (Sağlık İzi üreticisi); gerçek e-Nabız/hastane kaydı değildir"
    }
   ],
   "tedavi_analizi": [
    {
     "icd": "I10",
     "ad": "Esansiyel hipertansiyon",
     "ilk_kayit_tarihi": "2019-03-12",
     "seyir_sinifi": "kronik",
     "izlem_testi": {
      "kod": "sbp",
      "ad": "Sistolik kan basıncı",
      "birim": "mmHg",
      "yon": -1,
      "esik": 5,
      "esik_notu": "Değişim eşikleri demo değerleridir, klinik olarak doğrulanmamıştır."
     },
     "donemler": [
      {
       "ilac": "Amlodipin",
       "doz": "5 mg",
       "baslangic": "2019-04-02",
       "bitis": "2026-03-05",
       "durum": "sonlandırıldı",
       "bitis_nedeni": "ilaç değişikliği",
       "sure_gun": 2529,
       "sonuc": "yok",
       "sonuc_etiketi": "Belirgin değişim yok",
       "neden": null,
       "once": {
        "tarih": "2019-03-12",
        "deger": 155.0
       },
       "son": {
        "tarih": "2026-02-15",
        "deger": 152.0
       },
       "delta": -3.0,
       "uyarilar": [
        "Gözlenen değişimdir; ilacın bu değişime neden olduğunu kanıtlamaz (diğer ilaçlar, yaşam tarzı, ölçüm değişkenliği ve doğal seyir etkili olabilir)."
       ],
       "kaynak": "Sentetik veri (Sağlık İzi üreticisi); gerçek e-Nabız/hastane kaydı değildir"
      },
      {
       "ilac": "Ramipril",
       "doz": "5 mg",
       "baslangic": "2026-03-05",
       "bitis": null,
       "durum": "devam ediyor",
       "bitis_nedeni": null,
       "sure_gun": 284,
       "sonuc": "olumlu",
       "sonuc_etiketi": "Olumlu değişim",
       "neden": null,
       "once": {
        "tarih": "2026-02-15",
        "deger": 152.0
       },
       "son": {
        "tarih": "2026-11-15",
        "deger": 132.0
       },
       "delta": -20.0,
       "uyarilar": [
        "Gözlenen değişimdir; ilacın bu değişime neden olduğunu kanıtlamaz (diğer ilaçlar, yaşam tarzı, ölçüm değişkenliği ve doğal seyir etkili olabilir)."
       ],
       "kaynak": "Sentetik veri (Sağlık İzi üreticisi); gerçek e-Nabız/hastane kaydı değildir"
      }
     ],
     "seyir": {
      "durum": "olumlu",
      "etiket": "Düzelme eğilimi (ilk ve son ölçüm karşılaştırması)",
      "olcum_sayisi": 11,
      "ilk": {
       "tarih": "2019-03-12",
       "deger": 155.0
      },
      "son": {
       "tarih": "2026-11-15",
       "deger": 132.0
      },
      "sure_yil": 7.7
     },
     "olcumler": [
      {
       "tarih": "2019-03-12",
       "deger": 155.0
      },
      {
       "tarih": "2020-03-20",
       "deger": 150.0
      },
      {
       "tarih": "2021-04-02",
       "deger": 148.0
      },
      {
       "tarih": "2022-03-15",
       "deger": 146.0
      },
      {
       "tarih": "2023-05-09",
       "deger": 149.0
      },
      {
       "tarih": "2024-04-22",
       "deger": 150.0
      },
      {
       "tarih": "2025-03-11",
       "deger": 153.0
      },
      {
       "tarih": "2026-02-15",
       "deger": 152.0
      },
      {
       "tarih": "2026-06-15",
       "deger": 142.0
      },
      {
       "tarih": "2026-09-15",
       "deger": 134.0
      },
      {
       "tarih": "2026-11-15",
       "deger": 132.0
      }
     ]
    },
    {
     "icd": "J45.9",
     "ad": "Astım",
     "ilk_kayit_tarihi": "2011-05-20",
     "seyir_sinifi": "kronik",
     "izlem_testi": null,
     "donemler": [
      {
       "ilac": "Salbutamol inhaler",
       "doz": null,
       "baslangic": "2011-06-01",
       "bitis": null,
       "durum": "devam ediyor",
       "bitis_nedeni": null,
       "sure_gun": 5675,
       "sonuc": "yetersiz",
       "sonuc_etiketi": "Değerlendirme için yeterli veri bulunmuyor",
       "neden": "Bu hastalık için izlenen bir ölçüm tanımlı değil.",
       "once": null,
       "son": null,
       "delta": null,
       "uyarilar": [
        "Gözlenen değişimdir; ilacın bu değişime neden olduğunu kanıtlamaz (diğer ilaçlar, yaşam tarzı, ölçüm değişkenliği ve doğal seyir etkili olabilir)."
       ],
       "kaynak": "Sentetik veri (Sağlık İzi üreticisi); gerçek e-Nabız/hastane kaydı değildir"
      }
     ],
     "seyir": {
      "durum": "yetersiz",
      "etiket": "Bu hastalık için izlenen ölçüm tanımlı değil",
      "olcum_sayisi": 0
     },
     "olcumler": []
    },
    {
     "icd": "E78.0",
     "ad": "Hiperkolesterolemi",
     "ilk_kayit_tarihi": "2026-02-12",
     "seyir_sinifi": "kronik",
     "izlem_testi": {
      "kod": "ldl",
      "ad": "LDL kolesterol",
      "birim": "mg/dL",
      "yon": -1,
      "esik": 15,
      "esik_notu": "Değişim eşikleri demo değerleridir, klinik olarak doğrulanmamıştır."
     },
     "donemler": [
      {
       "ilac": "Atorvastatin",
       "doz": "20 mg",
       "baslangic": "2026-04-08",
       "bitis": null,
       "durum": "devam ediyor",
       "bitis_nedeni": null,
       "sure_gun": 250,
       "sonuc": "olumlu",
       "sonuc_etiketi": "Olumlu değişim",
       "neden": null,
       "once": {
        "tarih": "2026-02-15",
        "deger": 172.0
       },
       "son": {
        "tarih": "2026-11-15",
        "deger": 104.0
       },
       "delta": -68.0,
       "uyarilar": [
        "Gözlenen değişimdir; ilacın bu değişime neden olduğunu kanıtlamaz (diğer ilaçlar, yaşam tarzı, ölçüm değişkenliği ve doğal seyir etkili olabilir)."
       ],
       "kaynak": "Sentetik veri (Sağlık İzi üreticisi); gerçek e-Nabız/hastane kaydı değildir"
      }
     ],
     "seyir": {
      "durum": "olumlu",
      "etiket": "Düzelme eğilimi (ilk ve son ölçüm karşılaştırması)",
      "olcum_sayisi": 4,
      "ilk": {
       "tarih": "2026-02-15",
       "deger": 172.0
      },
      "son": {
       "tarih": "2026-11-15",
       "deger": 104.0
      },
      "sure_yil": 0.7
     },
     "olcumler": [
      {
       "tarih": "2026-02-15",
       "deger": 172.0
      },
      {
       "tarih": "2026-06-15",
       "deger": 128.0
      },
      {
       "tarih": "2026-09-15",
       "deger": 108.0
      },
      {
       "tarih": "2026-11-15",
       "deger": 104.0
      }
     ]
    }
   ],
   "eksik_veriler": [
    "Astım / Salbutamol inhaler: Bu hastalık için izlenen bir ölçüm tanımlı değil."
   ],
   "tedavi_notu": "Gözlenen değişimdir; ilacın bu değişime neden olduğunu kanıtlamaz (diğer ilaçlar, yaşam tarzı, ölçüm değişkenliği ve doğal seyir etkili olabilir). Değişim eşikleri demo değerleridir, klinik olarak doğrulanmamıştır."
  },
  "aile": {
   "kisi_id": "SNT-0045",
   "referans_tarihi": "2026-12-14",
   "sentetik": true,
   "uyari": "Bir akrabada gözlenen tedavi sonucu, bu hastada da aynı sonucun alınacağı anlamına GELMEZ. Yaş, eşlik eden hastalıklar, tedavi süresi ve klinik farklılıklar karşılaştırmayı sınırlar. Bilgiler yalnızca klinik değerlendirmeye yardımcı geçmiş gözlemlerdir; sistem ilaç veya tedavi seçmez.",
   "kaynak_notu": "Tüm kayıtlar sentetiktir; gerçek hasta, hekim veya tedavi sonucu değildir.",
   "nedensellik_notu": "Gözlenen değişimdir; ilacın bu değişime neden olduğunu kanıtlamaz (diğer ilaçlar, yaşam tarzı, ölçüm değişkenliği ve doğal seyir etkili olabilir).",
   "esik_notu": "Değişim eşikleri demo değerleridir, klinik olarak doğrulanmamıştır.",
   "izin": {
    "hasta_aile_analizine_katiliyor": true,
    "tedavi_paylasimina_onay_veren": 13,
    "mesaj": "Yalnızca hem aile analizine katılan hem de tedavi geçmişinin paylaşılmasına AYRICA onay veren (ve hayatta olan) yakınların verisi gösterilir. Aile ağacında yer almak, sağlık kayıtlarına erişim hakkı vermez."
   },
   "gruplar": [
    {
     "icd": "J45.9",
     "ad": "Astım",
     "hastada_var": true,
     "hasta": {
      "icd": "J45.9",
      "ad": "Astım",
      "ilk_kayit_tarihi": "2011-05-20",
      "seyir_sinifi": "kronik",
      "izlem_testi": null,
      "donemler": [
       {
        "ilac": "Salbutamol inhaler",
        "doz": null,
        "baslangic": "2011-06-01",
        "bitis": null,
        "durum": "devam ediyor",
        "bitis_nedeni": null,
        "sure_gun": 5675,
        "sonuc": "yetersiz",
        "sonuc_etiketi": "Değerlendirme için yeterli veri bulunmuyor",
        "neden": "Bu hastalık için izlenen bir ölçüm tanımlı değil.",
        "once": null,
        "son": null,
        "delta": null,
        "uyarilar": [
         "Gözlenen değişimdir; ilacın bu değişime neden olduğunu kanıtlamaz (diğer ilaçlar, yaşam tarzı, ölçüm değişkenliği ve doğal seyir etkili olabilir)."
        ],
        "kaynak": "Sentetik veri (Sağlık İzi üreticisi); gerçek e-Nabız/hastane kaydı değildir"
       }
      ],
      "seyir": {
       "durum": "yetersiz",
       "etiket": "Bu hastalık için izlenen ölçüm tanımlı değil",
       "olcum_sayisi": 0
      },
      "olcumler": []
     },
     "akrabalar": [
      {
       "derece": 3,
       "yas_araligi": "20-39",
       "tani_yasi": "10-19",
       "ilk_kayit_tarihi": "2001",
       "durum": "Aktif hastalık",
       "seyir": {
        "durum": "yetersiz",
        "etiket": "Bu hastalık için izlenen ölçüm tanımlı değil",
        "olcum_sayisi": 0
       },
       "tedaviler": [
        {
         "ilac": "Salbutamol inhaler",
         "doz": null,
         "baslangic": "2001",
         "bitis": null,
         "durum": "devam ediyor",
         "bitis_nedeni": null,
         "sure_gun": 9150,
         "sonuc": "yetersiz",
         "sonuc_etiketi": "Değerlendirme için yeterli veri bulunmuyor",
         "neden": "Bu hastalık için izlenen bir ölçüm tanımlı değil.",
         "once": null,
         "son": null,
         "delta": null,
         "uyarilar": [
          "Gözlenen değişimdir; ilacın bu değişime neden olduğunu kanıtlamaz (diğer ilaçlar, yaşam tarzı, ölçüm değişkenliği ve doğal seyir etkili olabilir)."
         ],
         "kaynak": "Sentetik veri (Sağlık İzi üreticisi); gerçek e-Nabız/hastane kaydı değildir"
        }
       ],
       "olcumler": [],
       "izlem_testi": null,
       "son_bilinen_durum": "Aktif hastalık; Tedavi sürüyor",
       "eslik_eden_kronik_hastalik_sayisi": "0",
       "_tedavi_onayi": false,
       "kaynak": "Sentetik veri (Sağlık İzi üreticisi); gerçek e-Nabız/hastane kaydı değildir",
       "kayit_tarihleri": {
        "tani": "2001",
        "son_olcum": null
       },
       "akraba_no": 1,
       "genellestirildi": true,
       "_k": "7fae355d"
      }
     ],
     "ozet": {
      "akraba_sayisi": 1,
      "tedavi_donemi_sayisi": 1,
      "olumlu": 0,
      "olumsuz": 0,
      "yok": 0,
      "yetersiz": 1,
      "etiketler": {
       "olumlu": "Olumlu değişim",
       "olumsuz": "Olumsuz değişim",
       "yok": "Belirgin değişim yok",
       "yetersiz": "Değerlendirme için yeterli veri bulunmuyor"
      }
     }
    },
    {
     "icd": "I10",
     "ad": "Hipertansiyon",
     "hastada_var": true,
     "hasta": {
      "icd": "I10",
      "ad": "Esansiyel hipertansiyon",
      "ilk_kayit_tarihi": "2019-03-12",
      "seyir_sinifi": "kronik",
      "izlem_testi": {
       "kod": "sbp",
       "ad": "Sistolik kan basıncı",
       "birim": "mmHg",
       "yon": -1,
       "esik": 5,
       "esik_notu": "Değişim eşikleri demo değerleridir, klinik olarak doğrulanmamıştır."
      },
      "donemler": [
       {
        "ilac": "Amlodipin",
        "doz": "5 mg",
        "baslangic": "2019-04-02",
        "bitis": "2026-03-05",
        "durum": "sonlandırıldı",
        "bitis_nedeni": "ilaç değişikliği",
        "sure_gun": 2529,
        "sonuc": "yok",
        "sonuc_etiketi": "Belirgin değişim yok",
        "neden": null,
        "once": {
         "tarih": "2019-03-12",
         "deger": 155.0
        },
        "son": {
         "tarih": "2026-02-15",
         "deger": 152.0
        },
        "delta": -3.0,
        "uyarilar": [
         "Gözlenen değişimdir; ilacın bu değişime neden olduğunu kanıtlamaz (diğer ilaçlar, yaşam tarzı, ölçüm değişkenliği ve doğal seyir etkili olabilir)."
        ],
        "kaynak": "Sentetik veri (Sağlık İzi üreticisi); gerçek e-Nabız/hastane kaydı değildir"
       },
       {
        "ilac": "Ramipril",
        "doz": "5 mg",
        "baslangic": "2026-03-05",
        "bitis": null,
        "durum": "devam ediyor",
        "bitis_nedeni": null,
        "sure_gun": 284,
        "sonuc": "olumlu",
        "sonuc_etiketi": "Olumlu değişim",
        "neden": null,
        "once": {
         "tarih": "2026-02-15",
         "deger": 152.0
        },
        "son": {
         "tarih": "2026-11-15",
         "deger": 132.0
        },
        "delta": -20.0,
        "uyarilar": [
         "Gözlenen değişimdir; ilacın bu değişime neden olduğunu kanıtlamaz (diğer ilaçlar, yaşam tarzı, ölçüm değişkenliği ve doğal seyir etkili olabilir)."
        ],
        "kaynak": "Sentetik veri (Sağlık İzi üreticisi); gerçek e-Nabız/hastane kaydı değildir"
       }
      ],
      "seyir": {
       "durum": "olumlu",
       "etiket": "Düzelme eğilimi (ilk ve son ölçüm karşılaştırması)",
       "olcum_sayisi": 11,
       "ilk": {
        "tarih": "2019-03-12",
        "deger": 155.0
       },
       "son": {
        "tarih": "2026-11-15",
        "deger": 132.0
       },
       "sure_yil": 7.7
      },
      "olcumler": [
       {
        "tarih": "2019-03-12",
        "deger": 155.0
       },
       {
        "tarih": "2020-03-20",
        "deger": 150.0
       },
       {
        "tarih": "2021-04-02",
        "deger": 148.0
       },
       {
        "tarih": "2022-03-15",
        "deger": 146.0
       },
       {
        "tarih": "2023-05-09",
        "deger": 149.0
       },
       {
        "tarih": "2024-04-22",
        "deger": 150.0
       },
       {
        "tarih": "2025-03-11",
        "deger": 153.0
       },
       {
        "tarih": "2026-02-15",
        "deger": 152.0
       },
       {
        "tarih": "2026-06-15",
        "deger": 142.0
       },
       {
        "tarih": "2026-09-15",
        "deger": 134.0
       },
       {
        "tarih": "2026-11-15",
        "deger": 132.0
       }
      ]
     },
     "akrabalar": [
      {
       "derece": 1,
       "yas_araligi": "60-79",
       "tani_yasi": "60-69",
       "ilk_kayit_tarihi": "2025",
       "durum": "Aktif hastalık",
       "seyir": {
        "durum": "olumlu",
        "etiket": "Düzelme eğilimi (ilk ve son ölçüm karşılaştırması)",
        "olcum_sayisi": 4,
        "ilk": {
         "tarih": "2025",
         "deger": 146.0
        },
        "son": {
         "tarih": "2026",
         "deger": 136.0
        },
        "sure_yil": 1.7
       },
       "tedaviler": [
        {
         "ilac": "Amlodipin",
         "doz": "5 mg",
         "baslangic": "2026",
         "bitis": null,
         "durum": "devam ediyor",
         "bitis_nedeni": null,
         "sure_gun": 210,
         "sonuc": "olumlu",
         "sonuc_etiketi": "Olumlu değişim",
         "neden": null,
         "once": {
          "tarih": "2026",
          "deger": 150.0
         },
         "son": {
          "tarih": "2026",
          "deger": 136.0
         },
         "delta": -14.0,
         "uyarilar": [
          "Gözlenen değişimdir; ilacın bu değişime neden olduğunu kanıtlamaz (diğer ilaçlar, yaşam tarzı, ölçüm değişkenliği ve doğal seyir etkili olabilir)."
         ],
         "kaynak": "Sentetik veri (Sağlık İzi üreticisi); gerçek e-Nabız/hastane kaydı değildir"
        }
       ],
       "olcumler": [
        {
         "tarih": "2025",
         "deger": 146.0
        },
        {
         "tarih": "2026",
         "deger": 150.0
        },
        {
         "tarih": "2026",
         "deger": 143.0
        },
        {
         "tarih": "2026",
         "deger": 136.0
        }
       ],
       "izlem_testi": {
        "kod": "sbp",
        "ad": "Sistolik kan basıncı",
        "birim": "mmHg",
        "yon": -1,
        "esik": 5,
        "esik_notu": "Değişim eşikleri demo değerleridir, klinik olarak doğrulanmamıştır."
       },
       "son_bilinen_durum": "Aktif hastalık; Tedavi sürüyor",
       "eslik_eden_kronik_hastalik_sayisi": "0",
       "_tedavi_onayi": true,
       "kaynak": "Sentetik veri (Sağlık İzi üreticisi); gerçek e-Nabız/hastane kaydı değildir",
       "kayit_tarihleri": {
        "tani": "2025",
        "son_olcum": "2026"
       },
       "akraba_no": 1,
       "genellestirildi": true,
       "_k": "00b13f07"
      },
      {
       "derece": 2,
       "yas_araligi": "60-79",
       "tani_yasi": "60-69",
       "ilk_kayit_tarihi": "2021",
       "durum": "Aktif hastalık",
       "seyir": {
        "durum": "olumlu",
        "etiket": "Düzelme eğilimi (ilk ve son ölçüm karşılaştırması)",
        "olcum_sayisi": 8,
        "ilk": {
         "tarih": "2021",
         "deger": 145.0
        },
        "son": {
         "tarih": "2026",
         "deger": 128.0
        },
        "sure_yil": 5.5
       },
       "tedaviler": [
        {
         "ilac": "Amlodipin",
         "doz": "5 mg",
         "baslangic": "2021",
         "bitis": "2026",
         "durum": "sonlandırıldı",
         "bitis_nedeni": "ilaç değişikliği",
         "sure_gun": 1980,
         "sonuc": "olumlu",
         "sonuc_etiketi": "Olumlu değişim",
         "neden": null,
         "once": {
          "tarih": "2021",
          "deger": 145.0
         },
         "son": {
          "tarih": "2026",
          "deger": 138.0
         },
         "delta": -7.0,
         "uyarilar": [
          "Gözlenen değişimdir; ilacın bu değişime neden olduğunu kanıtlamaz (diğer ilaçlar, yaşam tarzı, ölçüm değişkenliği ve doğal seyir etkili olabilir)."
         ],
         "kaynak": "Sentetik veri (Sağlık İzi üreticisi); gerçek e-Nabız/hastane kaydı değildir"
        },
        {
         "ilac": "Ramipril",
         "doz": "5 mg",
         "baslangic": "2026",
         "bitis": null,
         "durum": "devam ediyor",
         "bitis_nedeni": null,
         "sure_gun": 90,
         "sonuc": "yetersiz",
         "sonuc_etiketi": "Değerlendirme için yeterli veri bulunmuyor",
         "neden": "Tedavi sonrasında yeterli süreli ölçüm kaydı yok.",
         "once": {
          "tarih": "2026",
          "deger": 138.0
         },
         "son": null,
         "delta": null,
         "uyarilar": [
          "Gözlenen değişimdir; ilacın bu değişime neden olduğunu kanıtlamaz (diğer ilaçlar, yaşam tarzı, ölçüm değişkenliği ve doğal seyir etkili olabilir)."
         ],
         "kaynak": "Sentetik veri (Sağlık İzi üreticisi); gerçek e-Nabız/hastane kaydı değildir"
        }
       ],
       "olcumler": [
        {
         "tarih": "2021",
         "deger": 145.0
        },
        {
         "tarih": "2021",
         "deger": 143.0
        },
        {
         "tarih": "2022",
         "deger": 143.0
        },
        {
         "tarih": "2023",
         "deger": 142.0
        },
        {
         "tarih": "2024",
         "deger": 141.0
        },
        {
         "tarih": "2025",
         "deger": 137.0
        },
        {
         "tarih": "2026",
         "deger": 138.0
        },
        {
         "tarih": "2026",
         "deger": 128.0
        }
       ],
       "izlem_testi": {
        "kod": "sbp",
        "ad": "Sistolik kan basıncı",
        "birim": "mmHg",
        "yon": -1,
        "esik": 5,
        "esik_notu": "Değişim eşikleri demo değerleridir, klinik olarak doğrulanmamıştır."
       },
       "son_bilinen_durum": "Aktif hastalık; Tedavi sürüyor",
       "eslik_eden_kronik_hastalik_sayisi": "0",
       "_tedavi_onayi": true,
       "kaynak": "Sentetik veri (Sağlık İzi üreticisi); gerçek e-Nabız/hastane kaydı değildir",
       "kayit_tarihleri": {
        "tani": "2021",
        "son_olcum": "2026"
       },
       "akraba_no": 2,
       "genellestirildi": true,
       "_k": "fab13595"
      }
     ],
     "ozet": {
      "akraba_sayisi": 2,
      "tedavi_donemi_sayisi": 3,
      "olumlu": 2,
      "olumsuz": 0,
      "yok": 0,
      "yetersiz": 1,
      "etiketler": {
       "olumlu": "Olumlu değişim",
       "olumsuz": "Olumsuz değişim",
       "yok": "Belirgin değişim yok",
       "yetersiz": "Değerlendirme için yeterli veri bulunmuyor"
      }
     }
    },
    {
     "icd": "E03.9",
     "ad": "Hipotiroidi",
     "hastada_var": false,
     "hasta": null,
     "akrabalar": [
      {
       "derece": 2,
       "yas_araligi": "60-79",
       "tani_yasi": "60-69",
       "ilk_kayit_tarihi": "2024",
       "durum": "Aktif hastalık",
       "seyir": {
        "durum": "yok",
        "etiket": "Belirgin değişim yok",
        "olcum_sayisi": 4,
        "ilk": {
         "tarih": "2024",
         "deger": 3.07
        },
        "son": {
         "tarih": "2026",
         "deger": 3.1
        },
        "sure_yil": 1.8
       },
       "tedaviler": [
        {
         "ilac": "Levotiroksin",
         "doz": "50 mcg",
         "baslangic": "2026",
         "bitis": null,
         "durum": "devam ediyor",
         "bitis_nedeni": null,
         "sure_gun": 300,
         "sonuc": "yok",
         "sonuc_etiketi": "Belirgin değişim yok",
         "neden": null,
         "once": {
          "tarih": "2026",
          "deger": 3.72
         },
         "son": {
          "tarih": "2026",
          "deger": 3.1
         },
         "delta": -0.62,
         "uyarilar": [
          "Gözlenen değişimdir; ilacın bu değişime neden olduğunu kanıtlamaz (diğer ilaçlar, yaşam tarzı, ölçüm değişkenliği ve doğal seyir etkili olabilir)."
         ],
         "kaynak": "Sentetik veri (Sağlık İzi üreticisi); gerçek e-Nabız/hastane kaydı değildir"
        }
       ],
       "olcumler": [
        {
         "tarih": "2024",
         "deger": 3.07
        },
        {
         "tarih": "2026",
         "deger": 3.72
        },
        {
         "tarih": "2026",
         "deger": 3.5
        },
        {
         "tarih": "2026",
         "deger": 3.1
        }
       ],
       "izlem_testi": {
        "kod": "tsh",
        "ad": "TSH",
        "birim": "mIU/L",
        "yon": -1,
        "esik": 1.0,
        "esik_notu": "Değişim eşikleri demo değerleridir, klinik olarak doğrulanmamıştır."
       },
       "son_bilinen_durum": "Aktif hastalık; Tedavi sürüyor",
       "eslik_eden_kronik_hastalik_sayisi": "0",
       "_tedavi_onayi": false,
       "kaynak": "Sentetik veri (Sağlık İzi üreticisi); gerçek e-Nabız/hastane kaydı değildir",
       "kayit_tarihleri": {
        "tani": "2024",
        "son_olcum": "2026"
       },
       "akraba_no": 1,
       "genellestirildi": true,
       "_k": "f9b13402"
      }
     ],
     "ozet": {
      "akraba_sayisi": 1,
      "tedavi_donemi_sayisi": 1,
      "olumlu": 0,
      "olumsuz": 0,
      "yok": 1,
      "yetersiz": 0,
      "etiketler": {
       "olumlu": "Olumlu değişim",
       "olumsuz": "Olumsuz değişim",
       "yok": "Belirgin değişim yok",
       "yetersiz": "Değerlendirme için yeterli veri bulunmuyor"
      }
     }
    },
    {
     "icd": "C18",
     "ad": "Kolon kanseri",
     "hastada_var": false,
     "hasta": null,
     "akrabalar": [
      {
       "derece": 2,
       "yas_araligi": "80-99",
       "tani_yasi": "50-59",
       "ilk_kayit_tarihi": "1991",
       "durum": "Aktif hastalık",
       "seyir": null,
       "tedaviler": [],
       "olcumler": [],
       "izlem_testi": null,
       "son_bilinen_durum": "Aktif hastalık; Kayıtlı tedavi yok",
       "eslik_eden_kronik_hastalik_sayisi": "0",
       "_tedavi_onayi": true,
       "kaynak": "Sentetik veri (Sağlık İzi üreticisi); gerçek e-Nabız/hastane kaydı değildir",
       "kayit_tarihleri": {
        "tani": "1991",
        "son_olcum": null
       },
       "akraba_no": 1,
       "genellestirildi": true,
       "_k": "ffb13d74"
      },
      {
       "derece": 3,
       "yas_araligi": "20-39",
       "tani_yasi": "30-39",
       "ilk_kayit_tarihi": "2026",
       "durum": "Aktif hastalık",
       "seyir": null,
       "tedaviler": [],
       "olcumler": [],
       "izlem_testi": null,
       "son_bilinen_durum": "Aktif hastalık; Kayıtlı tedavi yok",
       "eslik_eden_kronik_hastalik_sayisi": "0",
       "_tedavi_onayi": false,
       "kaynak": "Sentetik veri (Sağlık İzi üreticisi); gerçek e-Nabız/hastane kaydı değildir",
       "kayit_tarihleri": {
        "tani": "2026",
        "son_olcum": null
       },
       "akraba_no": 2,
       "genellestirildi": true,
       "_k": "7eae33ca"
      }
     ],
     "ozet": {
      "akraba_sayisi": 2,
      "tedavi_donemi_sayisi": 0,
      "olumlu": 0,
      "olumsuz": 0,
      "yok": 0,
      "yetersiz": 0,
      "etiketler": {
       "olumlu": "Olumlu değişim",
       "olumsuz": "Olumsuz değişim",
       "yok": "Belirgin değişim yok",
       "yetersiz": "Değerlendirme için yeterli veri bulunmuyor"
      }
     }
    },
    {
     "icd": "I25.2",
     "ad": "Miyokard enfarktüsü (52 yaş)",
     "hastada_var": false,
     "hasta": null,
     "akrabalar": [
      {
       "derece": 1,
       "yas_araligi": "60-79",
       "tani_yasi": "50-59",
       "ilk_kayit_tarihi": "2013",
       "durum": "Aktif hastalık",
       "seyir": {
        "durum": "yetersiz",
        "etiket": "Bu hastalık için izlenen ölçüm tanımlı değil",
        "olcum_sayisi": 0
       },
       "tedaviler": [
        {
         "ilac": "Asetilsalisilik asit",
         "doz": "100 mg",
         "baslangic": "2013",
         "bitis": null,
         "durum": "devam ediyor",
         "bitis_nedeni": null,
         "sure_gun": 4920,
         "sonuc": "yetersiz",
         "sonuc_etiketi": "Değerlendirme için yeterli veri bulunmuyor",
         "neden": "Bu hastalık için izlenen bir ölçüm tanımlı değil.",
         "once": null,
         "son": null,
         "delta": null,
         "uyarilar": [
          "Gözlenen değişimdir; ilacın bu değişime neden olduğunu kanıtlamaz (diğer ilaçlar, yaşam tarzı, ölçüm değişkenliği ve doğal seyir etkili olabilir)."
         ],
         "kaynak": "Sentetik veri (Sağlık İzi üreticisi); gerçek e-Nabız/hastane kaydı değildir"
        }
       ],
       "olcumler": [],
       "izlem_testi": null,
       "son_bilinen_durum": "Aktif hastalık; Tedavi sürüyor",
       "eslik_eden_kronik_hastalik_sayisi": "1+",
       "_tedavi_onayi": true,
       "kaynak": "Sentetik veri (Sağlık İzi üreticisi); gerçek e-Nabız/hastane kaydı değildir",
       "kayit_tarihleri": {
        "tani": "2013",
        "son_olcum": null
       },
       "akraba_no": 1,
       "genellestirildi": true,
       "_k": "01b1409a"
      }
     ],
     "ozet": {
      "akraba_sayisi": 1,
      "tedavi_donemi_sayisi": 1,
      "olumlu": 0,
      "olumsuz": 0,
      "yok": 0,
      "yetersiz": 1,
      "etiketler": {
       "olumlu": "Olumlu değişim",
       "olumsuz": "Olumsuz değişim",
       "yok": "Belirgin değişim yok",
       "yetersiz": "Değerlendirme için yeterli veri bulunmuyor"
      }
     }
    },
    {
     "icd": "M81",
     "ad": "Osteoporoz",
     "hastada_var": false,
     "hasta": null,
     "akrabalar": [
      {
       "derece": 2,
       "yas_araligi": "80-99",
       "tani_yasi": "60-69",
       "ilk_kayit_tarihi": "2007",
       "durum": "Aktif hastalık",
       "seyir": {
        "durum": "yetersiz",
        "etiket": "Bu hastalık için izlenen ölçüm tanımlı değil",
        "olcum_sayisi": 0
       },
       "tedaviler": [
        {
         "ilac": "Alendronat",
         "doz": "70 mg",
         "baslangic": "2008",
         "bitis": null,
         "durum": "devam ediyor",
         "bitis_nedeni": null,
         "sure_gun": 6900,
         "sonuc": "yetersiz",
         "sonuc_etiketi": "Değerlendirme için yeterli veri bulunmuyor",
         "neden": "Bu hastalık için izlenen bir ölçüm tanımlı değil.",
         "once": null,
         "son": null,
         "delta": null,
         "uyarilar": [
          "Gözlenen değişimdir; ilacın bu değişime neden olduğunu kanıtlamaz (diğer ilaçlar, yaşam tarzı, ölçüm değişkenliği ve doğal seyir etkili olabilir)."
         ],
         "kaynak": "Sentetik veri (Sağlık İzi üreticisi); gerçek e-Nabız/hastane kaydı değildir"
        }
       ],
       "olcumler": [],
       "izlem_testi": null,
       "son_bilinen_durum": "Aktif hastalık; Tedavi sürüyor",
       "eslik_eden_kronik_hastalik_sayisi": "0",
       "_tedavi_onayi": false,
       "kaynak": "Sentetik veri (Sağlık İzi üreticisi); gerçek e-Nabız/hastane kaydı değildir",
       "kayit_tarihleri": {
        "tani": "2007",
        "son_olcum": null
       },
       "akraba_no": 1,
       "genellestirildi": true,
       "_k": "fbb13728"
      }
     ],
     "ozet": {
      "akraba_sayisi": 1,
      "tedavi_donemi_sayisi": 1,
      "olumlu": 0,
      "olumsuz": 0,
      "yok": 0,
      "yetersiz": 1,
      "etiketler": {
       "olumlu": "Olumlu değişim",
       "olumsuz": "Olumsuz değişim",
       "yok": "Belirgin değişim yok",
       "yetersiz": "Değerlendirme için yeterli veri bulunmuyor"
      }
     }
    },
    {
     "icd": "E11",
     "ad": "Tip 2 diyabet",
     "hastada_var": false,
     "hasta": null,
     "akrabalar": [
      {
       "derece": 1,
       "yas_araligi": "60-79",
       "tani_yasi": "60-69",
       "ilk_kayit_tarihi": "2022",
       "durum": "Aktif hastalık",
       "seyir": {
        "durum": "yok",
        "etiket": "Belirgin değişim yok",
        "olcum_sayisi": 6,
        "ilk": {
         "tarih": "2022",
         "deger": 7.19
        },
        "son": {
         "tarih": "2026",
         "deger": 6.97
        },
        "sure_yil": 4.1
       },
       "tedaviler": [
        {
         "ilac": "Metformin",
         "doz": "500 mg",
         "baslangic": "2022",
         "bitis": "2026",
         "durum": "sonlandırıldı",
         "bitis_nedeni": "doz artırıldı",
         "sure_gun": 1200,
         "sonuc": "olumsuz",
         "sonuc_etiketi": "Olumsuz değişim",
         "neden": null,
         "once": {
          "tarih": "2022",
          "deger": 7.19
         },
         "son": {
          "tarih": "2026",
          "deger": 8.42
         },
         "delta": 1.23,
         "uyarilar": [
          "Gözlenen değişimdir; ilacın bu değişime neden olduğunu kanıtlamaz (diğer ilaçlar, yaşam tarzı, ölçüm değişkenliği ve doğal seyir etkili olabilir)."
         ],
         "kaynak": "Sentetik veri (Sağlık İzi üreticisi); gerçek e-Nabız/hastane kaydı değildir"
        },
        {
         "ilac": "Metformin",
         "doz": "1000 mg",
         "baslangic": "2026",
         "bitis": null,
         "durum": "devam ediyor",
         "bitis_nedeni": null,
         "sure_gun": 300,
         "sonuc": "olumlu",
         "sonuc_etiketi": "Olumlu değişim",
         "neden": null,
         "once": {
          "tarih": "2026",
          "deger": 8.42
         },
         "son": {
          "tarih": "2026",
          "deger": 6.97
         },
         "delta": -1.45,
         "uyarilar": [
          "Gözlenen değişimdir; ilacın bu değişime neden olduğunu kanıtlamaz (diğer ilaçlar, yaşam tarzı, ölçüm değişkenliği ve doğal seyir etkili olabilir)."
         ],
         "kaynak": "Sentetik veri (Sağlık İzi üreticisi); gerçek e-Nabız/hastane kaydı değildir"
        }
       ],
       "olcumler": [
        {
         "tarih": "2022",
         "deger": 7.19
        },
        {
         "tarih": "2023",
         "deger": 7.5
        },
        {
         "tarih": "2024",
         "deger": 8.19
        },
        {
         "tarih": "2026",
         "deger": 8.42
        },
        {
         "tarih": "2026",
         "deger": 7.58
        },
        {
         "tarih": "2026",
         "deger": 6.97
        }
       ],
       "izlem_testi": {
        "kod": "hba1c",
        "ad": "HbA1c",
        "birim": "%",
        "yon": -1,
        "esik": 0.5,
        "esik_notu": "Değişim eşikleri demo değerleridir, klinik olarak doğrulanmamıştır."
       },
       "son_bilinen_durum": "Aktif hastalık; Tedavi sürüyor",
       "eslik_eden_kronik_hastalik_sayisi": "1+",
       "_tedavi_onayi": true,
       "kaynak": "Sentetik veri (Sağlık İzi üreticisi); gerçek e-Nabız/hastane kaydı değildir",
       "kayit_tarihleri": {
        "tani": "2022",
        "son_olcum": "2026"
       },
       "akraba_no": 1,
       "genellestirildi": true,
       "_k": "01b1409a"
      },
      {
       "derece": 2,
       "yas_araligi": "60-79",
       "tani_yasi": "60-69",
       "ilk_kayit_tarihi": "2022",
       "durum": "Aktif hastalık",
       "seyir": {
        "durum": "olumlu",
        "etiket": "Düzelme eğilimi (ilk ve son ölçüm karşılaştırması)",
        "olcum_sayisi": 7,
        "ilk": {
         "tarih": "2022",
         "deger": 7.9
        },
        "son": {
         "tarih": "2026",
         "deger": 6.53
        },
        "sure_yil": 3.9
       },
       "tedaviler": [
        {
         "ilac": "Metformin",
         "doz": "1000 mg",
         "baslangic": "2026",
         "bitis": null,
         "durum": "devam ediyor",
         "bitis_nedeni": null,
         "sure_gun": 300,
         "sonuc": "olumlu",
         "sonuc_etiketi": "Olumlu değişim",
         "neden": null,
         "once": {
          "tarih": "2026",
          "deger": 8.7
         },
         "son": {
          "tarih": "2026",
          "deger": 6.53
         },
         "delta": -2.17,
         "uyarilar": [
          "Gözlenen değişimdir; ilacın bu değişime neden olduğunu kanıtlamaz (diğer ilaçlar, yaşam tarzı, ölçüm değişkenliği ve doğal seyir etkili olabilir)."
         ],
         "kaynak": "Sentetik veri (Sağlık İzi üreticisi); gerçek e-Nabız/hastane kaydı değildir"
        }
       ],
       "olcumler": [
        {
         "tarih": "2022",
         "deger": 7.9
        },
        {
         "tarih": "2023",
         "deger": 8.32
        },
        {
         "tarih": "2024",
         "deger": 8.38
        },
        {
         "tarih": "2026",
         "deger": 8.7
        },
        {
         "tarih": "2026",
         "deger": 7.96
        },
        {
         "tarih": "2026",
         "deger": 7.15
        },
        {
         "tarih": "2026",
         "deger": 6.53
        }
       ],
       "izlem_testi": {
        "kod": "hba1c",
        "ad": "HbA1c",
        "birim": "%",
        "yon": -1,
        "esik": 0.5,
        "esik_notu": "Değişim eşikleri demo değerleridir, klinik olarak doğrulanmamıştır."
       },
       "son_bilinen_durum": "Aktif hastalık; Tedavi sürüyor",
       "eslik_eden_kronik_hastalik_sayisi": "0",
       "_tedavi_onayi": true,
       "kaynak": "Sentetik veri (Sağlık İzi üreticisi); gerçek e-Nabız/hastane kaydı değildir",
       "kayit_tarihleri": {
        "tani": "2022",
        "son_olcum": "2026"
       },
       "akraba_no": 2,
       "genellestirildi": true,
       "_k": "7cae30a4"
      }
     ],
     "ozet": {
      "akraba_sayisi": 2,
      "tedavi_donemi_sayisi": 3,
      "olumlu": 2,
      "olumsuz": 1,
      "yok": 0,
      "yetersiz": 0,
      "etiketler": {
       "olumlu": "Olumlu değişim",
       "olumsuz": "Olumsuz değişim",
       "yok": "Belirgin değişim yok",
       "yetersiz": "Değerlendirme için yeterli veri bulunmuyor"
      }
     }
    }
   ]
  }
 },
 "SNT-0082": {
  "gecmis": {
   "kisi_id": "SNT-0082",
   "referans_tarihi": "2026-12-14",
   "sentetik": true,
   "kaynak_notu": "Tüm kayıtlar sentetiktir; gerçek hasta, hekim veya tedavi sonucu değildir. Gerçek e-Nabız entegrasyonu yoktur.",
   "ayrim_notu": "Hekim tanısı (kayıt), sistemin risk tahmini ve klinik önerilerden ayrıdır; risk tahminleri /api/analiz çıktısındadır ve tanı değildir.",
   "tanilar": [
    {
     "icd": "J30.1",
     "ad": "Polene bağlı alerjik rinit",
     "durum": "Aktif hastalık",
     "kayit_durumu": "active",
     "dogrulama": "confirmed",
     "kayit_turu": "Hekim tanısı (sentetik kayıt)",
     "kaydeden": "Kulak Burun Boğaz/Alerji hekimi (sentetik)",
     "kayit_kurumu": "Sentetik Devlet Hastanesi",
     "kesinlik_kodu": "kesin",
     "kesinlik": "Kesin tanı",
     "ilk_kayit_tarihi": "2018-04-10",
     "seyir_sinifi": "kronik",
     "seyir_etiketi": "Kronik (katalog sınıflaması)",
     "seyir_kaynagi": "Sağlık İzi sentetik tanı kataloğu (tam ICD kodu eşlemesi; klinik doğrulanmamış demo sınıflaması)",
     "kaynak": "Sentetik veri (Sağlık İzi üreticisi); gerçek e-Nabız/hastane kaydı değildir"
    },
    {
     "icd": "E55.9",
     "ad": "D vitamini eksikliği",
     "durum": "Aktif hastalık",
     "kayit_durumu": "active",
     "dogrulama": "confirmed",
     "kayit_turu": "Hekim tanısı (sentetik kayıt)",
     "kaydeden": "Aile Hekimliği hekimi (sentetik)",
     "kayit_kurumu": "Sentetik Devlet Hastanesi",
     "kesinlik_kodu": "kesin",
     "kesinlik": "Kesin tanı",
     "ilk_kayit_tarihi": "2026-05-06",
     "seyir_sinifi": "belirsiz",
     "seyir_etiketi": "Sınıflandırılmadı",
     "seyir_kaynagi": "Sağlık İzi sentetik tanı kataloğu (tam ICD kodu eşlemesi; klinik doğrulanmamış demo sınıflaması)",
     "kaynak": "Sentetik veri (Sağlık İzi üreticisi); gerçek e-Nabız/hastane kaydı değildir"
    }
   ],
   "zaman_cizelgesi": [
    {
     "tarih": "2018-04-10",
     "tur": "basvuru",
     "baslik": "Poliklinik muayenesi",
     "ayrinti": "Kulak Burun Boğaz/Alerji",
     "icd": "J30.1"
    },
    {
     "tarih": "2018-04-10",
     "tur": "tani",
     "baslik": "Tanı kaydı: Polene bağlı alerjik rinit",
     "ayrinti": "J30.1 · Kesin tanı · Hekim tanısı (sentetik kayıt)",
     "icd": "J30.1"
    },
    {
     "tarih": "2024-04-10",
     "tur": "ilac_basladi",
     "baslik": "İlaç başladı: Setirizin 10 mg",
     "ayrinti": "Tedavi başlangıcı",
     "icd": "J30.1"
    },
    {
     "tarih": "2024-06-15",
     "tur": "ilac_bitti",
     "baslik": "İlaç sonlandı: Setirizin 10 mg",
     "ayrinti": "mevsimsel kullanım sona erdi",
     "icd": "J30.1"
    },
    {
     "tarih": "2025-04-08",
     "tur": "ilac_basladi",
     "baslik": "İlaç başladı: Setirizin 10 mg",
     "ayrinti": "Tedavi başlangıcı",
     "icd": "J30.1"
    },
    {
     "tarih": "2025-06-20",
     "tur": "ilac_bitti",
     "baslik": "İlaç sonlandı: Setirizin 10 mg",
     "ayrinti": "mevsimsel kullanım sona erdi",
     "icd": "J30.1"
    },
    {
     "tarih": "2026-04-12",
     "tur": "ilac_basladi",
     "baslik": "İlaç başladı: Setirizin 10 mg",
     "ayrinti": "Tedavi başlangıcı",
     "icd": "J30.1"
    },
    {
     "tarih": "2026-05-06",
     "tur": "basvuru",
     "baslik": "Poliklinik muayenesi",
     "ayrinti": "Aile Hekimliği",
     "icd": "E55.9"
    },
    {
     "tarih": "2026-05-06",
     "tur": "tani",
     "baslik": "Tanı kaydı: D vitamini eksikliği",
     "ayrinti": "E55.9 · Kesin tanı · Hekim tanısı (sentetik kayıt)",
     "icd": "E55.9"
    },
    {
     "tarih": "2026-06-05",
     "tur": "basvuru",
     "baslik": "Kontrol muayenesi",
     "ayrinti": "Aile Hekimliği",
     "icd": "E55.9"
    },
    {
     "tarih": "2026-06-05",
     "tur": "ilac_basladi",
     "baslik": "İlaç başladı: Kolekalsiferol (D3 vitamini) 1000 IU",
     "ayrinti": "Tedavi başlangıcı",
     "icd": "E55.9"
    }
   ],
   "ilac_gecmisi": [
    {
     "ilac": "Setirizin",
     "doz": "10 mg",
     "baslangic": "2024-04-10",
     "bitis": "2024-06-15",
     "durum": "sonlandırıldı",
     "bitis_nedeni": "mevsimsel kullanım sona erdi",
     "icd": "J30.1",
     "kaynak": "Sentetik veri (Sağlık İzi üreticisi); gerçek e-Nabız/hastane kaydı değildir"
    },
    {
     "ilac": "Setirizin",
     "doz": "10 mg",
     "baslangic": "2025-04-08",
     "bitis": "2025-06-20",
     "durum": "sonlandırıldı",
     "bitis_nedeni": "mevsimsel kullanım sona erdi",
     "icd": "J30.1",
     "kaynak": "Sentetik veri (Sağlık İzi üreticisi); gerçek e-Nabız/hastane kaydı değildir"
    },
    {
     "ilac": "Setirizin",
     "doz": "10 mg",
     "baslangic": "2026-04-12",
     "bitis": null,
     "durum": "devam ediyor",
     "bitis_nedeni": null,
     "icd": "J30.1",
     "kaynak": "Sentetik veri (Sağlık İzi üreticisi); gerçek e-Nabız/hastane kaydı değildir"
    },
    {
     "ilac": "Kolekalsiferol (D3 vitamini)",
     "doz": "1000 IU",
     "baslangic": "2026-06-05",
     "bitis": null,
     "durum": "devam ediyor",
     "bitis_nedeni": null,
     "icd": "E55.9",
     "kaynak": "Sentetik veri (Sağlık İzi üreticisi); gerçek e-Nabız/hastane kaydı değildir"
    }
   ],
   "basvurular": [
    {
     "tarih": "2018-04-10",
     "tur": "poliklinik",
     "birim": "Kulak Burun Boğaz/Alerji",
     "icd": "J30.1"
    },
    {
     "tarih": "2026-05-06",
     "tur": "poliklinik",
     "birim": "Aile Hekimliği",
     "icd": "E55.9"
    },
    {
     "tarih": "2026-06-05",
     "tur": "kontrol",
     "birim": "Aile Hekimliği",
     "icd": "E55.9"
    }
   ],
   "ameliyatlar": [],
   "raporlar": [],
   "tedavi_analizi": [
    {
     "icd": "J30.1",
     "ad": "Polene bağlı alerjik rinit",
     "ilk_kayit_tarihi": "2018-04-10",
     "seyir_sinifi": "kronik",
     "izlem_testi": null,
     "donemler": [
      {
       "ilac": "Setirizin",
       "doz": "10 mg",
       "baslangic": "2024-04-10",
       "bitis": "2024-06-15",
       "durum": "sonlandırıldı",
       "bitis_nedeni": "mevsimsel kullanım sona erdi",
       "sure_gun": 66,
       "sonuc": "yetersiz",
       "sonuc_etiketi": "Değerlendirme için yeterli veri bulunmuyor",
       "neden": "Bu hastalık için izlenen bir ölçüm tanımlı değil.",
       "once": null,
       "son": null,
       "delta": null,
       "uyarilar": [
        "Gözlenen değişimdir; ilacın bu değişime neden olduğunu kanıtlamaz (diğer ilaçlar, yaşam tarzı, ölçüm değişkenliği ve doğal seyir etkili olabilir)."
       ],
       "kaynak": "Sentetik veri (Sağlık İzi üreticisi); gerçek e-Nabız/hastane kaydı değildir"
      },
      {
       "ilac": "Setirizin",
       "doz": "10 mg",
       "baslangic": "2025-04-08",
       "bitis": "2025-06-20",
       "durum": "sonlandırıldı",
       "bitis_nedeni": "mevsimsel kullanım sona erdi",
       "sure_gun": 73,
       "sonuc": "yetersiz",
       "sonuc_etiketi": "Değerlendirme için yeterli veri bulunmuyor",
       "neden": "Bu hastalık için izlenen bir ölçüm tanımlı değil.",
       "once": null,
       "son": null,
       "delta": null,
       "uyarilar": [
        "Gözlenen değişimdir; ilacın bu değişime neden olduğunu kanıtlamaz (diğer ilaçlar, yaşam tarzı, ölçüm değişkenliği ve doğal seyir etkili olabilir)."
       ],
       "kaynak": "Sentetik veri (Sağlık İzi üreticisi); gerçek e-Nabız/hastane kaydı değildir"
      },
      {
       "ilac": "Setirizin",
       "doz": "10 mg",
       "baslangic": "2026-04-12",
       "bitis": null,
       "durum": "devam ediyor",
       "bitis_nedeni": null,
       "sure_gun": 246,
       "sonuc": "yetersiz",
       "sonuc_etiketi": "Değerlendirme için yeterli veri bulunmuyor",
       "neden": "Bu hastalık için izlenen bir ölçüm tanımlı değil.",
       "once": null,
       "son": null,
       "delta": null,
       "uyarilar": [
        "Gözlenen değişimdir; ilacın bu değişime neden olduğunu kanıtlamaz (diğer ilaçlar, yaşam tarzı, ölçüm değişkenliği ve doğal seyir etkili olabilir)."
       ],
       "kaynak": "Sentetik veri (Sağlık İzi üreticisi); gerçek e-Nabız/hastane kaydı değildir"
      }
     ],
     "seyir": {
      "durum": "yetersiz",
      "etiket": "Bu hastalık için izlenen ölçüm tanımlı değil",
      "olcum_sayisi": 0
     },
     "olcumler": []
    },
    {
     "icd": "E55.9",
     "ad": "D vitamini eksikliği",
     "ilk_kayit_tarihi": "2026-05-06",
     "seyir_sinifi": "belirsiz",
     "izlem_testi": null,
     "donemler": [
      {
       "ilac": "Kolekalsiferol (D3 vitamini)",
       "doz": "1000 IU",
       "baslangic": "2026-06-05",
       "bitis": null,
       "durum": "devam ediyor",
       "bitis_nedeni": null,
       "sure_gun": 192,
       "sonuc": "yetersiz",
       "sonuc_etiketi": "Değerlendirme için yeterli veri bulunmuyor",
       "neden": "Bu hastalık için izlenen bir ölçüm tanımlı değil.",
       "once": null,
       "son": null,
       "delta": null,
       "uyarilar": [
        "Gözlenen değişimdir; ilacın bu değişime neden olduğunu kanıtlamaz (diğer ilaçlar, yaşam tarzı, ölçüm değişkenliği ve doğal seyir etkili olabilir)."
       ],
       "kaynak": "Sentetik veri (Sağlık İzi üreticisi); gerçek e-Nabız/hastane kaydı değildir"
      }
     ],
     "seyir": {
      "durum": "yetersiz",
      "etiket": "Bu hastalık için izlenen ölçüm tanımlı değil",
      "olcum_sayisi": 0
     },
     "olcumler": []
    }
   ],
   "eksik_veriler": [
    "Polene bağlı alerjik rinit / Setirizin: Bu hastalık için izlenen bir ölçüm tanımlı değil.",
    "Polene bağlı alerjik rinit / Setirizin: Bu hastalık için izlenen bir ölçüm tanımlı değil.",
    "Polene bağlı alerjik rinit / Setirizin: Bu hastalık için izlenen bir ölçüm tanımlı değil.",
    "D vitamini eksikliği / Kolekalsiferol (D3 vitamini): Bu hastalık için izlenen bir ölçüm tanımlı değil."
   ],
   "tedavi_notu": "Gözlenen değişimdir; ilacın bu değişime neden olduğunu kanıtlamaz (diğer ilaçlar, yaşam tarzı, ölçüm değişkenliği ve doğal seyir etkili olabilir). Değişim eşikleri demo değerleridir, klinik olarak doğrulanmamıştır."
  },
  "aile": {
   "kisi_id": "SNT-0082",
   "referans_tarihi": "2026-12-14",
   "sentetik": true,
   "uyari": "Bir akrabada gözlenen tedavi sonucu, bu hastada da aynı sonucun alınacağı anlamına GELMEZ. Yaş, eşlik eden hastalıklar, tedavi süresi ve klinik farklılıklar karşılaştırmayı sınırlar. Bilgiler yalnızca klinik değerlendirmeye yardımcı geçmiş gözlemlerdir; sistem ilaç veya tedavi seçmez.",
   "kaynak_notu": "Tüm kayıtlar sentetiktir; gerçek hasta, hekim veya tedavi sonucu değildir.",
   "nedensellik_notu": "Gözlenen değişimdir; ilacın bu değişime neden olduğunu kanıtlamaz (diğer ilaçlar, yaşam tarzı, ölçüm değişkenliği ve doğal seyir etkili olabilir).",
   "esik_notu": "Değişim eşikleri demo değerleridir, klinik olarak doğrulanmamıştır.",
   "izin": {
    "hasta_aile_analizine_katiliyor": true,
    "tedavi_paylasimina_onay_veren": 8,
    "mesaj": "Yalnızca hem aile analizine katılan hem de tedavi geçmişinin paylaşılmasına AYRICA onay veren (ve hayatta olan) yakınların verisi gösterilir. Aile ağacında yer almak, sağlık kayıtlarına erişim hakkı vermez."
   },
   "gruplar": [
    {
     "icd": "J45.9",
     "ad": "Astım",
     "hastada_var": false,
     "hasta": null,
     "akrabalar": [
      {
       "derece": 3,
       "yas_araligi": "20-39",
       "tani_yasi": "10-19",
       "ilk_kayit_tarihi": "2016",
       "durum": "Aktif hastalık",
       "seyir": {
        "durum": "yetersiz",
        "etiket": "Bu hastalık için izlenen ölçüm tanımlı değil",
        "olcum_sayisi": 0
       },
       "tedaviler": [
        {
         "ilac": "Salbutamol inhaler",
         "doz": null,
         "baslangic": "2016",
         "bitis": null,
         "durum": "devam ediyor",
         "bitis_nedeni": null,
         "sure_gun": 3930,
         "sonuc": "yetersiz",
         "sonuc_etiketi": "Değerlendirme için yeterli veri bulunmuyor",
         "neden": "Bu hastalık için izlenen bir ölçüm tanımlı değil.",
         "once": null,
         "son": null,
         "delta": null,
         "uyarilar": [
          "Gözlenen değişimdir; ilacın bu değişime neden olduğunu kanıtlamaz (diğer ilaçlar, yaşam tarzı, ölçüm değişkenliği ve doğal seyir etkili olabilir)."
         ],
         "kaynak": "Sentetik veri (Sağlık İzi üreticisi); gerçek e-Nabız/hastane kaydı değildir"
        }
       ],
       "olcumler": [],
       "izlem_testi": null,
       "son_bilinen_durum": "Aktif hastalık; Tedavi sürüyor",
       "eslik_eden_kronik_hastalik_sayisi": "0",
       "_tedavi_onayi": false,
       "kaynak": "Sentetik veri (Sağlık İzi üreticisi); gerçek e-Nabız/hastane kaydı değildir",
       "kayit_tarihleri": {
        "tani": "2016",
        "son_olcum": null
       },
       "akraba_no": 1,
       "genellestirildi": true,
       "_k": "24fcf459"
      }
     ],
     "ozet": {
      "akraba_sayisi": 1,
      "tedavi_donemi_sayisi": 1,
      "olumlu": 0,
      "olumsuz": 0,
      "yok": 0,
      "yetersiz": 1,
      "etiketler": {
       "olumlu": "Olumlu değişim",
       "olumsuz": "Olumsuz değişim",
       "yok": "Belirgin değişim yok",
       "yetersiz": "Değerlendirme için yeterli veri bulunmuyor"
      }
     }
    },
    {
     "icd": "E78.5",
     "ad": "Hiperlipidemi",
     "hastada_var": false,
     "hasta": null,
     "akrabalar": [
      {
       "derece": 1,
       "yas_araligi": "60-79",
       "tani_yasi": "50-59",
       "ilk_kayit_tarihi": "2022",
       "durum": "Aktif hastalık",
       "seyir": {
        "durum": "olumlu",
        "etiket": "Düzelme eğilimi (ilk ve son ölçüm karşılaştırması)",
        "olcum_sayisi": 7,
        "ilk": {
         "tarih": "2022",
         "deger": 130.0
        },
        "son": {
         "tarih": "2026",
         "deger": 80.0
        },
        "sure_yil": 3.9
       },
       "tedaviler": [
        {
         "ilac": "Atorvastatin",
         "doz": "20 mg",
         "baslangic": "2026",
         "bitis": null,
         "durum": "devam ediyor",
         "bitis_nedeni": null,
         "sure_gun": 240,
         "sonuc": "olumlu",
         "sonuc_etiketi": "Olumlu değişim",
         "neden": null,
         "once": {
          "tarih": "2026",
          "deger": 140.0
         },
         "son": {
          "tarih": "2026",
          "deger": 80.0
         },
         "delta": -60.0,
         "uyarilar": [
          "Gözlenen değişimdir; ilacın bu değişime neden olduğunu kanıtlamaz (diğer ilaçlar, yaşam tarzı, ölçüm değişkenliği ve doğal seyir etkili olabilir)."
         ],
         "kaynak": "Sentetik veri (Sağlık İzi üreticisi); gerçek e-Nabız/hastane kaydı değildir"
        }
       ],
       "olcumler": [
        {
         "tarih": "2022",
         "deger": 130.0
        },
        {
         "tarih": "2024",
         "deger": 134.0
        },
        {
         "tarih": "2024",
         "deger": 132.0
        },
        {
         "tarih": "2026",
         "deger": 140.0
        },
        {
         "tarih": "2026",
         "deger": 124.0
        },
        {
         "tarih": "2026",
         "deger": 99.0
        },
        {
         "tarih": "2026",
         "deger": 80.0
        }
       ],
       "izlem_testi": {
        "kod": "ldl",
        "ad": "LDL kolesterol",
        "birim": "mg/dL",
        "yon": -1,
        "esik": 15,
        "esik_notu": "Değişim eşikleri demo değerleridir, klinik olarak doğrulanmamıştır."
       },
       "son_bilinen_durum": "Aktif hastalık; Tedavi sürüyor",
       "eslik_eden_kronik_hastalik_sayisi": "0",
       "_tedavi_onayi": true,
       "kaynak": "Sentetik veri (Sağlık İzi üreticisi); gerçek e-Nabız/hastane kaydı değildir",
       "kayit_tarihleri": {
        "tani": "2022",
        "son_olcum": "2026"
       },
       "akraba_no": 1,
       "genellestirildi": true,
       "_k": "27fcf912"
      },
      {
       "derece": 2,
       "yas_araligi": "40-59",
       "tani_yasi": "50-59",
       "ilk_kayit_tarihi": "2024",
       "durum": "Aktif hastalık",
       "seyir": {
        "durum": "olumsuz",
        "etiket": "Kötüleşme eğilimi (ilk ve son ölçüm karşılaştırması)",
        "olcum_sayisi": 3,
        "ilk": {
         "tarih": "2024",
         "deger": 130.0
        },
        "son": {
         "tarih": "2026",
         "deger": 148.0
        },
        "sure_yil": 2.0
       },
       "tedaviler": [
        {
         "ilac": "Atorvastatin",
         "doz": "20 mg",
         "baslangic": "2026",
         "bitis": null,
         "durum": "devam ediyor",
         "bitis_nedeni": null,
         "sure_gun": 270,
         "sonuc": "yetersiz",
         "sonuc_etiketi": "Değerlendirme için yeterli veri bulunmuyor",
         "neden": "Tedavi sonrasında yeterli süreli ölçüm kaydı yok.",
         "once": {
          "tarih": "2026",
          "deger": 148.0
         },
         "son": null,
         "delta": null,
         "uyarilar": [
          "Gözlenen değişimdir; ilacın bu değişime neden olduğunu kanıtlamaz (diğer ilaçlar, yaşam tarzı, ölçüm değişkenliği ve doğal seyir etkili olabilir)."
         ],
         "kaynak": "Sentetik veri (Sağlık İzi üreticisi); gerçek e-Nabız/hastane kaydı değildir"
        }
       ],
       "olcumler": [
        {
         "tarih": "2024",
         "deger": 130.0
        },
        {
         "tarih": "2025",
         "deger": 138.0
        },
        {
         "tarih": "2026",
         "deger": 148.0
        }
       ],
       "izlem_testi": {
        "kod": "ldl",
        "ad": "LDL kolesterol",
        "birim": "mg/dL",
        "yon": -1,
        "esik": 15,
        "esik_notu": "Değişim eşikleri demo değerleridir, klinik olarak doğrulanmamıştır."
       },
       "son_bilinen_durum": "Aktif hastalık; Tedavi sürüyor",
       "eslik_eden_kronik_hastalik_sayisi": "0",
       "_tedavi_onayi": true,
       "kaynak": "Sentetik veri (Sağlık İzi üreticisi); gerçek e-Nabız/hastane kaydı değildir",
       "kayit_tarihleri": {
        "tani": "2024",
        "son_olcum": "2026"
       },
       "akraba_no": 2,
       "genellestirildi": true,
       "_k": "23fcf2c6"
      }
     ],
     "ozet": {
      "akraba_sayisi": 2,
      "tedavi_donemi_sayisi": 2,
      "olumlu": 1,
      "olumsuz": 0,
      "yok": 0,
      "yetersiz": 1,
      "etiketler": {
       "olumlu": "Olumlu değişim",
       "olumsuz": "Olumsuz değişim",
       "yok": "Belirgin değişim yok",
       "yetersiz": "Değerlendirme için yeterli veri bulunmuyor"
      }
     }
    },
    {
     "icd": "E03.9",
     "ad": "Hipotiroidi",
     "hastada_var": false,
     "hasta": null,
     "akrabalar": [
      {
       "derece": 1,
       "yas_araligi": "40-59",
       "tani_yasi": "50-59",
       "ilk_kayit_tarihi": "2018",
       "durum": "Aktif hastalık",
       "seyir": {
        "durum": "olumlu",
        "etiket": "Düzelme eğilimi (ilk ve son ölçüm karşılaştırması)",
        "olcum_sayisi": 11,
        "ilk": {
         "tarih": "2018",
         "deger": 6.25
        },
        "son": {
         "tarih": "2026",
         "deger": 1.85
        },
        "sure_yil": 8.2
       },
       "tedaviler": [
        {
         "ilac": "Levotiroksin",
         "doz": "25 mcg",
         "baslangic": "2018",
         "bitis": "2026",
         "durum": "sonlandırıldı",
         "bitis_nedeni": "doz artırıldı",
         "sure_gun": 2940,
         "sonuc": "yok",
         "sonuc_etiketi": "Belirgin değişim yok",
         "neden": null,
         "once": {
          "tarih": "2018",
          "deger": 6.25
         },
         "son": {
          "tarih": "2026",
          "deger": 5.95
         },
         "delta": -0.3,
         "uyarilar": [
          "Gözlenen değişimdir; ilacın bu değişime neden olduğunu kanıtlamaz (diğer ilaçlar, yaşam tarzı, ölçüm değişkenliği ve doğal seyir etkili olabilir)."
         ],
         "kaynak": "Sentetik veri (Sağlık İzi üreticisi); gerçek e-Nabız/hastane kaydı değildir"
        },
        {
         "ilac": "Levotiroksin",
         "doz": "50 mcg",
         "baslangic": "2026",
         "bitis": null,
         "durum": "devam ediyor",
         "bitis_nedeni": null,
         "sure_gun": 150,
         "sonuc": "olumlu",
         "sonuc_etiketi": "Olumlu değişim",
         "neden": null,
         "once": {
          "tarih": "2026",
          "deger": 5.95
         },
         "son": {
          "tarih": "2026",
          "deger": 1.85
         },
         "delta": -4.1,
         "uyarilar": [
          "Gözlenen değişimdir; ilacın bu değişime neden olduğunu kanıtlamaz (diğer ilaçlar, yaşam tarzı, ölçüm değişkenliği ve doğal seyir etkili olabilir)."
         ],
         "kaynak": "Sentetik veri (Sağlık İzi üreticisi); gerçek e-Nabız/hastane kaydı değildir"
        }
       ],
       "olcumler": [
        {
         "tarih": "2018",
         "deger": 6.25
        },
        {
         "tarih": "2019",
         "deger": 6.17
        },
        {
         "tarih": "2019",
         "deger": 6.48
        },
        {
         "tarih": "2020",
         "deger": 5.98
        },
        {
         "tarih": "2021",
         "deger": 5.98
        },
        {
         "tarih": "2022",
         "deger": 5.94
        },
        {
         "tarih": "2023",
         "deger": 6.16
        },
        {
         "tarih": "2024",
         "deger": 5.99
        },
        {
         "tarih": "2025",
         "deger": 5.85
        },
        {
         "tarih": "2026",
         "deger": 5.95
        },
        {
         "tarih": "2026",
         "deger": 1.85
        }
       ],
       "izlem_testi": {
        "kod": "tsh",
        "ad": "TSH",
        "birim": "mIU/L",
        "yon": -1,
        "esik": 1.0,
        "esik_notu": "Değişim eşikleri demo değerleridir, klinik olarak doğrulanmamıştır."
       },
       "son_bilinen_durum": "Aktif hastalık; Tedavi sürüyor",
       "eslik_eden_kronik_hastalik_sayisi": "0",
       "_tedavi_onayi": true,
       "kaynak": "Sentetik veri (Sağlık İzi üreticisi); gerçek e-Nabız/hastane kaydı değildir",
       "kayit_tarihleri": {
        "tani": "2018",
        "son_olcum": "2026"
       },
       "akraba_no": 1,
       "genellestirildi": true,
       "_k": "26fcf77f"
      },
      {
       "derece": 2,
       "yas_araligi": "40-59",
       "tani_yasi": "50-59",
       "ilk_kayit_tarihi": "2024",
       "durum": "Aktif hastalık",
       "seyir": {
        "durum": "olumsuz",
        "etiket": "Kötüleşme eğilimi (ilk ve son ölçüm karşılaştırması)",
        "olcum_sayisi": 2,
        "ilk": {
         "tarih": "2024",
         "deger": 4.71
        },
        "son": {
         "tarih": "2026",
         "deger": 5.91
        },
        "sure_yil": 1.4
       },
       "tedaviler": [
        {
         "ilac": "Levotiroksin",
         "doz": "50 mcg",
         "baslangic": "2026",
         "bitis": null,
         "durum": "devam ediyor",
         "bitis_nedeni": null,
         "sure_gun": 270,
         "sonuc": "yetersiz",
         "sonuc_etiketi": "Değerlendirme için yeterli veri bulunmuyor",
         "neden": "Tedavi sonrasında yeterli süreli ölçüm kaydı yok.",
         "once": {
          "tarih": "2026",
          "deger": 5.91
         },
         "son": null,
         "delta": null,
         "uyarilar": [
          "Gözlenen değişimdir; ilacın bu değişime neden olduğunu kanıtlamaz (diğer ilaçlar, yaşam tarzı, ölçüm değişkenliği ve doğal seyir etkili olabilir)."
         ],
         "kaynak": "Sentetik veri (Sağlık İzi üreticisi); gerçek e-Nabız/hastane kaydı değildir"
        }
       ],
       "olcumler": [
        {
         "tarih": "2024",
         "deger": 4.71
        },
        {
         "tarih": "2026",
         "deger": 5.91
        }
       ],
       "izlem_testi": {
        "kod": "tsh",
        "ad": "TSH",
        "birim": "mIU/L",
        "yon": -1,
        "esik": 1.0,
        "esik_notu": "Değişim eşikleri demo değerleridir, klinik olarak doğrulanmamıştır."
       },
       "son_bilinen_durum": "Aktif hastalık; Tedavi sürüyor",
       "eslik_eden_kronik_hastalik_sayisi": "0",
       "_tedavi_onayi": false,
       "kaynak": "Sentetik veri (Sağlık İzi üreticisi); gerçek e-Nabız/hastane kaydı değildir",
       "kayit_tarihleri": {
        "tani": "2024",
        "son_olcum": "2026"
       },
       "akraba_no": 2,
       "genellestirildi": true,
       "_k": "22fcf133"
      }
     ],
     "ozet": {
      "akraba_sayisi": 2,
      "tedavi_donemi_sayisi": 3,
      "olumlu": 1,
      "olumsuz": 0,
      "yok": 1,
      "yetersiz": 1,
      "etiketler": {
       "olumlu": "Olumlu değişim",
       "olumsuz": "Olumsuz değişim",
       "yok": "Belirgin değişim yok",
       "yetersiz": "Değerlendirme için yeterli veri bulunmuyor"
      }
     }
    },
    {
     "icd": "M81",
     "ad": "Osteoporoz",
     "hastada_var": false,
     "hasta": null,
     "akrabalar": [
      {
       "derece": 2,
       "yas_araligi": "80-99",
       "tani_yasi": "50-59",
       "ilk_kayit_tarihi": "2001",
       "durum": "Aktif hastalık",
       "seyir": {
        "durum": "yetersiz",
        "etiket": "Bu hastalık için izlenen ölçüm tanımlı değil",
        "olcum_sayisi": 0
       },
       "tedaviler": [
        {
         "ilac": "Alendronat",
         "doz": "70 mg",
         "baslangic": "2001",
         "bitis": null,
         "durum": "devam ediyor",
         "bitis_nedeni": null,
         "sure_gun": 9210,
         "sonuc": "yetersiz",
         "sonuc_etiketi": "Değerlendirme için yeterli veri bulunmuyor",
         "neden": "Bu hastalık için izlenen bir ölçüm tanımlı değil.",
         "once": null,
         "son": null,
         "delta": null,
         "uyarilar": [
          "Gözlenen değişimdir; ilacın bu değişime neden olduğunu kanıtlamaz (diğer ilaçlar, yaşam tarzı, ölçüm değişkenliği ve doğal seyir etkili olabilir)."
         ],
         "kaynak": "Sentetik veri (Sağlık İzi üreticisi); gerçek e-Nabız/hastane kaydı değildir"
        }
       ],
       "olcumler": [],
       "izlem_testi": null,
       "son_bilinen_durum": "Aktif hastalık; Tedavi sürüyor",
       "eslik_eden_kronik_hastalik_sayisi": "0",
       "_tedavi_onayi": false,
       "kaynak": "Sentetik veri (Sağlık İzi üreticisi); gerçek e-Nabız/hastane kaydı değildir",
       "kayit_tarihleri": {
        "tani": "2001",
        "son_olcum": null
       },
       "akraba_no": 1,
       "genellestirildi": true,
       "_k": "28fcfaa5"
      }
     ],
     "ozet": {
      "akraba_sayisi": 1,
      "tedavi_donemi_sayisi": 1,
      "olumlu": 0,
      "olumsuz": 0,
      "yok": 0,
      "yetersiz": 1,
      "etiketler": {
       "olumlu": "Olumlu değişim",
       "olumsuz": "Olumsuz değişim",
       "yok": "Belirgin değişim yok",
       "yetersiz": "Değerlendirme için yeterli veri bulunmuyor"
      }
     }
    }
   ]
  }
 }
};
