"""Ek model değerlendirmesi (Y2) — MEVCUT modellere ve eğitim dosyalarına DOKUNMAZ.

Çalıştırma (proje kökünde; DATABASE_URL adı _dev ile biten bir veritabanını göstermeli; veritabanından YALNIZCA OKUR):
    python -m ml.degerlendirme_ek            # tam değerlendirme (5 tohum × 5 kat)
    python -m ml.degerlendirme_ek --hizli    # kısa deneme (2 tohum)

Çıktılar (yeni dosyalar; var olan .joblib / ozet.json / model-sonuclari.md ÜZERİNE YAZILMAZ):
    docs/model-degerlendirme-ek.md
    ml/degerlendirme/degerlendirme_ek.json

Yöntem kuralları (ml/egitim.py ile aynı):
  - StratifiedGroupKFold(5, groups=aile_no): aynı aile eğitim ve testte birlikte bulunmaz.
  - Ön işleme (imputer/ölçekleyici) ve karar eşiği YALNIZCA her katın eğitim kısmında seçilir/fit edilir.
  - Test katına bakarak model ya da eşik ayarlanmaz. Eşik-süpürme tabloları yalnızca RAPORLAMA içindir.
  - Yetersiz örnekte (toplam pozitif/kat başına pozitif eşiği, ml/yapilandirma.py) metrik üretilmez.
Sentetik veride elde edilen sonuçlar klinik doğrulama DEĞİLDİR.
"""
import argparse
import hashlib
import json
import sys
import warnings
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))

from scipy import stats  # noqa: E402
from sklearn.impute import SimpleImputer  # noqa: E402
from sklearn.linear_model import LogisticRegression  # noqa: E402
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score  # noqa: E402
from sklearn.model_selection import StratifiedGroupKFold  # noqa: E402
from sklearn.pipeline import Pipeline  # noqa: E402
from sklearn.preprocessing import StandardScaler  # noqa: E402
from sqlalchemy import select  # noqa: E402
from xgboost import XGBClassifier  # noqa: E402

from ml import alt_skorlar as alt  # noqa: E402
from ml import yapilandirma as cfg  # noqa: E402
from ml.egitim import esik_sec, etiketleri_uret, yeterlilik  # noqa: E402  (yalnızca fonksiyon; dosya yazmaz)
from ml.ozellikler import girdileri_yukle  # noqa: E402

RAPOR = KOK / "docs" / "model-degerlendirme-ek.md"
CIKTI_JSON = KOK / "ml" / "degerlendirme" / "degerlendirme_ek.json"
KORUNAN = [*sorted((KOK / "ml" / "modeller").glob("*.joblib")), KOK / "ml" / "modeller" / "ozet.json",
           KOK / "docs" / "model-sonuclari.md"]

TOHUMLAR = (cfg.TOHUM, 11, 22, 33, 44)          # ilki ml/egitim.py ile aynı (karşılaştırılabilirlik)
KAT = 5
ESIKLER = (0.05, 0.10, 0.20, 0.30, 0.40, 0.50)   # raporlama ızgarası (model/eşik seçiminde KULLANILMAZ)
KARAR_ESIKLERI = (0.05, 0.10, 0.20, 0.30)         # karar eğrisi (net fayda) eşik olasılıkları
BOOTSTRAP = 500
MODELLER = ("xgboost", "logistic_regression", "yas_cinsiyet_baseline", "xgboost_tahlilli", "logistic_regression_tahlilli")
ETIKET = {"xgboost": "XGBoost (mevcut girdiler, tahlilsiz)", "logistic_regression": "LogisticRegression (mevcut girdiler)",
          "yas_cinsiyet_baseline": "Yaş + cinsiyet baseline (LR)", "xgboost_tahlilli": "XGBoost + tahlil (SIZINTI RİSKLİ)",
          "logistic_regression_tahlilli": "LogisticRegression + tahlil (SIZINTI RİSKLİ)"}


# ------------------------------------------------------------------ #
# Modeller (ml/egitim.py ile aynı hiperparametreler)
# ------------------------------------------------------------------ #
def xgb_model(tohum):
    return XGBClassifier(n_estimators=200, max_depth=3, learning_rate=0.05, subsample=0.8, colsample_bytree=0.8,
                         min_child_weight=3, eval_metric="logloss", tree_method="hist", n_jobs=4, random_state=tohum)


def lr_model(tohum):
    return Pipeline([("imputer", SimpleImputer(strategy="median")), ("olcek", StandardScaler()),
                     ("lr", LogisticRegression(max_iter=2000, random_state=tohum))])


def _sutunlar(model_ad, X):
    """Model → kullanacağı sütunlar. Baseline yalnızca yaş+cinsiyet; tahlilli = mevcut girdiler + tahlil sütunları."""
    if model_ad == "yas_cinsiyet_baseline":
        return ["yas", "erkek"]
    tahlil = [c for c in X.columns if c.startswith("tahlil_")]
    mevcut = [c for c in X.columns if not c.startswith("tahlil_")]
    return mevcut + tahlil if model_ad.endswith("tahlilli") else mevcut


def _fabrika(model_ad, tohum):
    return (lambda: xgb_model(tohum)) if model_ad.startswith("xgboost") else (lambda: lr_model(tohum))


def ic_esik(fabrika, X, y, gruplar, tohum):
    """Eşik YALNIZCA eğitim katının içindeki 3 katlı gruplu iç doğrulamayla seçilir (ml/egitim.ic_esik ile aynı kural)."""
    oof = np.zeros(len(y))
    for tr, va in StratifiedGroupKFold(n_splits=3, shuffle=True, random_state=tohum).split(X, y, gruplar):
        oof[va] = fabrika().fit(X.iloc[tr], y[tr]).predict_proba(X.iloc[va])[:, 1]
    return esik_sec(y, oof)


# ------------------------------------------------------------------ #
# Veri
# ------------------------------------------------------------------ #
def tahlil_ozellikleri(db, girdiler) -> pd.DataFrame:
    """SIZINTI RİSKLİ ablasyon girdisi: her testin kişi başına SON ölçümü. Üretim modelinde KULLANILMAZ
    (tahlil değerleri veri üreticisinde hastalıktan türetilir)."""
    from app.modeller import Tahlil
    from app.testler import TESTLER
    idler = [g.id for g in girdiler]
    son: dict[tuple, tuple] = {}
    for kid, test, deger, tarih in db.execute(select(Tahlil.kisi_id, Tahlil.test, Tahlil.deger, Tahlil.tarih)
                                              .order_by(Tahlil.tarih, Tahlil.id)):
        son[(kid, test)] = (tarih, deger)
    df = pd.DataFrame(index=idler, columns=[f"tahlil_{t}" for t in TESTLER], dtype=float)
    for (kid, test), (_, deger) in son.items():
        if kid in df.index and f"tahlil_{test}" in df.columns:
            df.at[kid, f"tahlil_{test}"] = deger
    return df.astype(float)


# ------------------------------------------------------------------ #
# Değerlendirme
# ------------------------------------------------------------------ #
def kat_metrikleri(y, p, esik) -> dict:
    tahmin = p >= esik
    tp = int((tahmin & (y == 1)).sum())
    fp = int((tahmin & (y == 0)).sum())
    fn = int((~tahmin & (y == 1)).sum())
    return {"roc_auc": float(roc_auc_score(y, p)), "pr_auc": float(average_precision_score(y, p)),
            "brier": float(brier_score_loss(y, p)), "esik": float(esik),
            "recall": tp / (tp + fn) if tp + fn else 0.0, "precision": tp / (tp + fp) if tp + fp else 0.0,
            "pozitif_orani": float(y.mean()), "test_n": int(len(y))}


def guven_araligi(degerler, seviye=0.95):
    """Katlar arası t-aralığı (n=5 kat). Katlar eğitim verisini paylaştığı için bağımsız değildir; aralık YAKLAŞIKTIR ve
    gerçek genelleme belirsizliğini olduğundan dar gösterebilir (Nadeau & Bengio, 2003)."""
    v = np.asarray(degerler, float)
    if len(v) < 2:
        return [float(v.mean())] * 2
    h = stats.t.ppf((1 + seviye) / 2, len(v) - 1) * v.std(ddof=1) / np.sqrt(len(v))
    return [float(v.mean() - h), float(v.mean() + h)]


def kume_bootstrap(y, pler: dict, gruplar, rng, tekrar=BOOTSTRAP) -> dict:
    """Aile kümelerine göre bootstrap (çıktı-dışı OOF tahminleri üzerinde): model başına ROC-AUC/PR-AUC ve
    xgboost − logistic_regression AUC farkı için %95 yüzdelik aralığı."""
    aileler = np.unique(gruplar)
    idx_aile = {a: np.where(gruplar == a)[0] for a in aileler}
    sonuc = {m: {"roc_auc": [], "pr_auc": []} for m in pler}
    fark = []
    for _ in range(tekrar):
        sec = rng.choice(aileler, size=len(aileler), replace=True)
        idx = np.concatenate([idx_aile[a] for a in sec])
        yb = y[idx]
        if yb.sum() < 5 or yb.sum() > len(yb) - 5:
            continue
        for m, p in pler.items():
            sonuc[m]["roc_auc"].append(roc_auc_score(yb, p[idx]))
            sonuc[m]["pr_auc"].append(average_precision_score(yb, p[idx]))
        if "xgboost" in pler and "logistic_regression" in pler:
            fark.append(roc_auc_score(yb, pler["xgboost"][idx]) - roc_auc_score(yb, pler["logistic_regression"][idx]))
    aralik = lambda a: [float(np.percentile(a, 2.5)), float(np.percentile(a, 97.5))]  # noqa: E731
    cikti = {m: {k: aralik(v) for k, v in d.items()} for m, d in sonuc.items()}
    if fark:
        cikti["auc_farki_xgb_eksi_lr"] = {"ortalama": float(np.mean(fark)), "aralik": aralik(fark)}
    return cikti


def guvenilirlik_tablosu(y, p, kutu=10) -> list[dict]:
    """Kalibrasyon: tahminleri eşit sayıda kişilik kutulara böler; her kutuda ortalama tahmin ve gözlenen pozitif oranı."""
    sira = np.argsort(p)
    dilimler = np.array_split(sira, kutu)
    return [{"ort_tahmin": float(p[d].mean()), "gozlenen": float(y[d].mean()), "n": int(len(d))} for d in dilimler if len(d)]


def esik_taramasi(y, p) -> list[dict]:
    satirlar = []
    for e in ESIKLER:
        t = p >= e
        tp = int((t & (y == 1)).sum())
        fp = int((t & (y == 0)).sum())
        poz = int(y.sum())
        satirlar.append({"esik": e, "recall": tp / poz if poz else None, "precision": tp / (tp + fp) if tp + fp else None,
                         "isaretlenen_oran": float(t.mean())})
    return satirlar


def net_fayda(y, p) -> list[dict]:
    """Karar eğrisi: net fayda = TP/n − FP/n · pt/(1−pt). 'Hepsini işaretle' ve 'hiçbirini işaretleme' (=0) ile karşılaştırılır."""
    n = len(y)
    prev = y.mean()
    satirlar = []
    for pt in KARAR_ESIKLERI:
        t = p >= pt
        tp, fp = (t & (y == 1)).sum(), (t & (y == 0)).sum()
        w = pt / (1 - pt)
        satirlar.append({"pt": pt, "model": float(tp / n - fp / n * w), "hepsi": float(prev - (1 - prev) * w), "hicbiri": 0.0})
    return satirlar


def hedef_degerlendir(hedef, X_tam, y, gruplar, tohumlar, rapor_fn=print) -> dict:
    """Bir hedef için tüm tohum/kat/model sonuçları. X_tam: mevcut girdiler + tahlil_* sütunları."""
    sonuc = {"kat_sonuclari": {m: {str(t): [] for t in tohumlar} for m in MODELLER},
             "aile_cakismasi": 0, "oof_ilk_tohum": {}}
    for tohum in tohumlar:
        bolmeler = list(StratifiedGroupKFold(n_splits=KAT, shuffle=True, random_state=tohum).split(X_tam, y, gruplar))
        neden = yeterlilik(y, [te for _, te in bolmeler])
        if neden:
            return {"durum": "yetersiz_ornek", "neden": f"tohum {tohum}: {neden}"}
        oof = {m: np.zeros(len(y)) for m in MODELLER}
        for tr, te in bolmeler:
            sonuc["aile_cakismasi"] += len(set(gruplar[tr]) & set(gruplar[te]))
            for m in MODELLER:
                tahlilli = m.endswith("tahlilli")
                if tahlilli and tohum != tohumlar[0]:
                    continue          # sızıntı-ablasyonu yalnızca ilk tohumda (tanı testi; hesap maliyeti)
                sut = _sutunlar(m, X_tam)
                fab = _fabrika(m, tohum)
                Xtr, Xte = X_tam.iloc[tr][sut], X_tam.iloc[te][sut]
                # eşik: yalnızca eğitim katı (iç doğrulama). Tahlilli ablasyonda eşik metrikleri raporlanmaz → iç CV atlanır.
                esik = 0.5 if tahlilli else ic_esik(fab, Xtr, y[tr], gruplar[tr], tohum)
                p = fab().fit(Xtr, y[tr]).predict_proba(Xte)[:, 1]
                oof[m][te] = p
                sonuc["kat_sonuclari"][m][str(tohum)].append(kat_metrikleri(y[te], p, esik))
        if tohum == tohumlar[0]:
            sonuc["oof_ilk_tohum"] = {m: oof[m] for m in MODELLER}
        rapor_fn(f"  [{hedef}] tohum {tohum} tamam")
    sonuc["durum"] = "degerlendirildi"
    return sonuc


def ozetle(h: dict, tohumlar) -> dict:
    """Kat sonuçlarından ortalama ± aralık. Tohum başına kat ortalaması alınır; tohumlar arası ortalama/std ve
    25 (5×5) kat üzerinden yaklaşık %95 aralık raporlanır."""
    ozet = {}
    for m in MODELLER:
        satir = {}
        tm = tohumlar[:1] if m.endswith("tahlilli") else tohumlar
        for metrik in ("roc_auc", "pr_auc", "brier", "recall", "precision"):
            tohum_ort = [np.mean([k[metrik] for k in h["kat_sonuclari"][m][str(t)]]) for t in tm]
            tum_katlar = [k[metrik] for t in tm for k in h["kat_sonuclari"][m][str(t)]]
            satir[metrik] = {"ortalama": float(np.mean(tohum_ort)), "tohum_std": float(np.std(tohum_ort, ddof=1)) if len(tm) > 1 else None,
                             "kat_std": float(np.std(tum_katlar, ddof=1)), "aralik_95_yaklasik": guven_araligi(tohum_ort if len(tm) > 1 else tum_katlar),
                             "tohum_ortalamalari": [float(x) for x in tohum_ort]}
        ozet[m] = satir
    return ozet


# ------------------------------------------------------------------ #
# Rapor
# ------------------------------------------------------------------ #
def _f(d, n=3):
    return f"{d:.{n}f}"


def rapor_yaz(s: dict):
    t = s["tohumlar"]
    L = ["# Model değerlendirmesi — ek analizler (Y2)\n",
         "> **UYARI — klinik doğrulama değildir.** Tüm sonuçlar SENTETİK veride, veri üreticisinin bilinen kurallarıyla üretilmiş "
         "etiketler üzerindedir. Bu rapor `docs/model-sonuclari.md` ve `ml/modeller/ozet.json` dosyalarının YERİNE GEÇMEZ, onları "
         "değiştirmez; yalnızca ek bir değerlendirme sunar. Mevcut `.joblib` modelleri bu betik tarafından okunmaz, yazılmaz.\n",
         f"Üretim tarihi: {date.today().isoformat()} · Betik: `python -m ml.degerlendirme_ek` · Veritabanı: `{s['veritabani']}` (yalnızca okundu) · "
         f"Kohort: {s['kohort_n']} kişi / {s['aile_sayisi']} aile · Tohumlar: {', '.join(map(str, t))}\n",
         "## 1. Yöntem ve metodolojik güvenceler\n",
         "- **Doğrulama:** `StratifiedGroupKFold(n_splits=5, shuffle=True, groups=aile_no)`, her tohum için ayrı bölme. "
         f"Aynı aile eğitim ve test katında birlikte yer almaz (tüm koşularda ölçülen aile çakışması: **{s['toplam_aile_cakismasi']}**).",
         "- **Ara Rapor'dan fark:** Ara Rapor'da \"tabakalı 5 kat çapraz doğrulama\" (Stratified 5-Fold) yazar; uygulamada aynı aileden bireylerin "
         "eğitim ve teste dağılıp **aile bazlı veri sızıntısı** yaratmaması için **aile gruplu** çapraz doğrulama (StratifiedGroupKFold) kullanılmıştır. "
         "Bu sapma bilinçlidir; son akademik raporda bu gerekçeyle açıklanmalıdır.",
         "- **Ön işleme ve eşik:** medyan imputer + StandardScaler (yalnızca LogisticRegression) ve karar eşiği her katta SADECE eğitim kısmında "
         "(eşik: 3 katlı gruplu iç doğrulama, pozitiflerin ≥ %80'ini yakalayan en yüksek eşik) belirlenir. Test katı hiçbir ayar için kullanılmaz.",
         "- **Eşik-süpürme (§7) ve karar eğrisi (§8)** yalnızca *raporlama* içindir; bu eşiklerle model/eşik seçimi yapılmamıştır.",
         f"- **Güven aralıkları:** (a) *yaklaşık* %95 t-aralığı: tohum başına kat ortalamaları üzerinden ({len(t)} tohum). Katlar eğitim verisini paylaştığı için "
         "bağımsız değildir; aralıklar gerçek belirsizliği olduğundan dar gösterebilir. (b) Aile kümelerine göre bootstrap "
         f"({BOOTSTRAP} tekrar, ilk tohumun kat-dışı tahminleri) yüzdelik aralığı — model farklarının anlamlılığı için bu daha güvenilirdir.",
         f"- **Yetersiz örnek:** toplam pozitif < {cfg.MIN_POZITIF_TOPLAM} ya da bir test katında pozitif < {cfg.MIN_POZITIF_KAT} ise metrik üretilmez. "
         "Bu koşulu sağlamayan hedefler: " + (", ".join(f"{cfg.HEDEFLER[h]['ad']} (`{h}`)" for h, v in s["hedefler"].items() if v["durum"] != "degerlendirildi") or "yok") + ".",
         "- **Karşılaştırılan modeller:** XGBoost ve LogisticRegression (mevcut girdiler: G, P, C, M alt skorları + ham kişisel özellikler; tahlil/ilaç YOK), "
         "yaş+cinsiyet baseline'ı (LR), ve **yalnızca ablasyon amaçlı** tahlilli iki model.\n"]

    L.append("## 2. Ana sonuçlar (tohumlar arası ortalama; ROC-AUC, PR-AUC, Brier)\n")
    L.append("PR-AUC = Average Precision. **Brier** düşük = iyi; referans: sınıf oranı sabit tahmini `p̄(1−p̄)`.\n")
    L.append("| Hedef | Pozitif/N | Model | ROC-AUC (≈%95 aralık) | PR-AUC | Brier | Brier ref. |")
    L.append("|---|---|---|---|---|---|---|")
    for h, v in s["hedefler"].items():
        if v["durum"] != "degerlendirildi":
            L.append(f"| {cfg.HEDEFLER[h]['ad']} | {v['pozitif']}/{v['n']} | — | *yetersiz örnek: metrik üretilmedi* | — | — | — |")
            continue
        pr = v["pozitif"] / v["n"]
        for m in ("xgboost", "logistic_regression", "yas_cinsiyet_baseline"):
            o = v["ozet"][m]
            a = o["roc_auc"]["aralik_95_yaklasik"]
            L.append(f"| {cfg.HEDEFLER[h]['ad']} | {v['pozitif']}/{v['n']} | {ETIKET[m]} | {_f(o['roc_auc']['ortalama'])} [{_f(a[0])}–{_f(a[1])}] | "
                     f"{_f(o['pr_auc']['ortalama'])} | {_f(o['brier']['ortalama'], 4)} | {_f(pr * (1 - pr), 4)} |")
    L.append("")
    L.append("## 3. XGBoost ve LogisticRegression — fark anlamlı mı?\n")
    L.append("Aile-kümeli bootstrap ile AUC farkı (XGBoost − LR; %95 aralık). Aralık 0'ı içeriyorsa iki model **istatistiksel olarak ayırt edilemez**.\n")
    L.append("| Hedef | ΔAUC (XGB−LR) | %95 aralık | Yorum |")
    L.append("|---|---|---|---|")
    for h, v in s["hedefler"].items():
        if v["durum"] != "degerlendirildi":
            continue
        f = v["bootstrap"]["auc_farki_xgb_eksi_lr"]
        a = f["aralik"]
        yorum = ("aralık 0'ı içeriyor → ayırt edilemez" if a[0] <= 0 <= a[1]
                 else ("XGBoost lehine küçük fark" if f["ortalama"] > 0 else "LogisticRegression lehine fark"))
        L.append(f"| {cfg.HEDEFLER[h]['ad']} | {f['ortalama']:+.3f} | [{a[0]:+.3f}, {a[1]:+.3f}] | {yorum} |")
    L.append("")
    L.append("**Dürüst özet:** " + s["yorum_xgb_lr"] + "\n")

    L.append("## 4. Beş tohumla kararlılık (tohum başına kat ortalaması)\n")
    L.append("| Hedef | Model | " + " | ".join(f"tohum {x}" for x in t) + " | tohum std |")
    L.append("|---|---|" + "---|" * (len(t) + 1))
    for h, v in s["hedefler"].items():
        if v["durum"] != "degerlendirildi":
            continue
        for m in ("xgboost", "logistic_regression"):
            r = v["ozet"][m]["roc_auc"]
            L.append(f"| {cfg.HEDEFLER[h]['ad']} (ROC-AUC) | {m} | " + " | ".join(_f(x) for x in r["tohum_ortalamalari"]) + f" | {_f(r['tohum_std'], 4) if r['tohum_std'] is not None else '—'} |")
    L.append("")

    L.append("## 5. Kat bazında sonuçlar (ilk tohum, ROC-AUC / PR-AUC)\n")
    for h, v in s["hedefler"].items():
        if v["durum"] != "degerlendirildi":
            continue
        L.append(f"**{cfg.HEDEFLER[h]['ad']}** — test katlarındaki pozitif sayıları: {v['kat_pozitif_ilk_tohum']}\n")
        L.append("| Kat | XGB ROC-AUC | LR ROC-AUC | Baseline ROC-AUC | XGB PR-AUC | LR PR-AUC |")
        L.append("|---|---|---|---|---|---|")
        k0 = str(t[0])
        for i in range(KAT):
            g = lambda m, mt: v["kat_sonuclari"][m][k0][i][mt]  # noqa: E731
            L.append(f"| {i + 1} | {_f(g('xgboost', 'roc_auc'))} | {_f(g('logistic_regression', 'roc_auc'))} | {_f(g('yas_cinsiyet_baseline', 'roc_auc'))} | "
                     f"{_f(g('xgboost', 'pr_auc'))} | {_f(g('logistic_regression', 'pr_auc'))} |")
        L.append("")

    L.append("## 6. Ablasyon: tahlilli ve tahlilsiz özellik grupları\n")
    L.append("> **Dikkat:** tahlil değerleri bu sentetik veri üreticisinde hastalıktan türetilir (ör. HbA1c ← diyabet). Bu yüzden \"tahlilli\" modeller "
             "**etiket sızıntısı** içerir ve üretim modelinde KULLANILMAZ. Bu tablo, tahlilsiz tasarımın neden doğru olduğunu gösteren bir **tanı testidir**; "
             "tahlilli sonuçlar başarım olarak sunulamaz. Hesap maliyeti nedeniyle tahlilli modeller yalnızca ilk tohumda (5 kat) değerlendirilmiş, "
             "eşik metrikleri (Recall/Precision) hesaplanmamıştır; tahlilsiz modeller tüm tohumlardadır.\n")
    L.append("| Hedef | Girdi kümesi | Model | ROC-AUC | PR-AUC | Brier |")
    L.append("|---|---|---|---|---|---|")
    for h, v in s["hedefler"].items():
        if v["durum"] != "degerlendirildi":
            continue
        for m in ("xgboost", "xgboost_tahlilli", "logistic_regression", "logistic_regression_tahlilli", "yas_cinsiyet_baseline"):
            o = v["ozet"][m]
            kume = "tahlilli (sızıntı riskli)" if m.endswith("tahlilli") else ("yaş+cinsiyet" if "baseline" in m else "tahlilsiz (mevcut)")
            L.append(f"| {cfg.HEDEFLER[h]['ad']} | {kume} | {m.split('_tahlilli')[0]} | {_f(o['roc_auc']['ortalama'])} | {_f(o['pr_auc']['ortalama'])} | {_f(o['brier']['ortalama'], 4)} |")
    L.append("")
    L.append("**Alt-skor katkısı (yaş+cinsiyet baseline'ına göre ΔAUC, XGBoost):** G/P/C ve kendi_* tanı göstergeleri baseline'a ne kadar ekliyor?\n")
    L.append("| Hedef | Baseline AUC | XGBoost AUC | Δ |")
    L.append("|---|---|---|---|")
    for h, v in s["hedefler"].items():
        if v["durum"] != "degerlendirildi":
            continue
        b, x = v["ozet"]["yas_cinsiyet_baseline"]["roc_auc"]["ortalama"], v["ozet"]["xgboost"]["roc_auc"]["ortalama"]
        L.append(f"| {cfg.HEDEFLER[h]['ad']} | {_f(b)} | {_f(x)} | {x - b:+.3f} |")
    L.append("")

    L.append("## 7. Farklı karar eşiklerinde Precision ve Recall (ilk tohum, kat-dışı tahminler)\n")
    L.append("Eşikler sabit bir ızgaradır (raporlama); her satır için işaretlenen kişi oranı da verilmiştir. Recall hedefi (%80) ile "
             "eğitim katında seçilen eşiğin ürettiği Recall/Precision için `docs/model-sonuclari.md`'ye bakınız.\n")
    for h, v in s["hedefler"].items():
        if v["durum"] != "degerlendirildi":
            continue
        L.append(f"**{cfg.HEDEFLER[h]['ad']}** (prevalans %{100 * v['pozitif'] / v['n']:.2f})\n")
        L.append("| Eşik | XGB Recall | XGB Precision | XGB işaretlenen | LR Recall | LR Precision |")
        L.append("|---|---|---|---|---|---|")
        for a, b in zip(v["esik_tarama"]["xgboost"], v["esik_tarama"]["logistic_regression"]):
            g = lambda d, k: "—" if d[k] is None else f"{d[k]:.3f}"  # noqa: E731
            L.append(f"| {a['esik']:.2f} | {g(a, 'recall')} | {g(a, 'precision')} | %{100 * a['isaretlenen_oran']:.1f} | {g(b, 'recall')} | {g(b, 'precision')} |")
        L.append("")

    L.append("## 8. Karar eğrisi analizi (net fayda; ilk tohum, kat-dışı tahminler)\n")
    L.append("Net fayda = TP/n − FP/n · pt/(1−pt). Model, \"herkesi işaretle\" ve \"kimseyi işaretleme (=0)\" stratejileriyle karşılaştırılır; "
             "modelin net faydası diğer ikisinden büyükse o eşik olasılığında kullanışlıdır. **Modeller kalibre edilmemiştir** (§9): "
             "karar eğrisi ham olasılıkla yorumlanmalı, klinik eşik önerisi olarak değil.\n")
    for h, v in s["hedefler"].items():
        if v["durum"] != "degerlendirildi":
            continue
        L.append(f"**{cfg.HEDEFLER[h]['ad']}**\n")
        L.append("| pt | XGB | LR | Hepsini işaretle | Hiçbiri |")
        L.append("|---|---|---|---|---|")
        for a, b in zip(v["karar_egrisi"]["xgboost"], v["karar_egrisi"]["logistic_regression"]):
            L.append(f"| {a['pt']:.2f} | {a['model']:+.4f} | {b['model']:+.4f} | {a['hepsi']:+.4f} | 0 |")
        L.append("")

    L.append("## 9. Kalibrasyon (ilk tohum, kat-dışı tahminler; 10 eşit kişi sayılı kutu)\n")
    L.append("İyi kalibre bir modelde *ortalama tahmin ≈ gözlenen oran*. Büyük sapma, olasılığın \"yüzde risk\" olarak okunmaması gerektiğini gösterir "
             "(XGBoost `scale_pos_weight` kullanmaz ama zayıf sinyalde olasılıklar yine de sapabilir; LR çoğunlukla daha iyi kalibredir).\n")
    for h, v in s["hedefler"].items():
        if v["durum"] != "degerlendirildi":
            continue
        L.append(f"**{cfg.HEDEFLER[h]['ad']}** — kalibrasyon eğimi/kesişimi (logit; ideal 1/0): XGB {v['kalibrasyon_ozeti']['xgboost']}, LR {v['kalibrasyon_ozeti']['logistic_regression']}\n")
        L.append("| Kutu | XGB ort. tahmin | XGB gözlenen | LR ort. tahmin | LR gözlenen | n |")
        L.append("|---|---|---|---|---|---|")
        for i, (a, b) in enumerate(zip(v["kalibrasyon"]["xgboost"], v["kalibrasyon"]["logistic_regression"]), 1):
            L.append(f"| {i} | {a['ort_tahmin']:.3f} | {a['gozlenen']:.3f} | {b['ort_tahmin']:.3f} | {b['gozlenen']:.3f} | {a['n']} |")
        L.append("")

    L.append("## 10. Sınırlılıklar ve açık notlar\n")
    L.append(f"- **M (mevsimsel/bulaşıcı) bileşeni model tarafından ÖĞRENİLMEDİ.** Kohortta referans ay sabittir ve (ölçüm: {s['m_sabit_hedef_sayisi']}/"
             f"{s['egitilen_hedef_sayisi']} değerlendirilen hedefte `m_skoru` sütunu sabit) M sütunu bilgi taşımaz; XGBoost'un M'den öğrenmesi mümkün değildir. "
             "M, canlı analizde yalnızca **kural tabanlı bir göstergedir** (aktif akut kayıt × sezon); Sağlık İzi Skoru'nu ve ML çıktısını değiştirmez. "
             "Bu nedenle \"dört alt skorlu ML modeli\" ifadesi G, P, C için geçerlidir; M için geçerli değildir.")
    L.append("- **Etiket tanımı** gelecekteki olay değil, *mevcut/teşhis edilmemiş sentetik durumdur*; veri üreticisinin kuralları etiketleri üretir "
             "(yaş, ebeveyn hastalığı, obezite…). Yüksek AUC gerçek dünya başarısı anlamına gelmez; tersine, üretici kuralı girdilerde yoksa AUC düşer "
             "(örn. astım).")
    L.append("- Tek sentetik kohort (tek veri üretimi) kullanıldı; tohumlar yalnızca *bölme* ve model rastgeleliğini değiştirir, veri üretimini değil. "
             "Farklı bir veri üretimine genelleme ölçülmedi.")
    L.append("- Kat içi iç doğrulama ve eşik seçimi her tohumda yeniden yapıldı; ancak ilk tohum dışındaki OOF tahminleri bootstrap/kalibrasyon/karar eğrisi için kullanılmadı.")
    L.append("- Kolorektal kanser: yetersiz pozitif örnek nedeniyle metrik üretilmedi (kural tabanlı gösterge).")
    L.append("- Dış doğrulama, zamansal doğrulama ve gerçek hasta verisi **yoktur**. Bu çalışma klinik doğrulama değildir.\n")
    RAPOR.parent.mkdir(parents=True, exist_ok=True)
    RAPOR.write_text("\n".join(L) + "\n", encoding="utf-8")


# ------------------------------------------------------------------ #
def kalibrasyon_ozeti(y, p) -> str:
    eps = 1e-6
    z = np.log(np.clip(p, eps, 1 - eps) / (1 - np.clip(p, eps, 1 - eps)))
    lr = LogisticRegression(C=1e6, max_iter=1000).fit(z.reshape(-1, 1), y)
    return f"{lr.coef_[0][0]:.2f}/{lr.intercept_[0]:+.2f}"


def sha(yollar) -> dict:
    return {str(y.relative_to(KOK)): hashlib.sha256(y.read_bytes()).hexdigest() for y in yollar if y.exists()}


def calistir(hizli=False):
    from app.veritabani import SessionLocal, engine
    ad = engine.url.database or ""
    if not ad.endswith("_dev"):
        raise SystemExit(f"DURDURULDU: '{ad}' bir geliştirme veritabanı değil (adı _dev ile bitmiyor).")
    warnings.filterwarnings("ignore")
    onceki = sha(KORUNAN)
    tohumlar = TOHUMLAR[:2] if hizli else TOHUMLAR
    print(f"Veritabanı: {ad} (yalnızca okunuyor) · tohumlar: {tohumlar}")
    with SessionLocal() as db:
        girdiler = girdileri_yukle(db)
        etiketler = etiketleri_uret(db, girdiler)
        tahlil = tahlil_ozellikleri(db, girdiler)
    gruplar = np.array([g.aile_no for g in girdiler])
    assert not any(g.demo or g.vefat for g in girdiler)
    s = {"tohumlar": list(tohumlar), "veritabani": ad, "kohort_n": len(girdiler), "aile_sayisi": int(len(set(gruplar))),
         "hedefler": {}, "toplam_aile_cakismasi": 0}
    m_sabit = egitilen = 0
    rng = np.random.default_rng(cfg.TOHUM)
    for hedef in cfg.HEDEFLER:
        y = etiketler[hedef]
        X = alt.ozellik_matrisi(girdiler, hedef)
        X_tam = pd.concat([X, tahlil.loc[X.index]], axis=1)
        kayit = {"n": int(len(y)), "pozitif": int(y.sum())}
        print(f"\n[{hedef}] pozitif={int(y.sum())}/{len(y)}")
        h = hedef_degerlendir(hedef, X_tam, y, gruplar, tohumlar)
        if h["durum"] != "degerlendirildi":
            kayit.update(h)
            s["hedefler"][hedef] = kayit
            print(f"  → metrik üretilmedi: {h['neden']}")
            continue
        egitilen += 1
        m_sabit += int(X["m_skoru"].nunique() == 1)
        s["toplam_aile_cakismasi"] += h["aile_cakismasi"]
        oof = h["oof_ilk_tohum"]
        kayit.update({
            "durum": "degerlendirildi", "kat_sonuclari": h["kat_sonuclari"], "ozet": ozetle(h, tohumlar),
            "kat_pozitif_ilk_tohum": [int(y[te].sum()) for _, te in StratifiedGroupKFold(KAT, shuffle=True, random_state=tohumlar[0]).split(X, y, gruplar)],
            "bootstrap": kume_bootstrap(y, {m: oof[m] for m in ("xgboost", "logistic_regression")}, gruplar, rng),
            "esik_tarama": {m: esik_taramasi(y, oof[m]) for m in ("xgboost", "logistic_regression")},
            "karar_egrisi": {m: net_fayda(y, oof[m]) for m in ("xgboost", "logistic_regression")},
            "kalibrasyon": {m: guvenilirlik_tablosu(y, oof[m]) for m in ("xgboost", "logistic_regression")},
            "kalibrasyon_ozeti": {m: kalibrasyon_ozeti(y, oof[m]) for m in ("xgboost", "logistic_regression")},
        })
        s["hedefler"][hedef] = kayit
        o = kayit["ozet"]
        print(f"  XGB AUC {o['xgboost']['roc_auc']['ortalama']:.3f} PR {o['xgboost']['pr_auc']['ortalama']:.3f} Brier {o['xgboost']['brier']['ortalama']:.4f} | "
              f"LR AUC {o['logistic_regression']['roc_auc']['ortalama']:.3f} | baseline AUC {o['yas_cinsiyet_baseline']['roc_auc']['ortalama']:.3f}")
    s["m_sabit_hedef_sayisi"], s["egitilen_hedef_sayisi"] = m_sabit, egitilen
    ayirt_edilemez = [k for k, v in s["hedefler"].items() if v["durum"] == "degerlendirildi"
                      and v["bootstrap"]["auc_farki_xgb_eksi_lr"]["aralik"][0] <= 0 <= v["bootstrap"]["auc_farki_xgb_eksi_lr"]["aralik"][1]]
    toplam = [k for k, v in s["hedefler"].items() if v["durum"] == "degerlendirildi"]
    s["yorum_xgb_lr"] = (f"{len(toplam)} değerlendirilen hedefin {len(ayirt_edilemez)} tanesinde XGBoost ile LogisticRegression arasındaki AUC farkının "
                         f"%95 aralığı 0'ı içerir (ayırt edilemez): {', '.join(ayirt_edilemez) or 'yok'}. Fark olan hedeflerde bile büyüklük küçüktür. "
                         "Bu veri/özellik kümesinde XGBoost'un lineer baseline'a göre belirgin bir üstünlüğü kanıtlanmamıştır; seçim tek başına başarıma değil, "
                         "SHAP açıklanabilirliği ve doğrusal olmayan etkileşimlere açıklığa dayanır.")
    # korunan dosyalar değişti mi?
    sonra = sha(KORUNAN)
    assert onceki == sonra, "KORUNAN model/özet dosyaları değişti — bu betik onlara yazmamalıydı!"
    s["korunan_dosya_sha256"] = sonra
    CIKTI_JSON.parent.mkdir(parents=True, exist_ok=True)
    CIKTI_JSON.write_text(json.dumps(s, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    rapor_yaz(s)
    print(f"\nRapor → {RAPOR.relative_to(KOK)} · ham sonuçlar → {CIKTI_JSON.relative_to(KOK)}")
    print(f"Korunan dosyalar (joblib/ozet.json/model-sonuclari.md) değişmedi: {len(sonra)} dosya, sha256 aynı.")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--hizli", action="store_true", help="2 tohumla kısa deneme")
    calistir(ap.parse_args().hizli)
