"""Y2/SHAP: yönlü açıklanabilirlik. İşaret ELLE belirlenmez; model çıktısıyla ve bağımsız bir hesapla doğrulanır."""
import numpy as np
import pandas as pd
import pytest
import xgboost as xgb

from ml import alt_skorlar as alt
from ml import tahmin
from ml.ozellikler import girdileri_yukle

KISILER = ["SNT-0045", "SNT-0082", "SNT-0101", "SNT-10051"]


def _satir(db, kisi, hedef, paket):
    girdi = girdileri_yukle(db, [kisi])[0]
    return pd.DataFrame([alt.ozellik_satiri(girdi, hedef)])[paket["ozellikler"]].astype(float)


@pytest.mark.parametrize("kisi", KISILER)
def test_shap_toplami_model_ciktisina_esit(db, kisi):
    """taban + Σ SHAP = modelin ham çıktısı (log-odds); sigmoid(ham çıktı) = predict_proba."""
    for hedef, kayit in tahmin.modelleri_yukle().items():
        paket = kayit["paket"]
        satir = _satir(db, kisi, hedef, paket)
        sv = np.asarray(kayit["aciklayici"].shap_values(satir), float).reshape(1, -1)[0]
        taban = float(np.asarray(kayit["aciklayici"].expected_value).reshape(-1)[0])
        ham = float(paket["model"].predict(satir, output_margin=True)[0])
        assert taban + sv.sum() == pytest.approx(ham, abs=1e-3), (kisi, hedef)
        p = float(paket["model"].predict_proba(satir)[:, 1][0])
        assert 1 / (1 + np.exp(-ham)) == pytest.approx(p, abs=1e-4)


@pytest.mark.parametrize("kisi", KISILER)
def test_shap_degerleri_xgboost_kendi_hesabiyla_ayni(db, kisi):
    """Bağımsız doğrulama: shap kütüphanesi ≡ XGBoost'un kendi pred_contribs (TreeSHAP) hesabı → işaretler de aynı."""
    for hedef, kayit in tahmin.modelleri_yukle().items():
        paket = kayit["paket"]
        satir = _satir(db, kisi, hedef, paket)
        sv = np.asarray(kayit["aciklayici"].shap_values(satir), float).reshape(1, -1)[0]
        katki = paket["model"].get_booster().predict(xgb.DMatrix(satir), pred_contribs=True)[0][:-1]
        assert np.allclose(sv, katki, atol=1e-4), (kisi, hedef)


@pytest.mark.parametrize("kisi", KISILER)
def test_yonlu_alan_yapisi_ve_isaret_tutarliligi(db, kisi):
    r = tahmin.analiz_et(db, kisi)
    ml = [h for h in r["hastalik_riskleri"] if h["ml_modeli"]]
    assert ml
    for h in ml:
        s = h["shap_faktorleri"]
        f = s["ilk_faktorler"]
        assert len(f) == 3
        assert [x["buyukluk"] for x in f] == sorted((x["buyukluk"] for x in f), reverse=True)    # en etkiliden başlar
        for x in f:
            assert x["yon"] == ("artirir" if x["katki_logit"] > 0 else "azaltir" if x["katki_logit"] < 0 else "etkisiz")
            assert x["buyukluk"] == pytest.approx(abs(x["katki_logit"]), abs=1e-4)
            assert 0 <= x["goreli_pay"] <= 100 and x["grup"] in "GPCM"
        assert "nedensel" in s["sinir_notu"].lower() or "nedensellik" in s["sinir_notu"].lower()
        # toplam_logit, modelin gerçek çıktısıyla uyumlu (tam toplam, yalnızca ilk 3 değil)
        assert 1 / (1 + np.exp(-s["toplam_logit"])) * 100 == pytest.approx(h["risk_ondalik"], abs=0.1)


def test_mevcut_api_alanlari_bozulmadi(db):
    r = tahmin.analiz_et(db, "SNT-0045")
    for alan in ("faktorler", "faktor_notu", "hastalik_riskleri", "sistemler", "saglik_izi_skoru", "m_ogrenildi"):
        assert alan in r
    h = r["hastalik_riskleri"][0]
    for alan in ("anahtar", "ad", "risk", "risk_ondalik", "duzey", "yontem", "ml_modeli", "ailesel_katki", "alt_skorlar"):
        assert alan in h
    kural = [x for x in r["hastalik_riskleri"] if x["yontem"] == "kural"]
    assert all("shap_faktorleri" not in x for x in kural)        # kural tabanlı gösterge için SHAP uydurulmaz


# ---------------- Paket 1: artıranlar / azaltanlar ve kanıta dayalı model notu ----------------
@pytest.mark.parametrize("kisi", KISILER)
def test_artiran_azaltan_listeleri_ve_toplam_uyumu(db, kisi):
    """artiranlar/azaltanlar aynı SHAP vektöründen gelir; taban + Σ(+) + Σ(−) = toplam_logit."""
    r = tahmin.analiz_et(db, kisi)
    for h in (x for x in r["hastalik_riskleri"] if x["ml_modeli"]):
        s = h["shap_faktorleri"]
        assert len(s["artiranlar"]) <= 3 and len(s["azaltanlar"]) <= 3
        assert all(f["yon"] == "artirir" and f["katki_logit"] > 0 for f in s["artiranlar"])
        assert all(f["yon"] == "azaltir" and f["katki_logit"] < 0 for f in s["azaltanlar"])
        for liste in (s["artiranlar"], s["azaltanlar"]):
            assert [f["buyukluk"] for f in liste] == sorted((f["buyukluk"] for f in liste), reverse=True)
        assert s["taban_logit"] + s["artiran_toplam_logit"] + s["azaltan_toplam_logit"] == pytest.approx(s["toplam_logit"], abs=2e-3)
        assert s["artiran_toplam_logit"] >= 0 >= s["azaltan_toplam_logit"]
        # ilk_faktorler (mutlak büyüklük) ile tutarlı: en büyük mutlak katkı, ilgili yöndeki listenin başında
        ilk = s["ilk_faktorler"][0]
        yonlu = s["artiranlar"] if ilk["yon"] == "artirir" else s["azaltanlar"]
        assert yonlu and yonlu[0]["ozellik"] == ilk["ozellik"]


def test_degerlendirme_kaniti_keyfi_esik_kullanmaz_ve_dosyadan_gelir(db):
    """Uyarı, ek değerlendirme dosyasındaki Brier/kat sonuçlarından türetilir; astım ve hipotiroidide işaretlenir, iyi modellerde değil."""
    r = {h["anahtar"]: h for h in tahmin.analiz_et(db, "SNT-0045")["hastalik_riskleri"]}
    for hedef in ("astim", "hipotiroidi"):
        k = r[hedef]["degerlendirme_kanit"]
        assert k["olasilik_bilgisi_kanitlanmadi"] is True and k["iyi_kat_sayisi"] < k["kat_sayisi"]
    for hedef in ("hipertansiyon", "diyabet", "kardiyovaskuler", "hiperlipidemi"):
        k = r[hedef]["degerlendirme_kanit"]
        assert k["olasilik_bilgisi_kanitlanmadi"] is False and k["iyi_kat_sayisi"] == k["kat_sayisi"]
        assert "kalibre edilmiş bir olasılık değildir" in k["not"]
    assert r["kolon"]["degerlendirme_kanit"] is None            # kural tabanlı gösterge: ML kanıtı uydurulmaz


def test_degerlendirme_dosyasi_yoksa_uyari_uretilmez(monkeypatch, tmp_path):
    monkeypatch.setattr(tahmin, "KANIT_DOSYASI", tmp_path / "yok.json")
    monkeypatch.setattr(tahmin, "_kanit_onbellek", None)
    assert tahmin._degerlendirme_kaniti("astim") is None
    monkeypatch.setattr(tahmin, "_kanit_onbellek", None)       # sonraki testler gerçek dosyayı yeniden okusun


# ---------------- Paket 1 düzeltmeleri: arayüz açıklama metinleri ----------------
def _app_js() -> str:
    from pathlib import Path
    return (Path(__file__).resolve().parents[2] / "frontend" / "js" / "app.js").read_text(encoding="utf-8")


def test_arayuz_p_aciklamasi_yapilandirmayla_uyumlu():
    """Arayüzdeki P skoru açıklaması (sabit metin) ml/yapilandirma.py ağırlıklarıyla birebir uyumlu olmalı; ağırlık değişirse test uyarır."""
    from ml import yapilandirma as cfg
    js = _app_js()
    virgul = lambda x: f"{x:.2f}".replace(".", ",")
    assert f"yaş (ağırlık {virgul(cfg.P_AGIRLIK['yas'])}; yaş/{cfg.YAS_TAVAN})" in js
    assert f"sigara kullanımı ({virgul(cfg.P_AGIRLIK['sigara'])})" in js
    assert f"BKİ ≥ {int(cfg.OBEZ_BKI)} ise 1; {virgul(cfg.P_AGIRLIK['obezite'])}" in js
    assert f"sayısı/{cfg.TANI_TAVAN}, en çok {cfg.TANI_TAVAN}; {virgul(cfg.P_AGIRLIK['tani_yuku'])}" in js
    assert abs(sum(cfg.P_AGIRLIK.values()) - 1.0) < 1e-9


def test_arayuz_shap_aciklamalari_var_ve_varsayilan_kapali():
    js = _app_js()
    for parca in ("Bu katkılar klinik bir kural değildir", "yüzde puan değildir", "log-odds = ln(p / (1 − p))",
                  "P skoru neyden oluşur?", "Bu hastaya ait bileşen değerleri şu an arayüze iletilmiyor"):
        assert parca in js, parca
    assert '<details class="shap-detay">' in js and 'shap-detay" open' not in js     # SHAP bölümü varsayılan KAPALI


def test_arayuz_p_bileseni_kaynakta_gercekten_var():
    """P açıklamasındaki bileşen adları ml/alt_skorlar.py p_skoru kaynağında bulunmalı (uydurma bileşen yok)."""
    import inspect
    from ml import alt_skorlar as alt
    kaynak = inspect.getsource(alt.p_skoru)
    for ad in ('"yas"', '"sigara"', '"obezite"', '"tani_yuku"'):
        assert ad in kaynak
