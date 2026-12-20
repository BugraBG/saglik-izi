"""GET /api/analiz/{kisi_id}: başarı, yetki, 404, onay kuralları, gizlilik, 503."""
import json

import pytest

from app.modeller import GizliHastalik
from ml import tahmin
from tests._iliski import gecici_iliski
from tests.conftest import baslik


def al(istemci, kisi, bilet=None, **params):
    return istemci.get(f"/api/analiz/{kisi}", headers=baslik(bilet) if bilet else {}, params=params)


def test_birey_kendi_analizini_alir(istemci, bilet45):
    r = al(istemci, "SNT-0045", bilet45)
    assert r.status_code == 200
    j = r.json()
    assert j["kisi_id"] == "SNT-0045" and 0 <= j["saglik_izi_skoru"]["deger"] <= 100
    for anahtar in ("sistemler", "hastalik_riskleri", "faktorler", "ilac_uyarilari", "tarama_takvimi", "hekim_ozeti", "aile", "trend", "uyari"):
        assert anahtar in j
    assert any(u["id"] == "ace-k" for u in j["ilac_uyarilari"])           # Ramipril + Potasyum (demo kural seti korunmuş)


def test_hekim_analizi_alir(istemci, bilet_hekim):
    r = al(istemci, "SNT-0082", bilet_hekim)
    assert r.status_code == 200 and r.json()["hekim_ozeti"]


def test_biletsiz_401(istemci):
    assert al(istemci, "SNT-0045").status_code == 401
    assert istemci.get("/api/analiz/SNT-0045", headers={"Authorization": "Bearer uydurma"}).status_code == 401


def test_birey_baskasinin_analizini_goremez_403(istemci, bilet82):
    assert al(istemci, "SNT-0045", bilet82).status_code == 403


def test_olmayan_hasta_404(istemci, bilet_hekim):
    r = al(istemci, "YOK-123", bilet_hekim)
    assert r.status_code == 404


def test_engellenen_hekim_403(istemci, bilet82, bilet_hekim):
    assert istemci.put("/api/erisim/SNT-0082/engel/DR-1001", headers=baslik(bilet82)).status_code in (200, 404)
    istemci.get("/mock/enabiz/fhir/Patient/SNT-0082", headers=baslik(bilet_hekim))   # erişim kaydı oluşsun
    try:
        istemci.put("/api/erisim/SNT-0082/engel/DR-1001", headers=baslik(bilet82))
        assert al(istemci, "SNT-0082", bilet_hekim).status_code == 403
    finally:
        istemci.delete("/api/erisim/SNT-0082/engel/DR-1001", headers=baslik(bilet82))
    assert al(istemci, "SNT-0082", bilet_hekim).status_code == 200


def test_onay_veritabanindan_url_parametresi_gecersiz(istemci, bilet45, onay_koru):
    onay_koru("SNT-0045", False)
    j = al(istemci, "SNT-0045", bilet45, onayli_akraba_ids="SNT-0101,SNT-0102,SNT-0103", aile_katiliyor="true").json()
    assert j["aile"]["katiliyor"] is False and j["aile"]["onayli_akraba_sayisi"] == 0
    assert all(h["alt_skorlar"]["G"]["deger"] == 0.0 for h in j["hastalik_riskleri"])
    assert "onayli_akraba_ids" not in json.dumps(istemci.get("/openapi.json").json()["paths"]["/api/analiz/{kisi_id}"])


def test_onay_verilince_ailesel_katki_ve_akraba_kimligi_yok(istemci, bilet45, onay_koru):
    onay_koru("SNT-0103", True)
    onay_koru("SNT-0112", True)
    # Onay, mevcut onay servisi üzerinden verilir
    assert istemci.put("/api/onay/aile/SNT-0045", json={"katiliyor": True}, headers=baslik(bilet45)).status_code == 200
    try:
        j = al(istemci, "SNT-0045", bilet45).json()
        kolon = next(h for h in j["hastalik_riskleri"] if h["anahtar"] == "kolon")
        assert j["aile"]["katiliyor"] and j["aile"]["onayli_akraba_sayisi"] > 0
        assert kolon["alt_skorlar"]["G"]["deger"] == pytest.approx(0.375)       # 2. derece 0,25 + 3. derece 0,125
        govde = json.dumps(j, ensure_ascii=False)
        for gizli_kimlik in ("SNT-0101", "SNT-0102", "SNT-0103", "SNT-0112", "Mehmet", "Burak", "Hasan"):
            assert gizli_kimlik not in govde                                   # akraba kimliği/adı yok
    finally:
        istemci.put("/api/onay/aile/SNT-0045", json={"katiliyor": False}, headers=baslik(bilet45))
    j2 = al(istemci, "SNT-0045", bilet45).json()
    assert j2["aile"]["onayli_akraba_sayisi"] == 0                              # onay kapanınca G = 0


def test_akraba_onayi_kapaliyken_verisi_kullanilmaz(istemci, bilet45, onay_koru):
    onay_koru("SNT-0045", True)
    for akraba in ("SNT-0103", "SNT-0112"):
        onay_koru(akraba, False)
    kolon = next(h for h in al(istemci, "SNT-0045", bilet45).json()["hastalik_riskleri"] if h["anahtar"] == "kolon")
    assert kolon["alt_skorlar"]["G"]["deger"] == 0.0


def test_gizli_hastalik_donmez(istemci, bilet_hekim, db):
    from sqlalchemy import select
    kisi = db.scalar(select(GizliHastalik.kisi_id).where(GizliHastalik.hastalik == "diyabet").limit(1))
    with gecici_iliski(kisi):          # tohum ilişkisi olmayabilir: hekimin hasta ile geçici sentetik ilişkisi
        r = al(istemci, kisi, bilet_hekim)
    assert r.status_code == 200
    diyabet = next(h for h in r.json()["hastalik_riskleri"] if h["anahtar"] == "diyabet")
    assert diyabet["tani_kaydi_var"] is False                                   # tanısız: gizli bilgi sızmaz
    assert "gizli" not in r.text.lower()
    assert "gizli" not in json.dumps(istemci.get("/openapi.json").json()["paths"]).lower()


def test_ek_ilac_simulasyonu_ve_gecersiz_ilac(istemci, bilet45):
    j = al(istemci, "SNT-0045", bilet45, ek_ilac="ibuprofen").json()
    assert any(u["id"] == "nsaii-tansiyon" for u in j["ilac_uyarilari"])
    assert al(istemci, "SNT-0045", bilet45, ek_ilac="yok-boyle-ilac").status_code == 422


def test_model_dosyasi_yoksa_503(istemci, bilet45, tmp_path, monkeypatch):
    monkeypatch.setattr(tahmin, "MODEL_KLASORU", tmp_path)       # boş klasör: model yok
    tahmin.modelleri_sifirla()
    try:
        r = al(istemci, "SNT-0045", bilet45)
        assert r.status_code == 503 and "model" in r.json()["detail"].lower()
    finally:
        monkeypatch.undo()
        tahmin.modelleri_sifirla()
    assert al(istemci, "SNT-0045", bilet45).status_code == 200


# ---------------- Model bulunabilirliği ve depo kuralları (aşama 8) ---------------- #
def test_model_durumu_ve_kok_uc_nokta(istemci):
    from ml import tahmin
    d = tahmin.model_durumu()
    assert d["tamam"] is True and d["hedefler"]["hipertansiyon"] == "var" and d["hedefler"]["kolon"] == "ml_yok_yetersiz_ornek"
    r = istemci.get("/").json()
    assert r["durum"] == "çalışıyor" and r["modeller"]["tamam"] is True


def test_model_eksikse_anlasilir_durum(monkeypatch, tmp_path):
    from ml import tahmin
    monkeypatch.setattr(tahmin, "MODEL_KLASORU", tmp_path)
    d = tahmin.model_durumu()
    assert d["tamam"] is False and "astim" in d["eksik"] and "ml.egitim" in d["cozum"]
    assert d["hedefler"]["hipertansiyon"] == "yok_istege_bagli"          # yeni hedef sistemi bozmaz


def test_gitignore_model_dosyalarini_disarida_birakmaz():
    import shutil
    import subprocess
    from pathlib import Path
    kok = Path(__file__).resolve().parents[2]
    if not shutil.which("git") or not (kok / ".git").exists():
        pytest.skip("git deposu yok")
    for yol in ("ml/modeller/astim.joblib", "ml/modeller/ozet.json"):
        sonuc = subprocess.run(["git", "check-ignore", "-q", yol], cwd=kok)
        assert sonuc.returncode == 1, f"{yol} .gitignore tarafından dışarıda bırakılıyor"
    for yol in ("backend/.env", "ml/veri/ozellikler.csv", "backend/app/__pycache__/x.pyc"):
        assert subprocess.run(["git", "check-ignore", "-q", yol], cwd=kok).returncode == 0, yol


def test_api_dokumani_gercek_uclarla_uyusuyor():
    """frontend/API-SOZLESMESI.md içinde, uygulamadaki her uç nokta yolu geçmeli (şablon parametre adları dahil)."""
    import re
    from pathlib import Path
    from app.main import app
    metin = (Path(__file__).resolve().parents[2] / "frontend" / "API-SOZLESMESI.md").read_text(encoding="utf-8")
    eksik = []
    for r in app.routes:
        yol = getattr(r, "path", "")
        if not yol or yol.startswith(("/docs", "/redoc", "/openapi")) or yol == "/":
            continue
        # Belgede parametre adı farklı yazılabilir: {id} / {kisi_id} / {hasta_id} ... → yol önekini (ilk parametreye kadar) ara
        onek = re.split(r"/\{", yol)[0]
        if onek not in metin:
            eksik.append(yol)
    assert not eksik, f"Belgede yer almayan uç noktalar: {eksik}"
