"""Aşama 6: hekim parolası kaynak kodda düz metin değil; ortam değişkeni/özet; başarısız giriş sınırlaması; gizli bilgi günlüğe yazılmaz."""
import logging
from pathlib import Path

import pytest

from app import kimlik, parola

ROOT = Path(__file__).resolve().parents[1]


def _giris(istemci, sicil="DR-1001", p="demo1234"):
    return istemci.post("/api/hekim/giris", json={"sicil": sicil, "parola": p})


def test_kaynak_kodda_duz_metin_parola_yok():
    for yol in (ROOT / "app" / "kimlik.py", ROOT / "app" / "parola.py", ROOT / "app" / "main.py"):
        assert "demo1234" not in yol.read_text(encoding="utf-8"), yol.name


def test_demo_girisi_calisir_ve_mevcut_akis_bozulmaz(istemci):
    r = _giris(istemci)
    assert r.status_code == 200
    j = r.json()
    assert j["token_type"] == "Bearer" and j["doktor"] and j["access_token"]
    assert istemci.get("/api/ben", headers={"Authorization": f"Bearer {j['access_token']}"}).json()["rol"] == "hekim"


def test_yanlis_parola_ve_bilinmeyen_sicil_ayni_yanit(istemci):
    a, b = _giris(istemci, p="yanlis"), _giris(istemci, sicil="DR-9999")
    assert a.status_code == b.status_code == 401 and a.json() == b.json()


def test_ortam_degiskeni_ozeti_kullanilir(istemci, monkeypatch):
    monkeypatch.setenv("SAGLIK_IZI_HEKIM_PAROLA_OZETI", parola.ozet_uret("baska-Parola-42"))
    assert _giris(istemci).status_code == 401                       # eski demo parolası artık geçersiz
    assert _giris(istemci, p="baska-Parola-42").status_code == 200


def test_duz_ortam_parolasi_bellekte_ozetlenir(istemci, monkeypatch):
    monkeypatch.setenv("SAGLIK_IZI_HEKIM_PAROLA", "yerel-Gelistirme-1")
    assert _giris(istemci, p="yerel-Gelistirme-1").status_code == 200
    assert _giris(istemci).status_code == 401


def test_uretim_modunda_ayar_yoksa_hekim_girisi_kapali(istemci, monkeypatch):
    monkeypatch.setenv("SAGLIK_IZI_ORTAM", "uretim")
    monkeypatch.delenv("SAGLIK_IZI_HEKIM_PAROLA_OZETI", raising=False)
    monkeypatch.delenv("SAGLIK_IZI_HEKIM_PAROLA", raising=False)
    assert kimlik.hekim_hesaplari() == {}
    assert _giris(istemci).status_code == 401                       # demo parolası üretimde GEÇMEZ


def test_ozet_dogrulama_ve_bozuk_bicim():
    o = parola.ozet_uret("abc12345")
    assert parola.dogrula("abc12345", o) and not parola.dogrula("abc12346", o)
    assert o != parola.ozet_uret("abc12345")                        # rastgele tuz
    for bozuk in ("", "x", "md5$1$aa$bb", "pbkdf2_sha256$x$zz$yy"):
        assert parola.dogrula("abc12345", bozuk) is False


def test_yineleme_owasp_alt_sinirinda_ve_eski_ozet_hala_gecerli():
    assert parola.YINELEME >= 600_000
    assert not parola.yenilenmeli(kimlik._DEMO_PAROLA_OZETI)
    eski = parola.ozet_uret("abc12345", yineleme=240_000)
    assert parola.dogrula("abc12345", eski)                         # biçim yinelemeyi sakladığı için eski özet çalışır
    assert parola.yenilenmeli(eski) and parola.yenilenmeli("bozuk")


def test_eski_ozetle_giriste_uyari_yazilir_parola_yazilmaz(istemci, monkeypatch, caplog):
    monkeypatch.setenv("SAGLIK_IZI_HEKIM_PAROLA_OZETI", parola.ozet_uret("Eski-Parola-77", yineleme=240_000))
    with caplog.at_level(logging.WARNING, logger="saglik_izi.kimlik"):
        assert _giris(istemci, p="Eski-Parola-77").status_code == 200
    assert "yenileyin" in caplog.text and "Eski-Parola-77" not in caplog.text and "DR-1001" not in caplog.text


def test_basarisiz_denemeler_kilitler_dogru_parola_da_reddedilir(istemci):
    for i in range(kimlik.SICIL_LIMITI):
        assert _giris(istemci, p=f"yanlis{i}").status_code == 401
    r = _giris(istemci, p="demo1234")                              # doğru parola, ama sicil kilitli
    assert r.status_code == 429 and int(r.headers["Retry-After"]) > 0


def test_kilit_suresi_dolunca_giris_yeniden_mumkun(istemci, monkeypatch):
    for i in range(kimlik.SICIL_LIMITI):
        _giris(istemci, p=f"yanlis{i}")
    assert _giris(istemci).status_code == 429
    gercek = kimlik.time.time
    monkeypatch.setattr(kimlik.time, "time", lambda: gercek() + kimlik.KILIT_SURESI + 5)
    assert _giris(istemci).status_code == 200


def test_basarili_giris_sayaci_sifirlar(istemci):
    for i in range(kimlik.SICIL_LIMITI - 1):
        _giris(istemci, p=f"yanlis{i}")
    assert _giris(istemci).status_code == 200
    for i in range(kimlik.SICIL_LIMITI - 1):
        assert _giris(istemci, p=f"yanlis{i}").status_code == 401   # sayaç baştan başladı, kilit yok


def test_baska_sicilin_denemeleri_istemci_limitine_kadar_serbest(istemci):
    for i in range(kimlik.SICIL_LIMITI + 2):
        assert _giris(istemci, sicil=f"DR-9{i:03d}", p="x").status_code == 401   # farklı sicil → sicil kilidi yok
    assert _giris(istemci).status_code == 200


def test_istemci_adresi_limiti_sicil_taramasini_durdurur(istemci):
    for i in range(kimlik.ISTEMCI_LIMITI):
        _giris(istemci, sicil=f"DR-8{i:03d}", p="x")
    assert _giris(istemci).status_code == 429                      # aynı istemciden 20 hata → hepsi kilitli


def test_gunluge_parola_ve_sicil_yazilmaz(istemci, caplog):
    with caplog.at_level(logging.WARNING, logger="saglik_izi.kimlik"):
        _giris(istemci, sicil="DR-1001", p="GizliDeneme-987")
    metin = caplog.text
    assert "başarısız" in metin and "GizliDeneme-987" not in metin and "DR-1001" not in metin


def test_edevlet_numara_taramasi_sinirlanir(istemci):
    for _ in range(kimlik.ISTEMCI_LIMITI):
        assert istemci.post("/mock/edevlet/authorize", json={"tc": "99999999999"}).status_code == 404
    assert istemci.post("/mock/edevlet/authorize", json={"tc": "00000000045"}).status_code == 429


def test_gecerli_edevlet_girisi_sayilmaz(istemci):
    for _ in range(kimlik.ISTEMCI_LIMITI + 5):
        assert istemci.post("/mock/edevlet/authorize", json={"tc": "00000000045"}).status_code == 200


def test_saglik_verisi_yanitlari_onbellege_alinmaz_ve_guvenlik_basliklari_var(istemci, bilet45):
    from tests.conftest import baslik
    yanitlar = [istemci.get("/mock/enabiz/fhir/Patient/SNT-0045", headers=baslik(bilet45)),
                istemci.get("/mock/enabiz/fhir/Condition?patient=SNT-0045"),              # biletsiz: 401
                istemci.get("/mock/enabiz/fhir/metadata"),
                istemci.get("/api/erisim/SNT-0045", headers=baslik(bilet45))]
    assert [r.status_code for r in yanitlar] == [200, 401, 200, 200]
    for r in yanitlar:
        assert r.headers["cache-control"] == "no-store"
        assert r.headers["x-content-type-options"] == "nosniff"
        assert r.headers["content-security-policy"] == "frame-ancestors 'none'"
    kok = istemci.get("/")
    assert kok.headers["x-content-type-options"] == "nosniff" and kok.headers.get("cache-control") != "no-store"
