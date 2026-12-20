"""Paket 5 (Aşama 1-3): erişim kayıtlarının kapsamı, onay/geçmiş atomikliği, OnayGecmisi alanları ve eski satırların korunması.

Yalnızca `_test_dev` veritabanında çalışır (conftest). Testlerin eklediği denetim satırları oturum sonunda conftest tarafından
silinir; kalıcı durum (aile_katilimi, tedavi onayı, erişim engeli) her testte geri yüklenir.
"""
import logging
from datetime import datetime

import pytest
from sqlalchemy import create_engine, event, func, select, text

from app import denetim, gecmis_modeller as gm
from app.gecmis_modeller import AileTedaviOnayi, HekimIslemKaydi, OnayGecmisi
from app.modeller import ErisimEngeli, Kisi
from app.veritabani import engine
from ml import tahmin
from tests._iliski import gecici_iliski
from tests.conftest import baslik, giris

HASTA = "SNT-0045"
TC_45 = "00000000045"
SIFRE = "demo1234"


@pytest.fixture(autouse=True)
def _kimliksiz_sinirlayici_sifirla():
    denetim._son_kimliksiz.clear()
    yield
    denetim._son_kimliksiz.clear()


def _maks(db, tablo=HekimIslemKaydi):
    db.expire_all()
    return db.scalar(select(func.coalesce(func.max(tablo.id), 0)))


def _yeniler(db, once, tablo=HekimIslemKaydi):
    db.expire_all()
    return list(db.scalars(select(tablo).where(tablo.id > once).order_by(tablo.id)))


def _son(db, once):
    s = _yeniler(db, once)
    assert s, "yeni denetim satırı bekleniyordu"
    return s[-1]


def _gunluk(caplog) -> str:
    """Uygulama günlükleri. httpx/httpcore TEST İSTEMCİSİNİN kendi günlükleridir (URL'yi yazar); sunucu davranışı değildir."""
    return "\n".join(r.getMessage() for r in caplog.records if not r.name.startswith(("httpx", "httpcore")))


def _metin(satir) -> str:
    return "|".join(str(getattr(satir, c.name)) for c in satir.__table__.columns)


# ------------------------------------------------------------------ #
# Aşama 1: hasta araması
# ------------------------------------------------------------------ #
def test_basarili_hasta_aramasi_kaydedilir(istemci, bilet_hekim, db):
    once = _maks(db)
    r = istemci.post("/api/hekim/hasta-ara", json={"tc": TC_45}, headers=baslik(bilet_hekim))
    assert r.status_code == 200 and r.json() == {"id": HASTA}
    s = _yeniler(db, once)
    assert len(s) == 1
    k = s[0]
    assert (k.islem, k.sonuc, k.neden, k.aktor_rol, k.hasta_id, k.sicil) == ("hasta_ara", "izin", None, "hekim", HASTA, "DR-1001")
    assert TC_45 not in _metin(k)


def test_basarisiz_hasta_aramasi_kaydedilir_tc_ve_girdi_sizmaz(istemci, bilet_hekim, db, caplog):
    caplog.set_level(logging.DEBUG)
    vefat = db.scalar(select(Kisi).where(Kisi.vefat.is_(True)).limit(1))
    deneme = [("99999999999", 404, "tc_bulunamadi"), ("12ab", 422, "tc_gecersiz"), ("123", 422, "tc_gecersiz")]
    if vefat:
        deneme.append((vefat.tc, 403, "vefat"))
    once = _maks(db)
    with gecici_iliski(vefat.id if vefat else "SNT-0045"):          # vefat yanıtı (403) yalnızca İLİŞKİLİ hekime verilir
        for tc, kod, _ in deneme:
            assert istemci.post("/api/hekim/hasta-ara", json={"tc": tc}, headers=baslik(bilet_hekim)).status_code == kod
    satirlar = _yeniler(db, once)
    assert [(s.islem, s.sonuc, s.neden, s.hasta_id, s.aktor_rol, s.sicil) for s in satirlar] == [
        ("reddedildi_hasta_ara", "ret", neden, None, "hekim", "DR-1001") for _, _, neden in deneme]
    tum = " ".join(_metin(s) for s in satirlar) + _gunluk(caplog)
    for tc, _, _ in deneme:
        assert tc not in tum, "T.C. / ham arama girdisi kayda ya da günlüğe girmemeli"


def test_hekim_olmayan_ve_kimliksiz_hasta_ara_reddi(istemci, bilet45, db):
    once = _maks(db)
    assert istemci.post("/api/hekim/hasta-ara", json={"tc": TC_45}, headers=baslik(bilet45)).status_code == 403
    assert istemci.post("/api/hekim/hasta-ara", json={"tc": TC_45}).status_code == 403
    a, b = _yeniler(db, once)
    assert (a.islem, a.sonuc, a.neden, a.aktor_rol, a.hasta_id, a.sicil) == ("reddedildi_hasta_ara", "ret", "rol_hekim_degil", "birey", None, None)
    assert (b.neden, b.aktor_rol, b.hasta_id) == ("kimlik_yok", "kimliksiz", None)
    assert TC_45 not in _metin(a) + _metin(b)


# ------------------------------------------------------------------ #
# Aşama 1: yetkisiz erişimler
# ------------------------------------------------------------------ #
def test_kimliksiz_istek_kaydedilir_ve_sinirlanir(istemci, db):
    once = _maks(db)
    for _ in range(3):
        assert istemci.get("/mock/enabiz/fhir/Condition?patient=SNT-0045").status_code == 401
    s = _yeniler(db, once)
    assert len(s) == 1, "aynı (hasta, işlem, neden) için dakikada en çok bir kimliksiz kayıt"
    assert (s[0].islem, s[0].sonuc, s[0].neden, s[0].aktor_rol, s[0].hasta_id, s[0].sicil, s[0].doktor) == (
        "reddedildi_fhir_condition", "ret", "kimlik_yok", "kimliksiz", HASTA, None, None)
    once = _maks(db)
    assert istemci.get("/mock/enabiz/fhir/Condition?patient=SNT-0045", headers={"Authorization": "Bearer sahte"}).status_code == 401
    assert _yeniler(db, once) == []          # geçersiz bilet: kimlik dependency'sinde reddedilir (kayıt yok); belgelenmiş sınır


def test_kimliksiz_olmayan_hasta_icin_hasta_idsiz_kayit(istemci, db):
    once = _maks(db)
    assert istemci.get("/mock/enabiz/fhir/Condition?patient=SNT-YOK").status_code == 401
    k = _son(db, once)
    assert (k.neden, k.hasta_id) == ("kimlik_yok", None)


def test_hekim_olmayan_kullanici_hekim_uclarinda_reddedilir(istemci, bilet45, db):
    for yol, islem in [(f"/api/aile-gecmisi/{HASTA}", "reddedildi_aile_gecmisi"), (f"/api/karar-destek/{HASTA}", "reddedildi_karar_destek")]:
        once = _maks(db)
        assert istemci.get(yol, headers=baslik(bilet45)).status_code == 403
        k = _son(db, once)
        assert (k.islem, k.sonuc, k.neden, k.aktor_rol, k.hasta_id, k.sicil) == (islem, "ret", "rol_hekim_degil", "birey", HASTA, None), yol
    once = _maks(db)
    assert istemci.get(f"/api/aile-gecmisi/{HASTA}").status_code == 401
    assert _son(db, once).neden == "kimlik_yok"


def test_baska_birey_denemeleri_ret_olarak_kaydedilir(istemci, bilet82, db):
    uclar = {
        "gecmis": f"/api/gecmis/{HASTA}", "analiz": f"/api/analiz/{HASTA}", "fhir_hasta": f"/mock/enabiz/fhir/Patient/{HASTA}",
        "soyagaci": f"/mock/edevlet/soyagaci?patient={HASTA}", "onay_oku_aile": f"/api/onay/aile/{HASTA}",
        "onay_oku_tedavi": f"/api/onay/aile-tedavi/{HASTA}",
    }
    for islem, yol in uclar.items():
        once = _maks(db)
        assert istemci.get(yol, headers=baslik(bilet82)).status_code == 403, yol
        k = _son(db, once)
        assert (k.islem, k.sonuc, k.neden, k.aktor_rol, k.hasta_id, k.sicil) == (
            "reddedildi_" + islem, "ret", "baska_birey", "birey", HASTA, None), islem
        assert "SNT-0082" not in _metin(k), "başka bireyin kimliği kayda yazılmaz"


def test_baska_birey_onay_ve_denetim_denemeleri(istemci, bilet82, db, onay_koru):
    onceki = db.get(Kisi, HASTA).aile_katilimi
    db.rollback()
    once = _maks(db)
    r = istemci.put(f"/api/onay/aile/{HASTA}", json={"katiliyor": not onceki}, headers=baslik(bilet82))
    assert r.status_code == 403
    assert istemci.put(f"/api/onay/aile-tedavi/{HASTA}", json={"onay": True}, headers=baslik(bilet82)).status_code == 403
    assert istemci.get(f"/api/denetim/{HASTA}", headers=baslik(bilet82)).status_code == 403
    assert [s.islem for s in _yeniler(db, once)] == ["reddedildi_onay_yaz_aile", "reddedildi_onay_yaz_tedavi", "reddedildi_denetim_oku"]
    db.expire_all()
    assert db.get(Kisi, HASTA).aile_katilimi == onceki                      # ret: durum değişmedi


def test_olmayan_hasta_ret_kaydi_hasta_idsiz(istemci, bilet_hekim, db):
    for yol, islem in [("/api/gecmis/SNT-YOK", "reddedildi_gecmis"), ("/api/analiz/SNT-YOK", "reddedildi_analiz"),
                       ("/mock/enabiz/fhir/Patient/SNT-YOK", "reddedildi_fhir_hasta"),
                       ("/mock/enabiz/fhir/Condition?patient=SNT-YOK", "reddedildi_fhir_condition")]:
        once = _maks(db)
        r = istemci.get(yol, headers=baslik(bilet_hekim))
        assert r.status_code in (404, 200)
        k = _son(db, once)
        assert (k.islem, k.sonuc, k.neden, k.hasta_id, k.sicil) == (islem, "ret", "hasta_bulunamadi", None, "DR-1001"), yol


# ------------------------------------------------------------------ #
# Aşama 1: FHIR, aile geçmişi, soyağacı, onay okuma — izin kayıtları
# ------------------------------------------------------------------ #
def test_okuma_uclari_izin_ve_engel_kayitlari(istemci, bilet_hekim, bilet45, db):
    uclar = {
        "fhir_hasta": f"/mock/enabiz/fhir/Patient/{HASTA}", "fhir_condition": f"/mock/enabiz/fhir/Condition?patient={HASTA}",
        "fhir_ilac": f"/mock/enabiz/fhir/MedicationStatement?patient={HASTA}", "fhir_alerji": f"/mock/enabiz/fhir/AllergyIntolerance?patient={HASTA}",
        "fhir_gozlem": f"/mock/enabiz/fhir/Observation?patient={HASTA}&code=hba1c", "soyagaci": f"/mock/edevlet/soyagaci?patient={HASTA}",
        "aile_gecmisi": f"/api/aile-gecmisi/{HASTA}", "gecmis": f"/api/gecmis/{HASTA}", "karar_destek": f"/api/karar-destek/{HASTA}",
        "onay_oku_aile": f"/api/onay/aile/{HASTA}", "onay_oku_tedavi": f"/api/onay/aile-tedavi/{HASTA}", "analiz": f"/api/analiz/{HASTA}",
    }
    for islem, yol in uclar.items():
        once = _maks(db)
        assert istemci.get(yol, headers=baslik(bilet_hekim)).status_code == 200, yol
        s = _yeniler(db, once)
        assert len(s) == 1, f"{islem}: tam bir kayıt"
        assert (s[0].islem, s[0].sonuc, s[0].neden, s[0].aktor_rol) == (islem, "izin", None, "hekim")
    # hasta engelleyince aynı uçlar 'engellendi_' + ret/hasta_engelledi yazar
    assert istemci.put(f"/api/erisim/{HASTA}/engel/DR-1001", headers=baslik(bilet45)).status_code == 200
    try:
        for islem, yol in uclar.items():
            once = _maks(db)
            assert istemci.get(yol, headers=baslik(bilet_hekim)).status_code == 403, yol
            k = _son(db, once)
            assert (k.islem, k.sonuc, k.neden) == ("engellendi_" + islem, "ret", "hasta_engelledi"), islem
    finally:
        assert istemci.delete(f"/api/erisim/{HASTA}/engel/DR-1001", headers=baslik(bilet45)).status_code == 204


def test_birey_kendi_onayini_okuyunca_hekim_kaydi_yok(istemci, bilet45, db):
    once = _maks(db)
    assert istemci.get(f"/api/onay/aile/{HASTA}", headers=baslik(bilet45)).status_code == 200
    assert istemci.get(f"/api/onay/aile-tedavi/{HASTA}", headers=baslik(bilet45)).status_code == 200
    assert _yeniler(db, once) == []


# ------------------------------------------------------------------ #
# Aşama 1: hata sonucu ve denetim yazım hatası
# ------------------------------------------------------------------ #
def test_model_yoksa_sonuc_hata_isaretlenir(istemci, bilet_hekim, db, monkeypatch):
    def yok(*a, **k):
        raise tahmin.ModelBulunamadi("sahte")
    monkeypatch.setattr(tahmin, "analiz_et", yok)
    for yol, islem in [(f"/api/karar-destek/{HASTA}", "karar_destek"), (f"/api/analiz/{HASTA}", "analiz")]:
        once = _maks(db)
        assert istemci.get(yol, headers=baslik(bilet_hekim)).status_code == 503
        s = _yeniler(db, once)
        assert len(s) == 1 and (s[0].islem, s[0].sonuc, s[0].neden) == (islem, "hata", "model_yok")
    once = _maks(db)
    assert istemci.get(f"/api/analiz/{HASTA}?ek_ilac=yok_boyle_ilac", headers=baslik(bilet_hekim)).status_code == 422
    assert (_son(db, once).sonuc, _son(db, once).neden) == ("hata", "gecersiz_istek")


def test_ret_kaydi_yazilamazsa_yanit_yine_reddeder(istemci, bilet82, db, monkeypatch, caplog):
    def bozuk(*a, **k):
        raise RuntimeError("tablo yok TC=00000000045")
    monkeypatch.setattr(denetim, "_yaz", bozuk)
    caplog.set_level(logging.DEBUG)
    assert istemci.get(f"/api/gecmis/{HASTA}", headers=baslik(bilet82)).status_code == 403      # kayıt yazılamasa da ret
    assert istemci.get(f"/api/gecmis/{HASTA}").status_code == 401
    assert "00000000045" not in _gunluk(caplog) and "RuntimeError" in _gunluk(caplog)                    # yalnızca tür adı günlüğe yazılır


def test_izin_kaydi_yazilamazsa_erisim_verilmez(istemci, bilet_hekim, monkeypatch):
    def bozuk(*a, **k):
        raise RuntimeError("yazılamadı")
    monkeypatch.setattr(denetim, "_yaz", bozuk)
    with pytest.raises(RuntimeError):
        istemci.get(f"/mock/enabiz/fhir/Condition?patient={HASTA}", headers=baslik(bilet_hekim))


# ------------------------------------------------------------------ #
# Aşama 2: atomiklik
# ------------------------------------------------------------------ #
def _bozuk_gecmis(monkeypatch):
    """Geçmiş satırını oturuma ekler (commit etmeden) ve ardından hata verir."""
    asil = denetim.onay_degisti

    def bozuk(*a, **k):
        asil(*a, **{**k, "commit": False})
        raise RuntimeError("geçmiş yazılamadı")
    monkeypatch.setattr(denetim, "onay_degisti", bozuk)


def test_aile_onayi_ve_gecmis_tek_committe(istemci, bilet45, db, onay_koru):
    mevcut = db.get(Kisi, HASTA).aile_katilimi
    db.rollback()
    onay_koru(HASTA, mevcut)
    commitler = []
    dinle = lambda conn: commitler.append(1)   # noqa: E731
    once = _maks(db, OnayGecmisi)
    event.listen(engine, "commit", dinle)
    try:
        r = istemci.put(f"/api/onay/aile/{HASTA}", json={"katiliyor": not mevcut}, headers=baslik(bilet45))
    finally:
        event.remove(engine, "commit", dinle)
    assert r.status_code == 200 and r.json() == {"katiliyor": (not mevcut)}
    assert len(commitler) == 1, "onay + geçmiş TEK commit olmalı"
    db.expire_all()
    assert db.get(Kisi, HASTA).aile_katilimi == (not mevcut)
    yeni = _yeniler(db, once, OnayGecmisi)[-1]
    assert (yeni.onay_turu, yeni.onay, yeni.kaynak, yeni.aktor, yeni.kapsam, yeni.metin_surumu) == (
        "aile_analizi", not mevcut, "api", "kendisi", "aile_analizi", denetim.ONAY_METIN_SURUMU)
    assert yeni.zaman is not None


def test_aile_onayi_gecmis_hatasinda_geri_alinir(istemci, bilet45, db, monkeypatch, onay_koru):
    mevcut = db.get(Kisi, HASTA).aile_katilimi
    db.rollback()
    onay_koru(HASTA, mevcut)
    once = _maks(db, OnayGecmisi)
    _bozuk_gecmis(monkeypatch)
    with pytest.raises(RuntimeError):
        istemci.put(f"/api/onay/aile/{HASTA}", json={"katiliyor": not mevcut}, headers=baslik(bilet45))
    assert _yeniler(db, once, OnayGecmisi) == []
    db.expire_all()
    assert db.get(Kisi, HASTA).aile_katilimi == mevcut, "geçmiş yazılamadıysa onay da değişmemeli"


def test_tedavi_onayi_atomik(istemci, bilet45, db, monkeypatch, tedavi_onayi_koru):
    mevcut = db.get(AileTedaviOnayi, HASTA).onay
    db.rollback()
    tedavi_onayi_koru(HASTA, mevcut)
    once = _maks(db, OnayGecmisi)
    commitler = []
    dinle = lambda conn: commitler.append(1)   # noqa: E731
    event.listen(engine, "commit", dinle)
    try:
        assert istemci.put(f"/api/onay/aile-tedavi/{HASTA}", json={"onay": not mevcut}, headers=baslik(bilet45)).status_code == 200
    finally:
        event.remove(engine, "commit", dinle)
    assert len(commitler) == 1
    y = _yeniler(db, once, OnayGecmisi)[-1]
    assert (y.onay_turu, y.onay, y.kapsam, y.aktor, y.kaynak) == ("aile_tedavi", not mevcut, "aile_tedavi_gosterimi", "kendisi", "api")
    # hata: değişmez
    once = _maks(db, OnayGecmisi)
    _bozuk_gecmis(monkeypatch)
    with pytest.raises(RuntimeError):
        istemci.put(f"/api/onay/aile-tedavi/{HASTA}", json={"onay": mevcut}, headers=baslik(bilet45))
    db.expire_all()
    assert db.get(AileTedaviOnayi, HASTA).onay == (not mevcut) and _yeniler(db, once, OnayGecmisi) == []


def test_onay_kontrolleri_ve_g_sifir_degismedi(istemci, bilet_hekim, bilet45, onay_koru):
    """Onay veritabanından okunur; kişi onayı kapatınca ailesel katkı (G) tüm hastalıklarda sıfırdır."""
    onay_koru(HASTA, True)
    assert istemci.put(f"/api/onay/aile/{HASTA}", json={"katiliyor": False}, headers=baslik(bilet45)).status_code == 200
    j = istemci.get(f"/api/analiz/{HASTA}", headers=baslik(bilet_hekim)).json()
    assert j["hastalik_riskleri"] and all(h["alt_skorlar"]["G"]["deger"] == 0.0 for h in j["hastalik_riskleri"])


# ------------------------------------------------------------------ #
# Aşama 2: engel geçmişi
# ------------------------------------------------------------------ #
def test_engel_koyma_ve_kaldirma_gecmise_yazilir(istemci, bilet_hekim, bilet45, db):
    assert istemci.get(f"/mock/enabiz/fhir/Patient/{HASTA}", headers=baslik(bilet_hekim)).status_code == 200   # bakmış hekim
    once = _maks(db, OnayGecmisi)
    try:
        assert istemci.put(f"/api/erisim/{HASTA}/engel/DR-1001", headers=baslik(bilet45)).status_code == 200
        assert istemci.put(f"/api/erisim/{HASTA}/engel/DR-1001", headers=baslik(bilet45)).status_code == 200   # idempotent
    finally:
        assert istemci.delete(f"/api/erisim/{HASTA}/engel/DR-1001", headers=baslik(bilet45)).status_code == 204
    assert istemci.delete(f"/api/erisim/{HASTA}/engel/DR-1001", headers=baslik(bilet45)).status_code == 204    # yok → değişiklik yok
    satirlar = _yeniler(db, once, OnayGecmisi)
    assert [(s.onay_turu, s.onay, s.kapsam, s.aktor, s.kaynak) for s in satirlar] == [
        ("erisim_engeli", True, "erisim_engeli", "kendisi", "api"), ("erisim_engeli", False, "erisim_engeli", "kendisi", "api")]
    assert satirlar[0].hedef == satirlar[1].hedef == denetim.sicil_oneki("DR-1001") and len(satirlar[0].hedef) == 12
    assert "DR-1001" not in " ".join(_metin(s) for s in satirlar), "ham sicil geçmişe yazılmaz"
    d = istemci.get(f"/api/denetim/{HASTA}", headers=baslik(bilet45)).json()
    assert [e["eylem"] for e in d["engel_gecmisi"][:2]] == ["engel_kaldirildi", "engel_konuldu"]
    assert "DR-1001" not in str(d["engel_gecmisi"])
    assert all(o["onay_turu"] != "erisim_engeli" for o in d["onay_degisiklikleri"])      # eski liste anlamını korur


def test_engel_atomik_ve_reddedilen_engel_islemleri(istemci, bilet_hekim, bilet45, bilet82, db, monkeypatch):
    assert istemci.get(f"/mock/enabiz/fhir/Patient/{HASTA}", headers=baslik(bilet_hekim)).status_code == 200
    once, once_o = _maks(db), _maks(db, OnayGecmisi)
    _bozuk_gecmis(monkeypatch)
    with pytest.raises(RuntimeError):
        istemci.put(f"/api/erisim/{HASTA}/engel/DR-1001", headers=baslik(bilet45))
    db.expire_all()
    assert db.get(ErisimEngeli, (HASTA, "DR-1001")) is None and _yeniler(db, once_o, OnayGecmisi) == []
    monkeypatch.undo()
    # reddedilen: hekim hiç bakmamış (404) ve başka birey (403)
    assert istemci.put(f"/api/erisim/{HASTA}/engel/DR-9999", headers=baslik(bilet45)).status_code == 404
    assert istemci.put(f"/api/erisim/{HASTA}/engel/DR-1001", headers=baslik(bilet82)).status_code == 403
    assert istemci.delete(f"/api/erisim/{HASTA}/engel/DR-1001", headers=baslik(bilet82)).status_code == 403
    assert istemci.put(f"/api/erisim/{HASTA}/engel/DR-1001").status_code == 401
    a, b, c, d = _yeniler(db, once)
    assert (a.islem, a.sonuc, a.neden, a.aktor_rol) == ("reddedildi_engel_koy", "ret", "hekim_bakmamis", "birey")
    assert (b.islem, b.neden) == ("reddedildi_engel_koy", "baska_birey")
    assert (c.islem, c.neden) == ("reddedildi_engel_kaldir", "baska_birey")
    assert (d.neden, d.aktor_rol) == ("kimlik_yok", "kimliksiz")
    assert "DR-9999" not in _metin(a)
    assert _yeniler(db, once_o, OnayGecmisi) == []


# ------------------------------------------------------------------ #
# Aşama 3: ilk durum ve eski kayıtlar
# ------------------------------------------------------------------ #
def _gecmissiz_kisi(db):
    return db.scalar(select(Kisi).where(~select(OnayGecmisi.id).where(OnayGecmisi.kisi_id == Kisi.id).exists(),
                                        Kisi.vefat.is_(False), Kisi.demo.is_(False)).order_by(Kisi.id).limit(1))


def test_gecmisi_olmayan_kisi_icin_sanal_ilk_durum_veritabanina_yazilmaz(istemci, db):
    kisi = _gecmissiz_kisi(db)
    assert kisi is not None
    kid, tc, aile = kisi.id, kisi.tc, kisi.aile_katilimi
    db.rollback()
    bilet = giris(istemci, tc)
    once = _maks(db, OnayGecmisi)
    d = istemci.get(f"/api/denetim/{kid}", headers=baslik(bilet)).json()
    sanal = {o["onay_turu"]: o for o in d["onay_degisiklikleri"] if o["sanal_ilk_durum"]}
    assert set(sanal) == {"aile_analizi", "aile_tedavi"}
    for o in sanal.values():
        assert o["zaman"] is None, "tarih uydurulmaz"
        assert (o["kaynak"], o["metin_surumu"], o["aktor"]) == ("legacy-sentetik", "legacy-unknown", "legacy-unknown")
    assert sanal["aile_analizi"]["onay"] is aile
    assert _yeniler(db, once, OnayGecmisi) == [] and db.scalar(
        select(func.count()).select_from(OnayGecmisi).where(OnayGecmisi.kisi_id == kid)) == 0     # GET veritabanına yazmaz


def test_ilk_degisiklikte_ilk_durum_satiri_bir_kez_yazilir(istemci, db, onay_koru, tedavi_onayi_koru):
    kisi = _gecmissiz_kisi(db)
    kid, tc, aile = kisi.id, kisi.tc, kisi.aile_katilimi
    tedavi = db.get(AileTedaviOnayi, kid).onay
    db.rollback()
    onay_koru(kid, aile)
    tedavi_onayi_koru(kid, tedavi)
    bilet = giris(istemci, tc)
    once = _maks(db, OnayGecmisi)
    assert istemci.put(f"/api/onay/aile/{kid}", json={"katiliyor": not aile}, headers=baslik(bilet)).status_code == 200
    assert istemci.put(f"/api/onay/aile/{kid}", json={"katiliyor": aile}, headers=baslik(bilet)).status_code == 200
    s = _yeniler(db, once, OnayGecmisi)
    assert len(s) == 3, "1 ilk durum + 2 gerçek değişiklik (ilk durum yalnızca bir kez)"
    ilk, a, b = s
    assert (ilk.onay, ilk.zaman, ilk.kaynak, ilk.metin_surumu, ilk.aktor, ilk.kapsam) == (
        aile, None, "legacy-sentetik", "legacy-unknown", "legacy-unknown", "aile_analizi")
    assert (a.onay, a.aktor, a.kaynak, a.metin_surumu) == (not aile, "kendisi", "api", denetim.ONAY_METIN_SURUMU)
    assert (b.onay, ilk.id < a.id < b.id) == (aile, True)
    d = istemci.get(f"/api/denetim/{kid}", headers=baslik(bilet)).json()
    analiz = [o for o in d["onay_degisiklikleri"] if o["onay_turu"] == "aile_analizi"]
    assert [o["onay"] for o in analiz] == [aile, not aile, aile] and analiz[-1]["zaman"] is None     # boş zaman en sonda
    assert not [o for o in analiz if o["sanal_ilk_durum"]]
    assert [o["onay_turu"] for o in d["onay_degisiklikleri"] if o["sanal_ilk_durum"]] == ["aile_tedavi"]   # tedavi için hâlâ sanal
    # tedavi onayı: ilk durum = mevcut kayıt (yoksa onay yok)
    assert istemci.put(f"/api/onay/aile-tedavi/{kid}", json={"onay": not tedavi}, headers=baslik(bilet)).status_code == 200
    t = [o for o in _yeniler(db, once, OnayGecmisi) if o.onay_turu == "aile_tedavi"]
    assert [(o.onay, o.kaynak) for o in t] == [(tedavi, "legacy-sentetik"), (not tedavi, "api")]


def test_eski_satirlar_korunur_ve_legacy_unknown_gorunur(istemci, db):
    kisi = _gecmissiz_kisi(db)
    kid, tc = kisi.id, kisi.tc
    db.rollback()
    eski_zaman = datetime(2024, 3, 5, 10, 30)
    # Paket 5 öncesi biçimde satırlar: yeni sütunlar NULL
    db.add(OnayGecmisi(kisi_id=kid, onay_turu="aile_analizi", onay=True, zaman=eski_zaman))
    db.add(HekimIslemKaydi(hasta_id=kid, sicil="DR-1001", doktor="Dr. Eski", islem="engellendi_fhir_hasta", zaman=eski_zaman))
    db.add(HekimIslemKaydi(hasta_id=kid, sicil="DR-1001", doktor="Dr. Eski", islem="fhir_condition", zaman=eski_zaman))
    db.commit()
    bilet = giris(istemci, tc)
    d = istemci.get(f"/api/denetim/{kid}", headers=baslik(bilet)).json()
    o = [x for x in d["onay_degisiklikleri"] if x["onay_turu"] == "aile_analizi"]
    assert len(o) == 1 and o[0]["zaman"].startswith("2024-03-05T10:30") and not o[0]["sanal_ilk_durum"]
    assert (o[0]["metin_surumu"], o[0]["aktor"], o[0]["kaynak"], o[0]["kapsam"]) == ("legacy-unknown", "legacy-unknown", "legacy-unknown", "aile_analizi")
    h = {x["islem"]: x for x in d["hekim_islemleri"]}
    assert (h["engellendi_fhir_hasta"]["sonuc"], h["engellendi_fhir_hasta"]["neden"]) == ("ret", "hasta_engelledi")
    assert (h["fhir_condition"]["sonuc"], h["fhir_condition"]["neden"]) == ("izin", None)
    # DB'de eski satırlar toplu güncellenmedi: sütunlar hâlâ NULL
    db.expire_all()
    assert db.scalar(select(func.count()).select_from(HekimIslemKaydi).where(
        HekimIslemKaydi.hasta_id == kid, HekimIslemKaydi.sonuc.is_(None))) == 2


# ------------------------------------------------------------------ #
# Geriye uyumluluk ve gizlilik
# ------------------------------------------------------------------ #
def test_eski_yanit_bicimleri_korunur(istemci, bilet_hekim, bilet45):
    istemci.get(f"/mock/enabiz/fhir/Patient/{HASTA}", headers=baslik(bilet_hekim))
    d = istemci.get(f"/api/denetim/{HASTA}", headers=baslik(bilet45)).json()
    assert {"hekim_islemleri", "onay_degisiklikleri"} <= set(d)
    assert {"sicil", "doktor", "islem", "zaman"} <= set(d["hekim_islemleri"][0])
    assert {"onay_turu", "onay", "zaman"} <= set(d["onay_degisiklikleri"][0])
    assert all(i["sicil"] and i["doktor"] for i in d["hekim_islemleri"]), "hekim olmayan/sicilsiz satırlar listeye girmez"
    e = istemci.get(f"/api/erisim/{HASTA}", headers=baslik(bilet45)).json()
    assert set(e) == {"kayitlar", "engeller"} and set(e["kayitlar"][0]) == {"sicil", "doktor", "zaman"}
    assert istemci.get(f"/api/onay/aile/{HASTA}", headers=baslik(bilet45)).json().keys() == {"katiliyor"}
    assert istemci.get(f"/api/onay/aile-tedavi/{HASTA}", headers=baslik(bilet45)).json().keys() == {"onay"}


def test_yetkisiz_deneme_sayisi_kimlik_icermez(istemci, bilet45, bilet82):
    istemci.get(f"/api/gecmis/{HASTA}", headers=baslik(bilet82))
    d = istemci.get(f"/api/denetim/{HASTA}", headers=baslik(bilet45)).json()
    assert isinstance(d["yetkisiz_deneme_sayisi"], int) and d["yetkisiz_deneme_sayisi"] >= 1
    assert "SNT-0082" not in str(d)


def test_hassas_bilgi_kayda_ve_gunluge_sizmaz(istemci, bilet_hekim, bilet45, bilet82, db, caplog):
    caplog.set_level(logging.DEBUG)
    once = _maks(db)
    istemci.post("/api/hekim/hasta-ara", json={"tc": "11111111111"}, headers=baslik(bilet_hekim))
    istemci.get(f"/mock/enabiz/fhir/Observation?patient={HASTA}&code=hba1c", headers=baslik(bilet_hekim))
    istemci.get(f"/api/gecmis/{HASTA}", headers=baslik(bilet82))
    istemci.get(f"/api/aile-gecmisi/{HASTA}", headers=baslik(bilet45))
    istemci.post("/api/hekim/giris", json={"sicil": "DR-1001", "parola": "yanlis-parola-123"})
    tum = " ".join(_metin(s) for s in _yeniler(db, once)) + _gunluk(caplog)
    # LOINC kodu tam yazılır: yalnızca "4548" zaman damgasının mikrosaniyesinde (ör. .454881) rastlantıyla geçebiliyor
    for gizli in ("11111111111", "hba1c", "4548-4", SIFRE, "yanlis-parola-123", bilet_hekim, bilet45, bilet82, "SNT-0082"):
        assert gizli not in tum, gizli
    for s in _yeniler(db, once):
        assert s.zaman and not hasattr(s, "ip") and not hasattr(s, "oturum")


# ------------------------------------------------------------------ #
# Şema geçişi: eski şemadan güvenli yükseltme (ayrı geçici şemada; test veritabanındaki tablolara dokunulmaz)
# ------------------------------------------------------------------ #
def test_eski_semadan_yukseltme_veriyi_korur_ve_tekrar_calistirilabilir():
    gecici = "p5_gecici_sema"
    kok = engine.execution_options(isolation_level="AUTOCOMMIT")
    with kok.connect() as c:
        c.execute(text(f"DROP SCHEMA IF EXISTS {gecici} CASCADE"))
        c.execute(text(f"CREATE SCHEMA {gecici}"))
    e2 = create_engine(engine.url, connect_args={"options": f"-csearch_path={gecici}"})
    try:
        with e2.begin() as c:
            for t in ("kisi", "tani", "alerji"):                                   # yalnızca yabancı anahtar hedefleri (boş)
                c.execute(text(f"CREATE TABLE {gecici}.{t} (LIKE public.{t} INCLUDING DEFAULTS INCLUDING CONSTRAINTS INCLUDING INDEXES)"))
            c.execute(text("INSERT INTO kisi (id, tc, ad, soyad, cinsiyet, dogum_tarihi, aile_no, aile_katilimi, demo, vefat) "
                           "VALUES ('SNT-T1','00000000999','A','B','male','1990-01-01',1,false,false,false)"))
            c.execute(text("CREATE TABLE hekim_islem_kaydi (id serial PRIMARY KEY, hasta_id varchar(12) NOT NULL REFERENCES kisi(id), "
                           "sicil varchar(20) NOT NULL, doktor varchar(120) NOT NULL, islem varchar(40) NOT NULL, zaman timestamp NOT NULL)"))
            c.execute(text("CREATE TABLE onay_gecmisi (id serial PRIMARY KEY, kisi_id varchar(12) NOT NULL REFERENCES kisi(id), "
                           "onay_turu varchar(20) NOT NULL, onay boolean NOT NULL, zaman timestamp NOT NULL)"))
            c.execute(text("INSERT INTO hekim_islem_kaydi (hasta_id, sicil, doktor, islem, zaman) VALUES ('SNT-T1','DR-1','D','gecmis','2024-01-01')"))
            c.execute(text("INSERT INTO onay_gecmisi (kisi_id, onay_turu, onay, zaman) VALUES ('SNT-T1','aile_analizi',true,'2024-01-02')"))
        gm.tablolari_olustur(e2)
        gm.tablolari_olustur(e2)                                                    # ikinci çalıştırma zararsız
        with e2.connect() as c:
            kolon = {(t, n): nul for t, n, nul in c.execute(text(
                "SELECT table_name, column_name, is_nullable FROM information_schema.columns WHERE table_schema = :s "
                "AND table_name IN ('hekim_islem_kaydi','onay_gecmisi')"), {"s": gecici})}
            for t, ek in gm.EK_SUTUNLAR.items():
                for s, _ in ek:
                    assert kolon[(t, s)] == "YES", (t, s)
            for t, bos in gm.BOS_OLABILIR.items():
                for s in bos:
                    assert kolon[(t, s)] == "YES", (t, s)
            h = c.execute(text("SELECT hasta_id, sicil, doktor, islem, zaman, sonuc, neden, aktor_rol FROM hekim_islem_kaydi")).all()
            o = c.execute(text("SELECT kisi_id, onay_turu, onay, zaman, metin_surumu, aktor, kaynak, kapsam, hedef FROM onay_gecmisi")).all()
        assert [tuple(x) for x in h] == [("SNT-T1", "DR-1", "D", "gecmis", datetime(2024, 1, 1), None, None, None)]
        assert [tuple(x) for x in o] == [("SNT-T1", "aile_analizi", True, datetime(2024, 1, 2), None, None, None, None, None)]
    finally:
        e2.dispose()
        with kok.connect() as c:
            c.execute(text(f"DROP SCHEMA IF EXISTS {gecici} CASCADE"))
