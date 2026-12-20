"""Astım modeli incelemesi (yalnızca ANALİZ aracı; eğitilen/kaydedilen modeli DEĞİŞTİRMEZ, veri üretmez, skor şişirmez).

Çalıştırma (geliştirme veritabanında):  python -m ml.astim_inceleme
Sorular: (1) Astım AUC'si düşükse neden? (2) Hiperparametre ayarı iyileştiriyor mu? (3) Model, sentetik üreticinin gerçek ilişkilerini
(yaş/cinsiyet bandı + ebeveyn öyküsü) yakalayabiliyor mu? Üreticide (veri/fabrika.py) astım olasılığı YALNIZCA yaş bandı × cinsiyet tabanına ve
anne/babada astım olmasına (×2,0) bağlıdır; BKİ/sigara/diğer hastalıklar astımı etkilemez. Ebeveyn öyküsü modele YALNIZCA aile onayıyla girer.
"""
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))
sys.path.insert(0, str(KOK / "backend"))

from sklearn.linear_model import LogisticRegression  # noqa: E402
from sklearn.metrics import roc_auc_score  # noqa: E402
from sklearn.model_selection import StratifiedGroupKFold  # noqa: E402
from sqlalchemy import select  # noqa: E402
from xgboost import XGBClassifier  # noqa: E402

from app.modeller import Kisi, Tani  # noqa: E402
from app.veritabani import SessionLocal, engine  # noqa: E402
from ml import alt_skorlar as alt  # noqa: E402
from ml import yapilandirma as cfg  # noqa: E402
from ml.egitim import etiketleri_uret  # noqa: E402
from ml.ozellikler import girdileri_yukle  # noqa: E402


def cv_auc(model_fn, X, y, gruplar):
    bolucu = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=cfg.TOHUM)
    auclar = []
    for tr, te in bolucu.split(X, y, gruplar):
        m = model_fn()
        m.fit(X.iloc[tr], y[tr])
        auclar.append(roc_auc_score(y[te], m.predict_proba(X.iloc[te])[:, 1]))
    return float(np.mean(auclar)), float(np.std(auclar))


def main():
    ad = engine.url.database or ""
    if not ad.endswith("_dev"):
        raise SystemExit(f"DURDURULDU: '{ad}' bir geliştirme veritabanı değil.")
    warnings.filterwarnings("ignore")
    with SessionLocal() as db:
        girdiler = girdileri_yukle(db)
        y = etiketleri_uret(db, girdiler)["astim"]
        kisiler = {k.id: k for k in db.scalars(select(Kisi))}
        astimli = {t for t in db.scalars(select(Tani.kisi_id).where(Tani.icd_kodu.like("J45%"), Tani.klinik_durum == "active"))}
    gruplar = np.array([g.aile_no for g in girdiler])
    X = alt.ozellik_matrisi(girdiler, "astim")
    print(f"N={len(y)} pozitif={int(y.sum())} (%{100 * y.mean():.2f}); G=0 olan kişi oranı: %{100 * (X['g_skor'] == 0).mean():.1f}")

    # (1) Basit referanslar
    yas_cins = pd.DataFrame({"yas": X["yas"], "erkek": X["erkek"]})
    yas_cins["yas2"] = yas_cins["yas"] ** 2
    lr = lambda: LogisticRegression(max_iter=2000)
    print("\n[Referans] yalnızca yaş+yaş²+cinsiyet, LogisticRegression  AUC %.3f ± %.3f" % cv_auc(lr, yas_cins, y, gruplar))
    print("[Mevcut] model girdileri (G,P,C,M + ham), XGBoost(200,d3,lr.05) AUC %.3f ± %.3f" % cv_auc(
        lambda: XGBClassifier(n_estimators=200, max_depth=3, learning_rate=0.05, subsample=0.8, colsample_bytree=0.8,
                              eval_metric="logloss", random_state=cfg.TOHUM, n_jobs=1), X, y, gruplar))

    # (2) Kontrollü hiperparametre taraması (aynı 5 kat; test katı ayar için kullanılmaz değil—bu bir İNCELEMEDİR, modele yazılmaz)
    print("\n[Hiperparametre taraması] (derinlik, ağaç sayısı, öğrenme hızı) → ortalama AUC")
    for d in (1, 2, 3, 4):
        for n, lrate in ((100, 0.05), (300, 0.03)):
            m, s = cv_auc(lambda: XGBClassifier(n_estimators=n, max_depth=d, learning_rate=lrate, subsample=0.8, colsample_bytree=0.8,
                                                eval_metric="logloss", random_state=cfg.TOHUM, n_jobs=1), X, y, gruplar)
            print(f"  d={d} n={n} lr={lrate}: AUC {m:.3f} ± {s:.3f}")

    # (3) Üst sınır (YALNIZCA ANALİZ): ebeveyn astım öyküsü onaysız da gerçek değerle bilinseydi
    ebeveyn = np.array([int(kisiler[g.id].anne_id in astimli or kisiler[g.id].baba_id in astimli) for g in girdiler])
    ust = yas_cins.copy()
    ust["ebeveyn_astim_GERCEK"] = ebeveyn
    print("\n[Üst sınır analizi] yaş+yaş²+cinsiyet + GERÇEK ebeveyn astım öyküsü (onaysız veri; modele GİRMEZ) AUC %.3f ± %.3f"
          % cv_auc(lr, ust, y, gruplar))
    print(f"  ebeveyni astımlı kişi oranı: %{100 * ebeveyn.mean():.1f}; bunlarda astım oranı %{100 * y[ebeveyn == 1].mean():.1f} "
          f"(diğerlerinde %{100 * y[ebeveyn == 0].mean():.1f})")


if __name__ == "__main__":
    main()
