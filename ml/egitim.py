"""Adım 2 — Model eğitimi ve değerlendirmesi (XGBoost vs LogisticRegression).

Çalıştırma (proje kökünde; DATABASE_URL GELİŞTİRME veritabanını göstermeli, ör. saglik_izi_dev):
    python -m ml.egitim

Ne yapar:
  1. Kohortu okur: demo OLMAYAN, YAŞAYAN sentetik kişiler (veri/fabrika.py, sabit tohum 2026, ~10.000 kişi).
  2. Her hedef için etiket üretir: MEVCUT / TEŞHİS EDİLMEMİŞ sentetik hastalık durumu (tanı kaydı VEYA gizli_hastalik).
     Gizli hastalık tablosu YALNIZCA burada (etiket olarak) okunur; tahmin/API tarafında asla.
  3. Girdiler: G, P, C, M alt skorları + ham kişisel özellikler (ml/alt_skorlar.py). Tahlil ve ilaç KULLANILMAZ;
     hedefin kendi tanı kaydı da girdiden çıkarılır (veri sızıntısı).
  4. StratifiedGroupKFold(5, groups=aile_no): aynı aileden bireyler hem eğitimde hem testte bulunmaz.
     Ön işleme (imputer/ölçekleyici) HER KATTA yalnızca eğitim kısmına fit edilir; karar eşiği de yalnızca eğitim
     kısmındaki iç doğrulamadan seçilir (test katı eşik/ön işleme için KULLANILMAZ).
  5. Recall (öncelikli), Precision, Accuracy, ROC-AUC ortalama ± std. Yetersiz pozitif örnekli hedefte sonuç UYDURULMAZ.
  6. XGBoost modellerini ml/modeller/<hedef>.joblib olarak, özeti ml/modeller/ozet.json ve docs/model-sonuclari.md olarak yazar.

Sentetik veride elde edilen başarım KLİNİK DOĞRULAMA DEĞİLDİR.
"""
import argparse
import json
import sys
import warnings
from datetime import date
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))

from sklearn.impute import SimpleImputer  # noqa: E402
from sklearn.linear_model import LogisticRegression  # noqa: E402
from sklearn.metrics import accuracy_score, precision_score, recall_score, roc_auc_score  # noqa: E402
from sklearn.model_selection import StratifiedGroupKFold  # noqa: E402
from sklearn.pipeline import Pipeline  # noqa: E402
from sklearn.preprocessing import StandardScaler  # noqa: E402
from sqlalchemy import select  # noqa: E402
from xgboost import XGBClassifier  # noqa: E402

from ml import alt_skorlar as alt  # noqa: E402
from ml import yapilandirma as cfg  # noqa: E402
from ml.ozellikler import girdileri_yukle  # noqa: E402

MODEL_KLASORU = KOK / "ml" / "modeller"
RAPOR = KOK / "docs" / "model-sonuclari.md"
KAT_SAYISI = 5


def xgb_model() -> XGBClassifier:
    return XGBClassifier(n_estimators=200, max_depth=3, learning_rate=0.05, subsample=0.8, colsample_bytree=0.8,
                         min_child_weight=3, eval_metric="logloss", tree_method="hist", n_jobs=4,
                         random_state=cfg.TOHUM)


def lr_model() -> Pipeline:
    return Pipeline([("imputer", SimpleImputer(strategy="median")), ("olcek", StandardScaler()),
                     ("lr", LogisticRegression(max_iter=2000, random_state=cfg.TOHUM))])


def esik_sec(y, p, hedef_recall=cfg.HEDEF_RECALL) -> float:
    """Pozitiflerin en az hedef_recall oranını yakalayan EN YÜKSEK eşik (yalnızca verilen y/p'ye bakar)."""
    pozitif = np.sort(p[y == 1])
    atlanan = int(np.floor((1 - hedef_recall) * len(pozitif)))
    return float(pozitif[atlanan])


def ic_esik(model_fabrikasi, X, y, gruplar) -> float:
    """Eşik, YALNIZCA eğitim katının içinde 3 katlı gruplu iç doğrulamayla seçilir."""
    oof = np.zeros(len(y))
    ic = StratifiedGroupKFold(n_splits=3, shuffle=True, random_state=cfg.TOHUM)
    for tr, va in ic.split(X, y, gruplar):
        m = model_fabrikasi().fit(X.iloc[tr], y[tr])
        oof[va] = m.predict_proba(X.iloc[va])[:, 1]
    return esik_sec(y, oof)


def metrikler(y, p, esik) -> dict:
    tahmin = (p >= esik).astype(int)
    return {"recall": recall_score(y, tahmin, zero_division=0), "precision": precision_score(y, tahmin, zero_division=0),
            "accuracy": accuracy_score(y, tahmin), "roc_auc": roc_auc_score(y, p)}


def ozet_istatistik(katlar: list[dict]) -> dict:
    return {m: {"ortalama": float(np.mean([k[m] for k in katlar])), "std": float(np.std([k[m] for k in katlar]))}
            for m in ("recall", "precision", "accuracy", "roc_auc")}


def yeterlilik(y, katlar_test_idx) -> str | None:
    """Doğrulama uygulanabilir mi? Değilse nedenini döndürür (sonuç UYDURULMAZ)."""
    n_poz = int(y.sum())
    if n_poz < cfg.MIN_POZITIF_TOPLAM:
        return f"toplam {n_poz} pozitif örnek var (en az {cfg.MIN_POZITIF_TOPLAM} gerekir)"
    kat_poz = [int(y[t].sum()) for t in katlar_test_idx]
    if min(kat_poz) < cfg.MIN_POZITIF_KAT:
        return f"bir test katında yalnızca {min(kat_poz)} pozitif örnek var (en az {cfg.MIN_POZITIF_KAT} gerekir)"
    return None


def capraz_dogrula(X, y, gruplar, bolmeler) -> dict:
    sonuc = {"xgboost": [], "logistic_regression": []}
    oof = {"xgboost": np.zeros(len(y)), "logistic_regression": np.zeros(len(y))}
    aile_cakismasi = 0
    for tr, te in bolmeler:
        aile_cakismasi += len(set(gruplar[tr]) & set(gruplar[te]))
        for ad, fabrika in (("xgboost", xgb_model), ("logistic_regression", lr_model)):
            esik = ic_esik(fabrika, X.iloc[tr], y[tr], gruplar[tr])      # eşik: yalnızca eğitim katından
            model = fabrika().fit(X.iloc[tr], y[tr])                      # ön işleme de yalnızca eğitim katına fit
            p = model.predict_proba(X.iloc[te])[:, 1]
            oof[ad][te] = p
            sonuc[ad].append({**metrikler(y[te], p, esik), "esik": esik, "test_n": int(len(te)),
                              "test_pozitif": int(y[te].sum())})
    return {"katlar": sonuc, "oof": oof, "aile_cakismasi": aile_cakismasi}


def etiketleri_uret(db, girdiler) -> dict[str, np.ndarray]:
    """Etiket = hedef hastalık tanı kaydı VAR veya gizli_hastalik tablosunda VAR (yalnızca eğitim etiketi)."""
    from app.modeller import GizliHastalik
    gizli: dict[str, set] = {}
    for kid, h in db.execute(select(GizliHastalik.kisi_id, GizliHastalik.hastalik)):
        gizli.setdefault(kid, set()).add(h)
    etiketler = {}
    for hedef, t in cfg.HEDEFLER.items():
        hs = set(t["etiket_hastaliklari"])
        etiketler[hedef] = np.array([int(bool(hs & (g.tanilar | gizli.get(g.id, set())))) for g in girdiler])
    return etiketler


def grup_paylari(model, X, ozellikler, ornek=2000) -> dict:
    """Kohort ortalaması: |SHAP| değerlerinin dört gruba dağılımı (yüzde)."""
    import shap
    orn = X.sample(min(ornek, len(X)), random_state=cfg.TOHUM)
    degerler = np.abs(shap.TreeExplainer(model).shap_values(orn))
    toplam = {g: 0.0 for g in cfg.GRUP_ADLARI}
    for j, ad in enumerate(ozellikler):
        toplam[alt.ozellik_grubu(ad)] += float(degerler[:, j].mean())
    s = sum(toplam.values()) or 1.0
    return {g: round(100 * v / s, 1) for g, v in toplam.items()}


def calistir(ana_veritabani_onayli=False):
    from app.veritabani import SessionLocal, engine
    ad = engine.url.database or ""
    if not (ad.endswith("_dev") or ana_veritabani_onayli):
        raise SystemExit(f"DURDURULDU: '{ad}' bir geliştirme veritabanı değil (adı _dev ile bitmiyor). "
                         "Model eğitimi için saglik_izi_dev kullanın (backend/.env → DATABASE_URL).")
    warnings.filterwarnings("ignore")
    print(f"Veritabanı: {ad}")
    with SessionLocal() as db:
        girdiler = girdileri_yukle(db)                 # demo olmayan + yaşayan
        etiketler = etiketleri_uret(db, girdiler)
        akut_kayit = sum(1 for g in girdiler if alt.akut_puani(g.icd_kodlari)[0] > 0)
    gruplar = np.array([g.aile_no for g in girdiler])
    assert not any(g.demo or g.vefat for g in girdiler), "demo/vefat kişiler eğitime girmemeli"
    print(f"Kohort: {len(girdiler)} yaşayan sentetik kişi, {len(set(gruplar))} aile (hedef {cfg.KOHORT_HEDEF}); "
          f"akut enfeksiyon kaydı olan: {akut_kayit}")

    MODEL_KLASORU.mkdir(parents=True, exist_ok=True)
    ozet = {"surum": cfg.MODEL_SURUMU, "tohum": cfg.TOHUM, "kohort_n": len(girdiler), "aile_sayisi": int(len(set(gruplar))),
            "akut_enfeksiyon_kaydi": akut_kayit, "referans_tarihi": "2026-12-14 (BUGUN)", "hedefler": {}}
    bolucu = StratifiedGroupKFold(n_splits=KAT_SAYISI, shuffle=True, random_state=cfg.TOHUM)

    for hedef, t in cfg.HEDEFLER.items():
        y = etiketler[hedef]
        X = alt.ozellik_matrisi(girdiler, hedef)
        ozellikler = list(X.columns)
        assert not any(o == f"kendi_{h}" for h in t["etiket_hastaliklari"] for o in ozellikler), "hedef tanısı girdide!"
        kayit = {"ad": t["ad"], "tanim": t["tanim"], "n": len(y), "pozitif": int(y.sum()),
                 "pozitif_orani": float(y.mean()), "ozellikler": ozellikler,
                 "m_sabit": bool(X["m_skoru"].nunique() == 1), "g_sifir_orani": float((X["g_skor"] == 0).mean())}
        bolmeler = list(bolucu.split(X, y, gruplar))
        neden = yeterlilik(y, [te for _, te in bolmeler])
        print(f"\n[{hedef}] n={len(y)} pozitif={int(y.sum())} (%{100 * y.mean():.2f})", end=" ")
        if neden:
            kayit.update({"durum": "yetersiz_ornek", "neden": neden})
            ozet["hedefler"][hedef] = kayit
            print(f"→ YETERSİZ ÖRNEK: {neden}; 5 katlı doğrulama ve ML modeli YOK (sonuç uydurulmadı).")
            continue
        cv = capraz_dogrula(X, y, gruplar, bolmeler)
        kayit["durum"] = "egitildi"
        kayit["kat_pozitif"] = [int(y[te].sum()) for _, te in bolmeler]
        kayit["aile_cakismasi"] = cv["aile_cakismasi"]
        kayit["metrikler"] = {ad: ozet_istatistik(k) for ad, k in cv["katlar"].items()}
        for ad, m in kayit["metrikler"].items():
            print(f"\n   {ad:20} recall {m['recall']['ortalama']:.3f}±{m['recall']['std']:.3f}  "
                  f"precision {m['precision']['ortalama']:.3f}  acc {m['accuracy']['ortalama']:.3f}  "
                  f"AUC {m['roc_auc']['ortalama']:.3f}±{m['roc_auc']['std']:.3f}", end="")
        # Son model: tüm kohortla; eşik, katlar dışı (out-of-fold) XGBoost tahminlerinden
        esik = esik_sec(y, cv["oof"]["xgboost"])
        model = xgb_model().fit(X, y)
        kayit["esik"] = esik
        kayit["grup_paylari_ort"] = grup_paylari(model, X, ozellikler)
        joblib.dump({
            "surum": cfg.MODEL_SURUMU, "hedef": hedef, "hedef_ad": t["ad"], "hedef_tanimi": t["tanim"],
            "ozellikler": ozellikler, "ozellik_gruplari": {o: alt.ozellik_grubu(o) for o in ozellikler},
            "esik": esik, "model": model, "m_ogrenildi": not kayit["m_sabit"],
            "egitim": {"n": len(y), "pozitif": int(y.sum()), "tohum": cfg.TOHUM,
                       "dogrulama": "StratifiedGroupKFold(5, groups=aile_no)",
                       "metrikler": kayit["metrikler"]},
            "uyari": "Sentetik veriyle eğitilmiş prototip model; klinik doğrulama DEĞİLDİR.",
        }, MODEL_KLASORU / f"{hedef}.joblib", compress=3)
        ozet["hedefler"][hedef] = kayit
        print(f"\n   eşik={esik:.4f}  SHAP grup payları (kohort ort.): {kayit['grup_paylari_ort']}")

    (MODEL_KLASORU / "ozet.json").write_text(json.dumps(ozet, ensure_ascii=False, indent=2), encoding="utf-8")
    rapor_yaz(ozet)
    print(f"\nModeller → {MODEL_KLASORU.relative_to(KOK)}/, rapor → {RAPOR.relative_to(KOK)}")


# ------------------------------------------------------------------ #
# docs/model-sonuclari.md
# ------------------------------------------------------------------ #
def _f(m, ad):
    return f"{m[ad]['ortalama']:.3f} ± {m[ad]['std']:.3f}"


def rapor_yaz(o: dict):
    S = []
    S.append("# Model sonuçları (XGBoost vs LogisticRegression)\n")
    S.append("> **UYARI — klinik doğrulama değildir.** Tüm sonuçlar SENTETİK veride, veri üreticisinin bilinen kurallarıyla "
             "üretilmiş etiketler üzerinde elde edilmiştir. Bu değerler modelin tanımlı risk ilişkilerini sentetik veriden ne "
             "ölçüde öğrenebildiğini gösterir; gerçek hastalarda başarım, kesin tanı ya da tedavi önerisi anlamına gelmez.\n")
    S.append(f"Üretim tarihi: {date.today().isoformat()} · Model sürümü: {o['surum']} · Sabit tohum: {o['tohum']}\n")
    S.append("## Yöntem\n")
    S.append(f"- **Kohort:** `veri/fabrika.py` ile üretilen {o['kohort_n']} yaşayan sentetik kişi ({o['aile_sayisi']} aile; hedef 10.000, "
             "fabrika aileleri bütün üretir). Demo kişiler ve vefat etmiş kişiler satır olarak kullanılmadı; vefat etmiş akrabaların "
             "hastalıkları yalnızca aile öyküsü (G) hesabında geçer.")
    S.append("- **Etiket:** gelecekteki olay insidansı DEĞİL, **mevcut / teşhis edilmemiş sentetik hastalık durumu** (tanı kaydı "
             "veya `gizli_hastalik`). `I25.2` *geçirilmiş* miyokard enfarktüsü öyküsüdür; \"kardiyovasküler olay\" hedefi bu "
             "öykünün var olup olmadığıdır.")
    S.append("- **Girdiler:** dört alt skor (G, P, C, M) + ham kişisel özellikler (`yas, erkek, bki, sigara`, hedef dışı `kendi_*` "
             "tanı göstergeleri). **Kullanılmayanlar:** tahlil değerleri (hastalıktan türetildiği için), ilaçlar, hedefin kendi "
             "tanı kaydı, gizli hastalık bilgisi.")
    S.append("- **Doğrulama:** `StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=2026, groups=aile_no)`; aynı aileden "
             "bireyler eğitim ve test katmanlarına dağılmaz (her katta aile çakışması kontrol edildi). Ön işleme (medyan imputer + "
             "standartlaştırma, yalnızca LogisticRegression) her katta yalnızca eğitim kısmına fit edilir.")
    S.append(f"- **Karar eşiği (recall öncelikli):** her katta, yalnızca eğitim kısmı içindeki 3 katlı iç doğrulamada pozitiflerin en az "
             f"%{int(cfg.HEDEF_RECALL * 100)}'ini yakalayan en yüksek eşik seçilir; test katı eşik seçiminde kullanılmaz. "
             "Kaydedilen son model eşiği, kat dışı (out-of-fold) tahminlerden aynı kuralla seçilmiştir.")
    S.append("- **Modeller:** `XGBClassifier(n_estimators=200, max_depth=3, learning_rate=0.05, subsample=0.8, colsample_bytree=0.8)`; "
             "baseline: `LogisticRegression` (medyan imputer + StandardScaler).")
    S.append(f"- **Yetersiz örnek kuralı:** toplam pozitif < {cfg.MIN_POZITIF_TOPLAM} veya herhangi bir test katında pozitif < "
             f"{cfg.MIN_POZITIF_KAT} ise 5 katlı doğrulama uygulanmaz, başarım değeri üretilmez, model kaydedilmez.\n")

    egitilen = {h: k for h, k in o["hedefler"].items() if k["durum"] == "egitildi"}
    S.append("## Karşılaştırma tablosu (5 kat ortalama ± std)\n")
    S.append("| Hedef | Pozitif / N | Model | Recall | Precision | Accuracy | ROC-AUC |")
    S.append("|---|---|---|---|---|---|---|")
    for h, k in o["hedefler"].items():
        pn = f"{k['pozitif']} / {k['n']} (%{100 * k['pozitif_orani']:.2f})"
        if k["durum"] != "egitildi":
            S.append(f"| {k['ad']} | {pn} | — | *yetersiz örnek* | — | — | — |")
            continue
        for ad, etiket in (("xgboost", "XGBoost"), ("logistic_regression", "LogisticRegression")):
            m = k["metrikler"][ad]
            S.append(f"| {k['ad']} | {pn} | {etiket} | {_f(m, 'recall')} | {_f(m, 'precision')} | {_f(m, 'accuracy')} | {_f(m, 'roc_auc')} |")
    S.append("")
    S.append("Düşük precision, recall'u (%80 hedef) öne çıkaran eşiğin ve nadir sınıfların doğal sonucudur; accuracy tek başına "
             "yanıltıcıdır (örn. pozitif oranı %1 olan hedefte hep \"yok\" demek %99 accuracy verir).\n")

    S.append("## Hedef ayrıntıları\n")
    for h, k in o["hedefler"].items():
        S.append(f"### {k['ad']} (`{h}`)\n")
        S.append(f"- Tanım: {k['tanim']}")
        S.append(f"- Pozitif örnek: {k['pozitif']} / {k['n']} (%{100 * k['pozitif_orani']:.2f})")
        if k["durum"] != "egitildi":
            S.append(f"- **Durum: yetersiz örnek — {k['neden']}.** 5 katlı doğrulama uygulanamadı, ML modeli eğitilmedi ve başarım "
                     "değeri uydurulmadı. API bu hedef için *kural tabanlı gösterge* döndürür (`yontem: \"kural\"`), ML çıktısı gibi sunulmaz.\n")
            continue
        S.append(f"- Test katlarındaki pozitif sayıları: {k['kat_pozitif']} · aile çakışması (eğitim∩test): {k['aile_cakismasi']}")
        S.append(f"- Kaydedilen karar eşiği: {k['esik']:.4f} · G=0 olan kişi oranı: %{100 * k['g_sifir_orani']:.1f} "
                 "(aile onayı/akraba yoksa G = 0)")
        gp = k["grup_paylari_ort"]
        S.append("- Kohort ortalaması |SHAP| grup payları (model katkı dağılımıdır, nedensel klinik risk değildir): "
                 + ", ".join(f"{cfg.GRUP_ADLARI[g]} %{gp[g]}" for g in cfg.GRUP_ADLARI))
        S.append(f"- Model girdileri ({len(k['ozellikler'])}): `{', '.join(k['ozellikler'])}`\n")

    S.append("## Sınırlar ve açık notlar\n")
    S.append(f"- **M (mevsimsel/bulaşıcı) skoru öğrenilmedi.** Eğitim kohortunda tüm kişiler için referans ay aynıdır (BUGUN = "
             f"14.12.2026) ve akut enfeksiyon kaydı olan kişi sayısı {o['akut_enfeksiyon_kaydi']}'dır; bu yüzden M sütunu kohortta sabittir "
             "ve XGBoost'un M'den bir şey öğrenmesi mümkün değildir (SHAP'te Mevsimsel pay %0). M, canlı analizde yalnızca kural "
             "tabanlı bir **gösterge** olarak (J06.9 vb. aktif akut kayıt varsa) raporlanır; Sağlık İzi Skoru'nu değiştirmez. Mevcut "
             "`Tani` tablosunda tanı tarihi olmadığı için akut tanının ne zaman konduğu bilinemez; tarih uydurulmadı.")
    S.append("- **G'deki `g` (genetik geçiş oranı)** için belgelenmiş bir değer yoktur; varsayılan 1,0'dır (`ml/yapilandirma.py`, "
             "\"doğrulanmamış prototip varsayımı\"). `frontend/js/mock-data.js`'deki g değerleri en yüksek ailesel katkı *puanı*dır, "
             "genetik geçiş oranı değildir ve modelde kullanılmaz.")
    S.append("- **C ve P** kural tabanlı, yapılandırılabilir ve doğrulanmamış prototip varsayımlarıdır; bilimsel katsayı değildir.")
    S.append("- **Veri üreticisi etkisi:** etiketler veri üreticisinin bilinen kurallarıyla (yaş, cinsiyet, ebeveyn hastalığı, obezite, "
             "sigara, eşlik eden hastalıklar) üretildiğinden yüksek AUC, gerçek dünyada başarı anlamına gelmez.")
    S.append("- **Vücut sistemi eşlemesi** (`ml/yapilandirma.py` SISTEMLER, mock-data.js BILESEN_HASTALIK ile uyumlu): kalpDamar → "
             "kardiyovasküler olay + hipertansiyon + hiperlipidemi (gösterim düzeyi en yüksek olan), solunum → astım, bağışıklık → "
             "hipotiroidi, sindirim → kolorektal kanser. Tanısı kayıtlı hastalık sistem kutusunda en az Orta gösterilir "
             "(`ml/tahmin.py` gosterim_duzeyi). Veri bir sistemi desteklemiyorsa ML başarısı üretilmez (kolorektal kanser: kural tabanlı).")
    S.append("- Tek bir sentetik kohort ve tek tohum kullanıldı; farklı tohumlarla tekrar edilmedi.")
    RAPOR.parent.mkdir(parents=True, exist_ok=True)
    RAPOR.write_text("\n".join(S) + "\n", encoding="utf-8")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--ana-veritabani-onayli", action="store_true",
                    help="Adı _dev ile bitmeyen veritabanından OKUMAYA izin ver (yalnızca okur, hiçbir şey silmez)")
    calistir(ap.parse_args().ana_veritabani_onayli)
