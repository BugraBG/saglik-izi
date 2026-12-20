"""Paket 4: FHIR kaynak tutarlılığı: MedicationStatement dönem/durum, AllergyIntolerance doğrulama, Bundle (fullUrl, meta,
referanslar) ve CapabilityStatement. Veritabanı testleri yalnızca saglik_izi_test_dev üzerinde çalışır (conftest korur)."""
import json
import re
from datetime import date

import pytest
from sqlalchemy import func, select

from app import fhir, iliski
from app.gecmis_modeller import AlerjiKaydi, IlacDonemi, TedaviIliskisi
from app.main import app
from app.modeller import Alerji, Ilac, Kisi
from tests.conftest import baslik

KISILER = ["SNT-0045", "SNT-0082", "SNT-0101"]
TARIH = re.compile(r"^\d{4}-\d{2}-\d{2}$")
URN = re.compile(r"^urn:uuid:[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
KAYNAKLAR = {"Condition": "Condition", "MedicationStatement": "MedicationStatement",
             "AllergyIntolerance": "AllergyIntolerance", "Observation": "Observation"}


def _paket(istemci, bilet, tur, kisi):
    r = istemci.get(f"/mock/enabiz/fhir/{tur}?patient={kisi}", headers=baslik(bilet))
    assert r.status_code == 200, r.text
    return r.json()


def _kaynaklar(paket):
    return [e["resource"] for e in paket.get("entry", [])]


def d(bas, bit=None, ad="X", doz=None, icd=None, neden=None, id_=None, kisi="K"):
    return IlacDonemi(id=id_, kisi_id=kisi, ilac_ad=ad, doz=doz, baslangic=bas, bitis=bit, endikasyon_icd=icd,
                      bitis_nedeni=neden)


# ------------------------------------------------------------------ #
# MedicationStatement: birim
# ------------------------------------------------------------------ #
def test_ilac_durumu_donemden_turetilir():
    acik, kapali = d(date(2021, 1, 1)), d(date(2019, 1, 1), date(2020, 1, 1))
    assert fhir.ilac_durumu("active", [kapali, acik]) == "active"               # sürüyor
    assert fhir.ilac_durumu("active", [kapali]) == "completed"                  # kayıt 'active' dese de dönem kapalı
    assert fhir.ilac_durumu("active", None) == "active"                         # dönem yok → kayıtlı durum korunur
    assert fhir.ilac_durumu("bilinmez", []) == "unknown"                        # geçersiz kod üretilmez


def test_celiskili_donem_yok_sayilir_tarih_uydurulmaz():
    bozuk = d(date(2022, 5, 1), date(2022, 1, 1))                               # bitiş < başlangıç
    assert fhir.ilac_durumu("active", [bozuk]) == "active"                      # dönemden durum türetilmez
    i = Ilac(id=1, kisi_id="K", ad="X", doz=None, durum="active")
    assert "effectivePeriod" not in fhir.ilac(i, [bozuk])
    iyi = d(date(2020, 1, 1), date(2021, 1, 1))
    assert fhir.ilac(i, [bozuk, iyi])["effectivePeriod"] == {"start": "2020-01-01", "end": "2021-01-01"}


def test_devam_eden_ve_tamamlanmis_tedavi_ayrisir():
    i = Ilac(id=2, kisi_id="K", ad="X", doz="5 mg", durum="active")
    devam = fhir.ilac(i, [d(date(2021, 3, 1))])
    assert devam["status"] == "active" and devam["effectivePeriod"] == {"start": "2021-03-01"}
    bitti = fhir.ilac(i, [d(date(2019, 1, 1), date(2020, 6, 30))])
    assert bitti["status"] == "completed" and bitti["effectivePeriod"] == {"start": "2019-01-01", "end": "2020-06-30"}


def test_coklu_donem_araliklari_ve_endikasyon_gorunur():
    i = Ilac(id=3, kisi_id="K", ad="Setirizin", doz="10 mg", durum="active")
    m = fhir.ilac(i, [d(date(2024, 4, 10), date(2024, 6, 15), icd="J30.1"), d(date(2026, 4, 12), icd="J30.1")])
    assert m["effectivePeriod"] == {"start": "2024-04-10"}
    donemler = [e["valuePeriod"] for e in m["extension"] if e["url"] == fhir.DONEM_URL]
    assert donemler == [{"start": "2024-04-10", "end": "2024-06-15"}, {"start": "2026-04-12"}]   # aradaki boşluk korunur
    assert m["reasonCode"][0]["coding"][0] == {"system": fhir.ICD10, "code": "J30.1"}
    assert "note" not in m                                                                       # sürüyor: bitiş nedeni yok


def test_gecmis_ilac_kaynagi():
    donemler = [d(date(2019, 4, 2), date(2026, 3, 5), ad="Amlodipin", doz="5 mg", neden="ilaç değişikliği", id_=77, kisi="SNT-9")]
    m = fhir.gecmis_ilac(donemler)
    assert m["id"] == "ilac-gecmis-77" and m["status"] == "completed"
    assert m["subject"] == {"reference": "Patient/SNT-9"} and m["medicationCodeableConcept"]["text"] == "Amlodipin"
    assert m["effectivePeriod"] == {"start": "2019-04-02", "end": "2026-03-05"}
    assert m["dosage"] == [{"text": "5 mg"}] and "Kullanım bitiş nedeni: ilaç değişikliği" in m["note"][0]["text"]
    acik = fhir.gecmis_ilac([d(date(2020, 1, 1), id_=5, kisi="SNT-9")])
    assert acik["status"] == "active" and "end" not in acik["effectivePeriod"] and "note" not in acik


# ------------------------------------------------------------------ #
# MedicationStatement: API (veritabanıyla tutarlılık)
# ------------------------------------------------------------------ #
@pytest.mark.parametrize("kisi", KISILER)
def test_ilac_api_durum_ve_tarihler_kaynak_kayitlarla_tutarli(istemci, bilet_hekim, db, kisi):
    paket = _paket(istemci, bilet_hekim, "MedicationStatement", kisi)
    ilaclar = {i.ad for i in db.scalars(select(Ilac).where(Ilac.kisi_id == kisi))}
    gruplar = {}
    for dn in db.scalars(select(IlacDonemi).where(IlacDonemi.kisi_id == kisi)):
        gruplar.setdefault(dn.ilac_ad, []).append(dn)
    beklenen = len(ilaclar) + len([a for a in gruplar if a not in ilaclar])
    kaynaklar = _kaynaklar(paket)
    assert len(kaynaklar) == beklenen and paket["total"] == beklenen
    assert len({m["id"] for m in kaynaklar}) == len(kaynaklar)                   # id'ler benzersiz
    for m in kaynaklar:
        assert m["status"] in fhir.MED_DURUMLARI and m["subject"]["reference"] == f"Patient/{kisi}"
        p = m.get("effectivePeriod")
        if p:
            assert TARIH.match(p["start"]) and ("end" not in p or p["start"] <= p["end"] and TARIH.match(p["end"]))
            assert (m["status"] == "completed") == ("end" in p)                  # bitiş tarihi VAR ⇔ tamamlanmış
        if m["status"] == "completed":
            assert p and "end" in p                                              # bitişsiz tamamlanmış tedavi yok
    gecmis = [m for m in kaynaklar if m["id"].startswith("ilac-gecmis-")]
    for m in gecmis:
        assert m["medicationCodeableConcept"]["text"] not in ilaclar            # ilaç satırıyla çift kayıt yok
        assert "effectivePeriod" in m


def test_ilac_api_gecmis_ilac_bitis_tarihiyle_gelir(istemci, bilet_hekim, db):
    """Dönem kaydında bitmiş ve ilaç tablosunda olmayan bir ilacı olan kişi: 'completed' + end döner.
    Aday, DR-1001'in bugün aktif tedavi ilişkisi olan hastalardan ve sabit sırayla seçilir; yoksa hekim 403 alır."""
    iliskili = select(TedaviIliskisi.id).where(TedaviIliskisi.hekim_sicil == "DR-1001",
                                               TedaviIliskisi.hasta_id == IlacDonemi.kisi_id,
                                               *iliski.aktif_kosulu(iliski.bugun()))
    satir = db.execute(
        select(IlacDonemi.kisi_id, IlacDonemi.ilac_ad).where(IlacDonemi.bitis.is_not(None))
        .where(~select(Ilac.id).where(Ilac.kisi_id == IlacDonemi.kisi_id, Ilac.ad == IlacDonemi.ilac_ad).exists())
        .where(iliskili.exists())
        .order_by(IlacDonemi.kisi_id, IlacDonemi.ilac_ad)
        .limit(1)).first()
    assert satir is not None
    kisi, ad = satir
    gecmis = [m for m in _kaynaklar(_paket(istemci, bilet_hekim, "MedicationStatement", kisi))
              if m["medicationCodeableConcept"]["text"] == ad]
    assert gecmis and all(m["id"].startswith("ilac-gecmis-") for m in gecmis)
    assert all(m["status"] in ("completed", "active") for m in gecmis)
    assert any(m["status"] == "completed" and "end" in m["effectivePeriod"] for m in gecmis)


# ------------------------------------------------------------------ #
# AllergyIntolerance
# ------------------------------------------------------------------ #
def test_alerji_dogrulama_kodu_kurallari():
    def k(**kw):
        return AlerjiKaydi(alerji_id=1, kisi_id="K", **kw)
    assert fhir.alerji_dogrulama_kodu(None) == "unconfirmed"                          # kanıt yok
    assert fhir.alerji_dogrulama_kodu(k(dogrulama="confirmed", kanit="sentetik alerji testi")) == "confirmed"
    assert fhir.alerji_dogrulama_kodu(k(dogrulama="confirmed", kanit=None)) == "unconfirmed"       # kanıtsız 'confirmed' olmaz
    assert fhir.alerji_dogrulama_kodu(k(dogrulama="confirmed", kanit="   ")) == "unconfirmed"
    assert fhir.alerji_dogrulama_kodu(k(dogrulama="unconfirmed", kanit="x")) == "unconfirmed"
    assert fhir.alerji_dogrulama_kodu(k(dogrulama="saçma", kanit="x")) == "unconfirmed"


def test_alerji_kaynagi_alanlari_korunur():
    a = Alerji(id=9, kisi_id="SNT-X", ad="Polen")
    r = fhir.alerji(a)
    assert {"resourceType", "id", "verificationStatus", "code", "patient"} <= set(r)
    assert r["verificationStatus"]["coding"][0]["code"] == "unconfirmed" and "extension" not in r
    assert r["code"] == {"text": "Polen"} and r["patient"] == {"reference": "Patient/SNT-X"}
    onay = fhir.alerji(a, AlerjiKaydi(alerji_id=9, kisi_id="SNT-X", dogrulama="confirmed", kanit=" sentetik test "))
    assert onay["verificationStatus"]["coding"][0]["code"] == "confirmed"
    assert onay["extension"] == [{"url": fhir.ALERJI_KANIT_URL, "valueString": "sentetik test"}]


def test_alerji_api_kaniti_olmayan_hepsi_unconfirmed_ve_alanlar_duruyor(istemci, bilet45, db):
    satirlar = db.execute(select(Alerji, AlerjiKaydi).outerjoin(AlerjiKaydi, AlerjiKaydi.alerji_id == Alerji.id)
                          .where(Alerji.kisi_id == "SNT-0045")).all()
    assert satirlar
    kaynaklar = _kaynaklar(_paket(istemci, bilet45, "AllergyIntolerance", "SNT-0045"))
    assert len(kaynaklar) == len(satirlar)                                            # alerji kaydı kaldırılmadı
    assert {r["code"]["text"] for r in kaynaklar} == {a.ad for a, _ in satirlar}
    dogrulanmis = {a.id for a, kayit in satirlar if fhir.alerji_dogrulama_kodu(kayit) == "confirmed"}
    for r in kaynaklar:
        kod = r["verificationStatus"]["coding"][0]["code"]
        assert kod == ("confirmed" if int(r["id"].split("-")[1]) in dogrulanmis else "unconfirmed")
    # Hepsi otomatik 'confirmed' DEĞİL: kanıt kaydı olmayan her alerji unconfirmed
    assert all(r["verificationStatus"]["coding"][0]["code"] == "unconfirmed" for r in kaynaklar
               if int(r["id"].split("-")[1]) not in dogrulanmis)


def test_alerji_api_kanitli_kayit_confirmed_digerleri_unconfirmed(istemci, bilet45, db):
    alerjiler = db.scalars(select(Alerji).where(Alerji.kisi_id == "SNT-0045").order_by(Alerji.id)).all()
    assert alerjiler
    hedef = alerjiler[0]
    onceki = db.scalar(select(func.count()).select_from(AlerjiKaydi))
    db.add(AlerjiKaydi(alerji_id=hedef.id, kisi_id="SNT-0045", dogrulama="confirmed", kanit="sentetik alerji testi (test)"))
    db.commit()
    try:
        kaynaklar = {r["id"]: r for r in _kaynaklar(_paket(istemci, bilet45, "AllergyIntolerance", "SNT-0045"))}
        r = kaynaklar[f"alerji-{hedef.id}"]
        assert r["verificationStatus"]["coding"][0]["code"] == "confirmed"
        assert r["extension"][0]["valueString"] == "sentetik alerji testi (test)"
        for oid, o in kaynaklar.items():
            if oid != f"alerji-{hedef.id}":
                assert o["verificationStatus"]["coding"][0]["code"] == "unconfirmed"
        # kanıt metni silinirse (boş) doğrulama geçersizdir
        kayit = db.get(AlerjiKaydi, hedef.id)
        kayit.kanit = ""
        db.commit()
        r2 = {x["id"]: x for x in _kaynaklar(_paket(istemci, bilet45, "AllergyIntolerance", "SNT-0045"))}[f"alerji-{hedef.id}"]
        assert r2["verificationStatus"]["coding"][0]["code"] == "unconfirmed"
    finally:
        db.rollback()
        kayit = db.get(AlerjiKaydi, hedef.id)
        if kayit is not None:
            db.delete(kayit)
            db.commit()
    assert db.scalar(select(func.count()).select_from(AlerjiKaydi)) == onceki      # kalıcı kayıt bırakılmadı


# ------------------------------------------------------------------ #
# Bundle: fullUrl, meta, referanslar
# ------------------------------------------------------------------ #
def test_bundle_birim():
    a, b = {"resourceType": "Condition", "id": "tani-1"}, {"resourceType": "Patient", "id": "SNT-1", "meta": {"x": 1}}
    p = fhir.bundle([a, b], taban_url="http://sunucu/mock/enabiz/fhir/", self_url="http://sunucu/x?patient=SNT-1")
    assert p["type"] == "searchset" and p["total"] == 2 and p["link"] == [{"relation": "self", "url": "http://sunucu/x?patient=SNT-1"}]
    e1, e2 = p["entry"]
    assert URN.match(e1["fullUrl"]) and e2["fullUrl"] == "http://sunucu/mock/enabiz/fhir/Patient/SNT-1"
    assert e1["search"] == {"mode": "match"} and e1["resource"]["meta"]["tag"][0]["code"] == "sentetik"
    assert e2["resource"]["meta"] == {"x": 1}                                        # var olan meta ezilmez
    assert "meta" not in a                                                           # girdi değiştirilmez
    assert fhir.bundle([a])["entry"][0]["fullUrl"] == e1["fullUrl"]                  # kararlı
    assert "entry" not in fhir.bundle([]) and fhir.bundle([])["total"] == 0          # boş dizi yazılmaz


@pytest.mark.parametrize("kisi", KISILER)
@pytest.mark.parametrize("tur", list(KAYNAKLAR))
def test_bundle_api_fullurl_meta_ve_referanslar(istemci, bilet_hekim, kisi, tur):
    paket = _paket(istemci, bilet_hekim, tur, kisi)
    assert paket["resourceType"] == "Bundle" and paket["type"] == "searchset"
    assert paket["total"] == len(paket.get("entry", []))
    assert paket["link"][0]["relation"] == "self" and f"patient={kisi}" in paket["link"][0]["url"]
    urller, idler = [], []
    for e in paket.get("entry", []):
        r = e["resource"]
        assert r["resourceType"] == tur and r["id"]
        assert e["search"]["mode"] == "match"
        assert URN.match(e["fullUrl"])                                               # bu türlerde id ile okuma ucu yok
        assert any(t["code"] == "sentetik" for t in r["meta"]["tag"])
        assert "profile" not in r["meta"]                                            # doğrulanmamış profil iddiası yok
        for ref in re.findall(r'"reference": "([^"]+)"', json.dumps(r)):
            assert ref == f"Patient/{kisi}"                                          # tek ve doğru hedef: Patient/<hasta>
        urller.append(e["fullUrl"]); idler.append(r["id"])
    assert len(set(urller)) == len(urller) and len(set(idler)) == len(idler)


def test_patient_kaynagi_meta_etiketli_profilsiz(istemci, bilet_hekim):
    r = istemci.get("/mock/enabiz/fhir/Patient/SNT-0045", headers=baslik(bilet_hekim))
    assert r.status_code == 200 and r.json()["resourceType"] == "Patient"
    assert r.json()["meta"]["tag"][0]["code"] == "sentetik" and "profile" not in r.json()["meta"]


def test_soyagaci_bundle_tutarli_ve_akraba_kimligi_yok(istemci, bilet_hekim):
    r = istemci.get("/mock/edevlet/soyagaci?patient=SNT-0045", headers=baslik(bilet_hekim))
    assert r.status_code == 200
    paket = r.json()
    kaynaklar = _kaynaklar(paket)
    assert kaynaklar and all(k["resourceType"] == "FamilyMemberHistory" for k in kaynaklar)
    idler = [k["id"] for k in kaynaklar]
    assert len(set(idler)) == len(idler) and all(re.fullmatch(r"aile-SNT-0045-\d+", i) for i in idler)
    assert len({e["fullUrl"] for e in paket["entry"]}) == len(kaynaklar)
    assert all(k["patient"] == {"reference": "Patient/SNT-0045"} for k in kaynaklar)
    assert set(re.findall(r"SNT-\d+", json.dumps(paket))) == {"SNT-0045"}              # başka kimlik sızmaz


def test_bos_sonuc_gecerli_bundle_doner(istemci, bilet_hekim):
    r = istemci.get("/mock/enabiz/fhir/Observation?patient=SNT-0045&code=yok-boyle-test", headers=baslik(bilet_hekim))
    assert r.status_code == 200 and r.json()["total"] == 0 and "entry" not in r.json()


# ------------------------------------------------------------------ #
# Olumsuz: yetki
# ------------------------------------------------------------------ #
@pytest.mark.parametrize("tur", list(KAYNAKLAR))
def test_biletsiz_ve_baskasinin_verisi_reddedilir(istemci, bilet45, tur):
    assert istemci.get(f"/mock/enabiz/fhir/{tur}?patient=SNT-0045").status_code == 401
    assert istemci.get(f"/mock/enabiz/fhir/{tur}?patient=SNT-0082", headers=baslik(bilet45)).status_code == 403


# ------------------------------------------------------------------ #
# CapabilityStatement
# ------------------------------------------------------------------ #
def test_capability_statement_yalnizca_sunulanlari_bildirir(istemci):
    r = istemci.get("/mock/enabiz/fhir/metadata")                                      # bilet gerekmez
    assert r.status_code == 200 and r.headers["content-type"].startswith("application/fhir+json")
    cs = r.json()
    assert cs["resourceType"] == "CapabilityStatement" and cs["fhirVersion"] == "4.0.1" and cs["kind"] == "instance"
    assert cs["status"] == "draft" and cs["experimental"] is True
    assert "gerçek e-Nabız" in cs["description"] and "sentetik" in cs["description"]
    assert not re.search(r"SNT-\d+", r.text)                                           # hasta verisi yok
    kaynaklar = {k["type"]: k for k in cs["rest"][0]["resource"]}
    # 1) bildirilen her kaynak için gerçekten bir yol var
    yollar = set(app.openapi()["paths"])
    for tur, k in kaynaklar.items():
        etk = {x["code"] for x in k["interaction"]}
        assert etk <= {"read", "search-type"}                                          # yazma/geçmiş/vread bildirilmez
        assert ("/mock/enabiz/fhir/Patient/{hasta_id}" if etk == {"read"} else f"/mock/enabiz/fhir/{tur}") in yollar
    # 2) sunulan her FHIR uç noktası bildirilmiş (metadata hariç)
    sunulan = set()
    for y in yollar:
        m = re.fullmatch(r"/mock/enabiz/fhir/([A-Za-z]+)(/\{hasta_id\})?", y)
        if m and m.group(1) != "metadata":
            sunulan.add(m.group(1))
    assert sunulan == set(kaynaklar)
    assert "FamilyMemberHistory" not in kaynaklar                                      # FHIR tabanında sunulmuyor
    assert '"profile"' not in json.dumps(cs)                                           # profil uyumu iddia edilmez
    assert {p["name"] for p in kaynaklar["Observation"]["searchParam"]} == {"patient", "code"}


def test_capability_statement_yazma_islemlerini_gercekten_desteklemiyoruz(istemci, bilet_hekim):
    for tur in ("Condition", "MedicationStatement", "AllergyIntolerance", "Observation", "RiskAssessment"):
        assert istemci.post(f"/mock/enabiz/fhir/{tur}", json={}, headers=baslik(bilet_hekim)).status_code in (404, 405)
        assert istemci.delete(f"/mock/enabiz/fhir/{tur}/1", headers=baslik(bilet_hekim)).status_code in (404, 405)


# ------------------------------------------------------------------ #
# R4 uyumu: ait-1, içerik türü, OperationOutcome
# ------------------------------------------------------------------ #
FHIR_KABUL = {"Accept": "application/fhir+json, application/json"}


def test_alerji_clinical_status_ait1(istemci, bilet45):
    a = fhir.alerji(Alerji(id=9, kisi_id="SNT-X", ad="Polen"))
    assert a["clinicalStatus"] == {"coding": [{"system": fhir.ALERJI_KLINIK_URL, "code": "active"}]}
    kaynaklar = _kaynaklar(_paket(istemci, bilet45, "AllergyIntolerance", "SNT-0045"))
    assert kaynaklar
    for r in kaynaklar:                                  # ait-1: entered-in-error değilse clinicalStatus zorunlu
        if r["verificationStatus"]["coding"][0]["code"] != "entered-in-error":
            assert r["clinicalStatus"]["coding"][0]["code"] in ("active", "inactive", "resolved")


def test_fhir_kaynaklari_fhir_json_turunde_doner(istemci, bilet45):
    for yol in ("/mock/enabiz/fhir/Patient/SNT-0045", "/mock/enabiz/fhir/Condition?patient=SNT-0045",
                "/mock/enabiz/fhir/MedicationStatement?patient=SNT-0045",
                "/mock/enabiz/fhir/AllergyIntolerance?patient=SNT-0045",
                "/mock/enabiz/fhir/Observation?patient=SNT-0045", "/mock/enabiz/fhir/RiskAssessment?patient=SNT-0045",
                "/mock/edevlet/soyagaci?patient=SNT-0045"):
        r = istemci.get(yol, headers=baslik(bilet45))
        assert r.status_code == 200 and r.headers["content-type"].startswith("application/fhir+json"), yol


def _sorun(r, durum, kod):
    assert r.status_code == durum and r.headers["content-type"].startswith("application/fhir+json")
    oo = r.json()
    assert oo["resourceType"] == "OperationOutcome" and set(oo) == {"resourceType", "issue"}
    assert oo["issue"][0]["severity"] == "error" and oo["issue"][0]["code"] == kod
    return oo["issue"][0]["details"]["text"]


def test_fhir_istemcisine_hata_operation_outcome_olarak_doner(istemci, bilet45):
    assert _sorun(istemci.get("/mock/enabiz/fhir/Condition?patient=SNT-0045", headers=FHIR_KABUL), 401, "login")
    baska = istemci.get("/mock/enabiz/fhir/Condition?patient=SNT-0082", headers={**FHIR_KABUL, **baslik(bilet45)})
    assert _sorun(baska, 403, "forbidden")
    assert _sorun(istemci.get("/mock/enabiz/fhir/Yok", headers=FHIR_KABUL), 404, "not-found")
    eksik = _sorun(istemci.get("/mock/enabiz/fhir/Condition", headers={**FHIR_KABUL, **baslik(bilet45)}), 422, "invalid")
    assert "patient" in eksik


def test_fhir_istemeyen_istemci_eski_hata_bicimini_alir(istemci, bilet45):
    r = istemci.get("/mock/enabiz/fhir/Condition?patient=SNT-0082", headers=baslik(bilet45))
    assert r.status_code == 403 and isinstance(r.json()["detail"], str)
    assert r.json()["detail"] == _sorun(istemci.get("/mock/enabiz/fhir/Condition?patient=SNT-0082",
                                                    headers={**FHIR_KABUL, **baslik(bilet45)}), 403, "forbidden")


def test_islem_sonucu_bos_metinde_varsayilan_aciklama():
    oo = fhir.islem_sonucu(500, None)
    assert oo["issue"][0]["code"] == "processing" and oo["issue"][0]["details"]["text"]


# ------------------------------------------------------------------ #
# RiskAssessment (analizdeki hastalık riskleri)
# ------------------------------------------------------------------ #
def test_risk_assessment_analizle_tutarli_ve_r4_kurallarina_uyar(istemci, bilet45):
    r = istemci.get("/mock/enabiz/fhir/RiskAssessment?patient=SNT-0045", headers=baslik(bilet45))
    assert r.status_code == 200
    b = r.json()
    assert b["resourceType"] == "Bundle" and b["type"] == "searchset" and b["total"] == len(b["entry"])
    a = istemci.get("/api/analiz/SNT-0045", headers=baslik(bilet45)).json()
    kaynaklar = [e["resource"] for e in b["entry"]]
    assert [k["id"] for k in kaynaklar] == [f"risk-SNT-0045-{h['anahtar']}" for h in a["hastalik_riskleri"]]
    for e, k, h in zip(b["entry"], kaynaklar, a["hastalik_riskleri"]):
        assert e["fullUrl"].startswith("urn:uuid:") and e["search"]["mode"] == "match"
        assert k["resourceType"] == "RiskAssessment" and k["status"] == "preliminary"
        assert k["subject"] == {"reference": "Patient/SNT-0045"} and k["occurrenceDateTime"] == a["referans_tarihi"]
        assert k["meta"]["tag"][0]["code"] == "sentetik" and "kalibre" in k["note"][0]["text"]
        assert k["method"]["coding"][0] == {"system": fhir.RISK_YONTEMI_URL, "code": h["yontem"],
                                            "display": fhir.RISK_YONTEMLERI[h["yontem"]]}
        p = k["prediction"][0]
        assert 0 <= p["probabilityDecimal"] <= 100 and p["probabilityDecimal"] == round(h["risk_ondalik"], 1)   # ras-2
        assert p["qualitativeRisk"]["coding"] == [{"system": fhir.RISK_OLASILIK_URL, "code": fhir.RISK_NITEL[h["duzey"]]}]
        assert not any(x.startswith("when") for x in p)                    # zaman ufku yok: uydurulmaz
        assert p["outcome"]["text"] == h["ad"]
        assert ("kayıtlı tanısı var" in k["note"][0]["text"]) == h["tani_kaydi_var"]
    kv = next(k for k in kaynaklar if k["id"].endswith("-kardiyovaskuler"))
    assert {c["code"] for c in kv["prediction"][0]["outcome"]["coding"]} == {"I21", "I22", "I25.2"}
    assert all(c["system"] == fhir.ICD10 for k in kaynaklar for c in k["prediction"][0]["outcome"].get("coding", []))


def test_risk_assessment_yetenek_bildiriminde_ve_baska_kisiye_kapali(istemci, bilet45):
    cs = istemci.get("/mock/enabiz/fhir/metadata").json()
    ra = next(k for k in cs["rest"][0]["resource"] if k["type"] == "RiskAssessment")
    assert [x["code"] for x in ra["interaction"]] == ["search-type"] and ra["searchParam"][0]["name"] == "patient"
    assert istemci.get("/mock/enabiz/fhir/RiskAssessment?patient=SNT-0082", headers=baslik(bilet45)).status_code == 403
    assert istemci.get("/mock/enabiz/fhir/RiskAssessment?patient=SNT-0045").status_code == 401


def test_risk_degerlendirmesi_olasilik_sinirlari_ve_kanit_notu():
    h = {"anahtar": "diyabet", "ad": "Tip 2 diyabet", "risk_ondalik": 100.04, "duzey": "Yüksek", "yontem": "xgboost",
         "tani_kaydi_var": False, "degerlendirme_kanit": {"olasilik_bilgisi_kanitlanmadi": True}}
    k = fhir.risk_degerlendirmesi("SNT-X", h, "2026-12-14", ("E11",))
    assert k["prediction"][0]["probabilityDecimal"] == 100.0 and "Brier" in k["note"][0]["text"]
    assert fhir.risk_degerlendirmesi("SNT-X", {**h, "risk_ondalik": -1}, "2026-12-14")["prediction"][0]["probabilityDecimal"] == 0.0
    assert "coding" not in fhir.risk_degerlendirmesi("SNT-X", h, "2026-12-14")["prediction"][0]["outcome"]
