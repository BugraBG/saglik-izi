"""Acil erişim (break-glass): süreli beyan, ilişki ve engel aşımı, denetim, hastanın görmesi, hatalar ve saatlik sınır."""
import time
from datetime import datetime, timedelta

import pytest
from sqlalchemy import select, text

from app import acil, kimlik
from app.gecmis_modeller import AcilErisim, HekimIslemKaydi
from app.kimlik import Kimlik
from app.veritabani import SessionLocal
from tests.conftest import baslik, giris

ACIL = "/api/hekim/acil-erisim"


def _sorgu(sql, **p):
    with SessionLocal() as s:
        return s.execute(text(sql), p).all()


@pytest.fixture(scope="module")
def yabanci():
    """DR-1001'in ilişkisi OLMAYAN, vefat etmemiş bir kohort hastası (kimlik, T.C.)."""
    return tuple(_sorgu("SELECT id, tc FROM kisi k WHERE NOT demo AND NOT vefat AND NOT EXISTS "
                        "(SELECT 1 FROM tedavi_iliskisi t WHERE t.hasta_id = k.id AND t.hekim_sicil = 'DR-1001') "
                        "ORDER BY id LIMIT 1")[0])


@pytest.fixture(autouse=True)
def _beyanlari_temizle():
    """Her testin açtığı beyanlar silinir: başka testlerdeki 'ilişkisiz hekim 403' beklentisi bozulmasın."""
    once = _sorgu("SELECT COALESCE(MAX(id), 0) FROM acil_erisim")[0][0]
    yield
    with SessionLocal() as s:
        s.execute(text("DELETE FROM acil_erisim WHERE id > :m"), {"m": once})
        s.commit()


def _son_islem(hasta, islem):
    with SessionLocal() as s:
        k = s.scalar(select(HekimIslemKaydi).where(HekimIslemKaydi.hasta_id == hasta, HekimIslemKaydi.islem == islem)
                     .order_by(HekimIslemKaydi.id.desc()).limit(1))
        return (k.sonuc, k.neden) if k else None


def _bilet(sicil):
    return kimlik._belirtec_ver(Kimlik("hekim", None, "Test Hekimi", time.time() + 3600, sicil))


def test_iliskisiz_hastaya_sureli_erisim_acar_ve_kapatilinca_biter(istemci, bilet_hekim, yabanci):
    h, tc = yabanci
    kosul = f"/mock/enabiz/fhir/Condition?patient={h}"
    assert istemci.get(kosul, headers=baslik(bilet_hekim)).status_code == 403
    r = istemci.post(ACIL, json={"tc": tc, "gerekce": "acil_servis"}, headers=baslik(bilet_hekim))
    assert r.status_code == 200
    j = r.json()
    assert (j["id"], j["gerekce"], j["amac"], j["politika_asimi"], j["sicil"]) == (h, "acil_servis", "ETREAT", "BTG", "DR-1001")
    assert datetime.fromisoformat(j["bitis"]) - datetime.fromisoformat(j["baslangic"]) == acil.ACIL_SURE
    assert "bildirilir" in j["uyari"] and tc not in r.text
    assert istemci.get(kosul, headers=baslik(bilet_hekim)).status_code == 200
    assert _son_islem(h, "fhir_condition") == ("izin", "acil_erisim")
    assert _son_islem(h, "acil_erisim_baslat") == ("izin", "acil_erisim")
    ikinci = istemci.post(ACIL, json={"tc": tc, "gerekce": "acil_servis"}, headers=baslik(bilet_hekim)).json()
    assert ikinci["baslangic"] == j["baslangic"] and ikinci["bitis"] == j["bitis"]                  # süre uzatılmaz
    assert [x["hasta_id"] for x in istemci.get(ACIL, headers=baslik(bilet_hekim)).json()] == [h]
    assert istemci.delete(f"{ACIL}/{h}", headers=baslik(bilet_hekim)).status_code == 204
    assert istemci.get(kosul, headers=baslik(bilet_hekim)).status_code == 403
    assert istemci.delete(f"{ACIL}/{h}", headers=baslik(bilet_hekim)).status_code == 404
    assert istemci.get(ACIL, headers=baslik(bilet_hekim)).json() == []


def test_hasta_engeli_acil_erisimde_uygulanmaz_ve_hasta_gorur(istemci, bilet_hekim, yabanci):
    h, tc = yabanci
    hasta = giris(istemci, tc)
    # Hasta yalnızca kendisine bakmış hekimi engelleyebilir: önce acil erişimle bir bakış, beyan kapatılır
    istemci.post(ACIL, json={"tc": tc, "gerekce": "acil_servis"}, headers=baslik(bilet_hekim))
    assert istemci.get(f"/mock/enabiz/fhir/Patient/{h}", headers=baslik(bilet_hekim)).status_code == 200
    assert istemci.delete(f"{ACIL}/{h}", headers=baslik(bilet_hekim)).status_code == 204
    assert istemci.put(f"/api/erisim/{h}/engel/DR-1001", headers=baslik(hasta)).status_code == 200
    try:
        assert istemci.get(f"/api/gecmis/{h}", headers=baslik(bilet_hekim)).status_code == 403
        j = istemci.post(ACIL, json={"tc": tc, "gerekce": "yatis"}, headers=baslik(bilet_hekim)).json()
        assert j["amac"] == "TREAT"
        assert istemci.get(f"/api/gecmis/{h}", headers=baslik(bilet_hekim)).status_code == 200      # Yönetmelik md. 6/3
        d = istemci.get(f"/api/denetim/{h}", headers=baslik(hasta)).json()
        a = d["acil_erisimler"][0]
        assert (a["gerekce"], a["gerekce_metni"], a["sicil"], a["sonlandirma"]) == ("yatis", "Hastaneye yatış", "DR-1001", None)
        assert a["doktor"] and d["acil_erisimler"][1]["sonlandirma"] is not None                     # ilk beyan kapatılmış
        nedenler = {(i["islem"], i["neden"]) for i in d["hekim_islemleri"]}
        assert {("acil_erisim_baslat", "acil_erisim"), ("gecmis", "acil_erisim"), ("acil_erisim_bitir", "acil_erisim")} <= nedenler
    finally:
        istemci.delete(f"/api/erisim/{h}/engel/DR-1001", headers=baslik(hasta))
        istemci.delete(f"{ACIL}/{h}", headers=baslik(bilet_hekim))
    assert istemci.get(f"/api/gecmis/{h}", headers=baslik(bilet_hekim)).status_code == 403          # ilişki hâlâ yok


def test_suresi_dolan_beyan_erisim_vermez(istemci, bilet_hekim, yabanci):
    h, _ = yabanci
    simdi = datetime.now()
    with SessionLocal() as s:
        s.add(AcilErisim(hekim_sicil="DR-1001", doktor="Test", hasta_id=h, gerekce="acil_servis",
                         baslangic=simdi - timedelta(hours=13), bitis=simdi - timedelta(hours=1)))
        s.commit()
    assert istemci.get(f"/mock/enabiz/fhir/Condition?patient={h}", headers=baslik(bilet_hekim)).status_code == 403
    assert istemci.get(ACIL, headers=baslik(bilet_hekim)).json() == []


def test_hasta_ara_acil_beyanla_bulur(istemci, bilet_hekim, yabanci):
    h, tc = yabanci
    assert istemci.post("/api/hekim/hasta-ara", json={"tc": tc}, headers=baslik(bilet_hekim)).status_code == 404
    istemci.post(ACIL, json={"tc": tc, "gerekce": "acil_servis"}, headers=baslik(bilet_hekim))
    r = istemci.post("/api/hekim/hasta-ara", json={"tc": tc}, headers=baslik(bilet_hekim))
    assert r.status_code == 200 and r.json() == {"id": h}


def test_acil_erisim_hatalari(istemci, bilet_hekim, bilet45, yabanci):
    _, tc = yabanci
    olu = _sorgu("SELECT tc FROM kisi WHERE vefat ORDER BY id LIMIT 1")[0][0]
    assert istemci.post(ACIL, json={"tc": tc, "gerekce": "acil_servis"}, headers=baslik(bilet45)).status_code == 403
    assert istemci.post(ACIL, json={"tc": tc, "gerekce": "acil_servis"}).status_code == 403
    assert istemci.post(ACIL, json={"tc": "123", "gerekce": "acil_servis"}, headers=baslik(bilet_hekim)).status_code == 422
    assert istemci.post(ACIL, json={"tc": "99999999999", "gerekce": "acil_servis"}, headers=baslik(bilet_hekim)).status_code == 404
    assert istemci.post(ACIL, json={"tc": olu, "gerekce": "acil_servis"}, headers=baslik(bilet_hekim)).status_code == 403
    for govde in ({"tc": tc, "gerekce": "merak"}, {"tc": tc}):          # eksik alanda FastAPI gövdenin tamamını geri yazardı
        r = istemci.post(ACIL, json=govde, headers=baslik(bilet_hekim))
        assert r.status_code == 422 and tc not in r.text and "merak" not in r.text
        assert r.headers["cache-control"] == "no-store"
    assert istemci.get(ACIL, headers=baslik(bilet45)).status_code == 403
    assert _sorgu("SELECT count(*) FROM acil_erisim WHERE hekim_sicil = 'DR-1001' AND sonlandirma IS NULL "
                  "AND bitis > now()")[0][0] == 0                                                   # hiçbir hata beyan açmadı


def test_saatlik_sinir(istemci):
    bilet = _bilet("DR-ACIL-SINIR")
    for _ in range(acil.SAATLIK_SINIR):
        assert istemci.post(ACIL, json={"tc": "99999999999", "gerekce": "acil_servis"}, headers=baslik(bilet)).status_code == 404
    r = istemci.post(ACIL, json={"tc": "99999999999", "gerekce": "acil_servis"}, headers=baslik(bilet))
    assert r.status_code == 429 and r.headers["retry-after"] == "3600"
