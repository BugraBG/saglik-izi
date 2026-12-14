"""Sağlık İzi API'si.

Çalıştırma (backend klasöründe):
    python -m uvicorn app.main:app --port 8000
(Windows'ta --reload takılabiliyor; kod değişince sunucuyu elle yeniden başlatın.)

YETKİ (e-Nabız modeli): sağlık verisini kişinin kendisi ve hekimler görür; hekimin her açışı kaydedilir,
hasta istediği hekimi engelleyebilir. Tüm sağlık verisi uç noktaları bilet ister.
Belgeler: http://localhost:8000/docs
"""
from datetime import datetime

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import fhir, kimlik
from .akrabalik import derece
from .kimlik import Kimlik, giris_gerekli, kimlik_al, veri_yetkisi, yalniz_kendisi
from .modeller import Alerji, ErisimEngeli, ErisimKaydi, Ilac, Kisi, Tahlil, Tani
from .testler import TESTLER
from .veritabani import oturum_al

app = FastAPI(
    title="Sağlık İzi API",
    description="Simüle e-Nabız (FHIR R4) ve e-Devlet servisleri. Tüm kişiler sentetiktir.",
    version="0.1.0",
)

# Frontend 8765 portundan sunulur; tarayıcı başka porta istek atabilsin diye izin veriyoruz
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:8765", "http://127.0.0.1:8765"],
    allow_methods=["GET", "PUT", "POST", "DELETE"],
    allow_headers=["Authorization", "Accept", "Content-Type"],
)

app.include_router(kimlik.router)   # giriş: simüle e-Devlet OAuth + demo hekim

FHIR_JSON = "application/fhir+json"


@app.get("/")
def saglik_kontrolu():
    return {"durum": "çalışıyor", "not": "Tüm veriler sentetiktir."}


# ------------------------------------------------------------------ #
# Simüle e-Nabız (FHIR R4)
# Kural (e-Nabız modeli): kişinin kendisi görür; hekim, hasta onu engellemediyse görür.
# ------------------------------------------------------------------ #
@app.get("/mock/enabiz/fhir/Patient/{hasta_id}")
def hasta_getir(hasta_id: str, db: Session = Depends(oturum_al), k: Kimlik | None = Depends(kimlik_al)):
    veri_yetkisi(db, hasta_id, k)
    kisi = _hasta_bul(db, hasta_id)
    if k.rol == "hekim":
        # Hekimin kaydı her açışı hastanın "kim baktı" listesine yazılır
        db.add(ErisimKaydi(hasta_id=hasta_id, sicil=k.sicil, doktor=k.ad, zaman=datetime.now()))
        db.commit()
    return fhir.hasta(kisi)


@app.get("/mock/enabiz/fhir/Condition")
def tanilar(patient: str, db: Session = Depends(oturum_al), k: Kimlik | None = Depends(kimlik_al)):
    veri_yetkisi(db, patient, k)
    satirlar = db.scalars(select(Tani).where(Tani.kisi_id == patient).order_by(Tani.id))
    return fhir.bundle([fhir.tani(t) for t in satirlar])


@app.get("/mock/enabiz/fhir/MedicationStatement")
def ilaclar(patient: str, db: Session = Depends(oturum_al), k: Kimlik | None = Depends(kimlik_al)):
    veri_yetkisi(db, patient, k)
    satirlar = db.scalars(select(Ilac).where(Ilac.kisi_id == patient).order_by(Ilac.id))
    return fhir.bundle([fhir.ilac(i) for i in satirlar])


@app.get("/mock/enabiz/fhir/AllergyIntolerance")
def alerjiler(patient: str, db: Session = Depends(oturum_al), k: Kimlik | None = Depends(kimlik_al)):
    veri_yetkisi(db, patient, k)
    satirlar = db.scalars(select(Alerji).where(Alerji.kisi_id == patient).order_by(Alerji.id))
    return fhir.bundle([fhir.alerji(a) for a in satirlar])


@app.get("/mock/enabiz/fhir/Observation")
def tahliller(patient: str, code: str | None = None, db: Session = Depends(oturum_al),
              k: Kimlik | None = Depends(kimlik_al)):
    """Tahlil sonuçları, eskiden yeniye. code: LOINC kodu ya da kısa kod (ör. 4548-4 veya hba1c)."""
    veri_yetkisi(db, patient, k)
    sorgu = select(Tahlil).where(Tahlil.kisi_id == patient)
    if code:
        kisa = next((kod for kod, v in TESTLER.items() if code in (kod, v[0])), None)
        if not kisa:
            return fhir.bundle([])
        sorgu = sorgu.where(Tahlil.test == kisa)
    return fhir.bundle([fhir.tahlil(t) for t in db.scalars(sorgu.order_by(Tahlil.tarih, Tahlil.id))])


# ------------------------------------------------------------------ #
# Simüle e-Devlet soy ağacı
# ------------------------------------------------------------------ #
@app.get("/mock/edevlet/soyagaci")
def soyagaci(patient: str, db: Session = Depends(oturum_al), k: Kimlik | None = Depends(kimlik_al)):
    veri_yetkisi(db, patient, k)
    kisi = db.get(Kisi, patient)
    if not kisi:
        return fhir.bundle([])
    # "Hem görür hem görülür": aile analizine katılmayan, akrabalarının hastalıklarını da göremez
    hasta_katiliyor = kisi.aile_katilimi

    aile = db.scalars(select(Kisi).where(Kisi.aile_no == kisi.aile_no)).all()
    agac = {a.id: (a.anne_id, a.baba_id) for a in aile}

    # Akrabaların aktif tanıları tek sorguda
    tani_kodlari: dict[str, list[str]] = {}
    for kisi_id, kod in db.execute(
        select(Tani.kisi_id, Tani.icd_kodu)
        .where(Tani.kisi_id.in_(agac.keys()), Tani.klinik_durum == "active")
    ):
        tani_kodlari.setdefault(kisi_id, []).append(kod)

    kayitlar = []
    for akraba in aile:
        if akraba.id == kisi.id:
            continue
        d = derece(agac, kisi.id, akraba.id)
        if d not in (1, 2, 3):
            continue  # eş, eşin ailesi veya daha uzak akraba
        kayitlar.append((d, fhir.aile_oykusu(kisi.id, d, hasta_katiliyor and akraba.aile_katilimi,
                                              tani_kodlari.get(akraba.id, []))))
    # Yakından uzağa sırala; sıra kimin kim olduğunu ele vermesin diye kimlikle değil dereceyle
    kayitlar.sort(key=lambda x: x[0])
    return fhir.bundle([kayit for _, kayit in kayitlar])


def _hasta_bul(db: Session, hasta_id: str) -> Kisi:
    kisi = db.get(Kisi, hasta_id)
    if not kisi:
        raise HTTPException(404, detail=f"Hasta bulunamadı: {hasta_id}")
    return kisi


# ------------------------------------------------------------------ #
# Onaylar: aile analizine katılım
# ------------------------------------------------------------------ #
class AileOnayi(BaseModel):
    katiliyor: bool


@app.get("/api/onay/aile/{hasta_id}", response_model=AileOnayi)
def aile_onayi_oku(hasta_id: str, db: Session = Depends(oturum_al), k: Kimlik | None = Depends(kimlik_al)):
    veri_yetkisi(db, hasta_id, k)
    return AileOnayi(katiliyor=_hasta_bul(db, hasta_id).aile_katilimi)


@app.put("/api/onay/aile/{hasta_id}", response_model=AileOnayi)
def aile_onayi_kaydet(hasta_id: str, onay: AileOnayi, db: Session = Depends(oturum_al),
                      k: Kimlik = Depends(giris_gerekli)):
    """Kişi aile analizine katılır ya da ayrılır (YALNIZCA kendisi). Ayrılırsa hastalıkları
    akrabalarına gösterilmez, akrabalarınınkini de göremez."""
    yalniz_kendisi(hasta_id, k)
    kisi = _hasta_bul(db, hasta_id)
    kisi.aile_katilimi = onay.katiliyor
    db.commit()
    return AileOnayi(katiliyor=kisi.aile_katilimi)


# ------------------------------------------------------------------ #
# Hekim erişimi (e-Nabız modeli): hekim varsayılan olarak görür; her açış kaydedilir;
# hasta, kayıtlarına bakan bir hekimi engelleyebilir (ve engeli kaldırabilir). Yalnızca hastanın kendisi.
# ------------------------------------------------------------------ #
class ErisimKaydiCikti(BaseModel):
    sicil: str
    doktor: str
    zaman: datetime


class Engel(BaseModel):
    sicil: str
    doktor: str
    zaman: datetime


class ErisimOzeti(BaseModel):
    kayitlar: list[ErisimKaydiCikti]   # en yeniden eskiye, son 50 açış
    engeller: list[Engel]


@app.get("/api/erisim/{hasta_id}", response_model=ErisimOzeti)
def erisim_ozeti(hasta_id: str, db: Session = Depends(oturum_al), k: Kimlik = Depends(giris_gerekli)):
    yalniz_kendisi(hasta_id, k)
    _hasta_bul(db, hasta_id)
    kayitlar = db.scalars(select(ErisimKaydi).where(ErisimKaydi.hasta_id == hasta_id)
                          .order_by(ErisimKaydi.zaman.desc()).limit(50))
    engeller = db.scalars(select(ErisimEngeli).where(ErisimEngeli.hasta_id == hasta_id)
                          .order_by(ErisimEngeli.zaman))
    return ErisimOzeti(
        kayitlar=[ErisimKaydiCikti(sicil=e.sicil, doktor=e.doktor, zaman=e.zaman) for e in kayitlar],
        engeller=[Engel(sicil=e.sicil, doktor=e.doktor, zaman=e.zaman) for e in engeller],
    )


@app.put("/api/erisim/{hasta_id}/engel/{sicil}", response_model=Engel)
def hekimi_engelle(hasta_id: str, sicil: str, db: Session = Depends(oturum_al), k: Kimlik = Depends(giris_gerekli)):
    """Hasta, kayıtlarına daha önce bakmış bir hekimi engeller."""
    yalniz_kendisi(hasta_id, k)
    sicil = sicil.strip().upper()
    son = db.scalar(select(ErisimKaydi).where(ErisimKaydi.hasta_id == hasta_id, ErisimKaydi.sicil == sicil)
                    .order_by(ErisimKaydi.zaman.desc()).limit(1))
    if not son:
        raise HTTPException(404, detail="Bu hekim kayıtlarınıza hiç bakmamış.")
    engel = db.get(ErisimEngeli, (hasta_id, sicil)) or ErisimEngeli(
        hasta_id=hasta_id, sicil=sicil, doktor=son.doktor, zaman=datetime.now())
    db.add(engel)
    db.commit()
    return Engel(sicil=engel.sicil, doktor=engel.doktor, zaman=engel.zaman)


@app.delete("/api/erisim/{hasta_id}/engel/{sicil}", status_code=204)
def engeli_kaldir(hasta_id: str, sicil: str, db: Session = Depends(oturum_al), k: Kimlik = Depends(giris_gerekli)):
    yalniz_kendisi(hasta_id, k)
    engel = db.get(ErisimEngeli, (hasta_id, sicil.strip().upper()))
    if engel:
        db.delete(engel)
        db.commit()
