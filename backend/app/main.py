"""Sağlık İzi API'si.

Çalıştırma (backend klasöründe):
    python -m uvicorn app.main:app --port 8000
(Windows'ta --reload takılabiliyor; kod değişince sunucuyu elle yeniden başlatın.)

GÜVENLİK DURUMU: giriş, hekim araması, onay ve erişim uç noktaları bilet ister. FHIR veri uç noktaları
(/mock/enabiz/..., /mock/edevlet/soyagaci) henüz bilet İSTEMEZ: hekimin hangi hastayı görebileceği
erişim tasarımı kararına bağlı (frontend'de "hasta onayı" akışı). Karar sonrası açılacak.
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
from .kimlik import Kimlik, giris_gerekli, hekim_gerekli, kendisi_ya_da_hekim, yalniz_kendisi
from .modeller import Alerji, Erisim, Ilac, Kisi, Tahlil, Tani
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
# ------------------------------------------------------------------ #
@app.get("/mock/enabiz/fhir/Patient/{hasta_id}")
def hasta_getir(hasta_id: str, db: Session = Depends(oturum_al)):
    kisi = db.get(Kisi, hasta_id)
    if not kisi:
        raise HTTPException(404, detail=f"Hasta bulunamadı: {hasta_id}")
    return fhir.hasta(kisi)


@app.get("/mock/enabiz/fhir/Condition")
def tanilar(patient: str, db: Session = Depends(oturum_al)):
    satirlar = db.scalars(select(Tani).where(Tani.kisi_id == patient).order_by(Tani.id))
    return fhir.bundle([fhir.tani(t) for t in satirlar])


@app.get("/mock/enabiz/fhir/MedicationStatement")
def ilaclar(patient: str, db: Session = Depends(oturum_al)):
    satirlar = db.scalars(select(Ilac).where(Ilac.kisi_id == patient).order_by(Ilac.id))
    return fhir.bundle([fhir.ilac(i) for i in satirlar])


@app.get("/mock/enabiz/fhir/AllergyIntolerance")
def alerjiler(patient: str, db: Session = Depends(oturum_al)):
    satirlar = db.scalars(select(Alerji).where(Alerji.kisi_id == patient).order_by(Alerji.id))
    return fhir.bundle([fhir.alerji(a) for a in satirlar])


@app.get("/mock/enabiz/fhir/Observation")
def tahliller(patient: str, code: str | None = None, db: Session = Depends(oturum_al)):
    """Tahlil sonuçları, eskiden yeniye. code: LOINC kodu ya da kısa kod (ör. 4548-4 veya hba1c)."""
    sorgu = select(Tahlil).where(Tahlil.kisi_id == patient)
    if code:
        kisa = next((k for k, v in TESTLER.items() if code in (k, v[0])), None)
        if not kisa:
            return fhir.bundle([])
        sorgu = sorgu.where(Tahlil.test == kisa)
    return fhir.bundle([fhir.tahlil(t) for t in db.scalars(sorgu.order_by(Tahlil.tarih, Tahlil.id))])


# ------------------------------------------------------------------ #
# Simüle e-Devlet soy ağacı
# ------------------------------------------------------------------ #
@app.get("/mock/edevlet/soyagaci")
def soyagaci(patient: str, db: Session = Depends(oturum_al)):
    kisi = db.get(Kisi, patient)
    if not kisi:
        return fhir.bundle([])
    # "Hem görür hem görülür": aile analizine katılmayan, akrabalarının hastalıklarını da göremez
    hasta_katiliyor = kisi.aile_katilimi

    aile = db.scalars(select(Kisi).where(Kisi.aile_no == kisi.aile_no)).all()
    agac = {k.id: (k.anne_id, k.baba_id) for k in aile}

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
    return fhir.bundle([k for _, k in kayitlar])


# ------------------------------------------------------------------ #
# Onaylar: aile analizine katılım
# ------------------------------------------------------------------ #
class AileOnayi(BaseModel):
    katiliyor: bool


@app.get("/api/onay/aile/{hasta_id}", response_model=AileOnayi)
def aile_onayi_oku(hasta_id: str, db: Session = Depends(oturum_al), k: Kimlik = Depends(giris_gerekli)):
    kendisi_ya_da_hekim(hasta_id, k)
    kisi = db.get(Kisi, hasta_id)
    if not kisi:
        raise HTTPException(404, detail=f"Hasta bulunamadı: {hasta_id}")
    return AileOnayi(katiliyor=kisi.aile_katilimi)


@app.put("/api/onay/aile/{hasta_id}", response_model=AileOnayi)
def aile_onayi_kaydet(hasta_id: str, onay: AileOnayi, db: Session = Depends(oturum_al),
                      k: Kimlik = Depends(giris_gerekli)):
    """Kişi aile analizine katılır ya da ayrılır (YALNIZCA kendisi). Ayrılırsa hastalıkları
    akrabalarına gösterilmez, akrabalarınınkini de göremez."""
    yalniz_kendisi(hasta_id, k)
    kisi = db.get(Kisi, hasta_id)
    if not kisi:
        raise HTTPException(404, detail=f"Hasta bulunamadı: {hasta_id}")
    kisi.aile_katilimi = onay.katiliyor
    db.commit()
    return AileOnayi(katiliyor=kisi.aile_katilimi)


# ------------------------------------------------------------------ #
# Onaylar: hekimin hasta kayıtlarına erişimi
# ------------------------------------------------------------------ #
class ErisimTalebi(BaseModel):
    talepNo: str
    doktor: str | None = None   # yok sayılır: doktor adı hekimin girişinden alınır


class ErisimYaniti(BaseModel):
    onay: bool


class ErisimDurumu(BaseModel):
    talepNo: str
    doktor: str
    durum: str


def _hasta_bul(db: Session, hasta_id: str) -> Kisi:
    kisi = db.get(Kisi, hasta_id)
    if not kisi:
        raise HTTPException(404, detail=f"Hasta bulunamadı: {hasta_id}")
    return kisi


def _durum(e: Erisim | None) -> ErisimDurumu | None:
    return ErisimDurumu(talepNo=e.talep_no, doktor=e.doktor, durum=e.durum) if e else None


@app.get("/api/erisim/{hasta_id}", response_model=ErisimDurumu | None)
def erisim_oku(hasta_id: str, db: Session = Depends(oturum_al), k: Kimlik = Depends(giris_gerekli)):
    kendisi_ya_da_hekim(hasta_id, k)
    _hasta_bul(db, hasta_id)
    return _durum(db.get(Erisim, hasta_id))


@app.post("/api/erisim/{hasta_id}", response_model=ErisimDurumu)
def erisim_talep_et(hasta_id: str, talep: ErisimTalebi, db: Session = Depends(oturum_al),
                    hekim: Kimlik = Depends(hekim_gerekli)):
    """Hekim talep gönderir; hastanın önceki talebi (varsa) bununla değişir. Hasta onaylayana kadar 'bekliyor'.
    Doktor adı istemciden değil, hekimin girişinden alınır."""
    _hasta_bul(db, hasta_id)
    e = db.get(Erisim, hasta_id) or Erisim(hasta_id=hasta_id)
    e.talep_no, e.doktor, e.durum, e.guncellendi = talep.talepNo, hekim.ad, "bekliyor", datetime.now()
    db.add(e)
    db.commit()
    return _durum(e)


@app.put("/api/erisim/{hasta_id}", response_model=ErisimDurumu)
def erisim_yanitla(hasta_id: str, yanit: ErisimYaniti, db: Session = Depends(oturum_al),
                   k: Kimlik = Depends(giris_gerekli)):
    """Hasta talebi onaylar ya da reddeder (YALNIZCA hastanın kendisi)."""
    yalniz_kendisi(hasta_id, k)
    _hasta_bul(db, hasta_id)
    e = db.get(Erisim, hasta_id)
    if not e:
        raise HTTPException(404, detail="Bekleyen erişim talebi yok")
    e.durum, e.guncellendi = ("onaylandi" if yanit.onay else "reddedildi"), datetime.now()
    db.commit()
    return _durum(e)


@app.delete("/api/erisim/{hasta_id}", status_code=204)
def erisim_kaldir(hasta_id: str, db: Session = Depends(oturum_al), k: Kimlik = Depends(giris_gerekli)):
    """Hasta erişimi kaldırır ya da hekim hastayı kapatır/çıkış yapar."""
    kendisi_ya_da_hekim(hasta_id, k)
    _hasta_bul(db, hasta_id)
    e = db.get(Erisim, hasta_id)
    if e:
        db.delete(e)
        db.commit()
