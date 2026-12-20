"""Acil erişim (break-glass): süreli beyan, aktiflik kuralı ve hastaya gösterilen özet.

Kural TEK yerde (`aktif_acil`): kimlik.veri_yetkisi, kimlik.hasta_ara ve denetim.hekim_islemi buna bakar.
Beyan süresince hekim, tedavi ilişkisi olmasa da ve hasta onu engellemiş olsa da hastanın kaydını görür (Yönetmelik
md. 6/2-ç/d, 6/3); bu süredeki her erişim denetime `neden='acil_erisim'` ile yazılır ve hasta kendi denetim özetinde görür.
"""
from datetime import datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .gecmis_modeller import AcilErisim, HekimIslemKaydi

# Taburcu bilgisi tutulmadığı için üst sınır: doğrulanmamış prototip varsayımı. Hekim daha erken kapatabilir.
ACIL_SURE = timedelta(hours=12)
# Aynı hekimin bir saatteki beyan denemesi sınırı (bulunamayan numaralar dahil): numara taramasını yavaşlatır.
SAATLIK_SINIR = 10

# gerekçe kodu → (HL7 v3 ActReason amacı, hastaya gösterilen metin). Engel/ilişki aşımı ayrıca BTG (break the glass) sayılır.
GEREKCELER = {
    "acil_servis": ("ETREAT", "Acil servis başvurusu"),
    "yatis": ("TREAT", "Hastaneye yatış"),
}
POLITIKA_ASIMI = "BTG"


def _sicil(s: str | None) -> str:
    return (s or "").strip().upper()


def aktif_acil(db: Session, sicil: str | None, hasta_id: str, simdi: datetime | None = None) -> AcilErisim | None:
    """Süresi dolmamış ve kapatılmamış beyan (varsa en son açılanı)."""
    if not sicil or not hasta_id:
        return None
    simdi = simdi or datetime.now()
    return db.scalar(select(AcilErisim).where(
        AcilErisim.hekim_sicil == _sicil(sicil), AcilErisim.hasta_id == hasta_id, AcilErisim.sonlandirma.is_(None),
        AcilErisim.baslangic <= simdi, AcilErisim.bitis > simdi).order_by(AcilErisim.id.desc()).limit(1))


def aktif_beyanlar(db: Session, sicil: str | None) -> list[AcilErisim]:
    simdi = datetime.now()
    return list(db.scalars(select(AcilErisim).where(
        AcilErisim.hekim_sicil == _sicil(sicil), AcilErisim.sonlandirma.is_(None), AcilErisim.baslangic <= simdi,
        AcilErisim.bitis > simdi).order_by(AcilErisim.baslangic.desc(), AcilErisim.id.desc())))


def son_saatteki_deneme(db: Session, sicil: str) -> int:
    esik = datetime.now() - timedelta(hours=1)
    return db.scalar(select(func.count()).select_from(HekimIslemKaydi).where(
        HekimIslemKaydi.sicil == sicil, HekimIslemKaydi.zaman >= esik,
        HekimIslemKaydi.islem.in_(("acil_erisim_baslat", "reddedildi_acil_erisim_baslat")))) or 0


def baslat(db: Session, sicil: str, doktor: str, hasta_id: str, gerekce: str) -> AcilErisim:
    """Aktif beyan varsa onu döndürür (süre uzatılmaz); yoksa ACIL_SURE kadar yeni beyan açar."""
    var = aktif_acil(db, sicil, hasta_id)
    if var:
        return var
    simdi = datetime.now()
    kayit = AcilErisim(hekim_sicil=_sicil(sicil), doktor=doktor, hasta_id=hasta_id, gerekce=gerekce,
                       baslangic=simdi, bitis=simdi + ACIL_SURE)
    db.add(kayit)
    db.commit()
    return kayit


def bitir(db: Session, sicil: str, hasta_id: str) -> bool:
    kayit = aktif_acil(db, sicil, hasta_id)
    if not kayit:
        return False
    kayit.sonlandirma = datetime.now()
    db.commit()
    return True


def cikti(k: AcilErisim) -> dict:
    amac, metin = GEREKCELER[k.gerekce]
    return {"hasta_id": k.hasta_id, "doktor": k.doktor, "sicil": k.hekim_sicil, "gerekce": k.gerekce, "gerekce_metni": metin,
            "amac": amac, "politika_asimi": POLITIKA_ASIMI, "baslangic": k.baslangic, "bitis": k.bitis,
            "sonlandirma": k.sonlandirma}
