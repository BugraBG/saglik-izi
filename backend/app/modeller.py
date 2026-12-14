"""Veritabanı tabloları.

Her sınıf bir tablo, her alan bir sütun. Kişiler %100 sentetiktir:
kimlikler 0 ile başlar (gerçek T.C. kimlik numarası 0 ile başlamaz).
"""
from datetime import date, datetime

from sqlalchemy import Boolean, Date, DateTime, Float, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from .veritabani import Base


class Kisi(Base):
    __tablename__ = "kisi"

    id: Mapped[str] = mapped_column(String(12), primary_key=True)          # SNT-0045
    tc: Mapped[str] = mapped_column(String(11), unique=True, index=True)    # 00000000045
    ad: Mapped[str] = mapped_column(String(60))
    soyad: Mapped[str] = mapped_column(String(60))
    cinsiyet: Mapped[str] = mapped_column(String(6))                        # male / female (FHIR)
    dogum_tarihi: Mapped[date] = mapped_column(Date)
    # Soy ağacı: her kişi annesini ve babasını gösterir (bilinmiyorsa boş)
    anne_id: Mapped[str | None] = mapped_column(ForeignKey("kisi.id"), nullable=True)
    baba_id: Mapped[str | None] = mapped_column(ForeignKey("kisi.id"), nullable=True)
    aile_no: Mapped[int] = mapped_column(Integer, index=True)
    # Aile analizine katılım onayı: katılmayanın tanıları akrabalarına gönderilmez
    aile_katilimi: Mapped[bool] = mapped_column(Boolean, default=False)
    # Model için risk etkenleri (demo kişilerde boş kalabilir)
    bki: Mapped[float | None] = mapped_column(Float, nullable=True)         # beden kitle indeksi
    sigara: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    demo: Mapped[bool] = mapped_column(Boolean, default=False)              # frontend'in beklediği sabit kişi mi
    # Vefat edenler soy ağacında kalır (aile öyküsü için önemli), nüfus istatistiğine girmez
    vefat: Mapped[bool] = mapped_column(Boolean, default=False)


class Tani(Base):
    __tablename__ = "tani"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    kisi_id: Mapped[str] = mapped_column(ForeignKey("kisi.id", ondelete="CASCADE"), index=True)
    icd_kodu: Mapped[str] = mapped_column(String(10))
    ad: Mapped[str] = mapped_column(String(120))
    klinik_durum: Mapped[str] = mapped_column(String(20), default="active")   # active / resolved
    dogrulama: Mapped[str] = mapped_column(String(20), default="confirmed")


class Ilac(Base):
    __tablename__ = "ilac"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    kisi_id: Mapped[str] = mapped_column(ForeignKey("kisi.id", ondelete="CASCADE"), index=True)
    ad: Mapped[str] = mapped_column(String(120))
    doz: Mapped[str | None] = mapped_column(String(40), nullable=True)
    durum: Mapped[str] = mapped_column(String(20), default="active")


class Tahlil(Base):
    """Bir ölçüm sonucu: kim, hangi test (app/testler.py kısa kodu), değer, tarih."""
    __tablename__ = "tahlil"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    kisi_id: Mapped[str] = mapped_column(ForeignKey("kisi.id", ondelete="CASCADE"), index=True)
    test: Mapped[str] = mapped_column(String(10))
    deger: Mapped[float] = mapped_column(Float)
    tarih: Mapped[date] = mapped_column(Date)


class Alerji(Base):
    __tablename__ = "alerji"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    kisi_id: Mapped[str] = mapped_column(ForeignKey("kisi.id", ondelete="CASCADE"), index=True)
    ad: Mapped[str] = mapped_column(String(120))


class GizliHastalik(Base):
    """SENTETİK GERÇEK: kişide olan ama TEŞHİS EDİLMEMİŞ hastalık (tanı kodu ve ilacı yok, tahlilleri gösteriyor).
    Yalnızca yapay zekâ modelinin değerlendirilmesi içindir; hiçbir API uç noktası bu tabloyu döndürmez."""
    __tablename__ = "gizli_hastalik"

    kisi_id: Mapped[str] = mapped_column(ForeignKey("kisi.id", ondelete="CASCADE"), primary_key=True)
    hastalik: Mapped[str] = mapped_column(String(20), primary_key=True)   # hipertansiyon / diyabet


class ErisimEngeli(Base):
    """Hastanın engellediği hekim (e-Nabız modeli: hekim varsayılan olarak görür, hasta isterse engeller)."""
    __tablename__ = "erisim_engeli"

    hasta_id: Mapped[str] = mapped_column(ForeignKey("kisi.id", ondelete="CASCADE"), primary_key=True)
    sicil: Mapped[str] = mapped_column(String(20), primary_key=True)
    doktor: Mapped[str] = mapped_column(String(120))
    zaman: Mapped[datetime] = mapped_column(DateTime)


class ErisimKaydi(Base):
    """Hekimin hasta kaydını her açışı (hasta "kim baktı" listesinde görür)."""
    __tablename__ = "erisim_kaydi"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    hasta_id: Mapped[str] = mapped_column(ForeignKey("kisi.id", ondelete="CASCADE"), index=True)
    sicil: Mapped[str] = mapped_column(String(20))
    doktor: Mapped[str] = mapped_column(String(120))
    zaman: Mapped[datetime] = mapped_column(DateTime)
