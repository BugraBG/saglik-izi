"""Özellik mühendisliği, G formülü, çift taraflı onay, ICD-10 eşleştirmeleri, eksik veri, veri sızıntısı kontrolleri."""
import math

import numpy as np
import pytest
from sklearn.model_selection import StratifiedGroupKFold

from app.modeller import GizliHastalik, Kisi, Tahlil
from ml import alt_skorlar as alt
from ml import egitim
from ml import yapilandirma as cfg
from ml.ozellikler import KisiGirdisi, girdileri_yukle, hastalik_adi


def girdi(**kw):
    taban = dict(id="T-1", yas=50, erkek=1, bki=27.0, sigara=0, tanilar=frozenset(), icd_kodlari=(), aile_katiliyor=True,
                 akrabalar=(), toplam_akraba=0, ay=12)
    taban.update(kw)
    return KisiGirdisi(**taban)


# ---------------- G: Denklem 1 ----------------
def test_g_denklem1_agirliklar():
    g = lambda akr, **kw: alt.g_skoru(girdi(akrabalar=tuple(akr), **kw), "diyabet")
    D = frozenset({"diyabet"})
    assert g([(1, D)]).deger == pytest.approx(0.50)
    assert g([(2, D)]).deger == pytest.approx(0.25)
    assert g([(3, D)]).deger == pytest.approx(0.125)
    assert g([(1, D), (2, D), (3, D)]).deger == pytest.approx(0.875)
    assert g([(1, D), (1, D), (2, D)]).deger == pytest.approx(1.0)          # min(1, 1.25)
    assert g([(1, frozenset({"astim"}))]).deger == 0.0                         # başka hastalık sayılmaz
    assert g([(1, D)]).durum == "hesaplandi"


def test_g_g_parametresi_yapilandirilabilir(monkeypatch):
    monkeypatch.setitem(cfg.G_GECIS, "diyabet", 0.4)
    assert alt.g_skoru(girdi(akrabalar=((1, frozenset({"diyabet"})),)), "diyabet").deger == pytest.approx(0.20)


def test_g_onay_yoksa_sifir():
    D = frozenset({"diyabet"})
    kapali = alt.g_skoru(girdi(aile_katiliyor=False, akrabalar=((1, D),)), "diyabet")
    assert kapali.deger == 0.0 and kapali.durum == "onay_yok"
    bos = alt.g_skoru(girdi(aile_katiliyor=True, akrabalar=()), "diyabet")
    assert bos.deger == 0.0 and bos.durum == "onayli_akraba_yok"


def test_hedef_ve_kolon_hedefleri_tanimli():
    for h in cfg.HEDEFLER:
        assert h in cfg.G_GECIS
        assert "g_skor" in alt.ozellik_adlari(h)


# ---------------- Çift taraflı onay (veritabanından) ----------------
def test_cift_tarafli_onay_veritabanindan(onay_koru):
    """Demo aile 1: SNT-0045 (hasta). Kolon kanseri: dedeB SNT-0103 (2. derece), kuzen1 SNT-0112 (3. derece), ikisi de katılıyor."""
    from app.veritabani import SessionLocal

    def g_kolon():
        with SessionLocal() as s:
            gi = girdileri_yukle(s, ["SNT-0045"])[0]
        return alt.g_skoru(gi, "kolon"), gi

    onay_koru("SNT-0045", True)
    onay_koru("SNT-0103", True)
    onay_koru("SNT-0112", True)
    g, gi = g_kolon()
    assert g.deger == pytest.approx(0.25 + 0.125) and gi.akrabalar          # dedeB (2. derece) + kuzen1 (3. derece)
    onay_koru("SNT-0045", False)                                              # hasta katılmıyor → G = 0
    g, gi = g_kolon()
    assert g.deger == 0.0 and g.durum == "onay_yok" and gi.akrabalar == ()
    onay_koru("SNT-0045", True)
    onay_koru("SNT-0103", False)                                              # akraba katılmıyor → katkısı yok
    g, _ = g_kolon()
    assert g.deger == pytest.approx(0.125)
    onay_koru("SNT-0112", False)
    g, gi = g_kolon()
    assert g.deger == 0.0 and g.durum == "hesaplandi"
    assert all(isinstance(d, int) for d, _ in gi.akrabalar)                   # akrabalar kimliksiz: (derece, hastalıklar)


# ---------------- ICD-10 eşleştirmeleri ----------------
@pytest.mark.parametrize("icd,beklenen", [
    ("E78.0", "hiperlipidemi"), ("E78.5", "hiperlipidemi"), ("I10", "hipertansiyon"), ("E11.9", "diyabet"), ("E11", "diyabet"),
    ("I25.2", "kalp_krizi"), ("I21.0", "kalp_krizi"), ("C18.9", "kolon"), ("C20", "kolon"), ("J45.9", "astim"),
    ("E03.9", "hipotiroidi"), ("M81", "osteoporoz"), ("J06.9", None), ("E55.9", None), ("J30.1", None)])
def test_icd_eslestirme(icd, beklenen):
    assert hastalik_adi(icd) == beklenen


def test_c_kurali_hiperkolesterolemi_kodlari_ayni():
    # Demo E78.0 ile kohort E78.5 aynı hastalık adına düşer → aynı C kuralı tetiklenir
    for kod in ("E78.0", "E78.5"):
        t = frozenset({hastalik_adi(kod), "hipertansiyon"})
        deger, tetik, _ = alt.c_kurallari_uygula(t, 25.0, 0)
        assert "ht_hiperlipidemi" in tetik and deger == pytest.approx(0.30)


# ---------------- C / M / P ----------------
def test_c_hedef_hastaligi_iceren_kural_atlanir():
    t = frozenset({"hipertansiyon", "diyabet", "hiperlipidemi"})
    tam = alt.c_kurallari_uygula(t, 25.0, 0)[0]
    diyabet_haric = alt.c_kurallari_uygula(t, 25.0, 0, frozenset({"diyabet"}))
    assert "ht_diyabet" not in diyabet_haric[1] and "uclu_metabolik" not in diyabet_haric[1]
    assert diyabet_haric[0] < tam


def test_c_yapilandirilabilir_kurallar():
    kurallar = [{"id": "x", "gerekli": ("astim",), "puan": 0.7, "aciklama": "test"}]
    assert alt.c_kurallari_uygula(frozenset({"astim"}), None, None, kurallar=kurallar)[0] == pytest.approx(0.7)


def test_m_mevsimsel_ve_akut():
    kis = alt.m_skoru(girdi(icd_kodlari=("J06.9",), ay=12), "kardiyovaskuler")
    yaz = alt.m_skoru(girdi(icd_kodlari=("J06.9",), ay=7), "kardiyovaskuler")
    yok = alt.m_skoru(girdi(icd_kodlari=(), ay=12), "kardiyovaskuler")
    assert kis.deger == pytest.approx(0.8) and yaz.deger == pytest.approx(0.08) and yok.deger == 0.0
    assert yok.durum == "akut_kayit_yok"
    astimli = alt.m_skoru(girdi(icd_kodlari=("J06.9",), tanilar=frozenset({"astim"}), ay=12), "kardiyovaskuler")
    assert astimli.deger == pytest.approx(min(1.0, 0.8 * 1.5))
    assert 0 <= astimli.deger <= 1


def test_eksik_veri_nan_ve_sifir_ayri():
    g = girdi(bki=None, sigara=None)
    satir = alt.ozellik_satiri(g, "diyabet")
    assert math.isnan(satir["bki"]) and math.isnan(satir["sigara"])          # 0 değil: bilinmiyor
    p = alt.p_skoru(g, "diyabet")
    assert p.durum == "eksik_veri" and set(p.ayrinti["eksik"]) == {"bki", "sigara"}
    assert 0 <= p.deger <= 1
    bilinen_sifir = alt.ozellik_satiri(girdi(bki=0.0, sigara=0), "diyabet")
    assert bilinen_sifir["sigara"] == 0.0 and not math.isnan(bilinen_sifir["sigara"])
    # BKİ bilinmiyorsa BKİ'ye bağlı C kuralı "değerlendirilemedi" olur, sıfır risk sayılmaz
    _, _, belirsiz = alt.c_kurallari_uygula(frozenset({"hipertansiyon"}), None, 0)
    assert "obezite_ht" in belirsiz


def test_normalizasyon_sinirlari():
    for h in cfg.HEDEFLER:
        for bki in (None, 15.0, 45.0):
            s = alt.alt_skorlar(girdi(bki=bki, yas=120, tanilar=frozenset(alt.HASTALIK_KODU),
                                      akrabalar=tuple((1, frozenset(alt.HASTALIK_KODU)) for _ in range(5)),
                                      icd_kodlari=("J06.9", "J45.9")), h)
            for ad, v in s.items():
                assert 0.0 <= v.deger <= 1.0, (h, ad, v)


# ---------------- Veri sızıntısı ----------------
def test_hedefin_kendi_tanisi_girdide_yok():
    for h, t in cfg.HEDEFLER.items():
        adlar = alt.ozellik_adlari(h)
        for e in t["etiket_hastaliklari"]:
            assert f"kendi_{e}" not in adlar
        satir = alt.ozellik_satiri(girdi(tanilar=frozenset(t["etiket_hastaliklari"])), h)
        assert set(satir) == set(adlar)


def test_tahlil_ilac_gizli_girdide_yok():
    yasak = ("sbp", "dbp", "hba1c", "glukoz", "ldl", "hdl", "tg", "kre", "tsh", "dvit", "pef", "ilac", "gizli", "tahlil")
    for h in cfg.HEDEFLER:
        for ad in alt.ozellik_adlari(h):
            assert not any(y in ad for y in yasak), ad
    import ml.ozellikler as oz
    assert not hasattr(oz, "Tahlil") and not hasattr(oz, "GizliHastalik") and not hasattr(oz, "Ilac")


def test_tahlil_degisince_ozellikler_degismez(db):
    """Aşırı bir tahlil satırı eklense bile model girdisi aynı kalır (transaction geri alınır)."""
    onceki = alt.ozellik_satiri(girdileri_yukle(db, ["SNT-0045"])[0], "diyabet")
    import datetime
    db.add(Tahlil(kisi_id="SNT-0045", test="hba1c", deger=14.0, tarih=datetime.date(2026, 12, 1)))
    db.flush()
    try:
        sonra = alt.ozellik_satiri(girdileri_yukle(db, ["SNT-0045"])[0], "diyabet")
    finally:
        db.rollback()
    assert onceki == sonra


def test_aile_no_gruplu_bolme_sizinti_yok(db):
    girdiler = girdileri_yukle(db)
    gruplar = np.array([g.aile_no for g in girdiler])
    y = np.array([int("diyabet" in g.tanilar) for g in girdiler])
    X = alt.ozellik_matrisi(girdiler, "diyabet")
    bolucu = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=cfg.TOHUM)
    for tr, te in bolucu.split(X, y, gruplar):
        assert not (set(gruplar[tr]) & set(gruplar[te])), "aynı aile hem eğitimde hem testte"


def test_kohort_kurallari(db):
    girdiler = girdileri_yukle(db)
    assert len(girdiler) >= cfg.KOHORT_HEDEF
    assert not any(g.demo or g.vefat for g in girdiler)          # demo ve vefat eğitim satırı değil
    # Gizli hastalık tablosu girdilere hiç girmez: teşhis edilmemiş diyabetlide kendi_diyabet = 0
    from sqlalchemy import select
    gizli = set(db.scalars(select(GizliHastalik.kisi_id).where(GizliHastalik.hastalik == "diyabet")))
    ornek = [g for g in girdiler if g.id in gizli]
    assert ornek and all("diyabet" not in g.tanilar for g in ornek)


# ---------------- Eğitim yardımcıları ----------------
def test_esik_recall_hedefi():
    rng = np.random.default_rng(1)
    y = np.array([1] * 100 + [0] * 900)
    p = np.concatenate([rng.uniform(0.3, 1, 100), rng.uniform(0, 0.7, 900)])
    esik = egitim.esik_sec(y, p)
    assert ((p >= esik) & (y == 1)).sum() / 100 >= cfg.HEDEF_RECALL


def test_yetersiz_ornekte_dogrulama_uygulanmaz():
    y = np.array([1] * 9 + [0] * 991)
    assert "pozitif" in egitim.yeterlilik(y, [np.arange(0, 200), np.arange(200, 400)])
    y2 = np.array([1] * 200 + [0] * 800)
    assert egitim.yeterlilik(y2, [np.arange(i, 1000, 5) for i in range(5)]) is None
