"""Parola özeti (hash) yardımcıları — yalnızca standart kütüphane (PBKDF2-HMAC-SHA256).

Biçim:  pbkdf2_sha256$<yineleme>$<tuz_hex>$<özet_hex>
Yeni özet üretmek için (parola ekrana yazılmaz, getpass ile sorulur):
    python -m app.parola
Üretilen satırı ortam değişkenine koyun:  SAGLIK_IZI_HEKIM_PAROLA_OZETI=pbkdf2_sha256$...

Bu, DEMO için yeterli bir önlemdir; gerçek hekim kimlik doğrulaması değildir (bkz. docs/oturum-guvenligi.md).
"""
import hashlib
import hmac
import secrets

ALGORITMA = "pbkdf2_sha256"
YINELEME = 600_000       # OWASP Password Storage Cheat Sheet: PBKDF2-HMAC-SHA256 için 600.000


def ozet_uret(parola: str, tuz: bytes | None = None, yineleme: int = YINELEME) -> str:
    tuz = tuz if tuz is not None else secrets.token_bytes(16)
    ozet = hashlib.pbkdf2_hmac("sha256", parola.encode("utf-8"), tuz, yineleme)
    return f"{ALGORITMA}${yineleme}${tuz.hex()}${ozet.hex()}"


def dogrula(parola: str, kayit: str) -> bool:
    """Sabit zamanlı karşılaştırma. Biçim bozuksa False (istisna fırlatmaz)."""
    try:
        alg, yineleme, tuz_hex, ozet_hex = kayit.split("$")
        if alg != ALGORITMA:
            return False
        beklenen = bytes.fromhex(ozet_hex)
        hesap = hashlib.pbkdf2_hmac("sha256", parola.encode("utf-8"), bytes.fromhex(tuz_hex), int(yineleme))
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(hesap, beklenen)


def yenilenmeli(kayit: str) -> bool:
    """Özet bugünkü ayardan zayıfsa (daha az yineleme ya da başka algoritma) True. Eski özet doğrulanmaya devam eder;
    yenisi `python -m app.parola` ile üretilir."""
    try:
        alg, yineleme, _, _ = kayit.split("$")
        return alg != ALGORITMA or int(yineleme) < YINELEME
    except (ValueError, TypeError, AttributeError):
        return True


if __name__ == "__main__":
    import getpass
    p1 = getpass.getpass("Yeni hekim parolası: ")
    if p1 != getpass.getpass("Tekrar: "):
        raise SystemExit("Parolalar eşleşmiyor.")
    if len(p1) < 8:
        raise SystemExit("En az 8 karakter olmalı.")
    print(f"SAGLIK_IZI_HEKIM_PAROLA_OZETI={ozet_uret(p1)}")
