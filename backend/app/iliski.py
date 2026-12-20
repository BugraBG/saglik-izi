"""Hekim–hasta tedavi ilişkisi kuralı (Paket 5 / P5-01). Aktif ilişkinin TEK tanımı burasıdır.

TÜM İLİŞKİLER SENTETİKTİR: kayıtlar gerçek bir hekim–hasta ilişkisi ya da gerçek klinik yetki değildir (bkz. gecmis_modeller.TedaviIliskisi).

Aktif ilişki:
    durum == 'aktif'  VE  baslangic <= bugün  VE  (bitis boş  VEYA  bitis >= bugün)       → bitiş günü DAHİL.
"bugün" `bugun()` ile alınır: sunucunun YEREL takvim tarihi (`date.today()`), saat/saat dilimi içermeyen düz bir `date`.
Tüm karşılaştırmalar tarih (gün) düzeyindedir; saat bileşeni yoktur → gün sınırında belirsizlik kalmaz. Testlerde `bugun` monkeypatch edilir
(`app.iliski.bugun`) ya da `bugun=` parametresi verilir.

Güvenli varsayılan: ilişki BULUNAMAZSA erişim YOKTUR (otomatik izin yok; ortam bayrağıyla kapatma yolu da yoktur).
"""
from datetime import date

from sqlalchemy import exists, or_, select
from sqlalchemy.orm import Session

from .gecmis_modeller import TedaviIliskisi

DURUM_AKTIF = "aktif"
KAYNAK_SENTETIK = "sentetik-demo"


def bugun() -> date:
    """Erişim kuralının kullandığı tek 'bugün' (sunucu yerel tarihi). Testlerde monkeypatch edilebilir."""
    return date.today()


def iliski_aktif(satir, bugun_: date | None = None) -> bool:
    """Saf fonksiyon: satır (durum/baslangic/bitis alanlı herhangi bir nesne) verilen günde aktif mi?"""
    gun = bugun_ if bugun_ is not None else bugun()
    return (satir.durum == DURUM_AKTIF and satir.baslangic <= gun
            and (satir.bitis is None or satir.bitis >= gun))


def aktif_kosulu(bugun_: date):
    """`iliski_aktif` ile AYNI koşulun SQL karşılığı (tutarlılık testle doğrulanır)."""
    return (TedaviIliskisi.durum == DURUM_AKTIF, TedaviIliskisi.baslangic <= bugun_,
            or_(TedaviIliskisi.bitis.is_(None), TedaviIliskisi.bitis >= bugun_))


def aktif_iliski_var_mi(db: Session, sicil: str | None, hasta_id: str, bugun_: date | None = None) -> bool:
    """Hekim (sicil) ile hasta arasında bugün AKTİF bir tedavi ilişkisi var mı? Sicil boşsa False."""
    if not sicil:
        return False
    gun = bugun_ if bugun_ is not None else bugun()
    return bool(db.scalar(select(exists().where(TedaviIliskisi.hekim_sicil == sicil.strip().upper(),
                                                TedaviIliskisi.hasta_id == hasta_id, *aktif_kosulu(gun)))))
