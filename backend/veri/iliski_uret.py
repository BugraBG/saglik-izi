"""Sentetik hekim–hasta tedavi ilişkisi tohumlama (Paket 5 / P5-01).

BU İLİŞKİLER GERÇEK DEĞİLDİR: gerçek bir hekim–hasta ilişkisini, kurum atamasını ya da klinik yetkiyi temsil etmez; yalnızca demo ve
test için üretilir. DR-1002…DR-1005 için giriş hesabı YOKTUR (tek hesap DR-1001'dir); bu sicillerin ilişkileri yalnızca yetki
kuralını denemek içindir.

Kural (kişi kimliği SNT-<no>; HASH/RASTGELE YOK → her çalıştırmada AYNI sonuç):
  * Demo kişiler (Kisi.demo = True ya da no < 10000)  → hepsi DR-1001  (mevcut demo akışı aynen çalışır)
  * Kohort (no >= 10000), birincil hekim  = SENTETIK_SICILLER[no % 5]    → DR-1001 ≈ %20, diğerleri ≈ %20'şer
  * Kohort, no % 7 == 0 olanlarda İKİNCİ hekim = SENTETIK_SICILLER[(no % 5 + 1) % 5]   → ≈ %14 hasta iki hekimli
  * Her ilişki: baslangic = BASLANGIC (sabit, klinik anlamı olmayan sentetik etiket), bitis boş, durum 'aktif', kaynak 'sentetik-demo'

Idempotent: yalnızca EKSİK (hekim, hasta, başlangıç) üçlüleri eklenir; mevcut satır silinmez, güncellenmez, yeniden üretilmez.
Sağlık kayıtlarına ve kişi kimliklerine DOKUNMAZ. (Bir tohum satırı silinirse bir sonraki çalıştırmada yeniden eklenir; ilişkiyi
kapatmak için satırı silmek yerine `durum`/`bitis` güncellenmelidir.)
"""
import re
from datetime import date

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert

from app.gecmis_modeller import TedaviIliskisi
from app.modeller import Kisi

SENTETIK_SICILLER = ("DR-1001", "DR-1002", "DR-1003", "DR-1004", "DR-1005")
DEMO_HEKIM = SENTETIK_SICILLER[0]
BASLANGIC = date(2026, 1, 1)          # sabit sentetik etiket: gerçek bir tedavi başlangıcı DEĞİLDİR
KAYNAK = "sentetik-demo"
KOHORT_ILK_NO = 10_000
IKINCI_HEKIM_BOLENI = 7
PARTI = 5000


def kisi_no(kisi_id: str) -> int:
    """SNT-10051 → 10051 (sayısal kısım)."""
    m = re.search(r"(\d+)$", kisi_id)
    if not m:
        raise ValueError(f"Beklenmeyen kişi kimliği biçimi: {kisi_id!r}")
    return int(m.group(1))


def hekimler(kisi_id: str, demo: bool) -> list[str]:
    """Bir kişinin sentetik hekim sicilleri (birincil önce). Saf ve deterministik."""
    no = kisi_no(kisi_id)
    if demo or no < KOHORT_ILK_NO:
        return [DEMO_HEKIM]
    idx = no % len(SENTETIK_SICILLER)
    sonuc = [SENTETIK_SICILLER[idx]]
    if no % IKINCI_HEKIM_BOLENI == 0:
        sonuc.append(SENTETIK_SICILLER[(idx + 1) % len(SENTETIK_SICILLER)])
    return sonuc


def tohumla(db) -> int:
    """Eksik sentetik ilişkileri ekler; eklenen satır sayısını döner. Çağıran bağlantı/işlem yönetimini yapmaz: commit burada."""
    mevcut = set(db.execute(select(TedaviIliskisi.hekim_sicil, TedaviIliskisi.hasta_id, TedaviIliskisi.baslangic)))
    eksik = []
    for kisi_id, demo in db.execute(select(Kisi.id, Kisi.demo).order_by(Kisi.id)):
        for sicil in hekimler(kisi_id, bool(demo)):
            if (sicil, kisi_id, BASLANGIC) not in mevcut:
                eksik.append(dict(hekim_sicil=sicil, hasta_id=kisi_id, baslangic=BASLANGIC, bitis=None,
                                  durum="aktif", kaynak=KAYNAK))
    if not eksik:
        return 0
    postgres = db.get_bind().dialect.name == "postgresql"
    for i in range(0, len(eksik), PARTI):
        parca = eksik[i:i + PARTI]
        if postgres:        # eşzamanlı iki sunucu açılışında yinelenen satır/hata oluşmasın
            db.execute(pg_insert(TedaviIliskisi).values(parca).on_conflict_do_nothing(
                constraint="uq_tedavi_iliskisi_hekim_hasta_baslangic"))
        else:
            db.execute(TedaviIliskisi.__table__.insert(), parca)
    db.commit()
    return len(eksik)
