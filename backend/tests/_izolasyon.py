"""Test veritabanı izolasyon doğrulaması (saf Python: app/veritabani import ETMEZ, bağlantı kurmaz).

Hata mesajları parola ve adres içermez; yalnızca veritabanı adı bildirilir.
"""
from sqlalchemy.engine import make_url

ENV_ADI = "SAGLIK_IZI_TEST_DATABASE_URL"
YASAK_ADLAR = {"saglik_izi_dev", "saglik_izi"}
IZINLI_HOSTLAR = {"localhost", "127.0.0.1", "::1"}


class IzolasyonHatasi(Exception):
    pass


def dogrula(url):
    """Geçerliyse None döner; değilse 'DURDURULDU:' ile başlayan IzolasyonHatasi fırlatır."""
    if not url or not str(url).strip():
        raise IzolasyonHatasi(f"DURDURULDU: {ENV_ADI} tanımlı değil; testler yalnızca açıkça tanımlanmış _test_dev veritabanında çalışır.")
    try:
        u = make_url(str(url).strip())
    except Exception:
        raise IzolasyonHatasi(f"DURDURULDU: {ENV_ADI} çözümlenemedi (adres biçimi geçersiz).") from None
    ad = u.database or ""
    if ad in YASAK_ADLAR:
        raise IzolasyonHatasi(f"DURDURULDU: '{ad}' geliştirme/ana veritabanıdır; testler orada çalışamaz.")
    if not ad.endswith("_test_dev"):
        raise IzolasyonHatasi(f"DURDURULDU: test veritabanı adı '_test_dev' ile bitmelidir, '{ad}' değil.")
    host = (u.host or "").lower()
    if host not in IZINLI_HOSTLAR:
        raise IzolasyonHatasi("DURDURULDU: test veritabanı yalnızca yerel makinede (localhost/127.0.0.1/::1) olabilir.")
    return None


test_url_dogrula = dogrula
