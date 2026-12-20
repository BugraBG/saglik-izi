"""Testler için GEÇİCİ sentetik tedavi ilişkisi yardımcıları (conftest.py'ye dokunulmaz).

Eklenen satırlar `kaynak = 'test-gecici'` taşır ve çıkışta (hata olsa bile) silinir; tohumlanmış 'sentetik-demo' satırlarına
hiç dokunulmaz. Böylece test DB'sindeki kalıcı ilişki tablosu testten önce/sonra aynı kalır.
"""
from contextlib import contextmanager
from datetime import date, timedelta

from sqlalchemy import delete

from app import iliski
from app.gecmis_modeller import TedaviIliskisi
from app.veritabani import SessionLocal

TEST_KAYNAK = "test-gecici"
TEST_BASLANGIC = date(2000, 1, 1)      # tohum başlangıcından (2026-01-01) farklı → benzersizlik çakışmaz


def iliski_ekle(hasta_id: str, sicil: str = "DR-1001", *, baslangic: date | None = None, bitis: date | None = None,
                durum: str = "aktif") -> int:
    with SessionLocal() as s:
        satir = TedaviIliskisi(hekim_sicil=sicil, hasta_id=hasta_id, baslangic=baslangic or TEST_BASLANGIC, bitis=bitis,
                               durum=durum, kaynak=TEST_KAYNAK)
        s.add(satir)
        s.commit()
        return satir.id


def temizle() -> None:
    with SessionLocal() as s:
        s.execute(delete(TedaviIliskisi).where(TedaviIliskisi.kaynak == TEST_KAYNAK))
        s.commit()


@contextmanager
def gecici_iliski(hasta_id: str, sicil: str = "DR-1001", **kw):
    """Hekim–hasta için geçici AKTİF ilişki (varsayılan: açık uçlu, 2000-01-01'den beri)."""
    iliski_ekle(hasta_id, sicil, **kw)
    try:
        yield
    finally:
        temizle()
