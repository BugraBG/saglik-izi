"""Adım 1 — Özellik girdileri: her kişi = bir satır, modelin bakacağı ham bilgiler.

Çalıştırma (proje kökünde):  python -m ml.ozellikler
Çıktı: ml/veri/ozellikler.csv  (.gitignore'da: veri her zaman fabrikadan yeniden üretilir)

Bu modül hem EĞİTİMDE (ml/egitim.py) hem CANLI TAHMİNDE (ml/tahmin.py) aynı yolu kullanır:
`girdileri_yukle()` veritabanından KisiGirdisi nesneleri üretir; alt skorlar (ml/alt_skorlar.py) bunlardan hesaplanır.

Kullanılan veritabanı sütunları (veri sızıntısı önlemi): Kisi.dogum_tarihi, cinsiyet, bki, sigara, aile_katilimi, aile_no,
anne_id, baba_id + Tani.icd_kodu (yalnızca klinik_durum='active' VE dogrulama='confirmed').
KULLANILMAZ: Tahlil (hastalıktan türetildiği için), Ilac (tanıyı ele verir), GizliHastalik (yalnızca eğitim ETİKETİ).

AİLE GİZLİLİĞİ — çift taraflı onay: bir akrabanın tanıları ancak (hastanın kendi Kisi.aile_katilimi == True) VE
(akrabanın Kisi.aile_katilimi == True) ise hesaba katılır. Aksi halde o akraba yok sayılır (G'ye katkısı sıfır).
KisiGirdisi akrabaları kimliksiz tutar: yalnızca (derece, hastalık kümesi).

Eski sütunlar (kendi_<hastalık>, aile1_/aile2_/aile3_<hastalık>) `tablo_olustur()` ile hâlâ üretilir.
"""
import sys
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK / "backend"))   # backend'deki veritabanı kodunu kullanmak için

from sqlalchemy import select  # noqa: E402

from app.akrabalik import derece  # noqa: E402
from app.modeller import Kisi, Tani  # noqa: E402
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


def yas(dogum, referans=BUGUN) -> int:
    return referans.year - dogum.year - ((referans.month, referans.day) < (dogum.month, dogum.day))


@dataclass
class KisiGirdisi:
    """Bir kişinin model girdisine dönüşecek ham bilgileri. Akrabalar kimliksizdir."""
    id: str
    yas: int
    erkek: int
    bki: float | None                      # None = bilinmiyor (0 değildir)
    sigara: int | None                     # None = bilinmiyor
    tanilar: frozenset                     # aktif+doğrulanmış tanılardan çıkan hastalık adları (HASTALIK_KODU anahtarları)
    icd_kodlari: tuple                     # aynı tanıların ham ICD-10 kodları (akut enfeksiyon kuralları için)
    aile_katiliyor: bool                   # kişinin KENDİ aile analizi onayı
    akrabalar: tuple = ()                  # YALNIZCA çift taraflı onaylı akrabalar: (derece, hastalık kümesi)
    toplam_akraba: int = 0                 # 1–3. dereceden kayıtlı akraba sayısı (onaydan bağımsız; yalnızca sayı)
    aile_no: int = 0
    vefat: bool = False
    demo: bool = False
    ay: int = BUGUN.month                  # mevsim bileşeni için referans ay (tekrarlanabilirlik: BUGUN)


def _tani_kumeleri(db, kisi_idleri):
    hastaliklari = defaultdict(set)
    kodlar = defaultdict(list)
    sorgu = select(Tani.kisi_id, Tani.icd_kodu).where(
        Tani.kisi_id.in_(kisi_idleri), Tani.klinik_durum == "active", Tani.dogrulama == "confirmed")
    for kid, icd in db.execute(sorgu):
        kodlar[kid].append(icd)
        ad = hastalik_adi(icd)
        if ad:
            hastaliklari[kid].add(ad)
    return hastaliklari, kodlar


def girdileri_yukle(db, kisi_idleri=None, referans=BUGUN) -> list:
    """Girdi nesnelerini üretir.

    kisi_idleri=None → eğitim kohortu: demo OLMAYAN ve YAŞAYAN herkes (satır olarak).
    kisi_idleri=[...] → yalnızca bu kişiler (canlı tahmin; demo ya da vefat fark etmez).
    Akrabalar kişinin ailesinden (aynı aile_no) alınır; vefat etmiş akrabaların hastalıkları aile öyküsü sayılır."""
    if kisi_idleri is None:
        hedefler = db.scalars(select(Kisi).where(~Kisi.demo, ~Kisi.vefat)).all()
    else:
        hedefler = [k for k in (db.get(Kisi, i) for i in kisi_idleri) if k]
    aile_nolari = {k.aile_no for k in hedefler}
    if not aile_nolari:
        return []
    aile = defaultdict(list)
    for k in db.scalars(select(Kisi).where(Kisi.aile_no.in_(aile_nolari))):
        aile[k.aile_no].append(k)
    hastaliklari, kodlar = _tani_kumeleri(db, [k.id for uyeler in aile.values() for k in uyeler])

    sonuc = []
    for hedef in sorted(hedefler, key=lambda k: k.id):
        uyeler = aile[hedef.aile_no]
        agac = {u.id: (u.anne_id, u.baba_id) for u in uyeler}
        onayli, toplam = [], 0
        for akraba in uyeler:
            if akraba.id == hedef.id:
                continue
            d = derece(agac, hedef.id, akraba.id)
            if d not in (1, 2, 3):
                continue   # eş, eşin ailesi ya da daha uzak akraba
            toplam += 1
            # ÇİFT TARAFLI ONAY: hastanın kendisi VE akraba aile analizine katılıyor olmalı
            if hedef.aile_katilimi and akraba.aile_katilimi:
                onayli.append((d, frozenset(hastaliklari.get(akraba.id, ()))))
        sonuc.append(KisiGirdisi(
            id=hedef.id, yas=yas(hedef.dogum_tarihi, referans), erkek=int(hedef.cinsiyet == "male"),
            bki=hedef.bki, sigara=None if hedef.sigara is None else int(hedef.sigara),
            tanilar=frozenset(hastaliklari.get(hedef.id, ())), icd_kodlari=tuple(kodlar.get(hedef.id, ())),
            aile_katiliyor=bool(hedef.aile_katilimi), akrabalar=tuple(sorted(onayli, key=lambda x: x[0])),
            toplam_akraba=toplam, aile_no=hedef.aile_no, vefat=bool(hedef.vefat), demo=bool(hedef.demo),
            ay=referans.month))
    return sonuc


def tablo_olustur() -> pd.DataFrame:
    """Eski biçimli özellik tablosu (kendi_/aile1_/aile2_/aile3_ sütunları). Artık çift taraflı onayı da uygular."""
    from app.veritabani import SessionLocal
    with SessionLocal() as db:
        girdiler = girdileri_yukle(db)
    satirlar = []
    for g in girdiler:
        satir = {"id": g.id, "yas": g.yas, "erkek": g.erkek, "bki": g.bki, "sigara": g.sigara}
        for h in HASTALIK_KODU:
            satir[f"kendi_{h}"] = int(h in g.tanilar)
            for d in (1, 2, 3):
                satir[f"aile{d}_{h}"] = 0
        for d, hastaliklar in g.akrabalar:
            for h in hastaliklar:
                satir[f"aile{d}_{h}"] += 1
        satirlar.append(satir)
    return pd.DataFrame(satirlar).set_index("id").sort_index()


if __name__ == "__main__":
    df = tablo_olustur()
    CIKTI.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(CIKTI)
    print(f"{len(df)} kişi × {df.shape[1]} sütun → {CIKTI.relative_to(KOK)}")
