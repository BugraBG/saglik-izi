"""İlaç-böbrek kuralları: CKD-EPI 2021 eGFR, metformin eşikleri, üçlü kombinasyon, ARB, aspirin + NSAİİ, spironolakton."""
from datetime import date

import pytest
from sqlalchemy import select

from app.modeller import Ilac, Kisi, Tahlil
from ml import karar_destek as kd
from ml import tahmin

REF = date(2026, 12, 14)


def _kre(deger, tarih=date(2026, 11, 1)):
    return kd.tahlil_degerlendir([("kre", deger, tarih)])


def _idler(ilaclar, ek=(), tanilar=(), durum=None, **kw):
    return {x["id"]: x for x in kd.ilac_uyarilari(kd.ilac_listesi(ilaclar, ek), list(tanilar), [], durum, **kw)}


def test_ckd_epi_2021_bilinen_degerler_ve_kategoriler():
    # NKF hesaplayıcısıyla aynı: 50 yaş, kreatinin 1,0 mg/dL → kadın 69, erkek 92
    assert round(kd.egfr_ckd_epi_2021(1.0, 50, kadin=True)) == 69
    assert round(kd.egfr_ckd_epi_2021(1.0, 50, kadin=False)) == 92
    assert kd.egfr_ckd_epi_2021(0.6, 50, kadin=True) > kd.egfr_ckd_epi_2021(0.7, 50, kadin=True)   # K'nin altındaki dal
    assert kd.egfr_ckd_epi_2021(1.0, 70, kadin=False) < kd.egfr_ckd_epi_2021(1.0, 40, kadin=False)
    sinirlar = {90: "G1", 89: "G2", 60: "G2", 59: "G3a", 45: "G3a", 44: "G3b", 30: "G3b", 29: "G4", 15: "G4", 14: "G5", 0: "G5"}
    assert {e: kd.gfr_kategorisi(e) for e in sinirlar} == sinirlar


def test_bobrek_islevi_eksik_bilgide_hesaplamaz():
    assert kd.bobrek_islevi({}, 50, "male") is None
    assert kd.bobrek_islevi(_kre(1.0), None, "male") is None
    assert kd.bobrek_islevi(_kre(1.0), 17, "male") is None                  # eşitlik erişkin içindir
    assert kd.bobrek_islevi(_kre(1.0), 50, "unknown") is None
    b = kd.bobrek_islevi(_kre(1.0), 50, "female")
    assert b == {"egfr": 69, "kategori": "G2", "kreatinin": 1.0, "tarih": "2026-11-01", "yontem": "CKD-EPI 2021 (ırk katsayısız)",
                 "loinc": "98979-8", "birim": "mL/dk/1,73 m²"}


def test_yeni_ilac_gruplari():
    assert [kd.ilac_grubu(a) for a in ("Valsartan", "Losartan", "Ramipril", "Metformin", "Asetilsalisilik asit",
                                       "Hidroklorotiyazid", "Furosemid", "Spironolakton")] == \
        ["ARB", "ARB", "ACE_INHIBITORU", "METFORMIN", "ASA", "DIURETIK", "DIURETIK", "K_TUTUCU"]


@pytest.mark.parametrize("kre, duzey, baslik", [(2.7, "Yüksek", "kontrendike"), (1.9, "Orta", "30–44"), (1.45, "Düşük", "45–59")])
def test_metformin_egfr_bantlari(kre, duzey, baslik):
    durum = _kre(kre)
    b = kd.bobrek_islevi(durum, 70, "male")
    beklenen_bant = {"Yüksek": b["egfr"] < 30, "Orta": 30 <= b["egfr"] < 45, "Düşük": 45 <= b["egfr"] < 60}
    assert beklenen_bant[duzey], b
    u = _idler([("Metformin", "1000 mg")], durum=durum, yas=70, cinsiyet="male", referans=REF)
    assert u["metformin-bobrek"]["duzey"] == duzey and baslik in u["metformin-bobrek"]["klinikBaslik"]
    assert f"eGFR {b['egfr']}" in u["metformin-bobrek"]["metin"] and "CKD-EPI 2021" in u["metformin-bobrek"]["klinikMetin"]
    assert "metformin-egfr-izlem" not in u


def test_metformin_normal_egfr_ve_izlem_hatirlatmasi():
    u = _idler([("Metformin", "1000 mg")], durum=_kre(0.9), yas=50, cinsiyet="male", referans=REF)
    assert "metformin-bobrek" not in u and "metformin-egfr-izlem" not in u
    yok = _idler([("Metformin", "1000 mg")], yas=50, cinsiyet="male", referans=REF)
    assert list(yok) == ["metformin-egfr-izlem"] and "bu test yok" in yok["metformin-egfr-izlem"]["metin"]
    eski = _idler([("Metformin", "1000 mg")], durum=_kre(0.9, date(2025, 6, 1)), yas=50, cinsiyet="male", referans=REF)
    assert "12 aydan eski" in eski["metformin-egfr-izlem"]["metin"]
    assert "metformin-egfr-izlem" not in _idler([("Metformin", None)], durum=_kre(0.9, date(2026, 1, 5)), yas=50,
                                                 cinsiyet="male", referans=REF)


def test_uclu_kombinasyon_yalnizca_uclu_birliktelikte():
    u = _idler([("Ramipril", "5 mg")], ek=["spironolakton", "ibuprofen"])
    assert u["uclu-bobrek"]["duzey"] == "Yüksek" and "1,31" in u["uclu-bobrek"]["klinikMetin"]
    assert "varsayımla" in u["uclu-bobrek"]["klinikMetin"]                      # spironolakton: çalışma alt sınıf ayırmaz
    assert "Spironolakton" in u["uclu-bobrek"]["klinikBaslik"] and "İbuprofen" in u["uclu-bobrek"]["klinikBaslik"]
    tiyazid = _idler([("Valsartan", "80 mg"), ("Hidroklorotiyazid", "12,5 mg")], ek=["naproksen"])
    assert "uclu-bobrek" in tiyazid and "varsayımla" not in tiyazid["uclu-bobrek"]["klinikMetin"]
    assert "uclu-bobrek" not in _idler([("Ramipril", "5 mg")], ek=["ibuprofen"])                    # ikili: kural yok
    assert "uclu-bobrek" not in _idler([("Hidroklorotiyazid", None)], ek=["ibuprofen"])


def test_arb_ace_ile_ayni_kurallara_girer():
    u = _idler([("Valsartan", "80 mg")], ek=["ibuprofen"])
    assert {"bobrek", "nsaii-tansiyon"} <= set(u)
    k = _idler([("Valsartan", "80 mg"), ("Potasyum takviyesi", None)])
    assert k["arb-k"]["etkilesim"]["ilaclar"] == ["Valsartan", "Potasyum takviyesi"] and "ace-k" not in k
    cift = _idler([("Ramipril", "5 mg"), ("Valsartan", "80 mg")])
    assert cift["cift-ras"]["duzey"] == "Yüksek" and cift["bobrek"]["metin"].startswith("Bu ilaçları")


def test_aspirin_nsaii():
    u = _idler([("Asetilsalisilik asit", "100 mg")], ek=["ibuprofen"])
    assert u["asa-nsaii"]["duzey"] == "Orta" and "30 dakika" in u["asa-nsaii"]["klinikMetin"]
    assert "düşük doz aspirin" in u["asa-nsaii"]["metin"]
    nap = _idler([("Asetilsalisilik asit", "100 mg")], ek=["naproksen"])
    assert "30 dakika" not in nap["asa-nsaii"]["klinikMetin"] and "kanama" in nap["asa-nsaii"]["klinikMetin"]
    yuksek_doz = _idler([("Asetilsalisilik asit", "500 mg")], ek=["ibuprofen"])
    assert "düşük doz" not in yuksek_doz["asa-nsaii"]["metin"] and "30 dakika" not in yuksek_doz["asa-nsaii"]["klinikMetin"]


def test_spironolakton_nedenleri():
    assert "k-tutucu" not in _idler([], ek=["spironolakton"])
    nsaii = _idler([], ek=["spironolakton", "ibuprofen"])
    assert nsaii["k-tutucu"]["duzey"] == "Yüksek" and "NSAİİ" in nsaii["k-tutucu"]["klinikMetin"]
    durum = _kre(1.6)
    b = kd.bobrek_islevi(durum, 70, "male")
    assert b["egfr"] <= 50
    yalniz = _idler([], ek=["spironolakton"], durum=durum, yas=70, cinsiyet="male")
    assert yalniz["k-tutucu"]["duzey"] == "Orta" and yalniz["k-tutucu"]["metin"].startswith("Böbrek süzme hızınız")
    assert f"eGFR {b['egfr']}" in yalniz["k-tutucu"]["klinikMetin"]


def test_analizde_egfr_ve_metformin_kurali(db):
    """Test DB'sinde metformin kullanan ve son kreatinine göre eGFR'si 45–59 olan bir kişi: uyarı ve hekim notu gelir."""
    ilacli = select(Ilac.kisi_id).where(Ilac.ad == "Metformin", Ilac.durum == "active")
    satirlar = db.execute(select(Kisi.id, Kisi.cinsiyet, Kisi.dogum_tarihi, Tahlil.deger, Tahlil.tarih)
                          .join(Tahlil, Tahlil.kisi_id == Kisi.id)
                          .where(Tahlil.test == "kre", Kisi.id.in_(ilacli), ~Kisi.vefat)
                          .order_by(Kisi.id, Tahlil.tarih.desc())).all()
    son = {}
    for kid, cins, dt, deger, tarih in satirlar:
        son.setdefault(kid, (cins, dt, deger))
    aday = None
    for kid, (cins, dt, deger) in son.items():
        yas = REF.year - dt.year - ((REF.month, REF.day) < (dt.month, dt.day))
        if 45 <= round(kd.egfr_ckd_epi_2021(deger, yas, cins == "female")) < 58:
            aday = kid
            break
    assert aday, "test verisinde eGFR 45–57 olan metformin kullanıcısı yok"
    r = tahmin.analiz_et(db, aday)
    assert r["bobrek_islevi"]["kategori"] == "G3a"
    u = next(x for x in r["ilac_uyarilari"] if x["id"] == "metformin-bobrek")
    assert u["duzey"] == "Düşük" and f"eGFR {r['bobrek_islevi']['egfr']}" in r["hekim_ozeti"]
