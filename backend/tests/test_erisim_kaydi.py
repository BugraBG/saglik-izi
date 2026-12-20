"""Y1: hekim erişim kayıtları — her FHIR/soyağacı okuması ve engellenen denemeler denetim izine yazılır.

Kurallar: içerik kaydedilmez, yetkisiz (401/başka birey) istek BAŞARILI hekim erişimi olarak yazılmaz (Paket 5: 'ret' olarak
ayrıca kaydedilir; bkz. test_denetim_paket5.py), aynı istek için tek kayıt.
"""
from sqlalchemy import func, select

from app.gecmis_modeller import HekimIslemKaydi
from tests.conftest import baslik

HASTA = "SNT-0045"
UCLAR = {
    "fhir_hasta": "/mock/enabiz/fhir/Patient/SNT-0045",
    "fhir_condition": "/mock/enabiz/fhir/Condition?patient=SNT-0045",
    "fhir_ilac": "/mock/enabiz/fhir/MedicationStatement?patient=SNT-0045",
    "fhir_alerji": "/mock/enabiz/fhir/AllergyIntolerance?patient=SNT-0045",
    "fhir_gozlem": "/mock/enabiz/fhir/Observation?patient=SNT-0045&code=hba1c",
    "soyagaci": "/mock/edevlet/soyagaci?patient=SNT-0045",
}


def _sayi(db, islem, hasta=HASTA):
    db.expire_all()
    return db.scalar(select(func.count()).select_from(HekimIslemKaydi)
                     .where(HekimIslemKaydi.hasta_id == hasta, HekimIslemKaydi.islem == islem))


def test_her_kategori_tek_kayit_yazar(istemci, bilet_hekim, db):
    for islem, yol in UCLAR.items():
        once = _sayi(db, islem)
        assert istemci.get(yol, headers=baslik(bilet_hekim)).status_code == 200, yol
        assert _sayi(db, islem) == once + 1, f"{islem}: tam olarak 1 kayıt beklenir (çift kayıt yok)"
    son = db.scalars(select(HekimIslemKaydi).where(HekimIslemKaydi.hasta_id == HASTA)
                     .order_by(HekimIslemKaydi.id.desc()).limit(1)).one()
    assert son.sicil == "DR-1001" and son.doktor and son.zaman


def test_kayitta_saglik_icerigi_ve_sorgu_parametresi_yok(istemci, bilet_hekim, db):
    istemci.get(UCLAR["fhir_gozlem"], headers=baslik(bilet_hekim))
    db.expire_all()
    son = db.scalars(select(HekimIslemKaydi).where(HekimIslemKaydi.islem == "fhir_gozlem")
                     .order_by(HekimIslemKaydi.id.desc()).limit(1)).one()
    metin = f"{son.islem}|{son.sicil}|{son.doktor}".lower()
    assert "hba1c" not in metin and "4548" not in metin and "e11" not in metin


def test_birey_kendi_verisine_bakinca_hekim_kaydi_olmaz(istemci, bilet45, db):
    onceki = db.scalar(select(func.count()).select_from(HekimIslemKaydi).where(HekimIslemKaydi.hasta_id == HASTA))
    for yol in UCLAR.values():
        assert istemci.get(yol, headers=baslik(bilet45)).status_code == 200
    db.expire_all()
    assert db.scalar(select(func.count()).select_from(HekimIslemKaydi).where(HekimIslemKaydi.hasta_id == HASTA)) == onceki


def test_yetkisiz_istek_basarili_erisim_olarak_yazilmaz(istemci, bilet82, db):
    """Paket 5: yetkisiz denemeler artık 'ret' olarak kaydedilir; ama ASLA başarılı (izin) hekim erişimi olarak yazılmaz."""
    def izin_sayisi():
        db.expire_all()
        return db.scalar(select(func.count()).select_from(HekimIslemKaydi).where(
            HekimIslemKaydi.hasta_id == HASTA, HekimIslemKaydi.sonuc == "izin"))
    onceki = izin_sayisi()
    for yol in UCLAR.values():
        assert istemci.get(yol).status_code == 401                              # giriş yok
        assert istemci.get(yol, headers=baslik(bilet82)).status_code == 403     # başka bir birey
    assert izin_sayisi() == onceki


def test_engellenen_hekim_her_kategoride_ayri_islem_turuyle_kaydedilir(istemci, bilet_hekim, bilet45, db):
    istemci.get(UCLAR["fhir_hasta"], headers=baslik(bilet_hekim))              # bakmış hekim engellenebilir
    assert istemci.put("/api/erisim/SNT-0045/engel/DR-1001", headers=baslik(bilet45)).status_code == 200
    try:
        for islem, yol in UCLAR.items():
            basarili, engelli = _sayi(db, islem), _sayi(db, "engellendi_" + islem)
            r = istemci.get(yol, headers=baslik(bilet_hekim))
            assert r.status_code == 403, yol
            assert "SNT-0045" not in r.text.replace("Hasta, kayıtlarını", "")   # yanıtta veri yok
            assert _sayi(db, islem) == basarili, f"{islem}: engelli istek başarılı erişim yazmamalı"
            assert _sayi(db, "engellendi_" + islem) == engelli + 1, f"{islem}: engel denemesi 1 kez yazılmalı"
        # hasta-ara ve gecmis_api uçları
        assert istemci.post("/api/hekim/hasta-ara", json={"tc": "00000000045"}, headers=baslik(bilet_hekim)).status_code == 403
        assert _sayi(db, "engellendi_hasta_ara") >= 1
        db.expire_all()
        s = db.scalars(select(HekimIslemKaydi).where(HekimIslemKaydi.islem.like("engellendi_%"))
                       .order_by(HekimIslemKaydi.id.desc()).limit(1)).one()
        assert s.sicil == "DR-1001" and s.zaman
    finally:
        assert istemci.delete("/api/erisim/SNT-0045/engel/DR-1001", headers=baslik(bilet45)).status_code == 204


def test_engel_kaldirilinca_erisim_yeniden_basarili_yazilir(istemci, bilet_hekim, db):
    once = _sayi(db, "fhir_condition")
    assert istemci.get(UCLAR["fhir_condition"], headers=baslik(bilet_hekim)).status_code == 200
    assert _sayi(db, "fhir_condition") == once + 1


def test_olmayan_hasta_icin_fhir_500_vermez(istemci, bilet_hekim):
    r = istemci.get("/mock/enabiz/fhir/Condition?patient=SNT-YOK", headers=baslik(bilet_hekim))
    assert r.status_code == 200 and r.json().get("entry", []) == []
