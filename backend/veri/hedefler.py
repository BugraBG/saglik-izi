"""Hastalık hedef oranları: yaş grubu ve cinsiyete göre (kaynaklar: docs/veri-kaynaklari.md).

Fabrika bu tablolara ulaşana kadar kendini ayarlar (bkz. fabrika.kalibre_et).
Yaş grupları Sağlık Bakanlığı / DSÖ STEPS 2017 raporundakiyle aynıdır.

İki tür hedef var:
  * "bant": her yaş grubu için doğrudan oran (kaynakta yaş tablosu var)
  * "sekil": kaynakta yalnızca TOPLAM oran var; yaşa göre dağılım bir şekille
             (göreli ağırlıklar) verilir, fabrika şekli toplam tutacak biçimde ölçekler.
Oranlar 0–1 arasıdır (0,173 = %17,3).
"""

# 15-29, 30-44, 45-59, 60-69, 70+
BANTLAR = [(15, 29), (30, 44), (45, 59), (60, 69), (70, 200)]


def bant(yas: int) -> int | None:
    """Yaşın hangi gruba düştüğü; 15 yaş altı için None."""
    for i, (alt, ust) in enumerate(BANTLAR):
        if alt <= yas <= ust:
            return i
    return None


# Hipertansiyon (ölçülen ≥140/90 VEYA ilaç): raporda yalnızca uç yaş grupları (11,2 / 73,0) ve toplam (27,7) var.
# İlaçsız yükseklik ise her yaş grubu için var (Grafik 37). Ara değerler şöyle türetilir:
#   oran = ilaç dahil / ilaçsız  → uçlarda 11,2/10,0 = 1,12 ve 73,0/50,0 = 1,46; arada doğrusal artar.
# Sağlama: TÜİK 15+ nüfus yaş paylarıyla (~%27/30/23/11/9) ağırlıklı toplam %27,7 çıkar = raporun toplamı.
_HT_ILACSIZ = [.100, .133, .260, .367, .500]
_HT_ORAN = [1.12 + (1.46 - 1.12) * i / 4 for i in range(5)]
_HT = [p * o for p, o in zip(_HT_ILACSIZ, _HT_ORAN)]   # ≈ [.112, .160, .335, .505, .730]
# Cinsiyet farkı toplamlardan: E 26,1 / K 29,3 (toplam 27,7).

# Kalp krizi: STEPS "kalp krizi + kalp kaynaklı göğüs ağrısı + inme" ölçüyor. Bizde yalnızca
# geçirilmiş kalp krizi (I25.2) var → bu değerlerin YARISI alındı (VARSAYIM, raporda belirtilmeli).
_KDH_E = [.012, .014, .066, .201, .195]
_KDH_K = [.014, .010, .072, .106, .183]

HEDEFLER = {
    "hipertansiyon": {"tur": "bant", "kaynak": "STEPS 2017 Grafik 36-37 (ara yaş grupları ilaçsız eğriden türetildi)",
                      "male": [p * 26.1 / 27.7 for p in _HT], "female": [p * 29.3 / 27.7 for p in _HT]},
    "diyabet": {"tur": "bant", "kaynak": "STEPS 2017 Grafik 44",
                "male": [.040, .109, .268, .382, .389], "female": [.016, .109, .304, .443, .459]},
    "astim": {"tur": "bant", "kaynak": "STEPS 2017 Grafik 23",
              "male": [.041, .042, .057, .068, .085], "female": [.054, .070, .120, .117, .155]},
    "mi": {"tur": "bant", "kaynak": "STEPS 2017 Grafik 20 × 0,5 (varsayım)",
           "male": [p / 2 for p in _KDH_E], "female": [p / 2 for p in _KDH_K]},

    # Kolesterol ≥190 veya ilaç: toplam E %20,9 / K %28,5 (15+). Yaş şekli, yaş grubu
    # kolesterol ortalamalarından (Tablo 53) türetildi: ortalama − 120 mg/dl.
    "hiperlipidemi": {"tur": "sekil", "kaynak": "STEPS 2017 Grafik 45 + Tablo 53 (şekil türetildi)",
                      "kapsam": 15,
                      "toplam": {"male": .209, "female": .285},
                      "male": [17.8, 40.4, 48.1, 44.4, 36.9], "female": [21.8, 43.4, 69.5, 71.2, 72.0]},
    # Kolorektal kanser: GLOBOCAN 2024 5 yıllık prevalans yüz binde 72 (TÜM nüfus).
    # Cinsiyet oranı yeni vakalardan (E 12.463 / K 8.709). Yaş şekli: 65-75'te tepe (ikincil kaynak).
    "kolon": {"tur": "sekil", "kaynak": "GLOBOCAN 2024 (yaş şekli varsayım)",
              "kapsam": 0,
              "toplam": {"male": .00072 * 2 * 12463 / 21172, "female": .00072 * 2 * 8709 / 21172},
              "male": [0, .05, .3, .8, 1.0], "female": [0, .05, .3, .8, 1.0]},
    # Osteoporoz: 50+ yaş E %7,5 / K %12,9 — TEMD Osteoporoz Kılavuzu 2025, bölüm 1.1 (FRAKTÜRK'e atıfla). FRACTURK'ün özgün
    # yayını ve IOF Türkiye profili kadınlarda femur boynu için ~%33 bildirir; kaynaklar çelişir, TEMD rakamı kullanıldı
    # (docs/veri-kaynaklari.md). Yaşla artış şekli varsayım; 45-59 grubunun bir kısmı 50 altı olduğu için düşük ağırlık.
    "osteoporoz": {"tur": "sekil", "kaynak": "TEMD 2025 (FRAKTÜRK atfı; özgün yayınla çelişir), yaş şekli varsayım",
                   "kapsam": 50,
                   "toplam": {"male": .075, "female": .129},
                   "male": [0, 0, .4, 1.0, 2.0], "female": [0, 0, .4, 1.0, 2.0]},
    # Hipotiroidi: yalnızca belirgin (aşikar, ilaç başlanan) hipotiroidi; TEMD %0,1–2 → ~%2 alındı.
    # Kadında ~4 kat sık, yaşla artar (ikincil kaynak; oranlar varsayım).
    "hipotiroidi": {"tur": "sekil", "kaynak": "TEMD kılavuzu (oranlar varsayım)",
                    "kapsam": 15,
                    "toplam": {"male": .008, "female": .032},
                    "male": [1, 1.5, 2, 2.5, 3], "female": [1, 1.5, 2, 2.5, 3]},
}

# 15 yaş altında yalnızca astım üretilir (STEPS 15 yaş altını kapsamaz; VARSAYIM)
COCUK_ASTIM = .05

# Teşhis oranı: gerçekte hastalığı olanların (yukarıdaki hedefler: ölçüm VEYA ilaç) ne kadarı doktordan
# tanı almış? Kalanı "teşhis edilmemiş": tanı kodu ve ilacı yoktur ama tahlilleri hastalığı gösterir.
#   Hipertansiyon: tanı almış (beyan) E %12,3 / K %20,0 (STEPS Grafik 16)  ÷  gerçek E %26,1 / K %29,3
#   Diyabet:       tanı almış (beyan) E %7,6  / K %10,6 (STEPS Grafik 17)  ÷  gerçek E %16,3 / K %18,3
# VARSAYIM: oran yaştan bağımsız alındı (raporda yaş kırılımı yok).
TESHIS_ORANI = {
    "hipertansiyon": {"male": 12.3 / 26.1, "female": 20.0 / 29.3},
    "diyabet": {"male": 7.6 / 16.3, "female": 10.6 / 18.3},
}


def hedefleri_coz(kisiler: list[tuple[str, int]]) -> dict:
    """Her hastalık için (cinsiyet, yaş grubu) → hedef oran tablosu.
    kisiler: [(cinsiyet, yaş), ...] — 'sekil' hedeflerini toplamı tutacak biçimde ölçeklemek için."""
    sonuc = {}
    for anahtar, h in HEDEFLER.items():
        tablo = {}
        for c in ("male", "female"):
            if h["tur"] == "bant":
                deger = h[c]
            else:
                # Toplam = Σ s·şekil(kişi) / kapsamdaki kişi sayısı  →  s'yi çöz
                kapsam = [y for cc, y in kisiler if cc == c and y >= h["kapsam"]]
                agirlik = sum(h[c][bant(y)] for y in kapsam if bant(y) is not None)
                s = h["toplam"][c] * len(kapsam) / agirlik if agirlik else 0
                deger = [s * w for w in h[c]]
            for i, p in enumerate(deger):
                tablo[(c, i)] = p
        sonuc[anahtar] = tablo
    return sonuc
