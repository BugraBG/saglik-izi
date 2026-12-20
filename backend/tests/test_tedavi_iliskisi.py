"""Paket 5 / P5-01: hekim–hasta tedavi ilişkisi (sentetik), ilişki kuralı, hasta aramasının POST'a taşınması.

Yalnızca `_test_dev` veritabanında çalışır (conftest). Testin eklediği geçici ilişkiler (`kaynak='test-gecici'`), engeller ve
ödünç alınan hekim biletleri testten sonra temizlenir; tohumlanmış 'sentetik-demo' satırları testten önce/sonra aynıdır.
DR-1002…DR-1005 için GİRİŞ HESABI yoktur: testler bu sicillere yalnızca bellek içi bilet üretir (hesap/parola oluşturulmaz).
"""
import itertools
import json
import logging
import shutil
import subprocess
import time
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import denetim, iliski, kimlik
from app import gecmis_modeller as gm
from app.gecmis_modeller import HekimIslemKaydi, TedaviIliskisi
from app.kimlik import HASTA_ARA_BULUNAMADI, ILISKI_MESAJI, Kimlik
from app.modeller import ErisimEngeli, Kisi
from app.veritabani import SessionLocal, engine
from tests._iliski import TEST_KAYNAK, gecici_iliski, iliski_ekle, temizle
from tests.conftest import baslik, giris
from veri import iliski_uret

KOK = Path(__file__).resolve().parents[2]
HASTA = "SNT-0045"
HASTA_TC = "00000000045"
YOK_TC = "99999999999"


# ------------------------------------------------------------------ #
# Yardımcılar
# ------------------------------------------------------------------ #
def _bilet(sicil: str) -> str:
    """Bellek içi hekim bileti (HESAP YOK, parola YOK): yalnızca ilişki kuralını farklı sicillerle denemek içindir."""
    return kimlik._belirtec_ver(Kimlik("hekim", None, "Test Hekimi", time.time() + 3600, sicil))


def _sorgu(sql: str, **p):
    with SessionLocal() as s:
        return s.execute(text(sql), p).all()


def _maks():
    return _sorgu("SELECT COALESCE(MAX(id), 0) FROM hekim_islem_kaydi")[0][0]


def _yeniler(once):
    with SessionLocal() as s:
        return list(s.scalars(select(HekimIslemKaydi).where(HekimIslemKaydi.id > once).order_by(HekimIslemKaydi.id)))


def _metin(satir) -> str:
    return "|".join(str(getattr(satir, c.name)) for c in satir.__table__.columns)


@pytest.fixture(autouse=True)
def _temiz():
    temizle()
    denetim._son_kimliksiz.clear()
    yield
    temizle()


@pytest.fixture(scope="module")
def yabanci():
    """DR-1001'in tohum ilişkisi OLMAYAN, vefat etmemiş bir kohort hastası (kimlik, T.C.)."""
    satir = _sorgu("SELECT id, tc FROM kisi k WHERE NOT demo AND NOT vefat AND NOT EXISTS "
                   "(SELECT 1 FROM tedavi_iliskisi t WHERE t.hasta_id = k.id AND t.hekim_sicil = 'DR-1001') ORDER BY id LIMIT 1")[0]
    return satir[0], satir[1]


def _uclar(h):
    return {
        "fhir_hasta": f"/mock/enabiz/fhir/Patient/{h}",
        "fhir_condition": f"/mock/enabiz/fhir/Condition?patient={h}",
        "fhir_ilac": f"/mock/enabiz/fhir/MedicationStatement?patient={h}",
        "fhir_alerji": f"/mock/enabiz/fhir/AllergyIntolerance?patient={h}",
        "fhir_gozlem": f"/mock/enabiz/fhir/Observation?patient={h}",
        "fhir_risk": f"/mock/enabiz/fhir/RiskAssessment?patient={h}",
        "soyagaci": f"/mock/edevlet/soyagaci?patient={h}",
        "gecmis": f"/api/gecmis/{h}",
        "aile_gecmisi": f"/api/aile-gecmisi/{h}",
        "karar_destek": f"/api/karar-destek/{h}",
        "analiz": f"/api/analiz/{h}",
        "onay_oku_aile": f"/api/onay/aile/{h}",
        "onay_oku_tedavi": f"/api/onay/aile-tedavi/{h}",
    }


def _kod(istemci, bilet, hasta, yol="onay_oku_aile"):
    return istemci.get(_uclar(hasta)[yol], headers=baslik(bilet)).status_code


# ------------------------------------------------------------------ #
# (1)(2) İlişkili / ilişkisiz hekim
# ------------------------------------------------------------------ #
def test_iliskili_hekim_tum_hekim_uclarina_erisir(istemci, bilet_hekim):
    for ad, yol in _uclar(HASTA).items():
        assert istemci.get(yol, headers=baslik(bilet_hekim)).status_code == 200, ad


def test_iliskisiz_hekim_her_uctan_403_alir_ve_ret_iliski_yok_kaydedilir(istemci, bilet_hekim, yabanci):
    h, _ = yabanci
    once = _maks()
    uclar = _uclar(h)
    for ad, yol in uclar.items():
        r = istemci.get(yol, headers=baslik(bilet_hekim))
        assert r.status_code == 403, ad
        assert r.json()["detail"] == ILISKI_MESAJI
        assert h not in r.text.replace(yol, "")                      # yanıtta hasta verisi/kimliği yok
    satirlar = _yeniler(once)
    assert len(satirlar) == len(uclar)
    for s, ad in zip(satirlar, uclar):
        assert (s.sonuc, s.neden, s.aktor_rol, s.sicil, s.hasta_id) == ("ret", "iliski_yok", "hekim", "DR-1001", h)
        assert s.islem == "reddedildi_" + ad
    with SessionLocal() as s:    # başarılı erişim ya da 'kim baktı' kaydı oluşmadı
        assert s.scalar(select(func.count()).select_from(HekimIslemKaydi).where(
            HekimIslemKaydi.id > once, HekimIslemKaydi.sonuc == "izin")) == 0


def test_baska_sicil_baskasinin_hastasina_erisemez(istemci, yabanci):
    """Demo hastalar yalnızca DR-1001'e bağlıdır: DR-1003 bileti 403 alır."""
    assert _kod(istemci, _bilet("DR-1003"), HASTA) == 403
    assert _kod(istemci, _bilet("DR-1001"), HASTA) == 200


def test_var_olmayan_hasta_davranisi_degismedi(istemci, bilet_hekim):
    """Yok kimlik için ilişki sorgulanacak hasta yoktur: mevcut 404 korunur (veri dönmez)."""
    assert istemci.get("/mock/enabiz/fhir/Patient/YOK", headers=baslik(bilet_hekim)).status_code == 404
    assert istemci.get("/api/analiz/YOK", headers=baslik(bilet_hekim)).status_code == 404


# ------------------------------------------------------------------ #
# (3)(4)(5)(6) Bitmiş / pasif / sonlanmış / gelecekteki ilişki
# ------------------------------------------------------------------ #
@pytest.mark.parametrize("ad,kw", [
    ("suresi_bitmis", dict(bitis=date.today() - timedelta(days=1))),
    ("pasif", dict(durum="pasif")),
    ("sonlanmis", dict(durum="sonlandi", bitis=date.today() - timedelta(days=30))),
    ("gelecekte_baslayacak", dict(baslangic=date.today() + timedelta(days=1))),
])
def test_aktif_olmayan_iliski_erisim_vermez(istemci, bilet_hekim, yabanci, ad, kw):
    h, _ = yabanci
    with gecici_iliski(h, **kw):
        assert _kod(istemci, bilet_hekim, h) == 403, ad
        r = istemci.get(_uclar(h)["gecmis"], headers=baslik(bilet_hekim))
        assert r.status_code == 403
    assert _kod(istemci, bilet_hekim, h) == 403          # satır silindi: yine yok


def test_aktif_iliski_erisim_verir_silinince_biter(istemci, bilet_hekim, yabanci):
    h, _ = yabanci
    with gecici_iliski(h):
        assert _kod(istemci, bilet_hekim, h) == 200
    assert _kod(istemci, bilet_hekim, h) == 403


# ------------------------------------------------------------------ #
# (7) Bitiş günü sınırı (bugun() enjekte edilir)
# ------------------------------------------------------------------ #
def test_sinir_gunleri_bugun_enjekte(istemci, bilet_hekim, yabanci, monkeypatch):
    h, _ = yabanci
    D = date(2031, 6, 15)
    monkeypatch.setattr(iliski, "bugun", lambda: D)
    beklenen = [  # (baslangic, bitis, erisir mi)
        (D - timedelta(days=10), D, True),                          # bitis == bugün → DAHİL
        (D - timedelta(days=10), D - timedelta(days=1), False),     # bitis == bugün-1 → erişmez
        (D - timedelta(days=10), D + timedelta(days=1), True),
        (D, None, True),                                            # baslangic == bugün → erişir
        (D + timedelta(days=1), None, False),                       # baslangic == yarın → erişmez
        (D, D, True),                                               # tek günlük ilişki
    ]
    for bas, bit, ok in beklenen:
        with gecici_iliski(h, baslangic=bas, bitis=bit):
            assert _kod(istemci, bilet_hekim, h) == (200 if ok else 403), (bas, bit)


def test_python_ve_sql_aktiflik_tanimi_tutarli(db):
    """iliski_aktif (Python) ile aktif_iliski_var_mi (SQL) 4×7×5 kombinasyonun tamamında aynı sonucu verir."""
    D = date(2031, 6, 15)
    h = HASTA
    sayac = 0
    try:
        for durum, bas_g, bit_g in itertools.product(("aktif", "pasif", "sonlandi"), (-5, -1, 0, 1, 5), (None, -3, -1, 0, 1, 5, 400)):
            bas = D + timedelta(days=bas_g)
            bit = None if bit_g is None else D + timedelta(days=bit_g)
            if bit is not None and bit < bas:
                continue                                         # CHECK(bitis >= baslangic): bu kombinasyon yazılamaz
            temizle()
            iliski_ekle(h, "DR-7777", baslangic=bas, bitis=bit, durum=durum)
            satir = TedaviIliskisi(durum=durum, baslangic=bas, bitis=bit)
            with SessionLocal() as s:
                assert iliski.aktif_iliski_var_mi(s, "DR-7777", h, D) == iliski.iliski_aktif(satir, D), (durum, bas_g, bit_g)
            sayac += 1
    finally:
        temizle()
    assert sayac > 60


def test_iliski_aktif_saf_fonksiyon_ve_bugun_tek_nokta():
    S = lambda **k: TedaviIliskisi(**{"durum": "aktif", "baslangic": date(2026, 1, 1), "bitis": None, **k})
    assert iliski.iliski_aktif(S(), date(2026, 1, 1)) and not iliski.iliski_aktif(S(), date(2025, 12, 31))
    assert iliski.iliski_aktif(S(bitis=date(2026, 3, 1)), date(2026, 3, 1)) and not iliski.iliski_aktif(S(bitis=date(2026, 3, 1)), date(2026, 3, 2))
    assert not iliski.iliski_aktif(S(durum="pasif"), date(2026, 2, 1)) and not iliski.iliski_aktif(S(durum="sonlandi"), date(2026, 2, 1))
    assert type(iliski.bugun()) is date                           # saat/saat dilimi bileşeni yok (datetime değil)
    assert iliski.aktif_iliski_var_mi(SessionLocal(), None, HASTA) is False


# ------------------------------------------------------------------ #
# (8) Hasta engeli ilişkiye üstündür
# ------------------------------------------------------------------ #
def test_hasta_engeli_aktif_iliskiye_ragmen_engeller(istemci, bilet_hekim, db):
    once = _maks()
    with SessionLocal() as s:
        s.add(ErisimEngeli(hasta_id=HASTA, sicil="DR-1001", doktor="Dr. Ayşe Kaya", zaman=datetime.now()))
        s.commit()
    try:
        r = istemci.get(_uclar(HASTA)["gecmis"], headers=baslik(bilet_hekim))
        assert r.status_code == 403 and r.json()["detail"] == kimlik.ENGELLI_MESAJI
        r = istemci.post("/api/hekim/hasta-ara", json={"tc": HASTA_TC}, headers=baslik(bilet_hekim))
        assert r.status_code == 403 and r.json()["detail"] == kimlik.ENGELLI_MESAJI
    finally:
        with SessionLocal() as s:
            s.delete(s.get(ErisimEngeli, (HASTA, "DR-1001")))
            s.commit()
    s1, s2 = _yeniler(once)
    assert (s1.islem, s1.sonuc, s1.neden) == ("engellendi_gecmis", "ret", "hasta_engelledi")
    assert (s2.islem, s2.sonuc, s2.neden) == ("engellendi_hasta_ara", "ret", "hasta_engelledi")
    assert _kod(istemci, bilet_hekim, HASTA) == 200               # engel kalkınca ilişki sayesinde erişim döner


# ------------------------------------------------------------------ #
# (9) Bireyin kendi verisi
# ------------------------------------------------------------------ #
def test_birey_kendi_verisine_iliskiden_bagimsiz_erisir(istemci, bilet45, bilet82):
    for ad, yol in _uclar(HASTA).items():
        if ad in ("aile_gecmisi", "karar_destek"):
            continue                                              # yalnızca hekim uçları
        assert istemci.get(yol, headers=baslik(bilet45)).status_code == 200, ad
    assert istemci.get(_uclar(HASTA)["gecmis"], headers=baslik(bilet82)).status_code == 403    # başkasınınki yok


def test_hekim_iliskisi_olmayan_kisi_kendi_verisini_gorur(istemci):
    """Kendi verisine erişim tedavi ilişkisine bağlı değildir: DR-1001 ilişkisi olmayan bir kişi kendi kaydını görür."""
    with SessionLocal() as s:
        kisi = s.scalar(select(Kisi).where(Kisi.demo.is_(False), Kisi.vefat.is_(False), ~select(TedaviIliskisi.id).where(
            TedaviIliskisi.hasta_id == Kisi.id, TedaviIliskisi.hekim_sicil == "DR-1001").exists()).order_by(Kisi.id).limit(1))
        kid, tc = kisi.id, kisi.tc
    bilet = giris(istemci, tc)
    assert istemci.get(_uclar(kid)["gecmis"], headers=baslik(bilet)).status_code == 200
    assert istemci.get(_uclar(kid)["fhir_hasta"], headers=baslik(bilet)).status_code == 200


# ------------------------------------------------------------------ #
# (10)(11) Çoklu hasta / çoklu hekim
# ------------------------------------------------------------------ #
def test_bir_hekim_birden_cok_hastaya_erisir(istemci, bilet_hekim):
    kohort = _sorgu("SELECT hasta_id FROM tedavi_iliskisi WHERE hekim_sicil='DR-1001' AND hasta_id LIKE 'SNT-1%' ORDER BY hasta_id LIMIT 3")
    hastalar = ["SNT-0045", "SNT-0082", "SNT-0101"] + [k[0] for k in kohort]
    assert len(hastalar) == 6
    for h in hastalar:
        assert _kod(istemci, bilet_hekim, h) == 200, h


def test_bir_hastanin_iki_hekimi_biri_biterse_digeri_erisir(istemci):
    h = HASTA
    b4, b5 = _bilet("DR-1004"), _bilet("DR-1005")
    assert _kod(istemci, b4, h) == 403 and _kod(istemci, b5, h) == 403
    iliski_ekle(h, "DR-1004")
    iliski_ekle(h, "DR-1005")
    assert _kod(istemci, b4, h) == 200 and _kod(istemci, b5, h) == 200
    with SessionLocal() as s:     # DR-1004'ün ilişkisi dün bitti
        s.execute(text("UPDATE tedavi_iliskisi SET bitis = :d WHERE hekim_sicil='DR-1004' AND kaynak=:k"),
                  {"d": date.today() - timedelta(days=1), "k": TEST_KAYNAK})
        s.commit()
    assert _kod(istemci, b4, h) == 403 and _kod(istemci, b5, h) == 200


def test_tohumda_iki_hekimli_hastalar_gercekten_var():
    iki = _sorgu("SELECT hasta_id FROM tedavi_iliskisi GROUP BY hasta_id HAVING count(DISTINCT hekim_sicil) = 2 LIMIT 1")
    assert iki


# ------------------------------------------------------------------ #
# (12) Tohumlama: deterministik ve idempotent
# ------------------------------------------------------------------ #
def _tohum_kumesi():
    return _sorgu("SELECT hekim_sicil, hasta_id, baslangic, bitis, durum, kaynak FROM tedavi_iliskisi "
                  "WHERE kaynak = 'sentetik-demo' ORDER BY hekim_sicil, hasta_id")


def test_kural_saf_ve_deterministik():
    kimlikler = [("SNT-0045", True), ("SNT-0101", True), ("SNT-10000", False), ("SNT-10001", False), ("SNT-10003", False), ("SNT-10024", False)]
    ilk = [iliski_uret.hekimler(k, d) for k, d in kimlikler]
    assert ilk == [iliski_uret.hekimler(k, d) for k, d in kimlikler]       # her çağrıda aynı
    assert ilk[0] == ilk[1] == ["DR-1001"]
    assert ilk[2] == ["DR-1001"]                                              # 10000 % 5 = 0 (10000 % 7 ≠ 0)
    assert ilk[3] == ["DR-1002"]
    assert iliski_uret.hekimler("SNT-10002", False) == ["DR-1003"]            # 10002 % 5 = 2, % 7 ≠ 0
    assert ilk[4] == ["DR-1004", "DR-1005"]                                   # 10003 % 5 = 3, % 7 = 0 → ikinci hekim
    assert ilk[5] == ["DR-1005", "DR-1001"]                                   # 10024 % 5 = 4, % 7 = 0 → sarmal ikinci hekim
    assert iliski_uret.hekimler("SNT-10003", True) == ["DR-1001"]             # demo bayrağı kohort kuralından önce gelir


def test_tohumlama_idempotent_ve_mevcut_satirlara_dokunmaz():
    once = _tohum_kumesi()
    with SessionLocal() as s:
        assert iliski_uret.tohumla(s) == 0                                   # eksik yok → hiçbir şey eklenmez
        assert iliski_uret.tohumla(s) == 0
    assert _tohum_kumesi() == once
    # Elle değiştirilmiş (pasif yapılmış) tohum satırı: yeniden üretilmez, geri açılmaz, kopyası eklenmez
    hedef = _sorgu("SELECT id FROM tedavi_iliskisi WHERE hekim_sicil='DR-1002' AND kaynak='sentetik-demo' ORDER BY id LIMIT 1")[0][0]
    try:
        with SessionLocal() as s:
            s.execute(text("UPDATE tedavi_iliskisi SET durum='pasif' WHERE id=:i"), {"i": hedef})
            s.commit()
            assert iliski_uret.tohumla(s) == 0
        assert _sorgu("SELECT durum FROM tedavi_iliskisi WHERE id=:i", i=hedef)[0][0] == "pasif"
        assert len(_tohum_kumesi()) == len(once)
    finally:
        with SessionLocal() as s:
            s.execute(text("UPDATE tedavi_iliskisi SET durum='aktif' WHERE id=:i"), {"i": hedef})
            s.commit()
    assert _tohum_kumesi() == once


def test_tohumlama_yalnizca_eksigi_ekler_digerlerini_degistirmez():
    once = _tohum_kumesi()
    silinen = _sorgu("SELECT id, hekim_sicil, hasta_id FROM tedavi_iliskisi WHERE hekim_sicil='DR-1003' AND kaynak='sentetik-demo' ORDER BY id LIMIT 1")[0]
    diger_idler = {r[0] for r in _sorgu("SELECT id FROM tedavi_iliskisi WHERE id <> :i", i=silinen[0])}
    with SessionLocal() as s:
        s.execute(text("DELETE FROM tedavi_iliskisi WHERE id=:i"), {"i": silinen[0]})
        s.commit()
        assert iliski_uret.tohumla(s) == 1                                  # yalnızca o eksik satır
    assert _tohum_kumesi() == once                                           # küme eskisiyle aynı
    assert diger_idler <= {r[0] for r in _sorgu("SELECT id FROM tedavi_iliskisi")}   # diğer satırlar (kimlikleriyle) yerinde


# ------------------------------------------------------------------ #
# (13)(14) Kapsam sayıları
# ------------------------------------------------------------------ #
def test_tum_demo_kisiler_dr1001_ile_iliskili():
    demo = {r[0] for r in _sorgu("SELECT id FROM kisi WHERE demo")}
    bagli = {r[0] for r in _sorgu("SELECT hasta_id FROM tedavi_iliskisi WHERE hekim_sicil='DR-1001' AND kaynak='sentetik-demo'")}
    assert demo and demo <= bagli
    assert {r[0] for r in _sorgu("SELECT id FROM kisi WHERE id !~ '^SNT-[0-9]{5,}$'")} <= bagli   # 5 haneden kısa (demo) numaralar


def test_her_hastanin_en_az_bir_iliskisi_ve_oranlar():
    toplam = _sorgu("SELECT count(*) FROM kisi")[0][0]
    assert _sorgu("SELECT count(*) FROM kisi k WHERE NOT EXISTS (SELECT 1 FROM tedavi_iliskisi t WHERE t.hasta_id=k.id AND t.kaynak='sentetik-demo')")[0][0] == 0
    kohort = _sorgu("SELECT count(*) FROM kisi WHERE NOT demo")[0][0]
    birincil = _sorgu("SELECT count(*) FROM kisi WHERE NOT demo AND (CAST(substring(id from 5) AS int) % 5) = 0")[0][0]
    assert 0.18 <= birincil / kohort <= 0.22                                   # DR-1001 birincil payı ≈ %20
    dr1001_kohort = _sorgu("SELECT count(*) FROM tedavi_iliskisi t JOIN kisi k ON k.id=t.hasta_id WHERE t.hekim_sicil='DR-1001' AND NOT k.demo AND t.kaynak='sentetik-demo'")[0][0]
    assert 0.18 <= dr1001_kohort / kohort <= 0.26                              # ikinci hekim ilişkileriyle birlikte
    ikili = _sorgu("SELECT count(*) FROM (SELECT hasta_id FROM tedavi_iliskisi WHERE kaynak='sentetik-demo' GROUP BY hasta_id HAVING count(*) = 2) x")[0][0]
    assert 0.12 <= ikili / kohort <= 0.16                                      # ≈ %14 iki hekimli
    assert _sorgu("SELECT count(*) FROM (SELECT hasta_id FROM tedavi_iliskisi WHERE kaynak='sentetik-demo' GROUP BY hasta_id HAVING count(*) > 2) x")[0][0] == 0
    for sicil in iliski_uret.SENTETIK_SICILLER:
        assert _sorgu("SELECT count(*) FROM tedavi_iliskisi WHERE hekim_sicil=:s", s=sicil)[0][0] > 1000
    assert toplam > 10000


def test_tohum_satirlari_sentetik_etiketli_sabit_baslangicli():
    kaynak, bas, durum, bitis = _sorgu("SELECT array_agg(DISTINCT kaynak), array_agg(DISTINCT baslangic), array_agg(DISTINCT durum), "
                                       "array_agg(DISTINCT bitis) FROM tedavi_iliskisi WHERE kaynak <> :k", k=TEST_KAYNAK)[0]
    assert kaynak == ["sentetik-demo"] and bas == [iliski_uret.BASLANGIC] and durum == ["aktif"] and bitis == [None]
    assert iliski_uret.BASLANGIC == date(2026, 1, 1)


def test_dr1002_1005_icin_giris_hesabi_yok(istemci):
    assert set(kimlik.hekim_hesaplari()) == {"DR-1001"}
    for sicil in ("DR-1002", "DR-1003", "DR-1004", "DR-1005"):
        assert istemci.post("/api/hekim/giris", json={"sicil": sicil, "parola": "demo1234"}).status_code == 401


def test_tablo_kisitlari(yabanci):
    h, _ = yabanci
    D = date(2020, 5, 5)
    for kw in (dict(baslangic=D, bitis=D - timedelta(days=1)), dict(baslangic=D, durum="bilinmiyor")):   # CHECK'ler
        with SessionLocal() as s:
            s.add(TedaviIliskisi(hekim_sicil="DR-7777", hasta_id=h, kaynak=TEST_KAYNAK, **kw))
            with pytest.raises(IntegrityError):
                s.commit()
    iliski_ekle(h, "DR-7777", baslangic=D)
    with SessionLocal() as s:                                                                            # UNIQUE
        s.add(TedaviIliskisi(hekim_sicil="DR-7777", hasta_id=h, baslangic=D, kaynak=TEST_KAYNAK))
        with pytest.raises(IntegrityError):
            s.commit()
    with SessionLocal() as s:                                                                            # FK
        s.add(TedaviIliskisi(hekim_sicil="DR-7777", hasta_id="SNT-YOK-1", baslangic=D, kaynak=TEST_KAYNAK))
        with pytest.raises(IntegrityError):
            s.commit()
    idx = {r[0] for r in _sorgu("SELECT indexname FROM pg_indexes WHERE tablename='tedavi_iliskisi'")}
    assert "ix_tedavi_iliskisi_hekim_hasta" in idx


# ------------------------------------------------------------------ #
# (15)(16) hasta_ara: aynı 404, sızıntı yok
# ------------------------------------------------------------------ #
def _ara(istemci, bilet, tc):
    return istemci.post("/api/hekim/hasta-ara", json={"tc": tc}, headers=baslik(bilet))


def test_iliskisiz_ve_olmayan_tc_birebir_ayni_404(istemci, bilet_hekim, yabanci):
    _, tc = yabanci
    a, b = _ara(istemci, bilet_hekim, tc), _ara(istemci, bilet_hekim, YOK_TC)
    assert a.status_code == b.status_code == 404
    assert a.content == b.content and a.json() == {"detail": HASTA_ARA_BULUNAMADI}
    assert dict(a.headers) == dict(b.headers)                                 # başlıklar da aynı (uzunluk dahil)
    assert tc not in a.text + str(dict(a.headers))


def test_iliskisiz_vefat_da_ayni_404_iliskili_vefat_403(istemci, bilet_hekim):
    vefat = _sorgu("SELECT id, tc FROM kisi k WHERE vefat AND NOT EXISTS (SELECT 1 FROM tedavi_iliskisi t WHERE t.hasta_id=k.id "
                   "AND t.hekim_sicil='DR-1001') ORDER BY id LIMIT 1")[0]
    r = _ara(istemci, bilet_hekim, vefat[1])
    assert r.status_code == 404 and r.json() == {"detail": HASTA_ARA_BULUNAMADI}
    with gecici_iliski(vefat[0]):
        assert _ara(istemci, bilet_hekim, vefat[1]).status_code == 403


def test_hasta_ara_denetim_nedenleri_ayri_hasta_id_bos(istemci, bilet_hekim, yabanci):
    _, tc = yabanci
    once = _maks()
    _ara(istemci, bilet_hekim, tc)
    _ara(istemci, bilet_hekim, YOK_TC)
    _ara(istemci, bilet_hekim, "12ab")
    s = _yeniler(once)
    assert [(x.islem, x.sonuc, x.neden, x.hasta_id, x.sicil) for x in s] == [
        ("reddedildi_hasta_ara", "ret", "iliski_yok", None, "DR-1001"),
        ("reddedildi_hasta_ara", "ret", "tc_bulunamadi", None, "DR-1001"),
        ("reddedildi_hasta_ara", "ret", "tc_gecersiz", None, "DR-1001")]
    for x in s:
        assert tc not in _metin(x) and YOK_TC not in _metin(x)


def test_tc_gunluge_denetime_yanita_sizmaz(istemci, bilet_hekim, yabanci, caplog):
    caplog.set_level(logging.DEBUG)                  # httpx dahil TÜM günlükler: POST'ta URL'de T.C. yok
    _, tc = yabanci
    ozel = "98765432109"
    once = _maks()
    yanitlar = [_ara(istemci, bilet_hekim, tc), _ara(istemci, bilet_hekim, YOK_TC), _ara(istemci, bilet_hekim, ozel),
                _ara(istemci, bilet_hekim, HASTA_TC)]
    # 422 yolları: yanlış tür, eksik alan, bozuk JSON, uzun/yanlış biçim — hiçbiri gönderilen değeri yansıtmamalı
    h = {**baslik(bilet_hekim), "Content-Type": "application/json"}
    yanitlar += [istemci.post("/api/hekim/hasta-ara", json={"tc": 98765432109}, headers=baslik(bilet_hekim)),
                 istemci.post("/api/hekim/hasta-ara", json={"tc": ["98765432109"]}, headers=baslik(bilet_hekim)),
                 istemci.post("/api/hekim/hasta-ara", json={"numara": "98765432109"}, headers=baslik(bilet_hekim)),
                 istemci.post("/api/hekim/hasta-ara", content='{"tc": "98765432109"', headers=h),
                 istemci.post("/api/hekim/hasta-ara", json={"tc": "98765432109123"}, headers=baslik(bilet_hekim))]
    tum_yanit = " ".join(r.text + str(dict(r.headers)) for r in yanitlar)
    kayit = " ".join(_metin(s) for s in _yeniler(once)) + "\n".join(r.getMessage() + str(r.args) for r in caplog.records)
    for gizli in (tc, YOK_TC, ozel, HASTA_TC, "98765432109"):
        assert gizli not in tum_yanit.replace(f'"id":"{HASTA}"', ""), gizli
        assert gizli not in kayit, gizli
    assert [r.status_code for r in yanitlar[4:]] == [422] * 5
    assert all("input" not in r.text for r in yanitlar[4:])


def test_diger_uclarin_422_bicimi_degismedi(istemci, bilet_hekim):
    r = istemci.put("/api/onay/aile/SNT-0045", json={"katiliyor": "evet-belki"}, headers=baslik(bilet_hekim))
    assert r.status_code in (401, 403, 422)     # yetki önce reddedebilir; 422 ise FastAPI'nin standart biçimi
    r = istemci.get("/api/analiz/SNT-0045?ek_ilac=yok-boyle-ilac", headers=baslik(bilet_hekim))
    assert r.status_code == 422 and isinstance(r.json()["detail"], str)


# ------------------------------------------------------------------ #
# (17)(18) GET kaldırıldı, POST çalışıyor
# ------------------------------------------------------------------ #
def test_get_hasta_ara_kaldirildi_arama_yapmaz_kayit_uretmez(istemci, bilet_hekim):
    once = _maks()
    for yol in (f"/api/hekim/hasta-ara?tc={HASTA_TC}", "/api/hekim/hasta-ara"):
        r = istemci.get(yol, headers=baslik(bilet_hekim))
        assert r.status_code == 405, yol
        assert HASTA not in r.text and HASTA_TC not in r.text
    assert not any(s.islem.endswith("hasta_ara") for s in _yeniler(once)), "GET istek arama kaydı üretmemeli"
    yollar = istemci.get("/openapi.json").json()["paths"]["/api/hekim/hasta-ara"]
    assert set(yollar) == {"post"}


def test_post_hasta_ara_dogru_calisir(istemci, bilet_hekim, bilet45):
    once = _maks()
    r = _ara(istemci, bilet_hekim, HASTA_TC)
    assert r.status_code == 200 and r.json() == {"id": HASTA}
    assert r.headers["cache-control"] == "no-store"
    k = _yeniler(once)[-1]
    assert (k.islem, k.sonuc, k.hasta_id, k.sicil) == ("hasta_ara", "izin", HASTA, "DR-1001") and HASTA_TC not in _metin(k)
    assert _ara(istemci, bilet_hekim, f" {HASTA_TC} ").json() == {"id": HASTA}          # boşluklar kırpılır
    for r, kod in ((_ara(istemci, bilet45, HASTA_TC), 403), (istemci.post("/api/hekim/hasta-ara", json={"tc": HASTA_TC}), 403),
                   (_ara(istemci, "gecersiz-bilet", HASTA_TC), 401), (_ara(istemci, bilet_hekim, "123"), 422),
                   (_ara(istemci, bilet_hekim, YOK_TC), 404), (istemci.get("/api/hekim/hasta-ara"), 405)):
        assert r.status_code == kod
        assert r.headers["cache-control"] == "no-store"                                   # hata yanıtları dahil
    assert "cache-control" not in istemci.get("/").headers or istemci.get("/").headers["cache-control"] != "no-store"


def test_sorgu_dizesindeki_tc_post_aramasinda_kullanilmaz(istemci, bilet_hekim):
    r = istemci.post(f"/api/hekim/hasta-ara?tc={HASTA_TC}", json={"tc": YOK_TC}, headers=baslik(bilet_hekim))
    assert r.status_code == 404                                                              # yalnızca gövde dikkate alınır


# ------------------------------------------------------------------ #
# (19) Aile onayı / G = 0 değişmedi (ilişki, aile verisi erişimi vermez)
# ------------------------------------------------------------------ #
def test_iliski_aile_onayi_ve_g_sifir_kuralini_degistirmez(istemci, bilet_hekim, onay_koru):
    onay_koru(HASTA, False)
    j = istemci.get(f"/api/analiz/{HASTA}", headers=baslik(bilet_hekim)).json()
    assert j["aile"]["onayli_akraba_sayisi"] == 0
    assert all(h["alt_skorlar"]["G"]["deger"] == 0.0 for h in j["hastalik_riskleri"])         # onay yok → G = 0
    a = istemci.get(f"/api/aile-gecmisi/{HASTA}", headers=baslik(bilet_hekim)).json()
    assert a["gruplar"] == [] if "gruplar" in a else True
    onay_koru(HASTA, True)
    j2 = istemci.get(f"/api/analiz/{HASTA}", headers=baslik(bilet_hekim)).json()
    assert j2["aile"]["onayli_akraba_sayisi"] > 0                                              # onay varken akraba katkısı
    # İlişki yalnızca hasta kaydına erişim verir; hekim hasta kaydını kapsayan bir akrabanın kaydına KENDİLİĞİNDEN erişemez
    h = "SNT-10003"                                                                            # DR-1004 hastası; DR-1001 değil
    assert _kod(istemci, bilet_hekim, h) == 403


# ------------------------------------------------------------------ #
# Eski şemadan yükseltme (ayrı geçici şema; test veritabanındaki tablolara dokunulmaz)
# ------------------------------------------------------------------ #
def test_eski_semadan_yukseltme_tablo_ve_tohum_veriyi_korur():
    gecici = "p501_gecici_sema"
    kok = engine.execution_options(isolation_level="AUTOCOMMIT")
    with kok.connect() as c:
        c.execute(text(f"DROP SCHEMA IF EXISTS {gecici} CASCADE"))
        c.execute(text(f"CREATE SCHEMA {gecici}"))
    e2 = create_engine(engine.url, connect_args={"options": f"-csearch_path={gecici}"})
    try:
        with e2.begin() as c:
            for t in ("kisi", "tani", "alerji"):
                c.execute(text(f"CREATE TABLE {gecici}.{t} (LIKE public.{t} INCLUDING DEFAULTS INCLUDING CONSTRAINTS INCLUDING INDEXES)"))
            c.execute(text("INSERT INTO kisi (id, tc, ad, soyad, cinsiyet, dogum_tarihi, aile_no, aile_katilimi, demo, vefat) VALUES "
                           "('SNT-0045','00000000045','A','B','male','1990-01-01',1,true,true,false),"
                           "('SNT-10000','00000010000','C','D','female','1980-02-02',2,false,false,false),"
                           "('SNT-10003','00000010003','E','F','male','1970-03-03',3,true,false,false)"))
            c.execute(text("INSERT INTO tani (kisi_id, icd_kodu, ad, klinik_durum, dogrulama) VALUES ('SNT-0045','I10','Esansiyel hipertansiyon','active','confirmed')"))
        with e2.connect() as c:
            once = (c.execute(text("SELECT * FROM kisi ORDER BY id")).all(), c.execute(text("SELECT * FROM tani")).all())
            assert c.execute(text("SELECT to_regclass('tedavi_iliskisi')")).scalar() is None             # eski şemada tablo yok
        gm.tablolari_olustur(e2)
        gm.tablolari_olustur(e2)                                                                            # ikinci çalıştırma zararsız
        with Session(e2) as s:
            assert iliski_uret.tohumla(s) == 4                       # 0045→1001 · 10000→1001 · 10003→1004+1005
            assert iliski_uret.tohumla(s) == 0                       # tekrar: yinelenen yok
            satirlar = sorted((r.hekim_sicil, r.hasta_id) for r in s.scalars(select(TedaviIliskisi)))
        assert satirlar == [("DR-1001", "SNT-0045"), ("DR-1001", "SNT-10000"), ("DR-1004", "SNT-10003"), ("DR-1005", "SNT-10003")]
        with e2.connect() as c:
            son = (c.execute(text("SELECT * FROM kisi ORDER BY id")).all(), c.execute(text("SELECT * FROM tani")).all())
        assert son == once                                           # mevcut satırlar bire bir korundu
    finally:
        e2.dispose()
        with kok.connect() as c:
            c.execute(text(f"DROP SCHEMA IF EXISTS {gecici} CASCADE"))


# ------------------------------------------------------------------ #
# (20) Frontend: mock mod ve canlı hasta arama istemcisi (node)
# ------------------------------------------------------------------ #
@pytest.mark.parametrize("betik,beklenen", [("mock_gecmis_testi.js", "OK 9/9"), ("hasta_ara_testi.js", "4/4 test geçti")])
def test_frontend_node_testleri(betik, beklenen):
    node = shutil.which("node")
    if node is None:
        pytest.skip("node bulunamadı")
    r = subprocess.run([node, str(KOK / "frontend" / "tests" / betik)], capture_output=True, text=True, encoding="utf-8", timeout=120)
    assert r.returncode == 0 and beklenen in r.stdout, r.stdout[-600:] + r.stderr[-600:]
