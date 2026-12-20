"""Denetim izi yardımcıları: erişim kayıtları (hekim işlemleri, reddedilen denemeler) ve onay değişiklik geçmişi.

Yalnızca ekleme yapılır; İÇERİK KAYDEDİLMEZ. hekim_islem_kaydi satırı şunları taşır:
  hasta_id   : erişilmek istenen hasta (yoksa/bulunamadıysa BOŞ)
  sicil/doktor: yalnızca eylemi yapan HEKİM ise (aksi halde BOŞ)
  islem      : erişilen veri kategorisi; reddedilenlerde önek ("engellendi_" ya da "reddedildi_")
  sonuc      : izin | ret | hata
  neden      : kısa sabit kod (NEDENLER)
  aktor_rol  : hekim | birey | kimliksiz  (kişi kimliği/oturum/IP YAZILMAZ)
  zaman
KAYDEDİLMEYEN: T.C. kimlik no ve ham arama girdisi, tanı/ilaç/tahlil içeriği, sorgu parametreleri (ör. Observation `code`),
akraba kimlikleri, parola/belirteç, IP, oturum bilgisi, yanıt gövdesi.

Geriye uyumluluk: eski satırlarda sonuc/neden/aktor_rol NULL'dır ve TOPLU GÜNCELLENMEZ; okurken `sonuc_neden()` yorumlar:
"engellendi_" önekli → (ret, hasta_engelledi), diğerleri → (izin, None).

İşlem türleri
  Başarılı erişim : gecmis, aile_gecmisi, karar_destek, analiz, hasta_ara, onay_oku_aile, onay_oku_tedavi,
                    fhir_hasta, fhir_condition, fhir_ilac, fhir_alerji, fhir_gozlem, fhir_risk, soyagaci,
                    acil_erisim_baslat, acil_erisim_bitir
  Acil erişim      : beyan süresince yapılan her başarılı erişim neden = acil_erisim ile yazılır (app/acil.py)
  Hasta engeli    : "engellendi_" + yukarıdakilerden biri          (neden = hasta_engelledi)
  Diğer retler    : "reddedildi_" + kategori / hasta_ara / engel_koy / engel_kaldir / onay_yaz_aile / onay_yaz_tedavi / denetim_oku
                    (neden: kimlik_yok, rol_hekim_degil, rol_birey_degil, baska_birey, hasta_bulunamadi, tc_gecersiz,
                     tc_bulunamadi, vefat, hekim_bakmamis, iliski_yok)

Hata yönetimi (belgelenmiş karar)
  * Reddedilen denemenin kaydı BAŞARISIZ olursa istek yine reddedilir (güvenli taraf); hata yalnızca tür adıyla günlüğe yazılır,
    oturum geri alınır. Bu yol HİÇBİR ZAMAN istisna fırlatmaz.
  * İzin verilen erişimin kaydı başarısız olursa istek HATA verir (500): kayıt tutulamayan erişim sessizce verilmez.
  * Kimliksiz (401) denemeler aynı (hasta, işlem, neden) için KIMLIKSIZ_ARALIK saniyede en çok bir kez yazılır: anonim istek
    seli tabloyu şişirmesin. Kimlikli retler sınırlanmaz.
"""
import hashlib
import logging
import time
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from .gecmis_modeller import HekimIslemKaydi, OnayGecmisi

log = logging.getLogger("saglik_izi.denetim")

ENGEL_ONEKI = "engellendi_"
RED_ONEKI = "reddedildi_"

IZIN, RET, HATA = "izin", "ret", "hata"
NEDENLER = ("hasta_engelledi", "kimlik_yok", "rol_hekim_degil", "baska_birey", "hasta_bulunamadi",
            "tc_gecersiz", "tc_bulunamadi", "vefat", "hekim_bakmamis", "rol_birey_degil", "model_yok", "gecersiz_istek", "iliski_yok",
            "acil_erisim")

# Başarılı erişim kategorileri (frontend ve testlerle paylaşılan sözleşme)
ERISIM_KATEGORILERI = (
    "gecmis", "aile_gecmisi", "karar_destek", "analiz", "hasta_ara", "onay_oku_aile", "onay_oku_tedavi",
    "fhir_hasta", "fhir_condition", "fhir_ilac", "fhir_alerji", "fhir_gozlem", "fhir_risk", "soyagaci",
    "acil_erisim_baslat", "acil_erisim_bitir",
)

# Onay metni sürümü: bu bir PROTOTİP etiketidir; gerçek bir hukuki/KVKK aydınlatma metnini TEMSİL ETMEZ.
# Metin değişirse sürüm artırılır; eski satırlar kendi sürümünü korur.
ONAY_METIN_SURUMU = "v1-prototip"
BILINMEYEN = "legacy-unknown"
KAYNAK_API = "api"
KAYNAK_ESKI = "legacy-sentetik"
KAPSAM = {"aile_analizi": "aile_analizi", "aile_tedavi": "aile_tedavi_gosterimi", "erisim_engeli": "erisim_engeli"}

KIMLIKSIZ_ARALIK = 60      # sn
_son_kimliksiz: dict[tuple, float] = {}


def sonuc_neden(kayit) -> tuple[str, str | None]:
    """Satırın sonucu ve nedeni; eski (NULL) satırlar islem önekinden yorumlanır (veri değiştirilmez)."""
    if kayit.sonuc:
        return kayit.sonuc, kayit.neden
    if str(kayit.islem).startswith(ENGEL_ONEKI):
        return RET, "hasta_engelledi"
    return IZIN, None


def sicil_oneki(sicil: str) -> str:
    """Ham sicil yazılmaz: SHA-256'nın ilk 12 onaltılık hanesi (aynı hekim için karşılaştırılabilir, geri çevrilemez)."""
    return hashlib.sha256((sicil or "").strip().upper().encode("utf-8")).hexdigest()[:12]


def _yaz(db: Session, k, hasta_id: str | None, islem: str, sonuc: str, neden: str | None, commit: bool = True) -> HekimIslemKaydi:
    from .modeller import Kisi
    hekim = k is not None and k.rol == "hekim"
    # Var olmayan hasta için yabancı anahtar hatası (500) oluşmasın: kayıt hasta kimliği OLMADAN yazılır
    var = bool(hasta_id) and db.get(Kisi, hasta_id) is not None
    kayit = HekimIslemKaydi(
        hasta_id=hasta_id if var else None,
        sicil=k.sicil if hekim else None, doktor=k.ad if hekim else None,
        islem=islem, sonuc=sonuc, neden=neden, aktor_rol=(k.rol if k is not None else "kimliksiz"),
        zaman=datetime.now())
    db.add(kayit)
    if commit:
        db.commit()
    return kayit


def hekim_islemi(db: Session, k, hasta_id: str, islem: str) -> HekimIslemKaydi | None:
    """Hekim ise işlemi 'izin' olarak kaydeder (birey kendi verisine bakınca kayıt tutulmaz). Hasta yoksa 'ret/hasta_bulunamadi'
    yazılır (hasta kimliği boş). Dönen satır, istek sonradan başarısız olursa `hata_isaretle` ile işaretlenebilir."""
    if k is None or k.rol != "hekim":
        return None
    from .modeller import Kisi
    if db.get(Kisi, hasta_id) is None:
        reddet(db, k, None, islem, "hasta_bulunamadi")
        return None
    from . import acil
    return _yaz(db, k, hasta_id, islem, IZIN, "acil_erisim" if acil.aktif_acil(db, k.sicil, hasta_id) else None)


def hata_isaretle(db: Session, kayit: HekimIslemKaydi | None, neden: str) -> None:
    """Erişim izni verilmişti ama istek hata ile bitti (ör. model yok): AYNI isteğin satırı 'hata' olarak işaretlenir."""
    if kayit is None:
        return
    try:
        kayit.sonuc, kayit.neden = HATA, neden
        db.commit()
    except Exception as hata:   # noqa: BLE001 — denetim yazımı asıl hatayı gizlememeli
        db.rollback()
        log.error("denetim kaydı güncellenemedi (%s)", type(hata).__name__)


def reddet(db: Session, k, hasta_id: str | None, islem: str, neden: str, onek: str = RED_ONEKI) -> None:
    """Reddedilen denemeyi kaydeder. k = None → kimliksiz (401). Asla istisna fırlatmaz (bkz. modül açıklaması)."""
    try:
        if k is None:
            anahtar, simdi = (hasta_id, islem, neden), time.time()
            if simdi - _son_kimliksiz.get(anahtar, 0) < KIMLIKSIZ_ARALIK:
                return
            if len(_son_kimliksiz) > 5000:
                _son_kimliksiz.clear()
            _son_kimliksiz[anahtar] = simdi
        _yaz(db, k, hasta_id, (onek + islem)[:40], RET, neden)
    except Exception as hata:   # noqa: BLE001
        db.rollback()
        log.error("ret kaydı yazılamadı (%s)", type(hata).__name__)


def hekim_engellendi(db: Session, k, hasta_id: str, islem: str) -> None:
    """Hasta tarafından engellenmiş hekimin reddedilen denemesini 'engellendi_<islem>' olarak kaydeder (veri içeriği yok)."""
    reddet(db, k, hasta_id, islem, "hasta_engelledi", onek=ENGEL_ONEKI)


def onay_degisti(db: Session, kisi_id: str, tur: str, onay: bool, *, onceki: bool | None = None,
                 hedef: str | None = None, commit: bool = True) -> None:
    """Onay (ya da erişim engeli) değişikliğini OnayGecmisi'ne ekler.

    commit=False: satır yalnızca oturuma eklenir; ÇAĞIRAN, asıl değişiklikle birlikte TEK commit yapar (atomiklik).
    onceki: değişiklikten önceki durum. Bu kişi+tür için geçmişte HİÇ satır yoksa, önceki durum bir "ilk durum" satırı
      olarak temsil edilir: kaynak='legacy-sentetik', metin_surumu/aktor='legacy-unknown', zaman=NULL (TARİH UYDURULMAZ).
      Satır yalnızca eksikse eklenir (idempotent) ve hiçbir mevcut satır değiştirilmez.
    """
    kapsam = KAPSAM.get(tur)
    if onceki is not None and tur != "erisim_engeli":
        var = db.scalar(select(OnayGecmisi.id).where(OnayGecmisi.kisi_id == kisi_id, OnayGecmisi.onay_turu == tur).limit(1))
        if var is None:
            db.add(OnayGecmisi(kisi_id=kisi_id, onay_turu=tur, onay=bool(onceki), zaman=None, metin_surumu=BILINMEYEN,
                               aktor=BILINMEYEN, kaynak=KAYNAK_ESKI, kapsam=kapsam))
            db.flush()           # ilk durum satırı yeni satırdan önce (daha küçük id)
    db.add(OnayGecmisi(kisi_id=kisi_id, onay_turu=tur, onay=bool(onay), zaman=datetime.now(),
                       metin_surumu=None if tur == "erisim_engeli" else ONAY_METIN_SURUMU, aktor="kendisi", kaynak=KAYNAK_API, kapsam=kapsam, hedef=hedef))
    if commit:
        db.commit()
