"""tablolari_olustur: ALTER yalnızca sütun eksikse, lock_timeout ile, açık hata; veri korunur (yalnızca _test_dev)."""
import time

import pytest
from sqlalchemy import event, func, select, text
from sqlalchemy.exc import OperationalError

from app import gecmis_modeller as gm
from app.gecmis_modeller import AlerjiKaydi, TaniKaydi
from app.modeller import Alerji, Kisi
from app.veritabani import engine


def _sayilar(db):
    return tuple(db.scalar(select(func.count()).select_from(t)) for t in (Kisi, Alerji, TaniKaydi, AlerjiKaydi))


def test_tekrar_calistirilabilir_alter_calistirmaz_veri_degismez(db):
    once = _sayilar(db)
    db.rollback()
    kayit = []

    def dinle(conn, cursor, statement, parameters, context, executemany):
        kayit.append(statement)

    event.listen(engine, "before_cursor_execute", dinle)
    try:
        gm.tablolari_olustur(engine)
        gm.tablolari_olustur(engine)
    finally:
        event.remove(engine, "before_cursor_execute", dinle)
    assert not [s for s in kayit if "ALTER TABLE" in s.upper()]               # sütunlar varken ALTER yok
    assert any("lock_timeout" in s for s in kayit)                            # işlem bazında kısa kilit süresi
    assert not [s for s in kayit if s.lstrip().upper().startswith(("DROP", "DELETE", "TRUNCATE", "UPDATE", "INSERT"))]
    assert _sayilar(db) == once


def test_baska_oturum_tani_kaydini_kilitlerken_baslangic_asilmaz(db):
    db.rollback()
    with engine.connect() as kilit:
        kilit.execute(text("SET lock_timeout = 3000"))
        try:
            kilit.execute(text("LOCK TABLE tani_kaydi IN ACCESS EXCLUSIVE MODE"))
        except OperationalError:
            pytest.skip("tani_kaydi başka bir oturumca tutuluyor; kilit senaryosu kurulamadı")
        t0 = time.monotonic()
        gm.tablolari_olustur(engine)                      # katalog okumaları ve ALTER'sız akış kilit beklemez
        assert time.monotonic() - t0 < 3
        kilit.rollback()


class _Orig(Exception):
    def __init__(self, sqlstate):
        super().__init__("sahte")
        self.sqlstate = sqlstate


def test_kilit_zaman_asimi_acik_hata_verir(monkeypatch):
    def patla(*a, **k):
        raise OperationalError("DDL", {}, _Orig("55P03"))
    monkeypatch.setattr(gm.Base.metadata, "create_all", patla)
    with pytest.raises(RuntimeError, match="lock_timeout") as hata:
        gm.tablolari_olustur(engine)
    assert "Hiçbir veri değiştirilmedi" in str(hata.value)


def test_baska_veritabani_hatasi_sessizce_yutulmaz(monkeypatch):
    def patla(*a, **k):
        raise OperationalError("DDL", {}, _Orig("42501"))
    monkeypatch.setattr(gm.Base.metadata, "create_all", patla)
    with pytest.raises(OperationalError):
        gm.tablolari_olustur(engine)
