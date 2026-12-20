"""Sağlık geçmişi uç noktaları (hekim ve birey ekranları aynı sunucu hesabını kullanır).

Yetki: /api/gecmis → kişinin kendisi ya da (engellenmemiş) hekim. /api/aile-gecmisi ve /api/karar-destek → YALNIZCA hekim.
Aile tedavi paylaşımı onayı → okuma: kişinin kendisi ya da hekim; yazma: yalnızca kişinin kendisi.
Akraba kimliği/adı hiçbir yanıtta yoktur. Tüm veriler sentetiktir.
"""
import sys
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import acil, denetim, gecmis
from .gecmis_modeller import AcilErisim, AileTedaviOnayi, HekimIslemKaydi, OnayGecmisi
from .kimlik import Kimlik, hekim_zorunlu, kimlik_al, veri_yetkisi, yalniz_kendisi
from .modeller import Kisi
from .veritabani import oturum_al

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from ml import tahmin  # noqa: E402

router = APIRouter()


def _kisi(db: Session, kisi_id: str, k: Kimlik | None = None, islem: str | None = None) -> Kisi:
    """Hasta yoksa 404; hekim + islem verilirse bulunamayan hasta denemesi 'ret/hasta_bulunamadi' olarak kaydedilir."""
    kisi = db.get(Kisi, kisi_id)
    if not kisi:
        if islem:
            denetim.hekim_islemi(db, k, kisi_id, islem)
        raise HTTPException(404, detail=f"Hasta bulunamadı: {kisi_id}")
    return kisi


@router.get("/api/gecmis/{kisi_id}")
def gecmis_getir(kisi_id: str, db: Session = Depends(oturum_al), k: Kimlik | None = Depends(kimlik_al)):
    """Tanılar (kaynak/kesinlik/durum/seyir), zaman çizelgesi, ilaç dönemleri, tedavi sonuç analizi, eksik veriler."""
    veri_yetkisi(db, kisi_id, k, 'gecmis')
    _kisi(db, kisi_id, k, 'gecmis')
    denetim.hekim_islemi(db, k, kisi_id, 'gecmis')
    return gecmis.kisi_gecmisi(db, kisi_id)


@router.get("/api/aile-gecmisi/{kisi_id}")
def aile_gecmisi(kisi_id: str, db: Session = Depends(oturum_al), k: Kimlik | None = Depends(kimlik_al)):
    """Ailevi hastalık ve tedavi geçmişi analizi (YALNIZCA hekim). Onay yoksa akraba verisi yoktur; kimlik/ad hiçbir zaman yoktur."""
    hekim_zorunlu(db, kisi_id, k, 'aile_gecmisi')
    veri_yetkisi(db, kisi_id, k, 'aile_gecmisi')
    _kisi(db, kisi_id, k, 'aile_gecmisi')
    denetim.hekim_islemi(db, k, kisi_id, 'aile_gecmisi')
    return gecmis.aile_gecmisi(db, kisi_id)


class TedaviOnayi(BaseModel):
    onay: bool


@router.get("/api/onay/aile-tedavi/{kisi_id}", response_model=TedaviOnayi)
def tedavi_onayi_oku(kisi_id: str, db: Session = Depends(oturum_al), k: Kimlik | None = Depends(kimlik_al)):
    veri_yetkisi(db, kisi_id, k, 'onay_oku_tedavi')
    _kisi(db, kisi_id, k, 'onay_oku_tedavi')
    denetim.hekim_islemi(db, k, kisi_id, 'onay_oku_tedavi')
    return TedaviOnayi(onay=gecmis.tedavi_onayi(db, kisi_id))


@router.put("/api/onay/aile-tedavi/{kisi_id}", response_model=TedaviOnayi)
def tedavi_onayi_kaydet(kisi_id: str, govde: TedaviOnayi, db: Session = Depends(oturum_al), k: Kimlik | None = Depends(kimlik_al)):
    """Kişi, ilaç/tedavi geçmişinin yakınlarının hekimine gösterilmesine AYRICA izin verir ya da geri alır (YALNIZCA kendisi).

    ATOMİK: onay satırı ve OnayGecmisi satırı (gerekirse "ilk durum" satırıyla) TEK commit'te yazılır; biri başarısız olursa
    hiçbiri kalıcı olmaz."""
    yalniz_kendisi(kisi_id, k, db, 'onay_yaz_tedavi')
    _kisi(db, kisi_id)
    kayit = db.get(AileTedaviOnayi, kisi_id)
    onceki = bool(kayit.onay) if kayit else False         # kayıt yok = onay YOK
    kayit = kayit or AileTedaviOnayi(kisi_id=kisi_id)
    try:
        kayit.onay, kayit.zaman = govde.onay, datetime.now()
        db.add(kayit)
        denetim.onay_degisti(db, kisi_id, 'aile_tedavi', govde.onay, onceki=onceki, commit=False)
        db.commit()
    except Exception:
        db.rollback()
        raise
    return TedaviOnayi(onay=kayit.onay)


@router.get("/api/karar-destek/{kisi_id}")
def karar_destek(kisi_id: str, db: Session = Depends(oturum_al), k: Kimlik | None = Depends(kimlik_al)):
    """Hekim için yapılandırılmış karar destek özeti: kronik/akut/bulaşıcı/kalıtsal bulgular, tedavi geçmişi bulguları, eksik veriler,
    dikkat noktaları. Tanı koymaz, tedavi önermez; risk tahmini ve kayıtlı tanıyı AYRI tutar."""
    hekim_zorunlu(db, kisi_id, k, 'karar_destek')
    veri_yetkisi(db, kisi_id, k, 'karar_destek')
    _kisi(db, kisi_id, k, 'karar_destek')
    kayit = denetim.hekim_islemi(db, k, kisi_id, 'karar_destek')
    try:
        analiz = tahmin.analiz_et(db, kisi_id)
    except tahmin.ModelBulunamadi as hata:
        denetim.hata_isaretle(db, kayit, 'model_yok')
        raise HTTPException(503, detail=f"Risk modeli kullanılamıyor: {hata}")
    return gecmis.karar_destek_ozeti(db, kisi_id, analiz)


class IslemCikti(BaseModel):
    sicil: str
    doktor: str
    islem: str
    zaman: datetime
    # Paket 5 (yalnızca ekleme): eski satırlarda islem önekinden yorumlanır (denetim.sonuc_neden)
    sonuc: str = "izin"          # izin / ret / hata
    neden: str | None = None


class OnayCikti(BaseModel):
    onay_turu: str
    onay: bool
    zaman: datetime | None       # gerçek tarihi bilinmeyen eski/sentetik "ilk durum" satırlarında BOŞ (tarih uydurulmaz)
    # Paket 5 (yalnızca ekleme): eski satırlarda bilinmeyen değerler 'legacy-unknown' görünür
    metin_surumu: str = denetim.BILINMEYEN
    aktor: str = denetim.BILINMEYEN
    kaynak: str = denetim.BILINMEYEN
    kapsam: str | None = None
    sanal_ilk_durum: bool = False   # True: satır veritabanında YOK; geçmişi olmayan türün mevcut durumu "ilk durum" olarak sunuluyor


class EngelGecmisiCikti(BaseModel):
    eylem: str                  # engel_konuldu / engel_kaldirildi
    zaman: datetime | None
    hekim_kodu: str | None      # hekim sicilinin SHA-256 öneki (ham sicil değil)


class AcilErisimCikti(BaseModel):
    doktor: str
    sicil: str
    gerekce: str              # acil_servis / yatis
    gerekce_metni: str
    amac: str                 # HL7 v3 ActReason: ETREAT / TREAT
    politika_asimi: str       # BTG
    baslangic: datetime
    bitis: datetime
    sonlandirma: datetime | None = None


class DenetimOzeti(BaseModel):
    hekim_islemleri: list[IslemCikti]     # en yeniden eskiye, son 100
    onay_degisiklikleri: list[OnayCikti]  # en yeniden eskiye, son 100 (+ geçmişi olmayan türler için sanal ilk durum)
    # Paket 5 (yalnızca ekleme):
    engel_gecmisi: list[EngelGecmisiCikti] = []   # engel koyma/kaldırma, en yeniden eskiye, son 100
    yetkisiz_deneme_sayisi: int = 0               # hekim olmayan / kimliksiz / başka birey denemeleri (kimlik bilgisi içermez)
    acil_erisimler: list[AcilErisimCikti] = []    # acil erişim (break-glass) beyanları, yeniden eskiye, son 100


def _onay_cikti(o: OnayGecmisi) -> OnayCikti:
    return OnayCikti(onay_turu=o.onay_turu, onay=o.onay, zaman=o.zaman,
                     metin_surumu=o.metin_surumu or denetim.BILINMEYEN, aktor=o.aktor or denetim.BILINMEYEN,
                     kaynak=o.kaynak or denetim.BILINMEYEN, kapsam=o.kapsam or denetim.KAPSAM.get(o.onay_turu))


def _sanal_ilk_durumlar(db: Session, kisi: Kisi) -> list[OnayCikti]:
    """Hiç geçmiş satırı olmayan onay türleri için mevcut durumu "ilk durum" olarak GÖSTERİR (veritabanına yazmaz; tarih yok)."""
    var = set(db.scalars(select(OnayGecmisi.onay_turu).where(OnayGecmisi.kisi_id == kisi.id).distinct()))
    mevcut = {"aile_analizi": bool(kisi.aile_katilimi), "aile_tedavi": gecmis.tedavi_onayi(db, kisi.id)}
    return [OnayCikti(onay_turu=t, onay=d, zaman=None, metin_surumu=denetim.BILINMEYEN, aktor=denetim.BILINMEYEN,
                      kaynak=denetim.KAYNAK_ESKI, kapsam=denetim.KAPSAM[t], sanal_ilk_durum=True)
            for t, d in mevcut.items() if t not in var]


@router.get("/api/denetim/{kisi_id}", response_model=DenetimOzeti)
def denetim_ozeti(kisi_id: str, db: Session = Depends(oturum_al), k: Kimlik | None = Depends(kimlik_al)):
    """Kişi, verisine hangi hekimin hangi işlemi ne zaman yaptığını ve onay değişikliklerini görür (YALNIZCA kendisi)."""
    yalniz_kendisi(kisi_id, k, db, 'denetim_oku')
    kisi = _kisi(db, kisi_id)
    # Hekim satırları (sicil dolu); sicilsiz satırlar (hekim olmayan/kimliksiz denemeler) yalnızca sayı olarak verilir
    islemler = db.scalars(select(HekimIslemKaydi).where(HekimIslemKaydi.hasta_id == kisi_id, HekimIslemKaydi.sicil.is_not(None))
                          .order_by(HekimIslemKaydi.zaman.desc(), HekimIslemKaydi.id.desc()).limit(100))
    sirala = (OnayGecmisi.zaman.desc().nulls_last(), OnayGecmisi.id.desc())
    onaylar = db.scalars(select(OnayGecmisi).where(OnayGecmisi.kisi_id == kisi_id, OnayGecmisi.onay_turu != "erisim_engeli")
                         .order_by(*sirala).limit(100))
    engeller = db.scalars(select(OnayGecmisi).where(OnayGecmisi.kisi_id == kisi_id, OnayGecmisi.onay_turu == "erisim_engeli")
                          .order_by(*sirala).limit(100))
    yetkisiz = db.scalar(select(func.count()).select_from(HekimIslemKaydi).where(
        HekimIslemKaydi.hasta_id == kisi_id, HekimIslemKaydi.sicil.is_(None), HekimIslemKaydi.sonuc == denetim.RET)) or 0
    def islem_cikti(i):
        sonuc, neden = denetim.sonuc_neden(i)
        return IslemCikti(sicil=i.sicil, doktor=i.doktor, islem=i.islem, zaman=i.zaman, sonuc=sonuc, neden=neden)
    return DenetimOzeti(
        hekim_islemleri=[islem_cikti(i) for i in islemler],
        onay_degisiklikleri=[_onay_cikti(o) for o in onaylar] + _sanal_ilk_durumlar(db, kisi),
        engel_gecmisi=[EngelGecmisiCikti(eylem="engel_konuldu" if e.onay else "engel_kaldirildi", zaman=e.zaman, hekim_kodu=e.hedef)
                       for e in engeller],
        yetkisiz_deneme_sayisi=yetkisiz,
        acil_erisimler=[AcilErisimCikti(**acil.cikti(a)) for a in db.scalars(
            select(AcilErisim).where(AcilErisim.hasta_id == kisi_id).order_by(AcilErisim.baslangic.desc(), AcilErisim.id.desc())
            .limit(100))])
