"""Tahlil (laboratuvar ve ölçüm) tanımları: kısa kod → LOINC kodu, ad, birim, referans aralığı.

LOINC, tahlillerin uluslararası numarasıdır (hastalıklar için ICD-10 neyse tahliller için LOINC o).
Kısa kodlar frontend/js/mock-data.js içindeki TESTLER ile aynıdır (sbp, ldl, k, kre, alt, pef, dvit).
Referans aralıkları genel erişkin değerleridir (laboratuvara göre küçük farklar olabilir).
LOINC kodları loinc.org kayıtlarıyla karşılaştırıldı (14.12.2026).
"""

# kısa kod: (LOINC, ad, birim, referans alt, referans üst, kategori)
TESTLER = {
    "sbp":    ("8480-6",  "Sistolik kan basıncı",          "mmHg",   None, 139,  "vital-signs"),
    "dbp":    ("8462-4",  "Diastolik kan basıncı",         "mmHg",   None, 89,   "vital-signs"),
    "hba1c":  ("4548-4",  "HbA1c",                         "%",      None, 5.6,  "laboratory"),
    "glukoz": ("1558-6",  "Açlık kan şekeri",              "mg/dL",  70,   99,   "laboratory"),
    "tk":     ("2093-3",  "Total kolesterol",              "mg/dL",  None, 189,  "laboratory"),
    "hdl":    ("2085-9",  "HDL kolesterol",                "mg/dL",  40,   None, "laboratory"),
    "ldl":    ("13457-7", "LDL kolesterol",                "mg/dL",  None, 129,  "laboratory"),
    "tg":     ("2571-8",  "Trigliserid",                   "mg/dL",  None, 149,  "laboratory"),
    "kre":    ("2160-0",  "Kreatinin",                     "mg/dL",  0.7,  1.3,  "laboratory"),
    "k":      ("2823-3",  "Serum potasyum",                "mmol/L", 3.5,  5.1,  "laboratory"),
    "alt":    ("1742-6",  "ALT (karaciğer enzimi)",        "U/L",    0,    41,   "laboratory"),
    "tsh":    ("3016-3",  "TSH",                           "mIU/L",  0.4,  4.0,  "laboratory"),
    "dvit":   ("62292-8", "25-OH D vitamini (D2+D3)",      "ng/mL",  30,   100,  "laboratory"),
    "pef":    ("19935-6", "Tepe akım hızı (PEF)",          "L/dk",   None, None, "vital-signs"),
}

# Birimlerin UCUM kodları (FHIR valueQuantity.code; ekranda görünen birim yukarıdaki Türkçe yazımdır)
UCUM = {"mmHg": "mm[Hg]", "%": "%", "mg/dL": "mg/dL", "mmol/L": "mmol/L", "U/L": "U/L",
        "mIU/L": "m[IU]/L", "ng/mL": "ng/mL", "L/dk": "L/min"}
