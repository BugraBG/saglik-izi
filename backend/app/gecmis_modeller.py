"""Sağlık geçmişi tabloları (EK tablolar; mevcut tablolara dokunmaz).

Neden ayrı tablolar? Mevcut `tani`, `ilac`, `tahlil` tabloları tarih ve kaynak bilgisi taşımıyor (ilk kayıt tarihi,
ilaç kullanım dönemi vb. yoktu). Mevcut veritabanını silmeden/değiştirmeden bu bilgiyi eklemek için yeni tablolar
kullanılır; `create_all(tables=...)` yalnızca EKSİK tabloları oluşturur, var olanlara dokunmaz.

TÜM KAYITLAR SENTETİKTİR: `kaynak` sütunu her satırda bunu açıkça yazar. Gerçek e-Nabız, hastane veya hekim verisi değildir.
Veriler veri/gecmis_uret.py ile (sabit tohumla) üretilir; hiçbir kayıt gerçek bir kişi veya tedavi sonucu temsil etmez.
"""
from datetime import date, datetime

from sqlalchemy import Boolean, CheckConstraint, Date, DateTime, Float, ForeignKey, Index, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from .veritabani import Base

KAYNAK_SENTETIK = "Sentetik veri (Sağlık İzi üreticisi); gerçek e-Nabız/hastane kaydı değildir"


class TaniKaydi(Base):
    """Bir tanının ilk kayıt tarihi, kaynağı, kesinliği ve seyri. Sistem önerisi/risk tahmini BURADA tutulmaz (ayrı kavram)."""
    __tablename__ = "tani_kaydi"

    tani_id: Mapped[int] = mapped_column(ForeignKey("tani.id", ondelete="CASCADE"), primary_key=True)
    kisi_id: Mapped[str] = mapped_column(ForeignKey("kisi.id", ondelete="CASCADE"), index=True)
    ilk_kayit_tarihi: Mapped[date] = mapped_column(Date)
    kayit_turu: Mapped[str] = mapped_column(String(20), default="hekim_tanisi")   # hekim_tanisi (sentetik)
    kesinlik: Mapped[str] = mapped_column(String(10), default="kesin")           # kesin / on_tani
    durum: Mapped[str] = mapped_column(String(10), default="aktif")              # aktif / cozuldu
    seyir: Mapped[str] = mapped_column(String(10), default="belirsiz")           # kronik / akut / belirsiz
    seyir_kaynagi: Mapped[str] = mapped_column(String(160), default="")
    kaynak: Mapped[str] = mapped_column(String(160), default=KAYNAK_SENTETIK)
    # Kaydı giren birim/kurum (sentetik): kaydın kim tarafından girildiği ayrı alandır. Eski tablolarda sütun yoksa
    # tablolari_olustur() EK SÜTUNU ekler (yalnızca bu tabloya; mevcut tani tablosuna dokunulmaz).
    kaydeden: Mapped[str | None] = mapped_column(String(100), nullable=True)
    kayit_kurumu: Mapped[str | None] = mapped_column(String(100), nullable=True)


class IlacDonemi(Base):
    """Bir ilacın kullanım dönemi. bitis boşsa kullanım sürüyor. Ayrı satırlar ilaç/doz değişikliklerini gösterir."""
    __tablename__ = "ilac_donemi"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    kisi_id: Mapped[str] = mapped_column(ForeignKey("kisi.id", ondelete="CASCADE"), index=True)
    ilac_ad: Mapped[str] = mapped_column(String(120))
    doz: Mapped[str | None] = mapped_column(String(40), nullable=True)
    baslangic: Mapped[date] = mapped_column(Date)
    bitis: Mapped[date | None] = mapped_column(Date, nullable=True)
    endikasyon_icd: Mapped[str | None] = mapped_column(String(10), nullable=True)   # hangi tanı için
    bitis_nedeni: Mapped[str | None] = mapped_column(String(80), nullable=True)     # ör. "ilaç değişikliği"
    kaynak: Mapped[str] = mapped_column(String(160), default=KAYNAK_SENTETIK)


class Basvuru(Base):
    """Hastane/poliklinik başvurusu ve muayene kaydı."""
    __tablename__ = "basvuru"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    kisi_id: Mapped[str] = mapped_column(ForeignKey("kisi.id", ondelete="CASCADE"), index=True)
    tarih: Mapped[date] = mapped_column(Date)
    tur: Mapped[str] = mapped_column(String(20))        # poliklinik / acil / kontrol / yatis
    birim: Mapped[str] = mapped_column(String(60))
    tani_icd: Mapped[str | None] = mapped_column(String(10), nullable=True)
    kaynak: Mapped[str] = mapped_column(String(160), default=KAYNAK_SENTETIK)


class Ameliyat(Base):
    __tablename__ = "ameliyat"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    kisi_id: Mapped[str] = mapped_column(ForeignKey("kisi.id", ondelete="CASCADE"), index=True)
    tarih: Mapped[date] = mapped_column(Date)
    ad: Mapped[str] = mapped_column(String(120))
    tani_icd: Mapped[str | None] = mapped_column(String(10), nullable=True)
    kaynak: Mapped[str] = mapped_column(String(160), default=KAYNAK_SENTETIK)


class GoruntulemeRaporu(Base):
    """Radyoloji/görüntüleme ve diğer tetkik raporları (kısa, sentetik özet)."""
    __tablename__ = "goruntuleme_raporu"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    kisi_id: Mapped[str] = mapped_column(ForeignKey("kisi.id", ondelete="CASCADE"), index=True)
    tarih: Mapped[date] = mapped_column(Date)
    tur: Mapped[str] = mapped_column(String(80))
    ozet: Mapped[str] = mapped_column(String(240))
    tani_icd: Mapped[str | None] = mapped_column(String(10), nullable=True)
    kaynak: Mapped[str] = mapped_column(String(160), default=KAYNAK_SENTETIK)


class TahlilGecmisi(Base):
    """2026 öncesi (ve demo akrabaların) ölçümleri. `tahlil` tablosuyla birlikte okunur; ona dokunulmaz."""
    __tablename__ = "tahlil_gecmisi"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    kisi_id: Mapped[str] = mapped_column(ForeignKey("kisi.id", ondelete="CASCADE"), index=True)
    test: Mapped[str] = mapped_column(String(10))
    deger: Mapped[float] = mapped_column(Float)
    tarih: Mapped[date] = mapped_column(Date)
    kaynak: Mapped[str] = mapped_column(String(160), default=KAYNAK_SENTETIK)


class AileTedaviOnayi(Base):
    """AYRI onay: kişi, ilaç/tedavi geçmişinin ve ölçümlerinin yakınlarının hekimine (hasta izin verirse) gösterilmesine izin verir.
    Genel aile analizi onayından (Kisi.aile_katilimi) farklıdır: o yalnızca hastalık grubu + derece içindir.
    Kayıt yoksa onay YOKTUR."""
    __tablename__ = "aile_tedavi_onayi"

    kisi_id: Mapped[str] = mapped_column(ForeignKey("kisi.id", ondelete="CASCADE"), primary_key=True)
    onay: Mapped[bool] = mapped_column(Boolean, default=False)
    zaman: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class HekimIslemKaydi(Base):
    """Denetim izi: hekimin hasta verisine yaptığı her sorgu (hangi uç nokta, ne zaman). Üretici bu tabloya DOKUNMAZ.
    Yalnızca işlem türü kaydedilir; sağlık verisi içeriği kaydedilmez."""
    __tablename__ = "hekim_islem_kaydi"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    # Paket 5: hasta_id/sicil/doktor artık BOŞ olabilir (hasta bulunamadı, kimliksiz ya da hekim olmayan istekler). Boş sicil/doktor =
    # eylemi yapan hekim değil. Mevcut satırlar değişmez; eski şemada tablolari_olustur() NOT NULL kısıtını kaldırır.
    hasta_id: Mapped[str | None] = mapped_column(ForeignKey("kisi.id", ondelete="CASCADE"), index=True, nullable=True)
    sicil: Mapped[str | None] = mapped_column(String(20), nullable=True)
    doktor: Mapped[str | None] = mapped_column(String(120), nullable=True)
    islem: Mapped[str] = mapped_column(String(40))     # gecmis / aile_gecmisi / ... ya da "engellendi_"/"reddedildi_" + kategori
    zaman: Mapped[datetime] = mapped_column(DateTime)
    # Paket 5 (hepsi nullable; eski satırlarda NULL kalır ve okuma sırasında islem önekinden yorumlanır — bkz. denetim.sonuc_neden):
    sonuc: Mapped[str | None] = mapped_column(String(10), nullable=True)       # izin / ret / hata
    neden: Mapped[str | None] = mapped_column(String(40), nullable=True)       # kısa sabit kod (denetim.NEDENLER)
    aktor_rol: Mapped[str | None] = mapped_column(String(10), nullable=True)   # hekim / birey / kimliksiz (kişi kimliği YAZILMAZ)


class OnayGecmisi(Base):
    """Onay değişiklik geçmişi (aile analizi ve aile tedavi paylaşımı). Her değişiklik yeni satır; satır silinmez/güncellenmez."""
    __tablename__ = "onay_gecmisi"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    kisi_id: Mapped[str] = mapped_column(ForeignKey("kisi.id", ondelete="CASCADE"), index=True)
    onay_turu: Mapped[str] = mapped_column(String(20))   # aile_analizi / aile_tedavi / erisim_engeli
    onay: Mapped[bool] = mapped_column(Boolean)          # erisim_engeli için: True = engel konuldu, False = engel kaldırıldı
    # Paket 5: zaman BOŞ olabilir — gerçek tarihi bilinmeyen eski/sentetik "ilk durum" satırları için (tarih UYDURULMAZ).
    zaman: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    # Paket 5 (nullable; NULL = eski satır → API'de 'legacy-unknown' olarak gösterilir):
    metin_surumu: Mapped[str | None] = mapped_column(String(30), nullable=True)   # onay metni sürümü (denetim.ONAY_METIN_SURUMU)
    aktor: Mapped[str | None] = mapped_column(String(20), nullable=True)          # kendisi / sistem / legacy-unknown
    kaynak: Mapped[str | None] = mapped_column(String(20), nullable=True)         # api / legacy-sentetik
    kapsam: Mapped[str | None] = mapped_column(String(30), nullable=True)         # aile_analizi / aile_tedavi_gosterimi / erisim_engeli
    hedef: Mapped[str | None] = mapped_column(String(16), nullable=True)          # erisim_engeli: hekim sicilinin SHA-256 öneki (ham sicil yazılmaz)


class AlerjiKaydi(Base):
    """Bir alerji kaydının doğrulama durumu ve kanıtı (EK tablo; mevcut `alerji` tablosuna dokunmaz).

    `alerji` tablosunda doğrulama bilgisi YOKTUR. Burada satır bulunmaması = doğrulama kanıtı yok = FHIR `unconfirmed`.
    `confirmed` yalnızca bu tabloda `dogrulama='confirmed'` VE dolu `kanit` olan kayıtlar için üretilir.
    Kanıt sentetiktir (ör. "sentetik alerji testi kaydı"); gerçek bir klinik doğrulama temsil etmez."""
    __tablename__ = "alerji_kaydi"

    alerji_id: Mapped[int] = mapped_column(ForeignKey("alerji.id", ondelete="CASCADE"), primary_key=True)
    kisi_id: Mapped[str] = mapped_column(ForeignKey("kisi.id", ondelete="CASCADE"), index=True)
    dogrulama: Mapped[str] = mapped_column(String(15), default="unconfirmed")      # unconfirmed / confirmed
    kanit: Mapped[str | None] = mapped_column(String(160), nullable=True)           # doğrulamanın sentetik dayanağı
    kaynak: Mapped[str] = mapped_column(String(160), default=KAYNAK_SENTETIK)


class TedaviIliskisi(Base):
    """Hekim–hasta TEDAVİ İLİŞKİSİ (Paket 5 / P5-01): hekim, yalnızca hastayla AKTİF bir ilişkisi varsa hasta verisine erişebilir.

    BU TABLODAKİ KAYITLAR SENTETİKTİR (`kaynak='sentetik-demo'`): gerçek bir hekim–hasta ilişkisini, gerçek bir kurum atamasını
    ya da gerçek klinik yetkiyi TEMSİL ETMEZ; yalnızca demo/test için deterministik olarak üretilir (bkz. veri/iliski_uret.py).
    Aktif ilişki tanımı TEK yerde: app/iliski.py (`iliski_aktif`). Satır silinmez; ilişki bitirilirken `durum`/`bitis` güncellenir.
    """
    __tablename__ = "tedavi_iliskisi"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    hekim_sicil: Mapped[str] = mapped_column(String(40))                                   # büyük harf (ör. DR-1001)
    hasta_id: Mapped[str] = mapped_column(ForeignKey("kisi.id", ondelete="CASCADE"))
    baslangic: Mapped[date] = mapped_column(Date)
    bitis: Mapped[date | None] = mapped_column(Date, nullable=True)                       # boş = süresiz; bitiş günü DAHİL
    durum: Mapped[str] = mapped_column(String(12), default="aktif", server_default="aktif")   # aktif / pasif / sonlandi
    kaynak: Mapped[str] = mapped_column(String(24), default="sentetik-demo", server_default="sentetik-demo")
    olusturma: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)

    __table_args__ = (
        UniqueConstraint("hekim_sicil", "hasta_id", "baslangic", name="uq_tedavi_iliskisi_hekim_hasta_baslangic"),
        CheckConstraint("bitis IS NULL OR bitis >= baslangic", name="ck_tedavi_iliskisi_bitis"),
        CheckConstraint("durum IN ('aktif','pasif','sonlandi')", name="ck_tedavi_iliskisi_durum"),
        Index("ix_tedavi_iliskisi_hekim_hasta", "hekim_sicil", "hasta_id"),
    )


class AcilErisim(Base):
    """Acil erişim (break-glass) beyanı: hekim, tedavi ilişkisi olmayan ya da kendisini engellemiş bir hastanın kaydını acil
    servis ya da yatış gerekçesiyle SÜRESİ SINIRLI açar.

    Dayanak: Kişisel Sağlık Verileri Hakkında Yönetmelik md. 6/2 (ç) yatış yapılan tesisteki hekimler taburcu olana kadar,
    (d) acil serviste o tesisin hekimleri ilgili hizmetle sınırlı ve taburcu olana kadar erişir; md. 6/3: bu iki halde hastanın
    güvenlik ayarı (engel) uygulanmaz. Taburcu bilgisi tutulmadığından süre üst sınırı prototip varsayımıdır (app/acil.py).
    Gerekçe yalnızca koddur, serbest metin alınmaz (denetim kaydına sağlık bilgisi yazılmasın). Satır silinmez; hekim erken
    kapatırsa `sonlandirma` dolar. Kayıtlar demo/test içindir; gerçek bir acil başvuruyu temsil etmez."""
    __tablename__ = "acil_erisim"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    hekim_sicil: Mapped[str] = mapped_column(String(40))
    doktor: Mapped[str] = mapped_column(String(120))
    hasta_id: Mapped[str] = mapped_column(ForeignKey("kisi.id", ondelete="CASCADE"), index=True)
    gerekce: Mapped[str] = mapped_column(String(12))                     # acil_servis / yatis
    baslangic: Mapped[datetime] = mapped_column(DateTime)
    bitis: Mapped[datetime] = mapped_column(DateTime)
    sonlandirma: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    __table_args__ = (
        CheckConstraint("gerekce IN ('acil_servis','yatis')", name="ck_acil_erisim_gerekce"),
        CheckConstraint("bitis > baslangic", name="ck_acil_erisim_bitis"),
        Index("ix_acil_erisim_hekim_hasta", "hekim_sicil", "hasta_id"),
    )


DENETIM_TABLOLARI = [HekimIslemKaydi.__table__, OnayGecmisi.__table__]
ILISKI_TABLOLARI = [TedaviIliskisi.__table__]      # geçmiş verisi üreticisi bu tabloyu SİLMEZ (GECMIS_TABLOLARI'nda değildir)
ACIL_TABLOLARI = [AcilErisim.__table__]            # aynı şekilde üretici dokunmaz

GECMIS_TABLOLARI = [TaniKaydi.__table__, IlacDonemi.__table__, Basvuru.__table__, Ameliyat.__table__,
                    GoruntulemeRaporu.__table__, TahlilGecmisi.__table__, AileTedaviOnayi.__table__, AlerjiKaydi.__table__]


KILIT_ZAMAN_ASIMI_MS = 5000      # DDL en fazla bu kadar kilit bekler; aşılırsa açık hata verilir (sessizce devam edilmez)
TANI_KAYDI_EK_SUTUNLAR = ("kaydeden", "kayit_kurumu")
# Paket 5: yalnızca EKSİK ek sütunlar eklenir (hepsi nullable, varsayılansız → mevcut satırlara dokunulmaz, tablo yeniden yazılmaz)
EK_SUTUNLAR = {
    "hekim_islem_kaydi": (("sonuc", "VARCHAR(10)"), ("neden", "VARCHAR(40)"), ("aktor_rol", "VARCHAR(10)")),
    "onay_gecmisi": (("metin_surumu", "VARCHAR(30)"), ("aktor", "VARCHAR(20)"), ("kaynak", "VARCHAR(20)"),
                     ("kapsam", "VARCHAR(30)"), ("hedef", "VARCHAR(16)")),
}
# Yalnızca KISIT gevşetilir (veri değişmez): bu sütunlar artık boş olabilir. Zaten nullable ise ALTER çalışmaz.
BOS_OLABILIR = {"hekim_islem_kaydi": ("hasta_id", "sicil", "doktor"), "onay_gecmisi": ("zaman",)}


def _kilit_zaman_asimi_mi(hata) -> bool:
    """PostgreSQL 55P03 (lock_not_available): lock_timeout aşıldı."""
    orig = getattr(hata, "orig", None)
    return (getattr(orig, "sqlstate", None) or getattr(orig, "pgcode", None)) == "55P03"


def tablolari_olustur(engine) -> None:
    """Eksik geçmiş tablolarını oluşturur (var olanlara ve diğer tablolara dokunmaz).

    PostgreSQL'de tüm DDL tek işlemde ve `SET LOCAL lock_timeout` ile çalışır: başka bir oturum ilgili tabloyu kilitlemişse
    süresiz beklenmez; süre dolunca açık bir hata (RuntimeError) verilir, hiçbir şey değişmez. `ALTER TABLE` yalnızca
    sütun GERÇEKTEN eksikse çalışır (sütunlar varken kilit alınmaz). Veri silinmez veya değiştirilmez."""
    tablolar = GECMIS_TABLOLARI + DENETIM_TABLOLARI + ILISKI_TABLOLARI + ACIL_TABLOLARI
    if engine.dialect.name != "postgresql":
        Base.metadata.create_all(engine, tables=tablolar)
        return
    from sqlalchemy import text
    from sqlalchemy.exc import DBAPIError
    try:
        with engine.begin() as bag:
            bag.execute(text(f"SET LOCAL lock_timeout = {int(KILIT_ZAMAN_ASIMI_MS)}"))
            Base.metadata.create_all(bag, tables=tablolar)
            def sutunlar(tablo):    # {sütun: boş_olabilir_mi}
                return {s: n == "YES" for s, n in bag.execute(text(
                    "SELECT column_name, is_nullable FROM information_schema.columns "
                    "WHERE table_schema = current_schema() AND table_name = :t"), {"t": tablo})}
            mevcut = sutunlar("tani_kaydi")
            for sutun in TANI_KAYDI_EK_SUTUNLAR:
                if sutun not in mevcut:
                    bag.execute(text(f"ALTER TABLE tani_kaydi ADD COLUMN IF NOT EXISTS {sutun} VARCHAR(100)"))
            for tablo, ekler in EK_SUTUNLAR.items():            # Paket 5 ek sütunları (yalnızca eksik olanlar)
                mevcut = sutunlar(tablo)
                for sutun, tur in ekler:
                    if sutun not in mevcut:
                        bag.execute(text(f"ALTER TABLE {tablo} ADD COLUMN IF NOT EXISTS {sutun} {tur}"))
                for sutun in BOS_OLABILIR.get(tablo, ()):        # NOT NULL yalnızca hâlâ varsa kaldırılır
                    if mevcut.get(sutun) is False:
                        bag.execute(text(f"ALTER TABLE {tablo} ALTER COLUMN {sutun} DROP NOT NULL"))
    except DBAPIError as hata:
        if _kilit_zaman_asimi_mi(hata):
            raise RuntimeError(
                f"Veritabanı şeması hazırlanamadı: başka bir oturum ilgili tabloyu {KILIT_ZAMAN_ASIMI_MS // 1000} sn'den "
                "uzun süre kilitli tutuyor (lock_timeout aşıldı). Hiçbir veri değiştirilmedi. Açık veya yarım kalmış "
                "işlemleri (pgAdmin, psql, başka sunucu süreçleri) kapatıp yeniden deneyin.") from hata
        raise
