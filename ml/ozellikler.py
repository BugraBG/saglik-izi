"""Adım 1 — Özellik tablosu: her kişi = bir satır, modelin bakacağı sayılar.

Çalıştırma (proje kökünde):  python -m ml.ozellikler
Çıktı: ml/veri/ozellikler.csv  (.gitignore'da: veri her zaman fabrikadan yeniden üretilir)

Sütunlar:
  yas, erkek (1/0), bki, sigara (1/0)
  kendi_<hastalık>      : kişide o hastalığın TANI kaydı var mı (1/0). Teşhis edilmemiş hastalıklar burada 0'dır;
                          gerçek durum backend'deki gizli_hastalik tablosundadır (model değerlendirmesi için).
  aile1_<hastalık>      : 1. derece akrabalardan kaçında var (anne, baba, kardeş, çocuk)
  aile2_<hastalık>      : 2. derece (dede, nine, amca, hala, teyze, dayı, torun)
  aile3_<hastalık>      : 3. derece (kuzen)
GİZLİLİK: yalnızca aile analizine katılmayı ONAYLAMIŞ akrabalar sayılır (API'deki kuralın aynısı).
Satırlar yalnızca YAŞAYAN kohort kişileridir (demo ve vefat etmiş kişiler eğitime girmez);
vefat etmiş akrabaların hastalıkları ise aile öyküsü olarak sayılır.
"""
import sys
from collections import defaultdict
from pathlib import Path

import pandas as pd

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK / "backend"))   # backend'deki veritabanı kodunu kullanmak için

from sqlalchemy import select  # noqa: E402

from app.akrabalik import derece  # noqa: E402
from app.modeller import Kisi, Tani  # noqa: E402
from app.veritabani import SessionLocal  # noqa: E402
from veri.demo_kisiler import BUGUN  # noqa: E402

# ICD-10 kodunun başı → hastalık adı (frontend'deki eşleştirmeyle uyumlu)
HASTALIK_KODU = {
    "hipertansiyon": ("I10",),
    "diyabet": ("E11",),
    "hiperlipidemi": ("E78",),
    "astim": ("J45",),
    "hipotiroidi": ("E03",),
    "kolon": ("C18", "C19", "C20"),
    "kalp_krizi": ("I21", "I22", "I25.2"),
    "osteoporoz": ("M80", "M81"),
}
CIKTI = KOK / "ml" / "veri" / "ozellikler.csv"


def hastalik_adi(icd: str) -> str | None:
    for ad, onekler in HASTALIK_KODU.items():
        if icd.startswith(onekler):
            return ad
    return None


def yas(dogum) -> int:
    return BUGUN.year - dogum.year - ((BUGUN.month, BUGUN.day) < (dogum.month, dogum.day))


def tablo_olustur() -> pd.DataFrame:
    with SessionLocal() as db:
        kisiler = db.scalars(select(Kisi).where(~Kisi.demo)).all()   # demo kişiler eğitime girmez
        hastaliklari = defaultdict(set)
        for kid, icd in db.execute(select(Tani.kisi_id, Tani.icd_kodu).where(Tani.klinik_durum == "active")):
            ad = hastalik_adi(icd)
            if ad:
                hastaliklari[kid].add(ad)

    aileler = defaultdict(list)
    for k in kisiler:
        aileler[k.aile_no].append(k)

    satirlar = []
    for uyeler in aileler.values():
        agac = {k.id: (k.anne_id, k.baba_id) for k in uyeler}
        for k in uyeler:
            if k.vefat:
                continue
            satir = {"id": k.id, "yas": yas(k.dogum_tarihi), "erkek": int(k.cinsiyet == "male"),
                     "bki": k.bki, "sigara": int(bool(k.sigara))}
            for h in HASTALIK_KODU:
                satir[f"kendi_{h}"] = int(h in hastaliklari[k.id])
                for d in (1, 2, 3):
                    satir[f"aile{d}_{h}"] = 0
            for akraba in uyeler:
                if akraba.id == k.id or not akraba.aile_katilimi:
                    continue   # onay vermeyen akrabanın hastalıkları görülmez
                d = derece(agac, k.id, akraba.id)
                if d in (1, 2, 3):
                    for h in hastaliklari[akraba.id]:
                        satir[f"aile{d}_{h}"] += 1
            satirlar.append(satir)
    return pd.DataFrame(satirlar).set_index("id").sort_index()


if __name__ == "__main__":
    df = tablo_olustur()
    CIKTI.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(CIKTI)
    print(f"{len(df)} kişi × {df.shape[1]} sütun → {CIKTI.relative_to(KOK)}")
