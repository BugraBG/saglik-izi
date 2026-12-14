"""Frontend'in beklediği SABİT demo kişiler (frontend/js/mock-data.js ile birebir).

Bu kişiler her üretimde aynı kalır; 10.000 kişilik rastgele kohort ayrıca üretilir.
Hepsi uydurmadır.
"""
from datetime import date

BUGUN = date(2026, 12, 14)


def dogum(yas: int) -> date:
    """Yaştan doğum tarihi: yılın ortası (15 Haziran) varsayılır."""
    return date(BUGUN.year - yas, 6, 15)


# Hastalık adı → ICD-10 kodu (mock-data.js TANI_KODU ile aynı)
TANI_KODU = {
    "Tip 2 diyabet": "E11", "Miyokard enfarktüsü (52 yaş)": "I25.2", "Hipertansiyon": "I10",
    "Kolon kanseri": "C18", "Hipotiroidi": "E03.9", "Hiperlipidemi": "E78.5",
    "Osteoporoz": "M81", "Astım": "J45.9",
}

# İki ana demo hastanın ayrıntılı kayıtları
ANA_HASTALAR = {
    "SNT-0045": {
        "ad": "Aytaç", "soyad": "Demir", "yas": 45, "cinsiyet": "male",
        "tanilar": [("I10", "Esansiyel hipertansiyon"), ("J45.9", "Astım"),
                    ("E78.0", "Hiperkolesterolemi"), ("J06.9", "Üst solunum yolu enfeksiyonu")],
        "ilaclar": [("Ramipril", "5 mg"), ("Potasyum takviyesi", None),
                    ("Atorvastatin", "20 mg"), ("Salbutamol inhaler", None)],
        "alerjiler": ["Penisilin grubu antibiyotikler"],
        "bki": 29.1, "sigara": False,
    },
    "SNT-0082": {
        "ad": "Zeynep", "soyad": "Kaya", "yas": 32, "cinsiyet": "female",
        "tanilar": [("J30.1", "Polene bağlı alerjik rinit"), ("E55.9", "D vitamini eksikliği")],
        "ilaclar": [("Kolekalsiferol (D3 vitamini)", "1000 IU"), ("Setirizin", "10 mg")],
        "alerjiler": ["Polen"],
        "bki": 22.4, "sigara": False,
    },
}

E, K = "male", "female"
# (anahtar, ad soyad, yaş, cinsiyet, anne, baba, hastalıklar, aile analizine katılım, kimlik)
AILELER = [
    [
        ("dedeB", "Mehmet Demir", 92, E, None, None, ["Kolon kanseri"], True, "SNT-0103"),
        ("babaanne", "Fatma Demir", 89, K, None, None, [], True, "SNT-0106"),
        ("dedeA", "Ali Yıldız", 91, E, None, None, [], True, "SNT-0105"),
        ("anneanne", "Ayten Yıldız", 88, K, None, None, ["Osteoporoz"], True, "SNT-0107"),
        ("baba", "Hasan Demir", 70, E, "babaanne", "dedeB", ["Tip 2 diyabet", "Miyokard enfarktüsü (52 yaş)"], True, "SNT-0101"),
        ("amca", "Hüseyin Demir", 66, E, "babaanne", "dedeB", ["Hipertansiyon"], True, "SNT-0108"),
        ("hala", "Sevim Aksoy", 63, K, "babaanne", "dedeB", ["Hipotiroidi"], True, "SNT-0109"),
        ("anne", "Gül Demir", 68, K, "anneanne", "dedeA", ["Hipertansiyon"], True, "SNT-0102"),
        ("teyze", "Nermin Çetin", 65, K, "anneanne", "dedeA", ["Tip 2 diyabet"], True, "SNT-0110"),
        ("dayi", "Murat Yıldız", 60, E, "anneanne", "dedeA", [], False, "SNT-0111"),
        ("hasta", None, None, None, "anne", "baba", None, False, "SNT-0045"),
        ("kardes", "Emre Demir", 41, E, "anne", "baba", [], False, "SNT-0104"),
        ("kuzen1", "Burak Demir", 39, E, None, "amca", ["Kolon kanseri"], True, "SNT-0112"),
        ("kuzen2", "Selin Çetin", 36, K, "teyze", None, ["Astım"], False, "SNT-0113"),
    ],
    [
        ("zDedeA", "Kemal Arslan", 84, E, None, None, [], True, "SNT-0208"),
        ("zAnneanne", "Nuran Arslan", 81, K, None, None, ["Osteoporoz"], False, "SNT-0203"),
        ("zBabaanne", "Hatice Kaya", 83, K, None, None, [], True, "SNT-0204"),
        ("zAnne", "Derya Kaya", 58, K, "zAnneanne", "zDedeA", ["Hipotiroidi"], True, "SNT-0201"),
        ("zTeyze", "Pınar Arslan", 55, K, "zAnneanne", "zDedeA", ["Hipotiroidi"], True, "SNT-0205"),
        ("zDayi", "Okan Arslan", 52, E, "zAnneanne", "zDedeA", ["Hiperlipidemi"], True, "SNT-0206"),
        ("zBaba", "Serkan Kaya", 60, E, "zBabaanne", None, ["Hiperlipidemi"], True, "SNT-0202"),
        ("hasta", None, None, None, "zAnne", "zBaba", None, False, "SNT-0082"),
        ("zKuzen", "Ece Arslan", 27, K, None, "zDayi", ["Astım"], False, "SNT-0207"),
    ],
]


def tc_yap(kimlik: str) -> str:
    """SNT-0045 → 00000000045 (frontend demo girişiyle aynı)."""
    return kimlik.split("-")[1].zfill(11)


def demo_kayitlari():
    """Veritabanına yazılacak satırları üretir: (kisiler, tanilar, ilaclar, alerjiler)."""
    kisiler, tanilar, ilaclar, alerjiler = [], [], [], []
    for aile_no, aile in enumerate(AILELER, start=1):
        kimlik = {anahtar: kid for anahtar, *_, kid in aile}
        for anahtar, ad_soyad, yas, cinsiyet, anne, baba, durumlar, katilim, kid in aile:
            if ad_soyad is None:  # ana demo hasta
                h = ANA_HASTALAR[kid]
                ad, soyad, yas, cinsiyet = h["ad"], h["soyad"], h["yas"], h["cinsiyet"]
                bki, sigara = h["bki"], h["sigara"]
                tanilar += [{"kisi_id": kid, "icd_kodu": kod, "ad": tad} for kod, tad in h["tanilar"]]
                ilaclar += [{"kisi_id": kid, "ad": iad, "doz": doz} for iad, doz in h["ilaclar"]]
                alerjiler += [{"kisi_id": kid, "ad": a} for a in h["alerjiler"]]
            else:
                ad, soyad = ad_soyad.rsplit(" ", 1)
                bki, sigara = None, None
                tanilar += [{"kisi_id": kid, "icd_kodu": TANI_KODU[d], "ad": d} for d in durumlar]
            kisiler.append({
                "id": kid, "tc": tc_yap(kid), "ad": ad, "soyad": soyad, "cinsiyet": cinsiyet,
                "dogum_tarihi": dogum(yas), "anne_id": kimlik.get(anne), "baba_id": kimlik.get(baba),
                "aile_no": aile_no, "aile_katilimi": katilim, "bki": bki, "sigara": sigara, "demo": True, "vefat": False,
            })
    return kisiler, tanilar, ilaclar, alerjiler
