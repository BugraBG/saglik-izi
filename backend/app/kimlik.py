"""Giriş: simüle e-Devlet (OAuth 2.0 yetkilendirme kodu akışı) ve demo hekim girişi.

Akış: authorize (T.C. doğrulanır → tek kullanımlık, kısa ömürlü kod) → token (kod → erişim belirteci).
Sonraki isteklerde belirteç "Authorization: Bearer <belirteç>" başlığıyla gönderilir.

Gerçek e-Devlet bağlantısı YOKTUR; T.C. kimlik no yalnızca sentetik kayıtlarda aranır.
Belirteçler bellekte tutulur: sunucu yeniden başlarsa herkes yeniden giriş yapar (demo için yeterli).
"""
import secrets
import time
from dataclasses import dataclass

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from .modeller import ErisimEngeli, Kisi
from .veritabani import oturum_al

router = APIRouter()

KOD_OMRU = 60            # saniye: yetkilendirme kodu bir dakika içinde bilete çevrilmeli
BELIRTEC_OMRU = 8 * 3600  # saniye: bir iş günü
ISTEMCI = "saglik-izi"

# Demo hekim hesabı (frontend'in giriş ekranında yazan sentetik bilgi). Gerçek sistemde
# hekim doğrulaması hastanenin kimlik sistemi üzerinden yapılır.
DEMO_HEKIMLER = {"DR-1001": {"parola": "demo1234", "ad": "Dr. Ayşe Kaya"}}


@dataclass
class Kimlik:
    rol: str            # "birey" ya da "hekim"
    kisi_id: str | None  # birey için SNT-...
    ad: str
    bitis: float
    sicil: str | None = None  # hekim için sicil numarası


_kodlar: dict[str, tuple[str, float]] = {}    # kod → (kişi, son geçerlilik)
_belirtecler: dict[str, Kimlik] = {}


def _temizle() -> None:
    simdi = time.time()
    for kod in [k for k, (_, bitis) in _kodlar.items() if bitis < simdi]:
        del _kodlar[kod]
    for b in [b for b, k in _belirtecler.items() if k.bitis < simdi]:
        del _belirtecler[b]


def _belirtec_ver(k: Kimlik) -> str:
    _temizle()
    belirtec = secrets.token_urlsafe(32)
    _belirtecler[belirtec] = k
    return belirtec


def kimlik_al(authorization: str | None = Header(default=None)) -> Kimlik | None:
    """İstekteki bileti çözer. Bilet yoksa None; geçersiz/süresi dolmuşsa 401."""
    if not authorization:
        return None
    tur, _, belirtec = authorization.partition(" ")
    k = _belirtecler.get(belirtec) if tur.lower() == "bearer" else None
    if not k or k.bitis < time.time():
        _belirtecler.pop(belirtec, None)
        raise HTTPException(401, detail="Oturum geçersiz ya da süresi doldu. Yeniden giriş yapın.")
    return k


def hekim_gerekli(k: Kimlik | None = Depends(kimlik_al)) -> Kimlik:
    if not k or k.rol != "hekim":
        raise HTTPException(403, detail="Bu işlem için hekim girişi gerekir.")
    return k


def giris_gerekli(k: Kimlik | None = Depends(kimlik_al)) -> Kimlik:
    if not k:
        raise HTTPException(401, detail="Bu işlem için giriş yapmanız gerekir.")
    return k


def yalniz_kendisi(hasta_id: str, k: Kimlik) -> None:
    """İşlemi yalnızca kişinin kendisi yapabilir (ör. kendi onayını değiştirmek)."""
    if k.rol != "birey" or k.kisi_id != hasta_id:
        raise HTTPException(403, detail="Bu işlemi yalnızca kişinin kendisi yapabilir.")


ENGELLI_MESAJI = "Hasta, kayıtlarını sizin erişiminize kapatmış."


def veri_yetkisi(db: Session, hasta_id: str, k: Kimlik | None) -> None:
    """Sağlık verisi kuralı (e-Nabız modeli): kişinin kendisi görür; hekim, hasta onu ENGELLEMEDİYSE görür."""
    if not k:
        raise HTTPException(401, detail="Bu işlem için giriş yapmanız gerekir.")
    if k.rol == "birey":
        if k.kisi_id != hasta_id:
            raise HTTPException(403, detail="Bu kayda erişim yetkiniz yok.")
        return
    if db.get(ErisimEngeli, (hasta_id, k.sicil)):
        raise HTTPException(403, detail=ENGELLI_MESAJI)


def _tc_ile_bul(db: Session, tc: str) -> Kisi:
    tc = (tc or "").strip()
    if not (tc.isdigit() and len(tc) == 11):
        raise HTTPException(422, detail="T.C. kimlik no 11 haneli olmalı.")
    kisi = db.scalar(select(Kisi).where(Kisi.tc == tc))
    if not kisi:
        raise HTTPException(404, detail="Bu numara sentetik kayıtlarda yok. Gerçek T.C. kimlik numarası girmeyin.")
    if kisi.vefat:
        raise HTTPException(403, detail="Bu kayıt vefat etmiş bir kişiye ait.")
    return kisi


# ------------------------------------------------------------------ #
# Simüle e-Devlet: OAuth 2.0 yetkilendirme kodu akışı
# ------------------------------------------------------------------ #
class YetkiIstegi(BaseModel):
    tc: str
    client_id: str = ISTEMCI


class BelirtecIstegi(BaseModel):
    grant_type: str = "authorization_code"
    code: str
    client_id: str = ISTEMCI


@router.post("/mock/edevlet/authorize")
def yetkilendir(istek: YetkiIstegi, db: Session = Depends(oturum_al)):
    """1. adım (gişe): kimlik doğrulanır, kısa ömürlü tek kullanımlık bir KOD verilir."""
    if istek.client_id != ISTEMCI:
        raise HTTPException(400, detail="Tanınmayan uygulama (client_id).")
    kisi = _tc_ile_bul(db, istek.tc)
    kod = secrets.token_urlsafe(16)
    _kodlar[kod] = (kisi.id, time.time() + KOD_OMRU)
    return {"code": kod, "expires_in": KOD_OMRU}


@router.post("/mock/edevlet/token")
def belirtec_al(istek: BelirtecIstegi, db: Session = Depends(oturum_al)):
    """2. adım (bilet): kod, erişim belirtecine çevrilir. Kod bir kez kullanılabilir."""
    if istek.grant_type != "authorization_code" or istek.client_id != ISTEMCI:
        raise HTTPException(400, detail="Desteklenmeyen istek.")
    kayit = _kodlar.pop(istek.code, None)
    if not kayit or kayit[1] < time.time():
        raise HTTPException(400, detail="Kod geçersiz, kullanılmış ya da süresi dolmuş.")
    kisi = db.get(Kisi, kayit[0])
    belirtec = _belirtec_ver(Kimlik("birey", kisi.id, f"{kisi.ad} {kisi.soyad}", time.time() + BELIRTEC_OMRU))
    return {"access_token": belirtec, "token_type": "Bearer", "expires_in": BELIRTEC_OMRU, "patient": kisi.id}


# ------------------------------------------------------------------ #
# Hekim
# ------------------------------------------------------------------ #
class HekimGirisi(BaseModel):
    sicil: str
    parola: str


@router.post("/api/hekim/giris")
def hekim_girisi(g: HekimGirisi):
    hekim = DEMO_HEKIMLER.get(g.sicil.strip().upper())
    if not hekim or not secrets.compare_digest(hekim["parola"], g.parola):
        raise HTTPException(401, detail="Sicil numarası veya parola hatalı.")
    sicil = g.sicil.strip().upper()
    belirtec = _belirtec_ver(Kimlik("hekim", None, hekim["ad"], time.time() + BELIRTEC_OMRU, sicil))
    return {"access_token": belirtec, "token_type": "Bearer", "expires_in": BELIRTEC_OMRU, "doktor": hekim["ad"]}


@router.get("/api/hekim/hasta-ara")
def hasta_ara(tc: str, db: Session = Depends(oturum_al), _hekim: Kimlik = Depends(hekim_gerekli)):
    """Hekim T.C. ile hastanın sistem kimliğini bulur. Yalnızca kimlik döner; tıbbi bilgi DÖNMEZ.
    Hasta bu hekimi engellediyse 403."""
    kisi = _tc_ile_bul(db, tc)
    if db.get(ErisimEngeli, (kisi.id, _hekim.sicil)):
        raise HTTPException(403, detail=ENGELLI_MESAJI)
    return {"id": kisi.id}


@router.get("/api/ben")
def ben(k: Kimlik | None = Depends(kimlik_al)):
    """Biletin kime ait olduğu (frontend oturumu doğrulamak için)."""
    if not k:
        raise HTTPException(401, detail="Giriş yapılmamış.")
    return {"rol": k.rol, "kisi_id": k.kisi_id, "ad": k.ad}
