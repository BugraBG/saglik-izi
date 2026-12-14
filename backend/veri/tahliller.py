"""Tahlil üretici: kişinin hastalıkları ve ilaçlarıyla TUTARLI ölçüm değerleri.

Kurallar (tanı eşikleri klinik kılavuzlardan, normal değer ortalamaları STEPS 2017'den):
  * Hipertansiyon: tedavisiz ≥140/90; ilaçla kontrol altına iner. Hastalığı yoksa <140/90.
  * Diyabet: HbA1c ≥6,5; ilaçla ~7'ye iner. Yoksa <6,5 (yaşla hafif artar; STEPS Tablo 51 ort. 5,4–6,5).
    Açlık şekeri: diyabeti olmayanda <126 (STEPS: genel ortalama 97,8 mg/dl, %7,9'unda 110–126 arası);
    diyabette HbA1c'den hesaplanan ortalama şekerin (ADAG: 28,7×HbA1c − 46,7) biraz altında (YAKLAŞIM:
    açlık değeri gün içi ortalamadan düşüktür; −15 mg/dl alındı) ve en az 126.
  * Hiperlipidemi: total kolesterol ≥190; statinle düşer. Yoksa <190, ortalama STEPS Tablo 53'ten.
    Trigliserid ortalaması STEPS Tablo 55'ten (yaş grubu × cinsiyet). LDL = TK − HDL − TG/5 (Friedewald).
  * Hipotiroidi: TSH yüksek; levotiroksinle normale iner.
  * İlaç yan etkileri: ACE inhibitörü/ARB potasyumu hafif yükseltir; statin ALT'yi hafif artırır.
İlaç kullanan kişinin İLK tahlili tedavi öncesidir; sonraki tahlillerde değer hedefe doğru iner
(frontend'deki "tedavi takibi" ekranı bunu gösterir). Tüm değerler uydurmadır.
"""
import random
from datetime import date

from veri.demo_kisiler import BUGUN

TOHUM = 2030

# STEPS 2017, yaş grubu (15-29, 30-44, 45-59, 60-69, 70+) × cinsiyet ortalamaları (mg/dl)
TK_ORTALAMA = {"male": [137.8, 160.4, 168.1, 164.4, 156.9], "female": [141.8, 163.4, 189.5, 191.2, 192.0]}  # Tablo 53
TG_ORTALAMA = {"male": [109.9, 137.1, 143.1, 144.0, 116.4], "female": [87.7, 112.2, 145.8, 141.4, 135.6]}   # Tablo 55
ACE_ARB = {"Ramipril", "Valsartan"}
STATIN = {"Atorvastatin", "Rosuvastatin"}


def _bant(yas):
    return 0 if yas < 30 else 1 if yas < 45 else 2 if yas < 60 else 3 if yas < 70 else 4


def _ziyaret_tarihleri(zar) -> list[date]:
    """2026'da 1-4 tahlil günü (bugünden önce), eskiden yeniye."""
    n = zar.choice([1, 2, 2, 3, 4])
    aylar = sorted(zar.sample(range(1, BUGUN.month + 1), n))
    return [date(BUGUN.year, ay, zar.randint(1, 28 if ay < BUGUN.month else BUGUN.day)) for ay in aylar]


def _gecis(once, sonra, i, n):
    """Tedavi etkisi: ilk ziyaret 'once', son ziyaret 'sonra', arası doğrusal."""
    return once if n == 1 else once + (sonra - once) * i / (n - 1)


def kisi_tahlilleri(zar, cinsiyet, yas, obez, hastaliklar: set, ilaclar: set) -> list[tuple[str, float, date]]:
    erkek = cinsiyet == "male"
    tarihler = _ziyaret_tarihleri(zar)
    n = len(tarihler)
    tedavili = lambda h, *adlar: h in hastaliklar and bool(ilaclar & set(adlar))

    # --- Kişinin "gerçek" düzeyleri (tedavi öncesi ve tedavi sonrası) ---
    if "hipertansiyon" in hastaliklar:
        sbp0, dbp0 = max(zar.gauss(152, 11), 141), max(zar.gauss(94, 7), 90)
        ilacli = tedavili("hipertansiyon", "Ramipril", "Amlodipin", "Valsartan")
        sbp1, dbp1 = (zar.gauss(132, 7), zar.gauss(82, 5)) if ilacli else (sbp0, dbp0)
    else:
        sbp0 = sbp1 = min(max(zar.gauss(112 + 0.3 * (yas - 15), 9), 95), 138)
        dbp0 = dbp1 = min(max(zar.gauss(70 + 0.15 * (yas - 15), 7), 55), 88)

    if "diyabet" in hastaliklar:
        a1c0 = max(zar.gauss(8.0, 1.1), 6.6)
        a1c1 = max(zar.gauss(7.0, 0.6), 6.0) if tedavili("diyabet", "Metformin") else a1c0
    else:
        a1c0 = a1c1 = min(max(zar.gauss(5.3 + 0.008 * (yas - 15) + (0.2 if obez else 0), 0.3), 4.5), 6.3)

    hdl = max(zar.gauss(41 if erkek else 51, 9), 22)    # STEPS: HDL ortalaması E 40,5 / K 51,2
    tg = max(zar.gauss(TG_ORTALAMA[cinsiyet][_bant(yas)] + (25 if obez else -5), 40), 40)
    if "hiperlipidemi" in hastaliklar:
        tk0 = max(zar.gauss(228, 22), 191)
        tk1 = zar.gauss(172, 15) if tedavili("hiperlipidemi", *STATIN) else tk0
    else:
        tk0 = tk1 = min(max(zar.gauss(TK_ORTALAMA[cinsiyet][_bant(yas)] - 8, 22), 110), 189)

    if "hipotiroidi" in hastaliklar:
        tsh0 = max(zar.gauss(9, 3), 4.6)
        tsh1 = max(zar.gauss(2.4, 0.9), 0.5) if tedavili("hipotiroidi", "Levotiroksin") else tsh0
    else:
        tsh0 = tsh1 = min(max(zar.lognormvariate(0.6, 0.45), 0.4), 4.0)

    kre = max(zar.gauss(0.95 if erkek else 0.74, 0.12) + max(yas - 40, 0) * 0.003, 0.45)
    k_ = zar.gauss(4.3, 0.3)
    alt = max(zar.gauss(26 if erkek else 19, 8) + (6 if obez else 0), 7)
    # D vitamini: kaynaklı bir Türkiye dağılımı eklenmedi; düşük düzeyler yaygın kabul edilerek
    # ortalama 16-18 ng/ml VARSAYILDI (raporda varsayım olarak belirtilmeli).
    dvit = min(max(zar.gauss(18 if erkek else 16, 8), 4), 60)
    tsh_bak = "hipotiroidi" in hastaliklar or zar.random() < .3
    dvit_bak = zar.random() < .4

    sonuc = []
    for i, t in enumerate(tarihler):
        g = lambda a, b: _gecis(a, b, i, n)
        tk = g(tk0, tk1) + zar.gauss(0, 6)
        hdl_i, tg_i = hdl + zar.gauss(0, 3), max(tg + zar.gauss(0, 15), 40)
        a1c = g(a1c0, a1c1) + zar.gauss(0, 0.15)
        if "diyabet" in hastaliklar:
            glukoz = max(28.7 * a1c - 46.7 - 15 + zar.gauss(0, 10), 126 if i == 0 else 95)
        else:
            glukoz = min(max(zar.gauss(88 + 0.15 * (yas - 15) + (4 if obez else 0), 12), 65), 125)
        olcum = {
            "sbp": g(sbp0, sbp1) + zar.gauss(0, 4), "dbp": g(dbp0, dbp1) + zar.gauss(0, 3),
            "hba1c": a1c, "glukoz": glukoz,
            "tk": tk, "hdl": hdl_i, "tg": tg_i, "ldl": max(tk - hdl_i - tg_i / 5, 30),
            "kre": kre + zar.gauss(0, 0.04),
            "k": k_ + (0.15 * i if ilaclar & ACE_ARB else 0) + zar.gauss(0, 0.1),
            "alt": alt + (4 * i if ilaclar & STATIN else 0) + zar.gauss(0, 3),
        }
        if tsh_bak:
            olcum["tsh"] = max(g(tsh0, tsh1) + zar.gauss(0, 0.3), 0.1)
        if dvit_bak:
            olcum["dvit"] = max(dvit + zar.gauss(0, 2), 3)
        for test, deger in olcum.items():
            sonuc.append((test, round(deger, 2 if test in ("hba1c", "kre", "k", "tsh") else 1), t))
    return sonuc


def tahlil_uret(ozellik, hastaliklari, ilac_adlari) -> list[dict]:
    """Yaşayan 15+ yaş herkes için tahlil satırları. ilac_adlari: kişi → kullandığı ilaç adları."""
    zar = random.Random(TOHUM)
    satirlar = []
    for kid, cinsiyet, yas, obez, _sigara, _anne, _baba, vefat in ozellik:
        if vefat or yas < 15:
            continue
        for test, deger, tarih in kisi_tahlilleri(zar, cinsiyet, yas, obez, hastaliklari[kid],
                                                  ilac_adlari.get(kid, set())):
            satirlar.append({"kisi_id": kid, "test": test, "deger": deger, "tarih": tarih})
    return satirlar


# Demo hastaların tahlilleri: frontend/js/mock-data.js TAHLILLER ile birebir (ay ortası alınır)
DEMO_TAHLILLER = {
    "SNT-0045": {
        "sbp": [("2026-02", 152), ("2026-06", 142), ("2026-09", 134), ("2026-11", 132)],
        "ldl": [("2026-02", 172), ("2026-06", 128), ("2026-09", 108), ("2026-11", 104)],
        "k":   [("2026-02", 4.3), ("2026-06", 4.6), ("2026-09", 5.2), ("2026-11", 5.4)],
        "kre": [("2026-02", 0.95), ("2026-06", 1.0), ("2026-09", 1.04), ("2026-11", 1.05)],
        "alt": [("2026-02", 28), ("2026-06", 31), ("2026-09", 33), ("2026-11", 30)],
        "pef": [("2026-02", 430), ("2026-06", 436), ("2026-09", 428), ("2026-11", 432)],
    },
    "SNT-0082": {
        "dvit": [("2026-05", 14), ("2026-08", 28), ("2026-11", 33)],
    },
}


def demo_tahlilleri() -> list[dict]:
    return [{"kisi_id": kid, "test": test, "deger": deger, "tarih": date(int(ay[:4]), int(ay[5:]), 15)}
            for kid, testler in DEMO_TAHLILLER.items() for test, liste in testler.items()
            for ay, deger in liste]
