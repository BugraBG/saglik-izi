"""Ortak test düzeni.

Testler YALNIZCA SAGLIK_IZI_TEST_DATABASE_URL ile açıkça tanımlanan, adı `_test_dev` ile biten ve yerel makinedeki
veritabanında çalışır (ör. saglik_izi_test_dev). DATABASE_URL ve backend/.env bu amaçla ASLA okunmaz/yedek olarak kullanılmaz;
tanımsız ya da geliştirme/ana veritabanı (saglik_izi_dev, saglik_izi) ise test hiç bağlanmadan DURDURULUR.
Oturum sonunda yalnızca test DB'sinde, testlerin eklediği denetim kayıtları (hekim_islem_kaydi, onay_gecmisi, erisim_kaydi)
silinir ve kalıcı durum değişmediği doğrulanır (kapatmak için SAGLIK_IZI_TEST_TEMIZLE=0). Testler paralel (xdist) çalıştırılamaz.

Çalıştırma (backend klasöründe):  .\test_calistir.ps1
"""
import hashlib
import os
import sys
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parent.parent
KOK = BACKEND.parent
for yol in (str(KOK), str(BACKEND)):
    if yol not in sys.path:
        sys.path.insert(0, yol)

from tests._izolasyon import ENV_ADI, IzolasyonHatasi, dogrula  # noqa: E402  (saf Python; veritabanı import etmez)

# --- Güvenlik kapısı: app.veritabani import edilmeden ÖNCE ---
if os.environ.get("PYTEST_XDIST_WORKER"):
    pytest.exit("DURDURULDU: testler ortak DB durumunu değiştirir, paralel çalıştırılamaz", returncode=2)

_TEST_URL = os.environ.get(ENV_ADI)
try:
    dogrula(_TEST_URL)
except IzolasyonHatasi as hata:
    pytest.exit(str(hata), returncode=2)

# app.veritabani yalnızca bu değişkeni görür; load_dotenv mevcut ortam değişkenini ezmez (.env'e geri düşülmez).
os.environ["DATABASE_URL"] = _TEST_URL.strip()

from sqlalchemy import text  # noqa: E402
from sqlalchemy.engine import make_url  # noqa: E402

from app.veritabani import SessionLocal, engine  # noqa: E402

if engine.url.database != make_url(_TEST_URL.strip()).database or not (engine.url.database or "").endswith("_test_dev"):
    pytest.exit(f"DURDURULDU: motor beklenen test veritabanına bağlı değil ('{engine.url.database}').", returncode=2)

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from app.modeller import Kisi  # noqa: E402


@pytest.fixture(autouse=True)
def _giris_sinirlayicisini_sifirla():
    """Başarısız giriş sayaçları testler arasında taşınmasın (kilit testi kendi senaryosunu kurar)."""
    from app import kimlik
    kimlik.sinirlayiciyi_sifirla()
    yield
    kimlik.sinirlayiciyi_sifirla()


@pytest.fixture(scope="session")
def db():
    with SessionLocal() as oturum:
        yield oturum


@pytest.fixture(scope="session", autouse=True)
def _test_db_dogrula():
    """Gerçek bağlantıda da veritabanı adını doğrular (herhangi bir yazmadan önce çalışır)."""
    with engine.connect() as c:
        ad = c.execute(text("SELECT current_database()")).scalar()
    if not (ad or "").endswith("_test_dev"):
        pytest.exit(f"DURDURULDU: bağlanılan veritabanı '_test_dev' ile bitmiyor: '{ad}'.", returncode=2)


@pytest.fixture(scope="session", autouse=True)
def gecmis_verisi(db, _test_db_dogrula):
    """Sağlık geçmişi tabloları boşsa üretir (yalnızca YENİ geçmiş tablolarına yazar; test-DB korumasından sonra çalışır)."""
    from veri.gecmis_uret import eksikse_uret
    eksikse_uret(db)


_DENETIM_TABLOLARI = ("hekim_islem_kaydi", "onay_gecmisi", "erisim_kaydi", "acil_erisim")


def _ozet(c):
    """Testlerin (geri yüklemesi gereken) kalıcı durumunun özeti."""
    def karma(sorgu):
        satirlar = c.execute(text(sorgu)).all()
        return hashlib.sha256(repr([tuple(r) for r in satirlar]).encode("utf-8")).hexdigest()

    return {
        "aile_katilimi_true": c.execute(text("SELECT count(*) FROM kisi WHERE aile_katilimi = true")).scalar(),
        "kisi_aile_katilimi_karma": karma("SELECT id, aile_katilimi FROM kisi ORDER BY id"),
        "aile_tedavi_onay_true": c.execute(text("SELECT count(*) FROM aile_tedavi_onayi WHERE onay = true")).scalar(),
        "aile_tedavi_onay_karma": karma("SELECT kisi_id, onay, zaman FROM aile_tedavi_onayi ORDER BY kisi_id"),
        "erisim_engeli_sayi": c.execute(text("SELECT count(*) FROM erisim_engeli")).scalar(),
        "tani_dogrulama": karma("SELECT dogrulama, count(*) FROM tani GROUP BY dogrulama ORDER BY dogrulama"),
    }


@pytest.fixture(scope="session", autouse=True)
def _kalici_etki_korumasi(gecmis_verisi):
    """Oturum başı (geçmiş verisi üretildikten SONRA) anlık görüntü alır; sonunda test DB'sinde testlerin eklediği
    denetim kayıtlarını siler ve kalıcı durumun değişmediğini doğrular."""
    with engine.connect() as c:
        ilk_maks = {t: c.execute(text(f"SELECT COALESCE(MAX(id), 0) FROM {t}")).scalar() for t in _DENETIM_TABLOLARI}
        ilk_ozet = _ozet(c)
    yield
    temizle = os.environ.get("SAGLIK_IZI_TEST_TEMIZLE", "1") != "0"
    with engine.begin() as c:
        ad = c.execute(text("SELECT current_database()")).scalar() or ""
        if temizle and ad.endswith("_test_dev"):
            for t, m in ilk_maks.items():
                c.execute(text(f"DELETE FROM {t} WHERE id > :m"), {"m": m})
        son_ozet = _ozet(c)
    assert son_ozet == ilk_ozet, f"Testler kalıcı durumu değiştirdi ve geri yüklemedi: {ilk_ozet} != {son_ozet}"


@pytest.fixture(scope="session")
def istemci():
    return TestClient(app)


def giris(istemci, tc):
    kod = istemci.post("/mock/edevlet/authorize", json={"tc": tc}).json()["code"]
    return istemci.post("/mock/edevlet/token", json={"code": kod}).json()["access_token"]


@pytest.fixture(scope="session")
def bilet45(istemci):
    return giris(istemci, "00000000045")


@pytest.fixture(scope="session")
def bilet82(istemci):
    return giris(istemci, "00000000082")


@pytest.fixture(scope="session")
def bilet_hekim(istemci):
    return istemci.post("/api/hekim/giris", json={"sicil": "DR-1001", "parola": "demo1234"}).json()["access_token"]


def baslik(bilet):
    return {"Authorization": f"Bearer {bilet}"}


@pytest.fixture()
def onay_koru():
    """Testin değiştirdiği aile_katilimi değerlerini testten sonra eski haline getirir."""
    eskiler = {}

    def ayarla(kisi_id, deger):
        with SessionLocal() as s:
            k = s.get(Kisi, kisi_id)
            eskiler.setdefault(kisi_id, k.aile_katilimi)
            k.aile_katilimi = deger
            s.commit()

    yield ayarla
    with SessionLocal() as s:
        for kid, eski in eskiler.items():
            s.get(Kisi, kid).aile_katilimi = eski
        s.commit()


@pytest.fixture()
def tedavi_onayi_koru():
    """Testin değiştirdiği aile tedavi paylaşımı onaylarını testten sonra eski haline getirir."""
    from app.gecmis_modeller import AileTedaviOnayi
    eskiler = {}

    def ayarla(kisi_id, deger):
        with SessionLocal() as s:
            k = s.get(AileTedaviOnayi, kisi_id)
            eskiler.setdefault(kisi_id, (k.onay, k.zaman) if k else None)
            if k is None:
                k = AileTedaviOnayi(kisi_id=kisi_id)
                s.add(k)
            k.onay = deger
            s.commit()

    yield ayarla
    with SessionLocal() as s:
        for kisi_id, eski in eskiler.items():
            k = s.get(AileTedaviOnayi, kisi_id)
            if eski is None and k:
                s.delete(k)
            elif k:
                k.onay, k.zaman = eski   # zaman damgası da geri yüklenir (kalıcı etki bırakılmaz)
        s.commit()
