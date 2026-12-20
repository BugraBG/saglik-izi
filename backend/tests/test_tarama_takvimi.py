"""Tarama takvimi: kaynaklı yaş sınırları ve aralıklar, son ölçümden hesaplanan tarih, rutin TSH hatırlatıcısı olmaması."""
from datetime import date

from ml import karar_destek as kd
from ml import tahmin

REF = date(2026, 12, 14)


def _takvim(yas=45, cinsiyet="female", tanilar=frozenset(), bki=22.0, aile=frozenset(), referans=REF, **kw):
    return {x["ad"]: x for x in kd.tarama_takvimi(yas, cinsiyet, tanilar, (), bki, set(aile), {}, referans, **kw)}


def _olcum(*satirlar):
    return kd.tahlil_degerlendir(list(satirlar))


def test_her_ogede_kaynak_aralik_durum_var_ve_tsh_yok():
    for yas, cins in ((25, "male"), (45, "female"), (66, "female"), (72, "male")):
        t = _takvim(yas=yas, cinsiyet=cins, tanilar=frozenset({"astim"}))
        assert t and all(x["kaynak"] and x["aralik"] and x["durum"] in ("planli", "zamani_geldi", "kayit_yok") for x in t.values())
        assert not any("TSH" in ad or "tiroid" in ad.lower() for ad in t)      # USPSTF: belirtisizde kanıt yetersiz (I)


def test_hba1c_ada_2026_kapsami():
    assert "HbA1c testi" in _takvim(yas=35) and "HbA1c testi" not in _takvim(yas=30)
    assert "HbA1c testi" in _takvim(yas=30, bki=27.0, tanilar=frozenset({"hipertansiyon"}))      # fazla kilo + ek risk
    assert "HbA1c testi" in _takvim(yas=30, bki=27.0, aile={"diyabet"})
    assert "HbA1c testi" not in _takvim(yas=30, bki=27.0)                                         # ek risk etkeni yok


def test_hba1c_tarihi_son_olcumden():
    normal = _takvim(tahliller=_olcum(("hba1c", 5.4, date(2026, 6, 10))))["HbA1c testi"]
    assert (normal["tarih"], normal["durum"], normal["aralik"], normal["son_olcum"]) == ("2029-06", "planli", "3 yılda bir", "2026-06-10")
    pre = _takvim(tahliller=_olcum(("hba1c", 6.0, date(2026, 6, 10))))["HbA1c testi"]
    assert (pre["tarih"], pre["aralik"]) == ("2027-06", "yılda bir")
    aks = _takvim(tahliller=_olcum(("glukoz", 110, date(2026, 9, 1))))["HbA1c testi"]
    assert aks["tarih"] == "2027-09"                                                              # açlık şekeri 100–125
    eski = _takvim(tahliller=_olcum(("hba1c", 5.2, date(2022, 1, 5))))["HbA1c testi"]
    assert (eski["tarih"], eski["durum"]) == ("2026-12", "zamani_geldi")
    assert _takvim()["HbA1c testi"]["durum"] == "kayit_yok"


def test_tansiyon_esc_2024_araligi():
    dusuk = _olcum(("sbp", 115, date(2026, 3, 1)), ("dbp", 65, date(2026, 3, 1)))
    yuksek = _olcum(("sbp", 128, date(2026, 3, 1)), ("dbp", 76, date(2026, 3, 1)))
    assert _takvim(yas=35, tahliller=dusuk)["Tansiyon ölçümü"]["tarih"] == "2029-03"              # <40 ve yükselmemiş: 3 yıl
    assert _takvim(yas=35, tahliller=yuksek)["Tansiyon ölçümü"]["tarih"] == "2027-03"             # ≥120/70: yılda bir
    assert _takvim(yas=45, tahliller=dusuk)["Tansiyon ölçümü"]["tarih"] == "2027-03"              # ≥40: yılda bir
    assert "Tansiyon ölçümü" not in _takvim(tanilar=frozenset({"hipertansiyon"}))


def test_grip_sezonu_mart_sonuna_kadar():
    assert _takvim(yas=70, referans=date(2027, 3, 10))["Grip aşısı"]["tarih"] == "2027-03"
    assert _takvim(yas=70, referans=date(2027, 4, 10))["Grip aşısı"]["tarih"] == "2027-10"
    assert _takvim(yas=70, referans=date(2027, 10, 2))["Grip aşısı"]["tarih"] == "2027-10"


def test_kanser_taramalari_ulusal_program_sinirlari():
    assert {"Gaitada gizli kan testi", "Kolonoskopi"} <= set(_takvim(yas=55)) and "Gaitada gizli kan testi" not in _takvim(yas=72)
    assert "Kolonoskopi" not in _takvim(yas=72) and "Kolonoskopi" in _takvim(yas=42, aile={"kolon"})
    assert "Gaitada gizli kan testi" not in _takvim(yas=55, tanilar=frozenset({"kolon"}))         # izlemdeki hasta
    assert _takvim(yas=45)["Mamografi"]["aralik"] == "2 yılda bir" and "Mamografi" not in _takvim(yas=70)
    assert _takvim(yas=45)["Servikal kanser taraması"]["aralik"] == "5 yılda bir" and "Servikal kanser taraması" not in _takvim(yas=66)


def test_kemik_yogunlugu_temd():
    assert "Kemik yoğunluğu ölçümü" in _takvim(yas=65) and "Kemik yoğunluğu ölçümü" not in _takvim(yas=60)
    assert "Kemik yoğunluğu ölçümü" in _takvim(yas=60, sigara=1) and "Kemik yoğunluğu ölçümü" in _takvim(yas=60, bki=18.5)
    assert "Kemik yoğunluğu ölçümü" not in _takvim(yas=69, cinsiyet="male") and "Kemik yoğunluğu ölçümü" in _takvim(yas=70, cinsiyet="male")
    assert "Kemik yoğunluğu ölçümü" not in _takvim(yas=70, tanilar=frozenset({"osteoporoz"}))


def test_pnomokok_asisi():
    assert "Pnömokok aşısı" in _takvim(yas=65) and "Pnömokok aşısı" in _takvim(yas=50, tanilar=frozenset({"diyabet"}))
    assert "Pnömokok aşısı" not in _takvim(yas=50)


def test_analizde_tarih_son_olcumden_gelir(db):
    from sqlalchemy import select
    from app.modeller import Kisi, Tahlil, Tani
    ht = select(Tani.kisi_id).where(Tani.icd_kodu.like("I10%"))
    kisi = db.scalar(select(Tahlil.kisi_id).join(Kisi, Kisi.id == Tahlil.kisi_id)
                     .where(Tahlil.test == "sbp", ~Kisi.vefat, ~Kisi.demo, Tahlil.kisi_id.not_in(ht))
                     .order_by(Tahlil.kisi_id).limit(1))
    assert kisi, "test verisinde tansiyon ölçümü olan, hipertansiyonsuz kişi yok"
    t = {x["ad"]: x for x in tahmin.analiz_et(db, kisi)["tarama_takvimi"]}
    o = t["Tansiyon ölçümü"]
    assert o["son_olcum"] and o["durum"] in ("planli", "zamani_geldi") and o["tarih"] > o["son_olcum"][:7]
