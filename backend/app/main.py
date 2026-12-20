"""Sağlık İzi API'si.

Çalıştırma (backend klasöründe):
    python -m uvicorn app.main:app --port 8000
(Windows'ta --reload takılabiliyor; kod değişince sunucuyu elle yeniden başlatın.)

YETKİ (simüle e-Nabız): sağlık verisini kişinin kendisi görür; hekim yalnızca hastayla aktif SENTETİK tedavi ilişkisi
(tedavi_iliskisi; gerçek klinik yetki değildir) varsa görür, ilişki yoksa 403 (neden: iliski_yok). Hasta engeli ilişkiye üstündür.
Hekimin her açışı kaydedilir. T.C. ile hasta arama POST /api/hekim/hasta-ara'dır (eski GET: 405). Tüm sağlık verisi uç noktaları bilet ister.
Belgeler: http://localhost:8000/docs
"""
import sys
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.exception_handlers import http_exception_handler, request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session
from starlette.exceptions import HTTPException as StarletteHTTPException

from . import denetim, fhir, gecmis_api, gecmis_modeller, kimlik
from .akrabalik import derece
from .kimlik import Kimlik, kimlik_al, veri_yetkisi, yalniz_kendisi
from .gecmis_modeller import AlerjiKaydi, IlacDonemi, TaniKaydi
from .modeller import Alerji, ErisimEngeli, ErisimKaydi, Ilac, Kisi, Tahlil, Tani
from .testler import TESTLER
from .veritabani import SessionLocal, engine, oturum_al

# Yapay zekâ risk motoru (proje kökündeki ml/ paketi); sunucu backend klasöründen başlatıldığı için kök yola eklenir
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))     # backend/ (veri paketi: sentetik ilişki tohumlama)
from ml import karar_destek, tahmin  # noqa: E402
from ml.ozellikler import HASTALIK_KODU  # noqa: E402
from ml.yapilandirma import HEDEFLER  # noqa: E402

@asynccontextmanager
async def omur(_app: FastAPI):
    """Başlangıçta risk modellerini bir kez yükler (ilk istek yavaşlamasın). Model dosyası yoksa sunucu yine açılır;
    /api/analiz o zaman 503 döner."""
    gecmis_modeller.tablolari_olustur(engine)     # yalnızca EKSİK geçmiş tablolarını açar; mevcut tablolara dokunmaz
    # Sentetik hekim–hasta ilişkileri (P5-01): tablo ilk açılışta boşsa tohumlanır; yoksa hekim erişimi tümüyle 403 olurdu.
    # Yalnızca EKSİK ilişkiler eklenir (idempotent). Başarısızlık sessizce yutulmaz: sunucu açılmaz.
    from veri.iliski_uret import tohumla
    with SessionLocal() as _db:
        tohumla(_db)
    try:
        tahmin.modelleri_yukle()
    except tahmin.ModelBulunamadi as hata:
        d = tahmin.model_durumu()
        print(f"UYARI: {hata}\n       Eksik modeller: {', '.join(d['eksik'])}. {d['cozum']}")
    yield


app = FastAPI(
    title="Sağlık İzi API",
    description="Simüle e-Nabız (FHIR R4) ve e-Devlet servisleri + XGBoost risk motoru. Tüm kişiler sentetiktir.",
    version="0.2.0",
    lifespan=omur,
)

# Frontend 8765 portundan sunulur; tarayıcı başka porta istek atabilsin diye izin veriyoruz
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:8765", "http://127.0.0.1:8765"],
    allow_methods=["GET", "PUT", "POST", "DELETE"],
    allow_headers=["Authorization", "Accept", "Content-Type"],
)

HASTA_ARA_YOLU = "/api/hekim/hasta-ara"
ACIL_ERISIM_YOLU = "/api/hekim/acil-erisim"
SAGLIK_VERISI_ONEKLERI = ("/api/", "/mock/")


@app.middleware("http")
async def guvenlik_basliklari(request: Request, call_next):
    """OWASP REST Security Cheat Sheet başlıkları. Sağlık verisi taşıyan uçların (/api, /mock) yanıtları, hatalı olanlar
    (401/403/405/422) dahil, hiçbir önbellekte saklanmaz. Kök ve /docs önbellek kuralından muaftır."""
    yanit = await call_next(request)
    yanit.headers["X-Content-Type-Options"] = "nosniff"
    yanit.headers["X-Frame-Options"] = "DENY"
    yanit.headers["Content-Security-Policy"] = "frame-ancestors 'none'"
    if request.url.path.startswith(SAGLIK_VERISI_ONEKLERI):
        yanit.headers["Cache-Control"] = "no-store"
    return yanit


FHIR_JSON = "application/fhir+json"
FHIR_TABANI = "/mock/enabiz/fhir"


class FhirYaniti(JSONResponse):
    """FHIR kaynağı taşıyan yanıt: R4 http.html'e göre JSON için doğru tür application/fhir+json."""
    media_type = FHIR_JSON


def _fhir_istiyor(request: Request) -> bool:
    """FHIR tabanına gelen ve FHIR biçimi isteyen (Accept: application/fhir+json) istek. Böyle bir istemciye hata
    OperationOutcome olarak döner; diğerleri {"detail": ...} biçimini almaya devam eder."""
    return request.url.path.startswith(FHIR_TABANI) and FHIR_JSON in request.headers.get("accept", "")


@app.exception_handler(StarletteHTTPException)
async def http_hatasi(request: Request, hata: StarletteHTTPException):
    if _fhir_istiyor(request):
        return FhirYaniti(fhir.islem_sonucu(hata.status_code, hata.detail), status_code=hata.status_code,
                          headers=getattr(hata, "headers", None))
    return await http_exception_handler(request, hata)


@app.exception_handler(RequestValidationError)
async def dogrulama_hatasi(request: Request, hata: RequestValidationError):
    """Hasta-ara ve acil erişim: 422 yanıtı gönderilen değeri (T.C.) YANSITMAZ — FastAPI'nin varsayılan hata gövdesi `input`
    alanında girdiyi geri yazar (eksik alanda gövdenin tamamını). FHIR istemcisine yalnızca parametre adlarını söyleyen
    OperationOutcome döner. Diğer uçların 422 biçimi değişmez."""
    if request.url.path == HASTA_ARA_YOLU:
        return JSONResponse(status_code=422, content={"detail": 'Geçersiz istek: gövde {"tc": "<11 haneli numara>"} biçiminde olmalı.'})
    if request.url.path == ACIL_ERISIM_YOLU:
        return JSONResponse(status_code=422, content={"detail": 'Geçersiz istek: gövde {"tc": "<11 haneli numara>", '
                                                                '"gerekce": "acil_servis" ya da "yatis"} biçiminde olmalı.'})
    if _fhir_istiyor(request):
        alanlar = sorted({str(h["loc"][-1]) for h in hata.errors() if h.get("loc")})
        metin = "Eksik ya da geçersiz parametre: " + (", ".join(alanlar) or "bilinmiyor")
        return FhirYaniti(fhir.islem_sonucu(422, metin), status_code=422)
    return await request_validation_exception_handler(request, hata)


app.include_router(kimlik.router)   # giriş: simüle e-Devlet OAuth + demo hekim
app.include_router(gecmis_api.router)   # sağlık geçmişi, tedavi analizi, aile karşılaştırması, karar destek özeti

def _paket(request: Request, kaynaklar: list[dict]) -> dict:
    """Bundle'ı bu isteğin taban adresi ve self bağlantısıyla kurar (fullUrl, link)."""
    taban = str(request.base_url).rstrip("/") + FHIR_TABANI
    return fhir.bundle(kaynaklar, taban_url=taban, self_url=str(request.url))


@app.get("/")
def saglik_kontrolu():
    modeller = tahmin.model_durumu()
    return {"durum": "çalışıyor" if modeller["tamam"] else "kısıtlı (risk modeli dosyaları eksik)",
            "not": "Tüm veriler sentetiktir.", "modeller": modeller}


# ------------------------------------------------------------------ #
# Simüle e-Nabız (FHIR R4)
# Kural: kişinin kendisi görür; hekim yalnızca aktif SENTETİK tedavi ilişkisi varsa görür (yoksa 403, iliski_yok); hasta engeli ilişkiye üstündür.
# ------------------------------------------------------------------ #
@app.get("/mock/enabiz/fhir/metadata", response_class=FhirYaniti)
def yetenek_bildirimi(request: Request):
    """CapabilityStatement: hangi FHIR işlemlerinin (gerçekten) sunulduğunu bildirir. Bilet istemez; hasta verisi içermez."""
    taban = str(request.base_url).rstrip("/") + FHIR_TABANI
    return fhir.yetenek_bildirimi(taban, app.version)


@app.get("/mock/enabiz/fhir/Patient/{hasta_id}", response_class=FhirYaniti)
def hasta_getir(hasta_id: str, db: Session = Depends(oturum_al), k: Kimlik | None = Depends(kimlik_al)):
    veri_yetkisi(db, hasta_id, k, "fhir_hasta")
    kisi = _hasta_bul(db, hasta_id, k, "fhir_hasta")
    if k.rol == "hekim":
        # Hekimin kaydı her açışı hastanın "kim baktı" listesine yazılır
        db.add(ErisimKaydi(hasta_id=hasta_id, sicil=k.sicil, doktor=k.ad, zaman=datetime.now()))
        db.commit()
        denetim.hekim_islemi(db, k, hasta_id, "fhir_hasta")
    return fhir.hasta(kisi)


@app.get("/mock/enabiz/fhir/Condition", response_class=FhirYaniti)
def tanilar(patient: str, request: Request, db: Session = Depends(oturum_al), k: Kimlik | None = Depends(kimlik_al)):
    veri_yetkisi(db, patient, k, "fhir_condition")
    denetim.hekim_islemi(db, k, patient, "fhir_condition")
    satirlar = db.execute(select(Tani, TaniKaydi).outerjoin(TaniKaydi, TaniKaydi.tani_id == Tani.id)
                          .where(Tani.kisi_id == patient).order_by(Tani.id)).all()
    return _paket(request, [fhir.tani(t, kayit) for t, kayit in satirlar])


@app.get("/mock/enabiz/fhir/MedicationStatement", response_class=FhirYaniti)
def ilaclar(patient: str, request: Request, db: Session = Depends(oturum_al), k: Kimlik | None = Depends(kimlik_al)):
    veri_yetkisi(db, patient, k, "fhir_ilac")
    denetim.hekim_islemi(db, k, patient, "fhir_ilac")
    satirlar = db.scalars(select(Ilac).where(Ilac.kisi_id == patient).order_by(Ilac.id)).all()
    donemler: dict[str, list] = {}
    for d in db.scalars(select(IlacDonemi).where(IlacDonemi.kisi_id == patient).order_by(IlacDonemi.baslangic)):
        donemler.setdefault(d.ilac_ad, []).append(d)
    kaynaklar = [fhir.ilac(i, donemler.get(i.ad)) for i in satirlar]
    # Şu an kayıtlı ilaç satırı olmayan, yalnızca dönem kaydında bulunan ilaçlar (çoğunlukla geçmiş ilaçlar)
    kayitli = {i.ad for i in satirlar}
    gecmis = [d for ad, d in donemler.items() if ad not in kayitli]
    gecmis.sort(key=lambda d: (min(x.baslangic for x in d), min(x.id for x in d)))
    kaynaklar += [fhir.gecmis_ilac(d) for d in gecmis]
    return _paket(request, kaynaklar)


@app.get("/mock/enabiz/fhir/AllergyIntolerance", response_class=FhirYaniti)
def alerjiler(patient: str, request: Request, db: Session = Depends(oturum_al), k: Kimlik | None = Depends(kimlik_al)):
    veri_yetkisi(db, patient, k, "fhir_alerji")
    denetim.hekim_islemi(db, k, patient, "fhir_alerji")
    satirlar = db.execute(select(Alerji, AlerjiKaydi).outerjoin(AlerjiKaydi, AlerjiKaydi.alerji_id == Alerji.id)
                          .where(Alerji.kisi_id == patient).order_by(Alerji.id)).all()
    return _paket(request, [fhir.alerji(a, kayit) for a, kayit in satirlar])


@app.get("/mock/enabiz/fhir/Observation", response_class=FhirYaniti)
def tahliller(patient: str, request: Request, code: str | None = None, db: Session = Depends(oturum_al),
              k: Kimlik | None = Depends(kimlik_al)):
    """Tahlil sonuçları, eskiden yeniye. code: LOINC kodu ya da kısa kod (ör. 4548-4 veya hba1c)."""
    veri_yetkisi(db, patient, k, "fhir_gozlem")
    denetim.hekim_islemi(db, k, patient, "fhir_gozlem")     # `code` parametresi kaydedilmez
    sorgu = select(Tahlil).where(Tahlil.kisi_id == patient)
    if code:
        kisa = next((kod for kod, v in TESTLER.items() if code in (kod, v[0])), None)
        if not kisa:
            return _paket(request, [])
        sorgu = sorgu.where(Tahlil.test == kisa)
    return _paket(request, [fhir.tahlil(t) for t in db.scalars(sorgu.order_by(Tahlil.tarih, Tahlil.id))])


# ------------------------------------------------------------------ #
# Simüle e-Devlet soy ağacı
# ------------------------------------------------------------------ #
@app.get("/mock/edevlet/soyagaci", response_class=FhirYaniti)
def soyagaci(patient: str, request: Request, db: Session = Depends(oturum_al), k: Kimlik | None = Depends(kimlik_al)):
    veri_yetkisi(db, patient, k, "soyagaci")
    denetim.hekim_islemi(db, k, patient, "soyagaci")
    kisi = db.get(Kisi, patient)
    if not kisi:
        return _paket(request, [])
    # "Hem görür hem görülür": aile analizine katılmayan, akrabalarının hastalıklarını da göremez
    hasta_katiliyor = kisi.aile_katilimi

    aile = db.scalars(select(Kisi).where(Kisi.aile_no == kisi.aile_no).order_by(Kisi.id)).all()
    agac = {a.id: (a.anne_id, a.baba_id) for a in aile}

    # Akrabaların aktif tanıları tek sorguda
    tani_kodlari: dict[str, list[str]] = {}
    for kisi_id, kod in db.execute(
        select(Tani.kisi_id, Tani.icd_kodu)
        .where(Tani.kisi_id.in_(agac.keys()), Tani.klinik_durum == "active", Tani.dogrulama == "confirmed")   # risk modeliyle (ml/ozellikler) AYNI kural
    ):
        tani_kodlari.setdefault(kisi_id, []).append(kod)

    kayitlar = []
    for akraba in aile:
        if akraba.id == kisi.id:
            continue
        d = derece(agac, kisi.id, akraba.id)
        if d not in (1, 2, 3):
            continue  # eş, eşin ailesi veya daha uzak akraba
        kayitlar.append((d, hasta_katiliyor and akraba.aile_katilimi, tani_kodlari.get(akraba.id, [])))
    # Yakından uzağa sırala; sıra kimin kim olduğunu ele vermesin diye kimlikle değil dereceyle
    kayitlar.sort(key=lambda x: x[0])
    return _paket(request, [fhir.aile_oykusu(kisi.id, d, onayli, kodlar, sira=n)
                            for n, (d, onayli, kodlar) in enumerate(kayitlar, 1)])


# ------------------------------------------------------------------ #
@app.get("/mock/enabiz/fhir/RiskAssessment", response_class=FhirYaniti)
def risk_degerlendirmeleri(patient: str, request: Request, db: Session = Depends(oturum_al),
                           k: Kimlik | None = Depends(kimlik_al)):
    """Analizdeki hastalık riskleri, hastalık başına bir RiskAssessment (status 'preliminary'). Yetki /api/analiz ile aynı."""
    veri_yetkisi(db, patient, k, "fhir_risk")
    _hasta_bul(db, patient, k, "fhir_risk")
    kayit = denetim.hekim_islemi(db, k, patient, "fhir_risk")
    try:
        a = tahmin.analiz_et(db, patient)
    except tahmin.ModelBulunamadi as hata:
        denetim.hata_isaretle(db, kayit, "model_yok")
        raise HTTPException(503, detail=f"Risk modeli kullanılamıyor: {hata}")
    icd = {h: tuple(kod for e in HEDEFLER[h]["etiket_hastaliklari"] for kod in HASTALIK_KODU.get(e, ())) for h in HEDEFLER}
    return _paket(request, [fhir.risk_degerlendirmesi(patient, h, a["referans_tarihi"], icd.get(h["anahtar"], ()))
                            for h in a["hastalik_riskleri"]])


# Yapay zekâ risk motoru (XGBoost + SHAP + kural tabanlı karar destek) — ml/tahmin.py
# ------------------------------------------------------------------ #
@app.get("/api/analiz/{kisi_id}")
def analiz(kisi_id: str, ek_ilac: str | None = None, db: Session = Depends(oturum_al),
           k: Kimlik | None = Depends(kimlik_al)):
    """Kişinin risk analizi: vücut sistemi ve hastalık riskleri, Sağlık İzi Skoru, faktör katkıları (SHAP), ilaç/alerji
    uyarıları, tarama takvimi, hekim özeti. Yetki: kişinin kendisi ya da (engellenmemiş) hekim; birey yalnızca kendi analizini görür.

    Aile onayı URL'den DEĞİL veritabanından okunur (hasta VE akraba Kisi.aile_katilimi); onay yoksa ailesel katkı G = 0.
    Akraba kimliği/adı yanıtta yoktur; teşhis edilmemiş hastalık bilgisi hiçbir şekilde dönmez.
    ek_ilac: "İlaçlarım" simülasyonu için virgülle ayrılmış katalog kimlikleri (ör. ibuprofen,amoksisilin); yalnızca uyarıları etkiler.
    Hatalar: 401 giriş yok · 403 yetki yok · 404 hasta yok · 503 model dosyası yok."""
    veri_yetkisi(db, kisi_id, k, 'analiz')
    _hasta_bul(db, kisi_id, k, 'analiz')
    kayit = denetim.hekim_islemi(db, k, kisi_id, 'analiz')
    ek = [x.strip() for x in (ek_ilac or "").split(",") if x.strip()]
    bilinmeyen = [x for x in ek if x not in {i["id"] for i in karar_destek.ILAC_KATALOGU}]
    if bilinmeyen:
        denetim.hata_isaretle(db, kayit, "gecersiz_istek")
        raise HTTPException(422, detail=f"Bilinmeyen ilaç: {', '.join(bilinmeyen)}")
    try:
        return tahmin.analiz_et(db, kisi_id, ek)
    except tahmin.ModelBulunamadi as hata:
        denetim.hata_isaretle(db, kayit, "model_yok")
        raise HTTPException(503, detail=f"Risk modeli kullanılamıyor: {hata}")


def _hasta_bul(db: Session, hasta_id: str, k: Kimlik | None = None, islem: str | None = None) -> Kisi:
    """Hasta yoksa 404. k (hekim) ve islem verilirse bulunamayan hasta denemesi 'ret/hasta_bulunamadi' olarak kaydedilir."""
    kisi = db.get(Kisi, hasta_id)
    if not kisi:
        if islem:
            denetim.hekim_islemi(db, k, hasta_id, islem)      # hasta yok → ret kaydı (yalnızca hekim için)
        raise HTTPException(404, detail=f"Hasta bulunamadı: {hasta_id}")
    return kisi


# ------------------------------------------------------------------ #
# Onaylar: aile analizine katılım
# ------------------------------------------------------------------ #
class AileOnayi(BaseModel):
    katiliyor: bool


@app.get("/api/onay/aile/{hasta_id}", response_model=AileOnayi)
def aile_onayi_oku(hasta_id: str, db: Session = Depends(oturum_al), k: Kimlik | None = Depends(kimlik_al)):
    veri_yetkisi(db, hasta_id, k, "onay_oku_aile")
    kisi = _hasta_bul(db, hasta_id, k, "onay_oku_aile")
    denetim.hekim_islemi(db, k, hasta_id, "onay_oku_aile")
    return AileOnayi(katiliyor=kisi.aile_katilimi)


@app.put("/api/onay/aile/{hasta_id}", response_model=AileOnayi)
def aile_onayi_kaydet(hasta_id: str, onay: AileOnayi, db: Session = Depends(oturum_al),
                      k: Kimlik | None = Depends(kimlik_al)):
    """Kişi aile analizine katılır ya da ayrılır (YALNIZCA kendisi). Ayrılırsa hastalıkları
    akrabalarına gösterilmez, akrabalarınınkini de göremez.

    ATOMİK: onay değişikliği ve OnayGecmisi satırı (gerekirse "ilk durum" satırıyla birlikte) TEK commit'te yazılır;
    geçmiş yazılamazsa onay da değişmez (rollback)."""
    yalniz_kendisi(hasta_id, k, db, "onay_yaz_aile")
    kisi = _hasta_bul(db, hasta_id)
    onceki = bool(kisi.aile_katilimi)
    try:
        kisi.aile_katilimi = onay.katiliyor
        denetim.onay_degisti(db, hasta_id, 'aile_analizi', onay.katiliyor, onceki=onceki, commit=False)
        db.commit()
    except Exception:
        db.rollback()
        raise
    return AileOnayi(katiliyor=kisi.aile_katilimi)


# ------------------------------------------------------------------ #
# Hekim erişimi (simüle e-Nabız): yalnızca aktif sentetik tedavi ilişkisi olan hekim görür (hasta engeli üstündür); her açış kaydedilir;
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
def erisim_ozeti(hasta_id: str, db: Session = Depends(oturum_al), k: Kimlik | None = Depends(kimlik_al)):
    yalniz_kendisi(hasta_id, k, db, "erisim_oku")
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
def hekimi_engelle(hasta_id: str, sicil: str, db: Session = Depends(oturum_al), k: Kimlik | None = Depends(kimlik_al)):
    """Hasta, kayıtlarına daha önce bakmış bir hekimi engeller.

    Engel ve geçmiş satırı (OnayGecmisi: erisim_engeli, onay=True, hekim sicili yalnızca SHA-256 öneki olarak) TEK commit'te
    yazılır. Zaten engelliyse durum değişmez, geçmişe yeni satır eklenmez. Reddedilen deneme (başkası / hekim hiç bakmamış)
    denetim kaydına yazılır."""
    yalniz_kendisi(hasta_id, k, db, "engel_koy")
    sicil = sicil.strip().upper()
    son = db.scalar(select(ErisimKaydi).where(ErisimKaydi.hasta_id == hasta_id, ErisimKaydi.sicil == sicil)
                    .order_by(ErisimKaydi.zaman.desc()).limit(1))
    if not son:
        denetim.reddet(db, k, hasta_id, "engel_koy", "hekim_bakmamis")
        raise HTTPException(404, detail="Bu hekim kayıtlarınıza hiç bakmamış.")
    engel = db.get(ErisimEngeli, (hasta_id, sicil))
    try:
        if engel is None:
            engel = ErisimEngeli(hasta_id=hasta_id, sicil=sicil, doktor=son.doktor, zaman=datetime.now())
            db.add(engel)
            denetim.onay_degisti(db, hasta_id, "erisim_engeli", True, hedef=denetim.sicil_oneki(sicil), commit=False)
        db.commit()
    except Exception:
        db.rollback()
        raise
    return Engel(sicil=engel.sicil, doktor=engel.doktor, zaman=engel.zaman)


@app.delete("/api/erisim/{hasta_id}/engel/{sicil}", status_code=204)
def engeli_kaldir(hasta_id: str, sicil: str, db: Session = Depends(oturum_al), k: Kimlik | None = Depends(kimlik_al)):
    """Engeli kaldırır (atomik: engel silme + geçmiş satırı tek commit). Engel yoksa değişiklik ve geçmiş satırı yoktur."""
    yalniz_kendisi(hasta_id, k, db, "engel_kaldir")
    sicil = sicil.strip().upper()
    engel = db.get(ErisimEngeli, (hasta_id, sicil))
    if engel:
        try:
            db.delete(engel)
            denetim.onay_degisti(db, hasta_id, "erisim_engeli", False, hedef=denetim.sicil_oneki(sicil), commit=False)
            db.commit()
        except Exception:
            db.rollback()
            raise
