"""Model yükleme/tahmin, SHAP grupları, Sağlık İzi Skoru sınırları, karar destek kuralları."""
from datetime import date

import json

import pytest

from ml import karar_destek as kd
from ml import tahmin
from ml import yapilandirma as cfg


def test_modeller_bir_kez_yuklenir_ve_tahmin_uretir(db):
    a = tahmin.modelleri_yukle()
    assert a is tahmin.modelleri_yukle()                 # uygulama başına bir kez
    assert set(a) == set(cfg.HEDEFLER) - {"kolon"}       # kolon: yetersiz örnek → ML modeli yok
    for hedef, k in a.items():
        paket = k["paket"]
        assert paket["ozellikler"] and 0 < paket["esik"] < 1 and paket["surum"] and paket["hedef_tanimi"]
    r = tahmin.analiz_et(db, "SNT-0045")
    for h in r["hastalik_riskleri"]:
        assert 0 <= h["risk_ondalik"] <= 100


def test_saglik_izi_skoru_sinirlari():
    assert tahmin.saglik_izi_skoru([0, 0, 0, 0]) == 100
    assert tahmin.saglik_izi_skoru([100, 100, 100, 100]) == 0
    assert 0 <= tahmin.saglik_izi_skoru([10, 55, 3, 90]) <= 100
    assert tahmin.saglik_izi_skoru([20, 20, 20, 20]) > tahmin.saglik_izi_skoru([60, 60, 60, 60])   # ters yön


@pytest.mark.parametrize("kisi", ["SNT-0045", "SNT-0082", "SNT-0101", "SNT-10051"])
def test_analiz_sinirlari_ve_shap_gruplari(db, kisi):
    r = tahmin.analiz_et(db, kisi)
    assert 0 <= r["saglik_izi_skoru"]["deger"] <= 100
    assert [s["anahtar"] for s in r["sistemler"]] == ["kalpDamar", "solunum", "bagisiklik", "sindirim"]
    assert sum(f["oran"] for f in r["faktorler"]) == 100
    assert [f["grup"] for f in r["faktorler"]] == ["G", "P", "C", "M"]
    assert {f["ad_klinik"] for f in r["faktorler"]} == {"Ailesel yatkınlık", "Kişisel geçmiş ve yaşam tarzı", "Çapraz etkiler", "Mevsimsel risk"}
    assert r["m_ogrenildi"] is False and next(f for f in r["faktorler"] if f["grup"] == "M")["oran"] == 0
    sindirim = next(s for s in r["sistemler"] if s["anahtar"] == "sindirim")
    assert sindirim["yontem"] == "kural"                                  # ML başarısı uydurulmaz
    assert r["trend"]["yeterli_gecmis"] is False and r["trend"]["degerler"] == []   # sahte 12 aylık trend yok


def test_shap_grup_toplami_ozellik_toplamina_esit(db):
    import numpy as np
    import pandas as pd
    from ml import alt_skorlar as alt
    from ml.ozellikler import girdileri_yukle
    kayit = tahmin.modelleri_yukle()["diyabet"]
    g = girdileri_yukle(db, ["SNT-10051"])[0]
    satir = pd.DataFrame([alt.ozellik_satiri(g, "diyabet")])[kayit["paket"]["ozellikler"]].astype(float)
    gruplar = tahmin.shap_gruplari(kayit, satir)
    ham = np.abs(np.asarray(kayit["aciklayici"].shap_values(satir))).reshape(-1)
    assert sum(gruplar.values()) == pytest.approx(ham.sum())
    assert gruplar["M"] == 0.0


def test_yuzdeleri_yuvarla_toplam_100():
    assert sum(tahmin.yuzdeleri_yuvarla({"G": 1.0, "P": 1.0, "C": 1.0, "M": 0.0}).values()) == 100
    assert tahmin.yuzdeleri_yuvarla({"G": 0, "P": 0}) == {"G": 0, "P": 0}


def test_onaysiz_aile_g_sifir_ve_fark(db, onay_koru):
    onay_koru("SNT-0045", True)
    acik = tahmin.analiz_et(db, "SNT-0045")
    onay_koru("SNT-0045", False)
    db.expire_all()
    kapali = tahmin.analiz_et(db, "SNT-0045")
    assert acik["aile"]["onayli_akraba_sayisi"] > 0 and acik["aile"]["g_durumu"] in ("kismi", "tam")
    assert kapali["aile"]["onayli_akraba_sayisi"] == 0 and kapali["aile"]["g_durumu"] == "yok"
    assert all(h["alt_skorlar"]["G"]["deger"] == 0.0 for h in kapali["hastalik_riskleri"])
    assert any(h["alt_skorlar"]["G"]["deger"] > 0 for h in acik["hastalik_riskleri"])


def test_gizli_hastalik_yanitta_yok(db):
    import json
    r = json.dumps(tahmin.analiz_et(db, "SNT-10051"), ensure_ascii=False).lower()
    assert "gizli" not in r


def test_kolon_kural_tabanli():
    assert tahmin.kolon_kural_riski(30, 0.0) < tahmin.kolon_kural_riski(60, 0.0) < tahmin.kolon_kural_riski(60, 1.0) <= 100


# ---------------- Karar destek: ilaç / alerji / tahlil / tarama ----------------
def test_ilac_etkilesimi_ve_alerji():
    il = kd.ilac_listesi([("Ramipril", "5 mg"), ("Potasyum takviyesi", None)])
    u = kd.ilac_uyarilari(il, ["I10"], ["Penisilin grubu antibiyotikler"])
    kimlikler = {x["id"] for x in u}
    assert {"ace-k", "bobrek", "alerji"} <= kimlikler
    il2 = kd.ilac_listesi([], ek_ilac_idleri=["amoksisilin", "ibuprofen"])
    u2 = {x["id"] for x in kd.ilac_uyarilari(il2, ["I10", "J45.9"], ["Penisilin grubu antibiyotikler"])}
    assert {"alerji-cakisma", "antibiyotik", "nsaii-tansiyon", "nsaii-astim"} <= u2
    # metformin tek başına: yalnızca eGFR izlem hatırlatması (kreatinin kaydı yok); başka uyarı yok
    assert [x["id"] for x in kd.ilac_uyarilari(kd.ilac_listesi([("Metformin", "1000 mg")]), [], [])] == ["metformin-egfr-izlem"]


def test_ilac_uyari_potasyum_tahlili_ile_zenginlesir():
    il = kd.ilac_listesi([("Ramipril", None), ("Potasyum takviyesi", None)])
    durum = kd.tahlil_degerlendir([("k", 5.4, date(2026, 11, 15)), ("k", 4.3, date(2026, 2, 15))])
    u = next(x for x in kd.ilac_uyarilari(il, [], [], durum) if x["id"] == "ace-k")
    assert "5.4" in u["klinikMetin"] and durum["k"]["durum"] == "yuksek" and durum["k"]["onceki"] == 4.3


def test_eksik_tahlil_verisi():
    assert kd.tahlil_degerlendir([]) == {}
    assert kd.tahlil_uyarilari({}, frozenset()) == []
    d = kd.tahlil_degerlendir([("sbp", 152, date(2026, 2, 15)), ("bilinmeyen", 1, date(2026, 2, 15))])
    assert set(d) == {"sbp"}
    assert kd.tahlil_uyarilari(d, frozenset({"hipertansiyon"})) == []          # tanı varsa not düşülmez
    assert kd.tahlil_uyarilari(d, frozenset())[0]["kod"] == "sbp"              # tanı yoksa "değerlendirme önerilir"


def test_tarama_takvimi_yapilandirilabilir():
    r = lambda **kw: {x["ad"] for x in kd.tarama_takvimi(**{"yas": 45, "cinsiyet": "female", "tanilar": frozenset(), "icd_kodlari": (),
                                                         "bki": 22.0, "aile_hastaliklari": set(), "riskler": {}, "referans": date(2026, 12, 14), **kw})}
    kadin45 = r()
    assert {"Servikal kanser taraması", "Mamografi", "Yıllık genel kontrol", "HbA1c testi"} <= kadin45 and "Kolonoskopi" not in kadin45
    assert "Mamografi" not in r(cinsiyet="male")
    assert "Kolonoskopi" in r(aile_hastaliklari={"kolon"}) and "Kolonoskopi" in r(yas=55)
    assert "Grip aşısı" in r(tanilar=frozenset({"astim"})) and "Grip aşısı" not in r()
    assert "HbA1c testi" not in r(tanilar=frozenset({"diyabet"}))
    tarihler = {x["ad"]: x["tarih"] for x in kd.tarama_takvimi(45, "female", frozenset({"astim"}), (), 22.0, set(), {}, date(2026, 12, 14))}
    assert tarihler["Grip aşısı"] == "2026-12" and tarihler["HbA1c testi"] == "2027-03"
    assert all(x["etiket"] == cfg.VARSAYIM_ETIKETI for x in kd.tarama_takvimi(45, "female", frozenset(), (), None, set(), {}, date(2026, 12, 14)))


def test_hekim_ozeti_sablon_uydurma_yok():
    o = kd.hekim_ozeti(yas=45, cinsiyet="male", tanilar=[("I10", "Hipertansiyon")], aile_katiliyor=False, aile_ozeti=[], uyarilar=[],
                       tahlil_notlari=[], sistemler=[{"ad": "Kalp-damar", "risk": 3, "yontem": "xgboost"}],
                       faktorler=[{"ad_klinik": "Ailesel yatkınlık", "oran": 0}, {"ad_klinik": "Kişisel geçmiş ve yaşam tarzı", "oran": 100}],
                       m_ogrenildi=False, taramalar=[])
    assert "Hipertansiyon (I10)" in o and "G = 0" in o and "tanı veya tedavi önerisi değildir" in o
    assert "Mevsimsel/bulaşıcı bileşen" in o and "Kişisel geçmiş ve yaşam tarzı %100" in o and "Ailesel yatkınlık %0" not in o


def test_hipertansiyon_modeli_sizinti_yok_ve_analizde_listelenir(db):
    paket = tahmin.modelleri_yukle()["hipertansiyon"]["paket"]
    assert "kendi_hipertansiyon" not in paket["ozellikler"]                      # hedefin kendi tanısı girdi değil
    assert not any(o in paket["ozellikler"] for o in ("sbp", "dbp", "tansiyon"))  # tahlil değerleri girdi değil
    a = tahmin.analiz_et(db, "SNT-0082")
    ht = next(r for r in a["hastalik_riskleri"] if r["anahtar"] == "hipertansiyon")
    assert ht["ml_modeli"] is True and 0 <= ht["risk"] <= 100
    ozet = json.loads((tahmin.MODEL_KLASORU / "ozet.json").read_text(encoding="utf-8"))["hedefler"]["hipertansiyon"]
    assert ozet["durum"] == "egitildi" and ozet["aile_cakismasi"] == 0 and ozet["pozitif"] >= 50


def test_zayif_model_etiketlenir_ve_karar_destekte_belirtilir(db):
    a = tahmin.analiz_et(db, "SNT-0045")
    r = {x["anahtar"]: x for x in a["hastalik_riskleri"]}
    assert r["astim"]["ayirt_edicilik"]["duzey"] == "zayif" and r["astim"]["ayirt_edicilik"]["roc_auc"] < cfg.ZAYIF_AUC_ESIGI
    assert r["diyabet"]["ayirt_edicilik"]["duzey"] == "orta_veya_iyi"
    assert r["kolon"]["ayirt_edicilik"] is None                      # kural tabanlı gösterge: ML metriği yok, uydurulmaz
    from app import gecmis
    kd = gecmis.karar_destek_ozeti(db, "SNT-0045", a)
    metinler = [x["metin"] for x in kd["bolumler"]["kronik_riskler"] if x["ad"] == "Astım"]
    assert not metinler or "zayıf" in metinler[0]


def _h(**kw):
    taban = {"anahtar": "x", "ad": "X", "sade_ad": "Örnek", "risk": 3, "risk_ondalik": 3.2, "duzey": "Düşük",
             "tani_kaydi_var": False, "ml_modeli": True, "ailesel_katki": 0.0}
    return {**taban, **kw}


def test_tanili_hastalik_sistem_kutusunda_en_az_orta():
    assert tahmin.gosterim_duzeyi(_h(tani_kaydi_var=True)) == "Orta"
    assert tahmin.gosterim_duzeyi(_h(tani_kaydi_var=True, duzey="Yüksek")) == "Yüksek"      # yukarı çekilir, düşürülmez
    assert tahmin.gosterim_duzeyi(_h()) == "Düşük"                                         # tanısız: model düzeyi aynen


def test_sistem_aciklamasi_dogal_siklik_ve_tutarli_uyari():
    m = tahmin.sistem_aciklamasi([_h(risk_ondalik=23.4, risk=23)])
    assert "100 kişiden yaklaşık 23 kişi" in m and "%" not in m and "modelin tahminidir" in m
    assert "100 kişiden 1'den az kişi" in tahmin.sistem_aciklamasi([_h(risk_ondalik=0.3, risk=0)])
    tanili = tahmin.sistem_aciklamasi([_h(tani_kaydi_var=True, ailesel_katki=2.0)])
    assert "kayıtlarınızda tanı var" in tanili and "modelin tahminidir" not in tanili and "Aile öykünüz" not in tanili
    kural = tahmin.sistem_aciklamasi([_h(ml_modeli=False, risk=9, ailesel_katki=4.0)])
    assert "100 üzerinden 9" in kural and "100 kişiden" not in kural and "Aile öykünüz" in kural


@pytest.mark.parametrize("kisi", ["SNT-0045", "SNT-0101", "SNT-0103"])
def test_tani_kayitli_sistem_dusuk_gorunmez_ve_kalp_damar_uc_hedefe_bakar(db, kisi):
    r = tahmin.analiz_et(db, kisi)
    riskler = {h["anahtar"]: h for h in r["hastalik_riskleri"]}
    for s in r["sistemler"]:
        assert s["hedef"] in {x["anahtar"] for x in s["hedefler"]}
        assert s["risk"] == riskler[s["hedef"]]["risk"]
        if s["tani_kaydi_var"]:
            assert s["duzey"] != "Düşük"
    kalp = next(s for s in r["sistemler"] if s["anahtar"] == "kalpDamar")
    assert [x["anahtar"] for x in kalp["hedefler"]] == ["kardiyovaskuler", "hipertansiyon", "hiperlipidemi"]
    sira = tahmin.DUZEY_SIRASI
    assert sira[kalp["duzey"]] == max(sira[x["duzey"]] for x in kalp["hedefler"])
    assert r["saglik_izi_skoru"]["deger"] == tahmin.saglik_izi_skoru([s["risk"] for s in r["sistemler"]])
