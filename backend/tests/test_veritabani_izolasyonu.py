"""Test veritabanı izolasyonu: yanlış/tanımsız veritabanında testlerin HİÇ BAĞLANMADAN durduğunu kanıtlar."""
import os
import subprocess
import sys
from pathlib import Path

import pytest
from sqlalchemy import text

from tests._izolasyon import IzolasyonHatasi, dogrula

BACKEND = Path(__file__).resolve().parent.parent
SAHTE = "postgresql+psycopg://kullanici:GIZLIPAROLA@{host}:1/{ad}"


@pytest.mark.parametrize("url", [
    None,
    "",
    SAHTE.format(host="localhost", ad="saglik_izi_dev"),
    SAHTE.format(host="localhost", ad="saglik_izi"),
    SAHTE.format(host="localhost", ad="baska_ad"),
    SAHTE.format(host="db.example.com", ad="saglik_izi_test_dev"),
    "bu bir adres degil",
])
def test_gecersiz_url_reddedilir(url):
    with pytest.raises(IzolasyonHatasi) as h:
        dogrula(url)
    assert str(h.value).startswith("DURDURULDU:")


def test_gecerli_test_url_kabul_edilir():
    assert dogrula("postgresql+psycopg://u:x@localhost:5432/saglik_izi_test_dev") is None
    assert dogrula("postgresql+psycopg://u:x@127.0.0.1:5432/saglik_izi_test_dev") is None


def test_hata_mesaji_parola_ve_adres_icermez():
    for host, ad in (("localhost", "saglik_izi_dev"), ("uzak.example.com", "saglik_izi_test_dev"), ("localhost", "baska")):
        with pytest.raises(IzolasyonHatasi) as h:
            dogrula(SAHTE.format(host=host, ad=ad))
        mesaj = str(h.value)
        assert "GIZLIPAROLA" not in mesaj and "kullanici" not in mesaj and "uzak.example.com" not in mesaj


def _temiz_ortam(**ek):
    """Gerçek parola/adres alt sürece geçmesin: yalnızca gerekli sistem değişkenleri + verilenler."""
    env = {k: os.environ[k] for k in ("PATH", "SYSTEMROOT", "TEMP", "TMP", "WINDIR") if k in os.environ}
    env["PYTHONUTF8"] = "1"
    env.update(ek)
    return env


def _pytest_topla(env):
    return subprocess.run([sys.executable, "-m", "pytest", "--collect-only", "-q", "tests/test_alt_skorlar.py",
                           "-p", "no:cacheprovider"], cwd=BACKEND, env=env, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=120)


def _cikti(r):
    return (r.stdout or "") + (r.stderr or "")


def test_tanimsiz_test_url_durdurur_ve_database_urle_dusmez():
    r = _pytest_topla(_temiz_ortam(DATABASE_URL=SAHTE.format(host="127.0.0.1", ad="saglik_izi_dev")))
    assert r.returncode in (2, 4), _cikti(r)  # pytest.exit conftest içinde 4 (kullanım hatası) döndürebilir; sıfırdan farklı olmalı
    assert "DURDURULDU" in _cikti(r)
    assert "GIZLIPAROLA" not in _cikti(r)


def test_dev_adli_test_url_durdurur_ve_baglanti_denenmez():
    for ad in ("saglik_izi_dev", "saglik_izi"):
        r = _pytest_topla(_temiz_ortam(SAGLIK_IZI_TEST_DATABASE_URL=SAHTE.format(host="127.0.0.1", ad=ad)))
        c = _cikti(r)
        assert r.returncode in (2, 4), c
        assert "DURDURULDU" in c
        # Hiç bağlanılmadı: sahte uç (127.0.0.1:1) için bağlantı hatası görülmemeli.
        assert "OperationalError" not in c and "connection" not in c.lower() and "refused" not in c.lower()
        assert "GIZLIPAROLA" not in c


def test_oturum_test_veritabanina_bagli(db):
    assert db.execute(text("SELECT current_database()")).scalar().endswith("_test_dev")
