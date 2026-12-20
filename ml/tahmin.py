"""Adım 3 — Tahmin ve karar destek servisi (FastAPI `GET /api/analiz/{kisi_id}` bunu kullanır).

Modeller (ml/modeller/*.joblib) uygulama başına BİR KEZ yüklenir (modelleri_yukle()).
Üretilenler: vücut sistemi riskleri, hastalık riskleri, Sağlık İzi Skoru (0–100, yüksek = daha iyi), SHAP ile faktör
dağılımı, ilaç/alerji uyarıları, tarama takvimi, hekim özeti.

GİZLİLİK: aile onayı veritabanından (Kisi.aile_katilimi, hasta VE akraba) okunur; onay yoksa G = 0.
Akrabaların kimliği/adı çıktıda YOKTUR. gizli_hastalik tablosu bu modülde HİÇ okunmaz. Tahlil değerleri model girdisi
değildir; yalnızca kural tabanlı uyarı ve hekim özetinde kullanılır.
Sentetik veriyle çalışan karar destek prototipidir; tanı veya tedavi önerisi vermez.
"""
import json
import sys
import threading
from datetime import date
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK / "backend"))

from sqlalchemy import select  # noqa: E402

from app.modeller import Alerji, Ilac, Kisi, Tahlil, Tani  # noqa: E402
from ml import alt_skorlar as alt  # noqa: E402
from ml import karar_destek as kd  # noqa: E402
from ml import yapilandirma as cfg  # noqa: E402
from ml.ozellikler import girdileri_yukle  # noqa: E402
from veri.demo_kisiler import BUGUN  # noqa: E402

MODEL_KLASORU = KOK / "ml" / "modeller"

UYARI = ("Sentetik veriyle çalışan bir karar destek prototipidir; tanı veya tedavi önerisi değildir. Model başarımı "
         "sentetik veride ölçülmüştür, klinik doğrulama değildir.")


class ModelBulunamadi(RuntimeError):
    """Gerekli model dosyası yok (python -m ml.egitim çalıştırılmamış)."""


class KisiBulunamadi(LookupError):
    pass


# ------------------------------------------------------------------ #
# Model deposu (uygulama başına bir kez)
# ------------------------------------------------------------------ #
_kilit = threading.Lock()
_depo: dict | None = None


def modelleri_sifirla():
    """Testler ve model yeniden eğitimi sonrası için: depoyu boşaltır."""
    global _depo
    with _kilit:
        _depo = None


def model_durumu() -> dict:
    """Model dosyalarının bulunabilirliği (yükleme yapmadan). eksik: zorunlu olup bulunmayan hedefler; tamam: hepsi var mı.
    Klonlanan projede model eksikse uygulama sessizce bozulmaz: /api/analiz 503 + anlaşılır mesaj, kök uç nokta bu durumu gösterir."""
    ozet_yolu = MODEL_KLASORU / "ozet.json"
    ozet = json.loads(ozet_yolu.read_text(encoding="utf-8")) if ozet_yolu.exists() else {}
    hedefler, eksik = {}, []
    for hedef in cfg.HEDEFLER:
        if (MODEL_KLASORU / f"{hedef}.joblib").exists():
            hedefler[hedef] = "var"
        elif ozet.get("hedefler", {}).get(hedef, {}).get("durum") == "yetersiz_ornek":
            hedefler[hedef] = "ml_yok_yetersiz_ornek"      # bilinçli: kural tabanlı gösterge
        elif hedef in cfg.ISTEGE_BAGLI_HEDEFLER:
            hedefler[hedef] = "yok_istege_bagli"           # eğitilene kadar listeden çıkar
        else:
            hedefler[hedef] = "yok"
            eksik.append(hedef)
    return {"hedefler": hedefler, "eksik": eksik, "tamam": not eksik,
            "cozum": None if not eksik else "Proje kökünde `python -m ml.egitim` çalıştırın (yalnızca _dev veritabanında) ya da ml/modeller/ klasörünü depodan geri alın."}


def modelleri_yukle() -> dict:
    """{hedef: {"paket": joblib içeriği, "aciklayici": shap.TreeExplainer}} ; ML'siz (yetersiz örnek) hedefler yok."""
    global _depo
    with _kilit:
        if _depo is not None:
            return _depo
        import shap
        ozet_yolu = MODEL_KLASORU / "ozet.json"
        ozet = json.loads(ozet_yolu.read_text(encoding="utf-8")) if ozet_yolu.exists() else {}
        depo = {}
        for hedef in cfg.HEDEFLER:
            yol = MODEL_KLASORU / f"{hedef}.joblib"
            if yol.exists():
                paket = joblib.load(yol)
                auc = (ozet.get("hedefler", {}).get(hedef, {}).get("metrikler", {}).get("xgboost", {}).get("roc_auc", {}) or {}).get("ortalama")
                depo[hedef] = {"paket": paket, "aciklayici": shap.TreeExplainer(paket["model"]), "auc": auc}
            elif hedef in cfg.ISTEGE_BAGLI_HEDEFLER:
                continue                    # yeni hedef: model henüz eğitilmediyse atlanır (kural tabanlı gösterge UYDURULMAZ)
            elif ozet.get("hedefler", {}).get(hedef, {}).get("durum") == "yetersiz_ornek":
                continue                    # bilinçli: kural tabanlı gösterge kullanılır
            else:
                raise ModelBulunamadi(f"Model dosyası bulunamadı: ml/modeller/{hedef}.joblib "
                                      "(önce `python -m ml.egitim` çalıştırın)")
        _depo = depo
        return _depo


# ------------------------------------------------------------------ #
# Yardımcılar
# ------------------------------------------------------------------ #
def risk_duzeyi(yuzde: float) -> str:
    return "Yüksek" if yuzde >= cfg.DUZEY_YUKSEK else "Orta" if yuzde >= cfg.DUZEY_ORTA else "Düşük"


DUZEY_SIRASI = {"Düşük": 0, "Orta": 1, "Yüksek": 2}


def gosterim_duzeyi(h: dict) -> str:
    """Sistem kutusundaki düzey. Model hedefin kendi tanısını girdi olarak görmez (sızıntı önlemi), bu yüzden tanılı kişide
    olasılık düşük çıkabilir; tanısı kayıtlı hastalık en az 'Orta' (arayüzde "Takipte") gösterilir."""
    if h["tani_kaydi_var"] and DUZEY_SIRASI[h["duzey"]] < DUZEY_SIRASI["Orta"]:
        return "Orta"
    return h["duzey"]


def _yuzde_kisi(risk_ondalik: float) -> str:
    return "1'den az" if risk_ondalik < 0.5 else f"yaklaşık {int(round(risk_ondalik))}"


def sistem_aciklamasi(bilesenler: list[dict]) -> str:
    """Birey ekranı metni. Olasılık doğal sıklıkla verilir ("100 kişiden X"; Cochrane CD006776: yüzdeden daha iyi
    anlaşılır). Kural tabanlı gösterge bir sıklık olmadığı için "100 üzerinden" yazılır."""
    parcalar = []
    for h in bilesenler:
        if h["tani_kaydi_var"]:
            parcalar.append(f"{h['sade_ad']}: kayıtlarınızda tanı var, bu alan takipte.")
        elif h["ml_modeli"]:
            parcalar.append(f"{h['sade_ad']} için model tahmini: benzer özellikteki 100 kişiden {_yuzde_kisi(h['risk_ondalik'])} kişi.")
        else:
            parcalar.append(f"{h['sade_ad']} için kural tabanlı gösterge: 100 üzerinden {h['risk']}.")
    tahminler = [h for h in bilesenler if not h["tani_kaydi_var"]]          # tanılı olanlarda tahmin gösterilmez
    if any(h["ml_modeli"] for h in tahminler):
        parcalar.append("Bu bir tanı değildir; sentetik veriyle eğitilmiş bir modelin tahminidir.")
    elif tahminler:
        parcalar.append("ML modeli yok; tanı değildir.")
    if any(h["ailesel_katki"] > 0 for h in tahminler):
        parcalar.append("Aile öykünüz de hesaba katıldı.")
    return " ".join(parcalar)


def saglik_izi_skoru(sistem_riskleri: list[float]) -> int:
    """Skor = 100 − (w·max(r) + (1−w)·ortalama(r)), 0–100'e sınırlı (yüksek = daha iyi). Doğrulanmamış prototip formülü."""
    w = cfg.SKOR_W_EN_YUKSEK
    kotu = w * max(sistem_riskleri) + (1 - w) * (sum(sistem_riskleri) / len(sistem_riskleri))
    return int(round(min(100.0, max(0.0, 100.0 - kotu))))


def kolon_kural_riski(yas: int, g: float) -> float:
    """ML için yeterli pozitif yok → kural tabanlı gösterge (%): taban[yaş bandı] + G · aile_ek_puan."""
    taban = next(t for a, b, t in cfg.KOLON_KURAL["taban"] if a <= yas < b)
    return min(100.0, taban + g * cfg.KOLON_KURAL["aile_ek_puan"])


def yuzdeleri_yuvarla(degerler: dict[str, float]) -> dict[str, int]:
    """Toplamı tam 100 olan tamsayı yüzdeler (en büyük kalan yöntemi)."""
    toplam = sum(degerler.values())
    if toplam <= 0:
        return {k: 0 for k in degerler}
    ham = {k: 100 * v / toplam for k, v in degerler.items()}
    taban = {k: int(v) for k, v in ham.items()}
    kalan = 100 - sum(taban.values())
    for k in sorted(ham, key=lambda k: ham[k] - taban[k], reverse=True)[:kalan]:
        taban[k] += 1
    return taban


def shap_gruplari(kayit: dict, satir: pd.DataFrame) -> dict[str, float]:
    """Hasta özelinde |SHAP| katkılarının dört gruba toplamı (mutlak değer, normalize edilmemiş)."""
    paket = kayit["paket"]
    degerler = np.abs(np.asarray(kayit["aciklayici"].shap_values(satir))).reshape(len(satir), -1)[0]
    gruplar = {g: 0.0 for g in cfg.GRUP_ADLARI}
    for ad, v in zip(paket["ozellikler"], degerler):
        gruplar[paket["ozellik_gruplari"][ad]] += float(v)
    return gruplar


SHAP_SINIR_NOTU = ("SHAP katkısı, bu tahmin için modelin çıktısının (log-odds) bu girdiye ne kadar bağlı olduğunu gösterir; "
                   "klinik nedensellik DEĞİLDİR. 'Riski artırır' ifadesi modelin öğrendiği ilişkiyi tarif eder; girdiyi değiştirmenin "
                   "riski azaltacağı anlamına gelmez. Girdiler birbiriyle ilişkilidir (ör. yaş ve tanı göstergeleri), katkılar bölüşülür. "
                   "Sentetik veriyle eğitilmiş prototip modeldir; tanı veya tedavi önerisi değildir.")
_OZELLIK_ADI = {"g_skor": "Ailesel yatkınlık skoru (G)", "p_skoru": "Kişisel geçmiş ve yaşam tarzı skoru (P)",
                "c_skoru": "Çapraz etki skoru (C)", "m_skoru": "Mevsimsel gösterge (M)", "yas": "Yaş", "erkek": "Erkek cinsiyet",
                "bki": "Beden kitle indeksi", "sigara": "Sigara kullanımı"}


def ozellik_adi_goster(ad: str) -> str:
    if ad in _OZELLIK_ADI:
        return _OZELLIK_ADI[ad]
    if ad.startswith("kendi_"):
        return f"Kayıtlı tanı göstergesi: {ad[6:].replace('_', ' ')}"
    return ad


def shap_yonlu(kayit: dict, satir: pd.DataFrame, ilk_n: int = 3) -> dict:
    """Hasta özelinde en etkili `ilk_n` girdi: katkının işareti (artırır/azaltır), büyüklüğü ve yorumun sınırları.

    Katkılar shap.TreeExplainer çıktısından alınır (işaret elle belirlenmez): taban değer + Σ katkı = modelin ham çıktısı (log-odds).
    `katki_logit` > 0 → modelin ham çıktısını (riski) artırır, < 0 → azaltır. `goreli_pay` = |katkı| / Σ|katkı| (%).

    Geriye uyumlu ek alanlar (aynı SHAP vektöründen; yeniden hesaplama yok): `artiranlar` ve `azaltanlar` (her biri en çok
    `ilk_n` faktör, büyüklüğe göre), `artiran_toplam_logit` / `azaltan_toplam_logit` (TÜM faktörlerin işaretine göre toplamı).
    taban + artiran_toplam + azaltan_toplam = toplam_logit."""
    paket = kayit["paket"]
    degerler = np.asarray(kayit["aciklayici"].shap_values(satir), dtype=float).reshape(len(satir), -1)[0]
    taban = float(np.asarray(kayit["aciklayici"].expected_value).reshape(-1)[0])
    toplam_mutlak = float(np.abs(degerler).sum()) or 1.0

    def faktor(j) -> dict:
        ad = paket["ozellikler"][j]
        v = float(degerler[j])
        ham = satir.iloc[0, j]
        return {
            "ozellik": ad, "ad": ozellik_adi_goster(ad), "grup": paket["ozellik_gruplari"][ad],
            "deger": None if pd.isna(ham) else round(float(ham), 3),
            "yon": "artirir" if v > 0 else ("azaltir" if v < 0 else "etkisiz"),
            "katki_logit": round(v, 4), "buyukluk": round(abs(v), 4), "goreli_pay": round(100 * abs(v) / toplam_mutlak, 1)}

    sira = np.argsort(-np.abs(degerler))
    faktorler = [faktor(j) for j in sira[:ilk_n]]
    artiranlar = [faktor(j) for j in sira if degerler[j] > 0][:ilk_n]
    azaltanlar = [faktor(j) for j in sira if degerler[j] < 0][:ilk_n]
    return {"taban_logit": round(taban, 4), "toplam_logit": round(taban + float(degerler.sum()), 4),
            "birim": "log-odds (ham model çıktısı)", "ilk_faktorler": faktorler,
            "artiranlar": artiranlar, "azaltanlar": azaltanlar,
            "artiran_toplam_logit": round(float(degerler[degerler > 0].sum()), 4),
            "azaltan_toplam_logit": round(float(degerler[degerler < 0].sum()), 4),
            "sinir_notu": SHAP_SINIR_NOTU}


_kanit_onbellek: dict | None = None
KANIT_DOSYASI = KOK / "ml" / "degerlendirme" / "degerlendirme_ek.json"


def _degerlendirme_kaniti(hedef: str) -> dict | None:
    """Ek model değerlendirmesinden (ml/degerlendirme/degerlendirme_ek.json; `python -m ml.degerlendirme_ek`) bu hedef için
    OLASILIK BİLGİSİ kanıtı. Keyfî eşik YOKTUR: XGBoost Brier skoru, sınıf oranı sabit tahminine (p̄(1−p̄)) kıyasla değerlendirmenin
    5 katının TAMAMINDA daha iyi değilse `olasilik_bilgisi_kanitlanmadi` = True. Dosya ya da hedef yoksa None (uyarı üretilmez)."""
    global _kanit_onbellek
    if _kanit_onbellek is None:
        try:
            _kanit_onbellek = json.loads(KANIT_DOSYASI.read_text(encoding="utf-8")).get("hedefler", {})
        except (OSError, ValueError):
            _kanit_onbellek = {}
    v = _kanit_onbellek.get(hedef)
    if not v or v.get("durum") != "degerlendirildi":
        return None
    try:
        p = v["pozitif"] / v["n"]
        referans = p * (1 - p)
        # ilk tohumun kat sonuçları (docs/model-degerlendirme-ek.md §9 ile aynı kaynak)
        katlar = [k["brier"] for k in v["kat_sonuclari"]["xgboost"][next(iter(v["kat_sonuclari"]["xgboost"]))]]
        brier = v["ozet"]["xgboost"]["brier"]["ortalama"]
    except (KeyError, TypeError, ZeroDivisionError, StopIteration):
        return None
    iyi = sum(1 for b in katlar if b < referans)
    kanitlanmadi = iyi < len(katlar)
    return {"olasilik_bilgisi_kanitlanmadi": kanitlanmadi, "brier": round(float(brier), 5), "brier_referans": round(referans, 5),
            "iyi_kat_sayisi": iyi, "kat_sayisi": len(katlar), "kaynak": "docs/model-degerlendirme-ek.md (§2, §9)",
            "not": ("Sentetik veride bu modelin olasılık çıktısı, sınıf oranı sabit tahmininden tüm katlarda daha iyi bulunmadı; "
                    "yüzde değeri bilgi taşıyan bir olasılık olarak yorumlanmamalıdır." if kanitlanmadi else
                    "Model çıktısı kalibre edilmiş bir olasılık değildir; sıralama göstergesi olarak yorumlanmalıdır.")}


def _ayirt_edicilik(auc) -> dict | None:
    """Sentetik veride ölçülen 5 kat ROC-AUC (ml/modeller/ozet.json). AUC bilinmiyorsa (kural tabanlı gösterge) None."""
    if auc is None:
        return None
    zayif = auc < cfg.ZAYIF_AUC_ESIGI
    return {"roc_auc": round(float(auc), 3), "duzey": "zayif" if zayif else "orta_veya_iyi",
            "not": ("Bu modelin sentetik veride ölçülen ayırt ediciliği düşüktür; tahmin yalnızca zayıf bir göstergedir."
                    if zayif else "Ayırt edicilik sentetik veride ölçülmüştür; klinik doğrulama değildir.")}


def _alt_skor_ozeti(s: dict) -> dict:
    return {k: {"deger": None if v.deger is None else round(v.deger, 4), "durum": v.durum} for k, v in s.items()}


# ------------------------------------------------------------------ #
# Ana servis
# ------------------------------------------------------------------ #
def analiz_et(db, kisi_id: str, ek_ilaclar=(), referans: date = BUGUN) -> dict:
    kisi = db.get(Kisi, kisi_id)
    if not kisi:
        raise KisiBulunamadi(kisi_id)
    modeller = modelleri_yukle()            # model yoksa ModelBulunamadi (API → 503)
    girdi = girdileri_yukle(db, [kisi_id], referans)[0]

    # ---- Hastalık riskleri (ML ya da kural) ----
    hastalik_riskleri, sistem_olasiliklari, kayitlar = {}, {}, {}
    for hedef in cfg.HEDEFLER:
        if hedef in cfg.ISTEGE_BAGLI_HEDEFLER and hedef not in modeller:
            continue
        t = cfg.HEDEFLER[hedef]
        s = alt.alt_skorlar(girdi, hedef)
        tani_var = bool(set(t["etiket_hastaliklari"]) & girdi.tanilar)
        if hedef in modeller:
            kayit = modeller[hedef]
            paket = kayit["paket"]
            satir = pd.DataFrame([alt.ozellik_satiri(girdi, hedef)])[paket["ozellikler"]].astype(float)
            p = float(paket["model"].predict_proba(satir)[:, 1][0])
            satir0 = satir.copy()
            satir0["g_skor"] = 0.0                                   # karşı-olgusal: ailesel katkı olmasaydı
            p0 = float(paket["model"].predict_proba(satir0)[:, 1][0])
            kayitlar[hedef] = (kayit, satir)
            risk, yontem, ailesel = 100 * p, "xgboost", 100 * (p - p0)
            isaret = bool(p >= paket["esik"])
        else:
            risk, yontem, ailesel, isaret = kolon_kural_riski(girdi.yas, s["G"].deger), "kural", \
                cfg.KOLON_KURAL["aile_ek_puan"] * s["G"].deger, None
        hastalik_riskleri[hedef] = {
            "anahtar": hedef, "ad": t["ad"], "sade_ad": t["sade_ad"], "risk": int(round(risk)), "risk_ondalik": round(risk, 2),
            "duzey": risk_duzeyi(risk), "yontem": yontem, "ml_modeli": yontem == "xgboost",
            "tani_kaydi_var": tani_var, "ailesel_katki": round(ailesel, 2), "esik_ustu": isaret,
            "ayirt_edicilik": _ayirt_edicilik(modeller.get(hedef, {}).get("auc")),
            "degerlendirme_kanit": _degerlendirme_kaniti(hedef) if yontem == "xgboost" else None,
            "alt_skorlar": _alt_skor_ozeti(s)}
        if yontem == "xgboost":
            # Yeni, geriye uyumlu alan: mevcut alanlar değişmez
            hastalik_riskleri[hedef]["shap_faktorleri"] = shap_yonlu(*kayitlar[hedef])
        if yontem == "kural":
            hastalik_riskleri[hedef]["etiket"] = cfg.VARSAYIM_ETIKETI + " (kural tabanlı gösterge; ML modeli yok: yetersiz örnek)"

    # ---- Vücut sistemleri ----
    sistemler, belirleyenler = [], {}
    for anahtar, sistem in cfg.SISTEMLER.items():
        bilesenler = [hastalik_riskleri[x] for x in sistem.get("hedefler", (sistem["hedef"],)) if x in hastalik_riskleri]
        h = max(bilesenler, key=lambda x: (DUZEY_SIRASI[gosterim_duzeyi(x)], x["risk_ondalik"]))
        belirleyenler[anahtar] = h["anahtar"]
        sistemler.append({"anahtar": anahtar, "ad": sistem["ad"], "hedef": h["anahtar"], "risk": h["risk"],
                          "duzey": gosterim_duzeyi(h), "yontem": h["yontem"],
                          "aileselKatki": max(x["ailesel_katki"] for x in bilesenler),
                          "tani_kaydi_var": any(x["tani_kaydi_var"] for x in bilesenler),
                          "belirleyen_ad": h["ad"], "aciklama": sistem_aciklamasi(bilesenler),
                          "hedefler": [{"anahtar": x["anahtar"], "sade_ad": x["sade_ad"], "risk": x["risk"],
                                        "duzey": gosterim_duzeyi(x), "tani_kaydi_var": x["tani_kaydi_var"]}
                                       for x in bilesenler]})
        if h["ml_modeli"]:
            sistem_olasiliklari[anahtar] = h["risk_ondalik"]

    skor = saglik_izi_skoru([s["risk"] for s in sistemler])

    # ---- SHAP: sistemi belirleyen modelin grup katkıları, sistem riskiyle ağırlıklı ----
    toplam = {g: 0.0 for g in cfg.GRUP_ADLARI}
    for anahtar in cfg.SISTEMLER:
        if belirleyenler[anahtar] not in kayitlar:
            continue
        gr = shap_gruplari(*kayitlar[belirleyenler[anahtar]])
        pay = sum(gr.values()) or 1.0
        agirlik = max(sistem_olasiliklari[anahtar], 1e-6)
        for g, v in gr.items():
            toplam[g] += agirlik * v / pay
    yuzde = yuzdeleri_yuvarla(toplam)
    faktorler = [{"grup": g, "ad": cfg.GRUP_ARAYUZ_ADLARI[g], "ad_klinik": cfg.GRUP_ADLARI[g], "oran": yuzde[g]}
                 for g in cfg.GRUP_ADLARI]
    m_ogrenildi = all(m["paket"]["m_ogrenildi"] for m in modeller.values())

    # ---- Kural tabanlı karar destek: ilaç, alerji, tahlil, tarama ----
    ilaclar = [(i.ad, i.doz) for i in db.scalars(select(Ilac).where(Ilac.kisi_id == kisi_id, Ilac.durum == "active").order_by(Ilac.id))]
    alerjiler = [a.ad for a in db.scalars(select(Alerji).where(Alerji.kisi_id == kisi_id).order_by(Alerji.id))]
    tanilar = [(t.icd_kodu, t.ad) for t in db.scalars(select(Tani).where(
        Tani.kisi_id == kisi_id, Tani.klinik_durum == "active", Tani.dogrulama == "confirmed").order_by(Tani.id))]
    tahlil_satirlari = db.execute(select(Tahlil.test, Tahlil.deger, Tahlil.tarih).where(Tahlil.kisi_id == kisi_id)).all()
    tahlil_durumlari = kd.tahlil_degerlendir(tahlil_satirlari)

    ilac_listesi = kd.ilac_listesi(ilaclar, ek_ilaclar)
    cinsiyet = "male" if girdi.erkek else "female"
    bobrek = kd.bobrek_islevi(tahlil_durumlari, girdi.yas, cinsiyet)
    uyarilar = kd.ilac_uyarilari(ilac_listesi, [k for k, _ in tanilar], alerjiler, tahlil_durumlari,
                                 yas=girdi.yas, cinsiyet=cinsiyet, referans=referans)
    tahlil_uy = kd.tahlil_uyarilari(tahlil_durumlari, girdi.tanilar)
    aile_hastaliklari = set().union(*(h for _, h in girdi.akrabalar)) if girdi.akrabalar else set()
    taramalar = kd.tarama_takvimi(
        girdi.yas, cinsiyet, girdi.tanilar, girdi.icd_kodlari, girdi.bki, aile_hastaliklari,
        {h: r["risk_ondalik"] for h, r in hastalik_riskleri.items()}, referans, tahliller=tahlil_durumlari, sigara=girdi.sigara)

    tahlil_notlari = []
    if "k" in tahlil_durumlari and tahlil_durumlari["k"]["durum"] == "yuksek":
        d = tahlil_durumlari["k"]
        tahlil_notlari.append(f"Son serum potasyum {d['son']} {d['birim']} ({d['tarih']}), referans aralığının üzerinde.")
    if bobrek and bobrek["egfr"] < 60:
        tahlil_notlari.append(f"Son kreatinin {bobrek['kreatinin']} mg/dL ({bobrek['tarih']}): eGFR {bobrek['egfr']} "
                              f"{bobrek['birim']} ({bobrek['kategori']}, {bobrek['yontem']}); tek ölçümdür, KBH tanısı değildir.")
    tahlil_notlari += [u["mesaj"] for u in tahlil_uy]
    ozet = kd.hekim_ozeti(
        yas=girdi.yas, cinsiyet=cinsiyet, tanilar=tanilar, aile_katiliyor=girdi.aile_katiliyor,
        aile_ozeti=kd.aile_oykusu_ozeti(girdi.akrabalar), uyarilar=uyarilar, tahlil_notlari=tahlil_notlari,
        sistemler=sistemler, faktorler=faktorler, m_ogrenildi=m_ogrenildi, taramalar=taramalar)

    # ---- Aile durumu (kimliksiz; yalnızca sayılar) ----
    onayli = len(girdi.akrabalar)
    g_durumu = "yok" if onayli == 0 else ("tam" if onayli >= girdi.toplam_akraba else "kismi")
    m_skor = alt.m_skoru(girdi, "kardiyovaskuler")

    return {
        "kisi_id": kisi_id, "model_surumu": cfg.MODEL_SURUMU, "referans_tarihi": referans.isoformat(), "uyari": UYARI,
        "aile": {"katiliyor": girdi.aile_katiliyor, "onayli_akraba_sayisi": onayli, "toplam_akraba_sayisi": girdi.toplam_akraba,
                 "g_durumu": g_durumu},
        "saglik_izi_skoru": {"deger": skor, "yuksek_iyi": True,
                             "formul": f"100 − ({cfg.SKOR_W_EN_YUKSEK}·en yüksek sistem riski + {1 - cfg.SKOR_W_EN_YUKSEK}·sistem riski ortalaması)",
                             "etiket": cfg.VARSAYIM_ETIKETI},
        "sistemler": sistemler,
        "hastalik_riskleri": [hastalik_riskleri[h] for h in cfg.HASTALIK_LISTESI if h in hastalik_riskleri],
        "faktorler": faktorler,
        "faktor_notu": "Model katkı dağılımıdır (SHAP); nedensel klinik risk değildir.",
        "m_ogrenildi": m_ogrenildi,
        "mevsimsel_gosterge": {"deger": round(m_skor.deger, 3), "durum": m_skor.durum, "aciklama":
                               "Kural tabanlı gösterge; eğitim verisinde değişkenlik olmadığından model tarafından öğrenilmedi."},
        "ilac_uyarilari": uyarilar,
        "tahlil_uyarilari": tahlil_uy,
        "bobrek_islevi": bobrek,
        "tarama_takvimi": taramalar,
        "hekim_ozeti": ozet,
        "kapsam_notu": "İlaç/alerji kuralları küçük bir demo kural setidir; uyarı çıkmaması ilacın güvenli olduğu anlamına gelmez.",
        "trend": {"yeterli_gecmis": False, "etiketler": [], "degerler": [],
                  "mesaj": "Veritabanında geçmiş skor kaydı yok; trend gösterilemiyor."},
    }
