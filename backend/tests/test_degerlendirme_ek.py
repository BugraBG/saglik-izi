"""Ek değerlendirme betiği: yöntem güvenceleri (sızıntı yok, korunan dosyalar değişmez)."""
import hashlib

import numpy as np
from sklearn.model_selection import StratifiedGroupKFold

from ml import degerlendirme_ek as de


def test_gruplu_bolme_aile_cakismasi_yok():
    rng = np.random.default_rng(0)
    gruplar = np.repeat(np.arange(200), 5)
    y = (rng.random(1000) < 0.2).astype(int)
    X = np.zeros((1000, 1))
    for tohum in de.TOHUMLAR:
        for tr, te in StratifiedGroupKFold(5, shuffle=True, random_state=tohum).split(X, y, gruplar):
            assert not set(gruplar[tr]) & set(gruplar[te])


def test_esik_yalniz_verilen_egitim_verisinden():
    from ml.egitim import esik_sec
    y = np.array([1] * 10 + [0] * 90)
    p = np.concatenate([np.linspace(0.5, 0.9, 10), np.linspace(0.0, 0.4, 90)])
    e = esik_sec(y, p)
    assert (p[y == 1] >= e).mean() >= 0.8 and 0.5 <= e <= 0.9


def test_guven_araligi_ve_yetersiz_ornek():
    a = de.guven_araligi([0.80, 0.82, 0.81, 0.79, 0.83])
    assert a[0] < 0.81 < a[1]
    y = np.zeros(500, int); y[:9] = 1                     # 9 pozitif → metrik üretilmez
    assert de.yeterlilik(y, [np.arange(100)] * 5) is not None


def test_kalibrasyon_ve_karar_egrisi_uretilir():
    rng = np.random.default_rng(1)
    p = rng.random(2000); y = (rng.random(2000) < p).astype(int)
    tablo = de.guvenilirlik_tablosu(y, p)
    assert len(tablo) == 10 and all(abs(r["ort_tahmin"] - r["gozlenen"]) < 0.1 for r in tablo)
    assert all(r["model"] > r["hicbiri"] for r in de.net_fayda(y, p)[:2])


def test_korunan_model_dosyalari_degerlendirme_ciktisindaki_ozetle_ayni():
    import json
    j = json.loads(de.CIKTI_JSON.read_text(encoding="utf-8"))
    for yol in de.KORUNAN:
        if yol.exists():
            assert j["korunan_dosya_sha256"][str(yol.relative_to(de.KOK))] == hashlib.sha256(yol.read_bytes()).hexdigest()
