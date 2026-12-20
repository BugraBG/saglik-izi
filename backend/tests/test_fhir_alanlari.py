"""Aşama 5: FHIR Condition / MedicationStatement ek alanları — anlam, veri tipi ve geriye dönük uyumluluk."""
import re
from datetime import date

import pytest
from sqlalchemy import select

from app import fhir
from app.gecmis_modeller import IlacDonemi, TaniKaydi
from app.modeller import Ilac, Tani
from tests._iliski import gecici_iliski
from tests.conftest import baslik

TARIH = re.compile(r"^\d{4}-\d{2}-\d{2}$")
KISILER = ["SNT-0045", "SNT-0082", "SNT-0101", "SNT-10051"]


@pytest.fixture(scope="module", autouse=True)
def _kohort_iliskisi():
    """SNT-10051 kohort kişisidir: sentetik ilişki dağılımında DR-1001'in hastası DEĞİLDİR; bu modül için geçici ilişki kurulur."""
    with gecici_iliski("SNT-10051"):
        yield


ESKI_CONDITION = {"resourceType", "id", "clinicalStatus", "verificationStatus", "code", "subject"}
ESKI_MEDICATION = {"resourceType", "id", "status", "medicationCodeableConcept", "subject", "dosage"}


def _al(istemci, bilet, yol, kisi):
    r = istemci.get(f"/mock/enabiz/fhir/{yol}?patient={kisi}", headers=baslik(bilet))
    assert r.status_code == 200
    return [e["resource"] for e in r.json()["entry"]]


@pytest.mark.parametrize("kisi", KISILER)
def test_condition_eski_alanlar_ayni_yeni_alanlar_dogru_tipte(istemci, bilet_hekim, db, kisi):
    kaynaklar = _al(istemci, bilet_hekim, "Condition", kisi)
    assert kaynaklar
    for c in kaynaklar:
        assert ESKI_CONDITION <= set(c)                                  # eski alanların hepsi duruyor
        assert c["code"]["coding"][0]["system"] == fhir.ICD10 and c["subject"]["reference"] == f"Patient/{kisi}"
        assert c["clinicalStatus"]["coding"][0]["code"] in ("active", "resolved")
        kod = c["verificationStatus"]["coding"][0]["code"]
        assert kod in fhir.VER_STATUS_KODLARI                            # kod, FHIR değer kümesinden
        if "recordedDate" in c:
            assert TARIH.match(c["recordedDate"])                        # FHIR 'date' tipi
        if "recorder" in c:
            assert isinstance(c["recorder"], dict) and c["recorder"]["display"] and "reference" not in c["recorder"]   # kimlik uydurulmadı
        assert "onsetDateTime" not in c and "category" not in c           # kaynakta veri yok → eklenmez
        assert "differential" != kod                                      # ayırıcı tanı üretilmez


def test_condition_recordedDate_ve_recorder_tani_kaydindan(istemci, bilet_hekim, db):
    kaynaklar = _al(istemci, bilet_hekim, "Condition", "SNT-0045")
    kayitlar = {f"tani-{t.id}": k for t, k in db.execute(
        select(Tani, TaniKaydi).join(TaniKaydi, TaniKaydi.tani_id == Tani.id).where(Tani.kisi_id == "SNT-0045"))}
    assert kayitlar
    for c in kaynaklar:
        k = kayitlar.get(c["id"])
        assert k is not None and c["recordedDate"] == k.ilk_kayit_tarihi.isoformat()
        assert c["recorder"]["display"] == k.kaydeden


def test_on_tani_kesin_tani_gibi_gosterilmez(db):
    """tani_kaydi 'on_tani' → verificationStatus 'provisional' (Tani.dogrulama 'confirmed' olsa bile); 'kesin' → değişmez; yükseltme yok."""
    t = Tani(id=1, kisi_id="x", icd_kodu="I10", ad="Hipertansiyon", klinik_durum="active", dogrulama="confirmed")
    on = TaniKaydi(tani_id=1, kisi_id="x", ilk_kayit_tarihi=date(2020, 1, 1), kesinlik="on_tani")
    kesin = TaniKaydi(tani_id=1, kisi_id="x", ilk_kayit_tarihi=date(2020, 1, 1), kesinlik="kesin")
    assert fhir.dogrulama_kodu(t, on) == "provisional"
    assert fhir.dogrulama_kodu(t, kesin) == "confirmed"
    assert fhir.dogrulama_kodu(t, None) == "confirmed"                    # kayıt yoksa eski davranış
    sup = Tani(id=2, kisi_id="x", icd_kodu="I10", ad="a", klinik_durum="active", dogrulama="provisional")
    assert fhir.dogrulama_kodu(sup, kesin) == "provisional"               # 'kesin' kaydı şüpheli tanıyı YÜKSELTMEZ
    bilinmeyen = Tani(id=3, kisi_id="x", icd_kodu="I10", ad="a", klinik_durum="active", dogrulama="bilinmez")
    assert fhir.dogrulama_kodu(bilinmeyen, None) == "unconfirmed"


def test_tani_kaydi_yoksa_condition_eskisiyle_birebir_ayni():
    t = Tani(id=7, kisi_id="SNT-X", icd_kodu="E11.9", ad="Tip 2 diyabet", klinik_durum="active", dogrulama="confirmed")
    c = fhir.tani(t)
    assert set(c) == ESKI_CONDITION
    assert c["verificationStatus"]["coding"][0]["code"] == "confirmed"


def test_veritabaninda_on_tani_condition_provisional_doner(istemci, bilet_hekim, db):
    satir = db.execute(select(Tani, TaniKaydi).join(TaniKaydi, TaniKaydi.tani_id == Tani.id)
                       .where(TaniKaydi.kesinlik == "on_tani").limit(1)).first()
    if satir is None:
        pytest.skip("veritabanında ön tanı kaydı yok")
    t, _ = satir
    c = next(c for c in _al(istemci, bilet_hekim, "Condition", t.kisi_id) if c["id"] == f"tani-{t.id}")
    assert c["verificationStatus"]["coding"][0]["code"] == "provisional"


@pytest.mark.parametrize("kisi", KISILER)
def test_medication_effectivePeriod_dogru_ve_tutarli(istemci, bilet_hekim, db, kisi):
    kaynaklar = _al(istemci, bilet_hekim, "MedicationStatement", kisi)
    if not kaynaklar:
        pytest.skip(f"{kisi} için ilaç kaydı yok")
    donemler = {}
    for d in db.scalars(select(IlacDonemi).where(IlacDonemi.kisi_id == kisi)):
        donemler.setdefault(d.ilac_ad, []).append(d)
    ilaclar = {f"ilac-{i.id}": i for i in db.scalars(select(Ilac).where(Ilac.kisi_id == kisi))}
    for m in kaynaklar:
        assert ESKI_MEDICATION - {"dosage"} <= set(m)
        if m["id"].startswith("ilac-gecmis-"):
            continue                                                  # yalnızca dönem kaydı olan ilaçlar: test_fhir_paket4.py
        i = ilaclar[m["id"]]
        liste = donemler.get(i.ad)
        if not liste:
            assert "effectivePeriod" not in m                         # eşleşen dönem yok → tarih uydurulmaz
            continue
        p = m["effectivePeriod"]
        assert TARIH.match(p["start"]) and p["start"] == min(d.baslangic for d in liste).isoformat()
        if "end" in p:
            assert TARIH.match(p["end"]) and p["start"] <= p["end"]
            assert all(d.bitis is not None for d in liste)
        else:
            assert any(d.bitis is None for d in liste)               # end yoksa gerçekten süren dönem var
        if len(liste) > 1:
            assert m["extension"][0]["valueInteger"] == len(liste)


def test_medication_donem_yoksa_eskisiyle_ayni_ve_acik_donem_end_icermez():
    i = Ilac(id=3, kisi_id="SNT-X", ad="Ramipril", doz="5 mg", durum="active")
    assert set(fhir.ilac(i)) == ESKI_MEDICATION
    acik = IlacDonemi(kisi_id="SNT-X", ilac_ad="Ramipril", baslangic=date(2021, 3, 1), bitis=None)
    kapali = IlacDonemi(kisi_id="SNT-X", ilac_ad="Ramipril", baslangic=date(2019, 1, 1), bitis=date(2021, 2, 28))
    m = fhir.ilac(i, [kapali, acik])
    assert m["effectivePeriod"] == {"start": "2019-01-01"}              # sürüyor: end YOK
    kapali2 = IlacDonemi(kisi_id="SNT-X", ilac_ad="Ramipril", baslangic=date(2021, 3, 1), bitis=date(2022, 1, 1))
    assert fhir.ilac(i, [kapali, kapali2])["effectivePeriod"] == {"start": "2019-01-01", "end": "2022-01-01"}


def test_bundle_yapisi_degismedi(istemci, bilet_hekim):
    r = istemci.get("/mock/enabiz/fhir/Condition?patient=SNT-0045", headers=baslik(bilet_hekim)).json()
    assert r["resourceType"] == "Bundle" and r["type"] == "searchset" and r["total"] == len(r["entry"])


def test_en_az_bir_ilacta_effectivePeriod_uretiliyor(istemci, bilet_hekim):
    kaynaklar = _al(istemci, bilet_hekim, "MedicationStatement", "SNT-0045")
    assert any("effectivePeriod" in m for m in kaynaklar)
