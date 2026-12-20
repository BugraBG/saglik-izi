"""Giriş: simüle e-Devlet (OAuth 2.0 yetkilendirme kodu akışı) ve demo hekim girişi.

Akış: authorize (T.C. doğrulanır → tek kullanımlık, kısa ömürlü kod) → token (kod → erişim belirteci).
Sonraki isteklerde belirteç "Authorization: Bearer <belirteç>" başlığıyla gönderilir.

Gerçek e-Devlet bağlantısı YOKTUR; T.C. kimlik no yalnızca sentetik kayıtlarda aranır.
Belirteçler bellekte tutulur: sunucu yeniden başlarsa herkes yeniden giriş yapar (demo için yeterli).
"""
import hashlib
import logging
import os
import secrets
import time
from collections import defaultdict, deque
from dataclasses import dataclass
from typing import Literal

from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import acil, denetim, iliski, parola
from .modeller import ErisimEngeli, Kisi
from .veritabani import oturum_al

router = APIRouter()

KOD_OMRU = 60            # saniye: yetkilendirme kodu bir dakika içinde bilete çevrilmeli
BELIRTEC_OMRU = 8 * 3600  # saniye: bir iş günü
ISTEMCI = "saglik-izi"

log = logging.getLogger("saglik_izi.kimlik")

# Demo hekim hesabı (sentetik; frontend giriş ekranında demo bilgisi olarak gösterilir). Gerçek sistemde hekim doğrulaması
# hastanenin kimlik sistemi / kurumsal SSO üzerinden yapılır; burada GERÇEK hekim kimlik doğrulaması YOKTUR.
# Parola kaynak kodda DÜZ METİN olarak tutulmaz:
#   1) SAGLIK_IZI_HEKIM_PAROLA_OZETI  (önerilen)  : `python -m app.parola` ile üretilen PBKDF2 özeti
#   2) SAGLIK_IZI_HEKIM_PAROLA                    : düz parola ortam değişkeni (bellekte hemen özetlenir; yalnızca yerel geliştirme)
#   3) hiçbiri yok ve SAGLIK_IZI_ORTAM != "uretim": ekranda gösterilen DEMO parolasının ÖZETİ kullanılır (demo akışı bozulmaz)
#   4) SAGLIK_IZI_ORTAM == "uretim" ve (1)/(2) yok: hekim girişi KAPALI kalır (güvenli varsayılan = reddet)
# Sicil: SAGLIK_IZI_HEKIM_SICIL (varsayılan DR-1001), ad: SAGLIK_IZI_HEKIM_AD.
_DEMO_PAROLA_OZETI = ("pbkdf2_sha256$600000$fade67aacdb68c454619c86318aaa559$"
                      "f6ba6e7e8ae271f5c8177228e4de696a4f13d1edc636fc737452e53dc915782b")
_SAHTE_OZET = parola.ozet_uret("giris-yok", tuz=b"sahte-tuz-sabit-1")    # bilinmeyen sicilde de aynı hesaplama süresi


def hekim_hesaplari() -> dict:
    """Ortam değişkenlerinden hekim hesabı (her çağrıda okunur → testlerde değiştirilebilir)."""
    sicil = os.environ.get("SAGLIK_IZI_HEKIM_SICIL", "DR-1001").strip().upper()
    ad = os.environ.get("SAGLIK_IZI_HEKIM_AD", "Dr. Ayşe Kaya")
    ozet = os.environ.get("SAGLIK_IZI_HEKIM_PAROLA_OZETI")
    if not ozet and os.environ.get("SAGLIK_IZI_HEKIM_PAROLA"):
        ozet = parola.ozet_uret(os.environ["SAGLIK_IZI_HEKIM_PAROLA"])
    if not ozet:
        if os.environ.get("SAGLIK_IZI_ORTAM", "").lower() == "uretim":
            return {}                                        # üretimde varsayılan demo parolası KULLANILMAZ
        ozet = _DEMO_PAROLA_OZETI
    return {sicil: {"ozet": ozet, "ad": ad}}


# ------------------------------------------------------------------ #
# Başarısız giriş sınırlaması (bellek içi; tek süreç). Üretimde merkezi/dağıtık rate limiting gerekir.
# ------------------------------------------------------------------ #
PENCERE = 300            # sn: sayım penceresi
SICIL_LIMITI = 5         # aynı sicil için pencere içinde en çok başarısız deneme
ISTEMCI_LIMITI = 20      # aynı istemci adresi için (farklı sicilleri deneyerek tarama)
KILIT_SURESI = 300       # sn: limit aşılınca bu süre boyunca yeni denemeler 429 alır (doğru parola da)
_basarisiz: dict[str, deque] = defaultdict(deque)
_kilit_bitis: dict[str, float] = {}


def sinirlayiciyi_sifirla() -> None:
    """Testler için."""
    _basarisiz.clear()
    _kilit_bitis.clear()


def _anahtarlar(istek: Request | None, sicil: str) -> list[tuple[str, int]]:
    ip = istek.client.host if istek is not None and istek.client else "bilinmiyor"
    return [(f"sicil:{sicil}", SICIL_LIMITI), (f"ip:{ip}", ISTEMCI_LIMITI)]


def _kilitli_mi(anahtarlar) -> int:
    simdi = time.time()
    kalan = 0
    for a, _ in anahtarlar:
        if _kilit_bitis.get(a, 0) > simdi:
            kalan = max(kalan, int(_kilit_bitis[a] - simdi) + 1)
        elif a in _kilit_bitis:
            del _kilit_bitis[a]
            _basarisiz.pop(a, None)
    return kalan


def _basarisiz_kaydet(anahtarlar) -> None:
    simdi = time.time()
    for a, limit in anahtarlar:
        d = _basarisiz[a]
        d.append(simdi)
        while d and d[0] < simdi - PENCERE:
            d.popleft()
        if len(d) >= limit:
            _kilit_bitis[a] = simdi + KILIT_SURESI


def _maske(deger: str) -> str:
    """Günlüğe parola/sicil düz yazılmaz: yalnızca kısa özet."""
    return hashlib.sha256(deger.encode("utf-8")).hexdigest()[:8]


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


def yalniz_kendisi(hasta_id: str, k: Kimlik | None, db: Session | None = None, islem: str | None = None) -> None:
    """İşlemi yalnızca kişinin kendisi yapabilir (ör. kendi onayını değiştirmek). db+islem verilirse reddedilen deneme
    denetim kaydına yazılır (kimlik_yok / baska_birey / rol_birey_degil); kayıt asla yanıtı değiştirmez."""
    if k is None:
        if db is not None and islem:
            denetim.reddet(db, None, hasta_id, islem, "kimlik_yok")
        raise HTTPException(401, detail="Bu işlem için giriş yapmanız gerekir.")
    if k.rol != "birey" or k.kisi_id != hasta_id:
        if db is not None and islem:
            denetim.reddet(db, k, hasta_id, islem, "baska_birey" if k.rol == "birey" else "rol_birey_degil")
        raise HTTPException(403, detail="Bu işlemi yalnızca kişinin kendisi yapabilir.")


def hekim_zorunlu(db: Session, hasta_id: str | None, k: Kimlik | None, islem: str) -> None:
    """Yalnızca hekim uçları: hekim olmayan deneme (403) ve kimliksiz deneme (401) 'rol_hekim_degil' / 'kimlik_yok' olarak kaydedilir.
    Kayıt hasta kimliği olmadan da yazılabilir; yanıt (403) değişmez."""
    if k is None:
        denetim.reddet(db, None, hasta_id, islem, "kimlik_yok")
        raise HTTPException(401, detail="Bu işlem için giriş yapmanız gerekir.")
    if k.rol != "hekim":
        denetim.reddet(db, k, hasta_id, islem, "rol_hekim_degil")
        raise HTTPException(403, detail="Bu bilgi yalnızca hekim ekranı içindir.")


ENGELLI_MESAJI = "Hasta, kayıtlarını sizin erişiminize kapatmış."
ILISKI_MESAJI = "Bu hasta için aktif bir tedavi ilişkiniz bulunmuyor (sentetik ilişki modeli; gerçek klinik yetki değildir)."
# hasta_ara: ilişkisiz hasta ile bulunmayan numara İKİSİ DE bu AYNI yanıtı alır (numara taramasıyla kayıt varlığı sızdırılmasın)
HASTA_ARA_BULUNAMADI = "Bu numara için erişilebilir sentetik kayıt bulunamadı. Gerçek T.C. kimlik numarası girmeyin."
TC_GECERSIZ = "T.C. kimlik no 11 haneli olmalı."


def veri_yetkisi(db: Session, hasta_id: str, k: Kimlik | None, islem: str | None = None) -> None:
    """Sağlık verisi kuralı: kişinin kendisi görür; hekim, hastayla AKTİF bir tedavi ilişkisi varsa VE hasta onu ENGELLEMEDİYSE görür.
    Sıra: kimlik yok → 401 · birey: yalnızca kendisi (değişmedi) · hekim: açık acil erişim beyanı varsa ilişki ve engele
    bakılmadan izin (app/acil.py) · aktif ilişki yok → 403 ('iliski_yok') · engel → 403 ('hasta_engelledi'; engel aktif
    ilişkiye rağmen engeller). İlişki bulunamazsa otomatik izin YOKTUR.
    Var olmayan hasta kimliği: ilişki sorgulanacak bir hasta yoktur; çağıran uç mevcut davranışıyla 404/boş yanıt verir
    (veri döndürülmez). Reddedilen her deneme `islem` kategorisiyle denetim kaydına yazılır; islem verilmezse 'erisim'."""
    islem = islem or "erisim"
    if not k:
        denetim.reddet(db, None, hasta_id, islem, "kimlik_yok")
        raise HTTPException(401, detail="Bu işlem için giriş yapmanız gerekir.")
    if k.rol == "birey":
        if k.kisi_id != hasta_id:
            denetim.reddet(db, k, hasta_id, islem, "baska_birey")
            raise HTTPException(403, detail="Bu kayda erişim yetkiniz yok.")
        return
    if acil.aktif_acil(db, k.sicil, hasta_id):
        return      # acil erişim beyanı (Yönetmelik md. 6/2-ç/d, 6/3): ilişki ve engel uygulanmaz; erişim 'acil_erisim' ile kaydedilir
    if db.get(Kisi, hasta_id) is not None and not iliski.aktif_iliski_var_mi(db, k.sicil, hasta_id):
        denetim.reddet(db, k, hasta_id, islem, "iliski_yok")
        raise HTTPException(403, detail=ILISKI_MESAJI)
    if db.get(ErisimEngeli, (hasta_id, k.sicil)):
        denetim.hekim_engellendi(db, k, hasta_id, islem)
        raise HTTPException(403, detail=ENGELLI_MESAJI)


def _tc_dogrula(tc: str) -> str:
    tc = (tc or "").strip()
    if not (tc.isdigit() and len(tc) == 11):
        raise HTTPException(422, detail=TC_GECERSIZ)
    return tc


def _tc_ile_bul(db: Session, tc: str) -> Kisi:
    tc = _tc_dogrula(tc)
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
def yetkilendir(istek: YetkiIstegi, http: Request, db: Session = Depends(oturum_al)):
    """1. adım (gişe): kimlik doğrulanır, kısa ömürlü tek kullanımlık bir KOD verilir.
    Kayıtlı olmayan T.C. denemeleri (numara taraması) istemci adresi başına sınırlanır."""
    if istek.client_id != ISTEMCI:
        raise HTTPException(400, detail="Tanınmayan uygulama (client_id).")
    anahtar = [(f"edevlet:{http.client.host if http.client else 'bilinmiyor'}", ISTEMCI_LIMITI)]
    kalan = _kilitli_mi(anahtar)
    if kalan:
        raise HTTPException(429, detail="Çok fazla başarısız deneme. Lütfen biraz sonra tekrar deneyin.",
                            headers={"Retry-After": str(kalan)})
    try:
        kisi = _tc_ile_bul(db, istek.tc)
    except HTTPException as hata:
        if hata.status_code in (404, 422):
            _basarisiz_kaydet(anahtar)
        raise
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
def hekim_girisi(g: HekimGirisi, http: Request):
    """Demo hekim girişi (GERÇEK hekim kimlik doğrulaması değildir). Başarısız denemeler sınırlanır:
    aynı sicil için 5 / aynı istemci için 20 hata → 5 dk kilit (429, Retry-After). Bilinmeyen sicil ile yanlış parola AYNI
    yanıtı ve benzer süreyi verir (sicil varlığı sızdırılmaz). Parola ve sicil günlüğe yazılmaz."""
    sicil = g.sicil.strip().upper()[:40]
    anahtarlar = _anahtarlar(http, sicil)
    kalan = _kilitli_mi(anahtarlar)
    if kalan:
        log.warning("hekim girişi kilitli sicil#%s", _maske(sicil))
        raise HTTPException(429, detail="Çok fazla başarısız deneme. Lütfen biraz sonra tekrar deneyin.",
                            headers={"Retry-After": str(kalan)})
    hekim = hekim_hesaplari().get(sicil)
    gecerli = parola.dogrula(g.parola, hekim["ozet"] if hekim else _SAHTE_OZET) and hekim is not None
    if not gecerli:
        _basarisiz_kaydet(anahtarlar)
        log.warning("hekim girişi başarısız sicil#%s", _maske(sicil))
        raise HTTPException(401, detail="Sicil numarası veya parola hatalı.")
    _basarisiz.pop(f"sicil:{sicil}", None)                    # başarılı girişte yalnızca o sicilin sayacı sıfırlanır
    if parola.yenilenmeli(hekim["ozet"]):
        log.warning("hekim parola özeti güncel ayardan zayıf (sicil#%s); `python -m app.parola` ile yenileyin", _maske(sicil))
    belirtec = _belirtec_ver(Kimlik("hekim", None, hekim["ad"], time.time() + BELIRTEC_OMRU, sicil))
    return {"access_token": belirtec, "token_type": "Bearer", "expires_in": BELIRTEC_OMRU, "doktor": hekim["ad"]}


class HastaAra(BaseModel):
    tc: str          # kasıtlı olarak kısıtsız: 11 hane doğrulaması sabit mesajla _tc_dogrula içinde yapılır


@router.post("/api/hekim/hasta-ara")
def hasta_ara(govde: HastaAra, db: Session = Depends(oturum_al), k: Kimlik | None = Depends(kimlik_al)):
    """Hekim T.C. ile hastanın sistem kimliğini bulur (T.C. YALNIZCA POST gövdesinde; URL/sorgu dizesinde asla). Yalnızca kimlik
    döner; tıbbi bilgi DÖNMEZ. Eski GET ucu kaldırıldı. Yanıtlar `Cache-Control: no-store` taşır (main.py ara katmanı).

    Yanıtlar: 200 {id} · 401 geçersiz bilet · 403 hekim değil / vefat / hasta bu hekimi engellemiş · 422 T.C. 11 hane değil ·
    404 AYNI sabit mesaj: numara kayıtlı değil YA DA hekimin hastayla aktif tedavi ilişkisi yok (ikisi ayırt edilemez; ilişkisiz
    hasta için vefat bilgisi de verilmez). Sentetik ilişki, gerçek klinik yetki değildir.

    Denetim (T.C./ham girdi YAZILMAZ): başarılı → hasta kimliğiyle 'hasta_ara' izin; geçersiz/bulunamayan/ilişkisiz/vefat →
    hasta kimliği OLMADAN 'reddedildi_hasta_ara' ret (neden: tc_gecersiz / tc_bulunamadi / iliski_yok / vefat). İlişkisiz-bulunan
    hasta için hasta_id BİLEREK boş bırakılır: (1) arayan hekim o hastanın 'kim baktı' ya da denetim özetinde bir erişim gibi
    görünmez, (2) numara tarayan bir hekim rastgele hastaların denetim özetini şişiremez, (3) kayıt varlığı hasta tarafından
    görünen kayıtlardan çıkarılamaz. Neden kodları yalnızca yönetim tarafı içindir."""
    if k is None or k.rol != "hekim":
        denetim.reddet(db, k, None, "hasta_ara", "kimlik_yok" if k is None else "rol_hekim_degil")
        raise HTTPException(403, detail="Bu işlem için hekim girişi gerekir.")
    try:
        tc = _tc_dogrula(govde.tc)
    except HTTPException:
        denetim.reddet(db, k, None, "hasta_ara", "tc_gecersiz")
        raise
    kisi = db.scalar(select(Kisi).where(Kisi.tc == tc))
    if not kisi:
        denetim.reddet(db, k, None, "hasta_ara", "tc_bulunamadi")
        raise HTTPException(404, detail=HASTA_ARA_BULUNAMADI)
    acil_var = acil.aktif_acil(db, k.sicil, kisi.id) is not None
    if not acil_var and not iliski.aktif_iliski_var_mi(db, k.sicil, kisi.id):
        denetim.reddet(db, k, None, "hasta_ara", "iliski_yok")
        raise HTTPException(404, detail=HASTA_ARA_BULUNAMADI)
    if kisi.vefat:
        denetim.reddet(db, k, None, "hasta_ara", "vefat")
        raise HTTPException(403, detail="Bu kayıt vefat etmiş bir kişiye ait.")
    if not acil_var and db.get(ErisimEngeli, (kisi.id, k.sicil)):
        denetim.hekim_engellendi(db, k, kisi.id, "hasta_ara")
        raise HTTPException(403, detail=ENGELLI_MESAJI)
    denetim.hekim_islemi(db, k, kisi.id, "hasta_ara")
    return {"id": kisi.id}


@router.get("/api/ben")
def ben(k: Kimlik | None = Depends(kimlik_al)):
    """Biletin kime ait olduğu (frontend oturumu doğrulamak için)."""
    if not k:
        raise HTTPException(401, detail="Giriş yapılmamış.")
    return {"rol": k.rol, "kisi_id": k.kisi_id, "ad": k.ad}


# ------------------------------------------------------------------ #
# Acil erişim (break-glass) — app/acil.py
# ------------------------------------------------------------------ #
class AcilErisimIstegi(BaseModel):
    tc: str                                       # hasta_ara gibi: T.C. yalnızca POST gövdesinde
    gerekce: Literal["acil_servis", "yatis"]      # serbest metin alınmaz


ACIL_UYARI = ("Bu erişim hastaya bildirilir ve denetlenir; süre dolunca ya da siz kapattığınızda sona erer. Sentetik bir "
              "akademik modeldir; gerçek acil erişim yetkisi değildir.")


def _hekim_mi(db: Session, k: Kimlik | None, islem: str) -> None:
    if k is None or k.rol != "hekim":
        denetim.reddet(db, k, None, islem, "kimlik_yok" if k is None else "rol_hekim_degil")
        raise HTTPException(403, detail="Bu işlem için hekim girişi gerekir.")


@router.post("/api/hekim/acil-erisim")
def acil_erisim_baslat(govde: AcilErisimIstegi, db: Session = Depends(oturum_al), k: Kimlik | None = Depends(kimlik_al)):
    """Hekim, tedavi ilişkisi olmayan ya da kendisini engellemiş hastanın kaydını acil servis / yatış gerekçesiyle süreli açar
    (acil.ACIL_SURE). Aktif beyan varsa aynısı döner, süre uzamaz. Yanıt: hasta kimliği ve beyan (tıbbi bilgi yok).
    Hatalar: 403 hekim değil / vefat · 422 T.C. ya da gerekçe geçersiz · 404 numara kayıtlı değil · 429 saatlik sınır.
    Denetim: başarı 'acil_erisim_baslat' (neden acil_erisim, hasta kimliğiyle); retler hasta kimliği OLMADAN."""
    islem = "acil_erisim_baslat"
    _hekim_mi(db, k, islem)
    if acil.son_saatteki_deneme(db, k.sicil) >= acil.SAATLIK_SINIR:
        raise HTTPException(429, detail="Bir saat içinde çok fazla acil erişim denemesi yapıldı.", headers={"Retry-After": "3600"})
    try:
        tc = _tc_dogrula(govde.tc)
    except HTTPException:
        denetim.reddet(db, k, None, islem, "tc_gecersiz")
        raise
    kisi = db.scalar(select(Kisi).where(Kisi.tc == tc))
    if not kisi:
        denetim.reddet(db, k, None, islem, "tc_bulunamadi")
        raise HTTPException(404, detail="Bu numara sentetik kayıtlarda yok. Gerçek T.C. kimlik numarası girmeyin.")
    if kisi.vefat:
        denetim.reddet(db, k, None, islem, "vefat")
        raise HTTPException(403, detail="Bu kayıt vefat etmiş bir kişiye ait.")
    kayit = acil.baslat(db, k.sicil, k.ad, kisi.id, govde.gerekce)
    denetim.hekim_islemi(db, k, kisi.id, islem)
    return {**acil.cikti(kayit), "id": kisi.id, "uyari": ACIL_UYARI}


@router.get("/api/hekim/acil-erisim")
def acil_erisimlerim(db: Session = Depends(oturum_al), k: Kimlik | None = Depends(kimlik_al)):
    """Hekimin şu an açık acil erişim beyanları (yeniden eskiye)."""
    _hekim_mi(db, k, "acil_erisim_listele")
    return [acil.cikti(x) for x in acil.aktif_beyanlar(db, k.sicil)]


@router.delete("/api/hekim/acil-erisim/{hasta_id}", status_code=204)
def acil_erisim_bitir(hasta_id: str, db: Session = Depends(oturum_al), k: Kimlik | None = Depends(kimlik_al)):
    """Hekim açık beyanını süresi dolmadan kapatır. Açık beyan yoksa 404."""
    _hekim_mi(db, k, "acil_erisim_bitir")
    if not acil.aktif_acil(db, k.sicil, hasta_id):
        raise HTTPException(404, detail="Bu hasta için açık bir acil erişiminiz yok.")
    denetim.hekim_islemi(db, k, hasta_id, "acil_erisim_bitir")
    acil.bitir(db, k.sicil, hasta_id)
    return Response(status_code=204)
