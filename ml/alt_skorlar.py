"""Dört alt skor (Ara rapor 3.6): G ailesel yatkınlık, P kişisel geçmiş ve yaşam tarzı, C çapraz etkiler,
M mevsimsel ve bulaşıcı risk. Hepsi 0–1 arasına normalize edilir.

Tüm katsayı ve kurallar ml/yapilandirma.py içindedir ve "doğrulanmamış prototip varsayımı"dır.
Her fonksiyon (girdi, hedef) alır; HEDEF HASTALIĞIN kendi tanı kaydı ve ondan türeyen kurallar hesaba KATILMAZ
(veri sızıntısı önlemi: hedef = "kişide bu hastalık var mı" olduğundan, hedefin tanı kaydı girdi olamaz).

Eksik veri (None) ile "sıfır risk" ayrı tutulur: AltSkor.durum bunu açıkça söyler; model matrisinde eksik değer
NaN olur (0 yazılmaz).

Model özellikleri (ozellik_adlari) ve SHAP gruplaması (ozellik_grubu) da burada tanımlıdır.
"""
import math
from dataclasses import dataclass, field

import pandas as pd

from ml import yapilandirma as cfg
from ml.ozellikler import HASTALIK_KODU, KisiGirdisi


@dataclass
class AltSkor:
    deger: float | None                    # 0–1; None = hesaplanamadı (veri yok)
    durum: str                             # hesaplandi / onay_yok / onayli_akraba_yok / eksik_veri / ...
    ayrinti: dict = field(default_factory=dict)


def hedef_hastaliklari(hedef: str) -> frozenset:
    return frozenset(cfg.HEDEFLER[hedef]["etiket_hastaliklari"])


# ------------------------------------------------------------------ #
# G – Ailesel yatkınlık:  G = min(1, Σ wᵢ·Iᵢ) · g        (Denklem 1)
# ------------------------------------------------------------------ #
def g_skoru(girdi: KisiGirdisi, hedef: str) -> AltSkor:
    """Iᵢ = onaylı akrabada hedef hastalığın olması. ONAY YOKSA G = 0 (hasta VE akraba onayı gerekir;
    onay kontrolü girdileri_yukle() içinde veritabanındaki Kisi.aile_katilimi değerlerinden yapılmıştır)."""
    if not girdi.aile_katiliyor:
        return AltSkor(0.0, "onay_yok", {"onayli_akraba": 0})
    if not girdi.akrabalar:
        return AltSkor(0.0, "onayli_akraba_yok", {"onayli_akraba": 0})
    hastaliklar = hedef_hastaliklari(hedef)
    toplam = sum(cfg.AGIRLIK[d] for d, h in girdi.akrabalar if hastaliklar & h)
    g = cfg.G_GECIS[hedef]
    return AltSkor(min(1.0, toplam) * g, "hesaplandi",
                   {"onayli_akraba": len(girdi.akrabalar), "etkili_akraba": sum(bool(hastaliklar & h) for _, h in girdi.akrabalar),
                    "g": g})


# ------------------------------------------------------------------ #
# P – Kişisel geçmiş ve yaşam tarzı
# ------------------------------------------------------------------ #
def p_skoru(girdi: KisiGirdisi, hedef: str) -> AltSkor:
    """P = Σ aᵢ·bileşenᵢ / Σ aᵢ (yalnızca bilinen bileşenler). Bilinmeyen BKİ/sigara atlanır, sıfır sayılmaz."""
    haric = hedef_hastaliklari(hedef)
    bilesenler, eksik = {}, []
    bilesenler["yas"] = min(max(girdi.yas, 0), cfg.YAS_TAVAN) / cfg.YAS_TAVAN
    if girdi.sigara is None:
        eksik.append("sigara")
    else:
        bilesenler["sigara"] = float(girdi.sigara)
    if girdi.bki is None:
        eksik.append("bki")
    else:
        bilesenler["obezite"] = float(girdi.bki >= cfg.OBEZ_BKI)
    bilesenler["tani_yuku"] = min(len(girdi.tanilar - haric), cfg.TANI_TAVAN) / cfg.TANI_TAVAN
    pay = sum(cfg.P_AGIRLIK[k] * v for k, v in bilesenler.items())
    payda = sum(cfg.P_AGIRLIK[k] for k in bilesenler)
    return AltSkor(pay / payda, "eksik_veri" if eksik else "hesaplandi", {"bilesenler": bilesenler, "eksik": eksik})


# ------------------------------------------------------------------ #
# C – Çapraz etkiler (eşlik eden hastalık kombinasyonları)
# ------------------------------------------------------------------ #
def c_kurallari_uygula(tanilar, bki, sigara, haric=frozenset(), kurallar=None) -> tuple[float, list, list]:
    """Dönüş: (C değeri 0–1, tetiklenen kural kimlikleri, değerlendirilemeyen kural kimlikleri)."""
    kurallar = cfg.C_KURALLARI if kurallar is None else kurallar
    tetiklenen, degerlendirilemeyen, toplam = [], [], 0.0
    for k in kurallar:
        if haric & set(k["gerekli"]):
            continue                                   # hedef hastalığı içeren kural bu hedef için atlanır
        if "bki_en_az" in k and bki is None:
            degerlendirilemeyen.append(k["id"])
            continue
        if "sigara" in k and sigara is None:
            degerlendirilemeyen.append(k["id"])
            continue
        if not set(k["gerekli"]) <= set(tanilar):
            continue
        if "bki_en_az" in k and bki < k["bki_en_az"]:
            continue
        if "sigara" in k and bool(sigara) != k["sigara"]:
            continue
        tetiklenen.append(k["id"])
        toplam += k["puan"]
    return min(1.0, toplam), tetiklenen, degerlendirilemeyen


def c_skoru(girdi: KisiGirdisi, hedef: str) -> AltSkor:
    deger, tetiklenen, belirsiz = c_kurallari_uygula(girdi.tanilar, girdi.bki, girdi.sigara, hedef_hastaliklari(hedef))
    return AltSkor(deger, "eksik_veri" if belirsiz else "hesaplandi", {"tetiklenen": tetiklenen, "degerlendirilemeyen": belirsiz})


# ------------------------------------------------------------------ #
# M – Mevsimsel ve bulaşıcı risk
# ------------------------------------------------------------------ #
def akut_puani(icd_kodlari) -> tuple[float, str | None]:
    en_iyi, kod = 0.0, None
    for icd in icd_kodlari:
        p = cfg.AKUT_ICD.get(icd[:3], 0.0)
        if p > en_iyi:
            en_iyi, kod = p, icd
    return en_iyi, kod


def m_skoru(girdi: KisiGirdisi, hedef: str) -> AltSkor:
    """M = min(1, sezon[ay] · akut_puanı · (1 + artış·[kronik solunum hastalığı])).
    Tanı tarihi tabloda olmadığından aktif akut tanı bugün de sürüyor sayılır (tarih uydurulmaz)."""
    akut, kod = akut_puani(girdi.icd_kodlari)
    kronik = cfg.KRONIK_SOLUNUM_HASTALIK in girdi.tanilar and cfg.KRONIK_SOLUNUM_HASTALIK not in hedef_hastaliklari(hedef)
    sezon = cfg.SEZON[girdi.ay]
    deger = min(1.0, sezon * akut * (1 + (cfg.KRONIK_SOLUNUM_ARTISI if kronik else 0)))
    return AltSkor(deger, "hesaplandi" if akut else "akut_kayit_yok",
                   {"sezon": sezon, "akut_icd": kod, "kronik_solunum": bool(kronik)})


# ------------------------------------------------------------------ #
# Model özellikleri ve gruplar
# ------------------------------------------------------------------ #
HAM_P = ("yas", "erkek", "bki", "sigara")


def ozellik_adlari(hedef: str) -> list[str]:
    """Hedef için model girdileri (sıra sabit). Hedef hastalığın kendi kendi_<hastalık> sütunu YOKTUR."""
    haric = hedef_hastaliklari(hedef)
    kendi = [f"kendi_{h}" for h in HASTALIK_KODU if h not in haric]
    return ["g_skor", *HAM_P, *kendi, "p_skoru", "c_skoru", "m_skoru"]


def ozellik_grubu(ad: str) -> str:
    if ad == "g_skor":
        return "G"
    if ad == "c_skoru":
        return "C"
    if ad == "m_skoru":
        return "M"
    return "P"          # yas, erkek, bki, sigara, kendi_*, p_skoru


def alt_skorlar(girdi: KisiGirdisi, hedef: str) -> dict[str, AltSkor]:
    return {"G": g_skoru(girdi, hedef), "P": p_skoru(girdi, hedef), "C": c_skoru(girdi, hedef), "M": m_skoru(girdi, hedef)}


def ozellik_satiri(girdi: KisiGirdisi, hedef: str) -> dict[str, float]:
    s = alt_skorlar(girdi, hedef)
    nan = math.nan
    satir = {"g_skor": s["G"].deger, "yas": float(girdi.yas), "erkek": float(girdi.erkek),
             "bki": nan if girdi.bki is None else float(girdi.bki),
             "sigara": nan if girdi.sigara is None else float(girdi.sigara),
             "p_skoru": s["P"].deger, "c_skoru": s["C"].deger, "m_skoru": s["M"].deger}
    for h in HASTALIK_KODU:
        if h not in hedef_hastaliklari(hedef):
            satir[f"kendi_{h}"] = float(h in girdi.tanilar)
    return satir


def ozellik_matrisi(girdiler: list, hedef: str) -> pd.DataFrame:
    adlar = ozellik_adlari(hedef)
    satirlar = [ozellik_satiri(g, hedef) for g in girdiler]
    return pd.DataFrame(satirlar, index=[g.id for g in girdiler])[adlar].astype(float)
