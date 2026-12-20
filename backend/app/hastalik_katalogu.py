"""Merkezi hastalık kataloğu: tanı sınıflaması (kronik/akut), izlenen ölçüm, ilaç endikasyonu ve sentetik üretim profili TEK YERDE.

Tedavi sonuç analizi (app/gecmis.py) ve sentetik üretici (veri/gecmis_uret.py) bu katalogdan beslenir. Yeni bir hastalık eklemek
için yalnızca KATALOG'a bir `HastalikTanimi` eklenir (ya da `kaydet()` ile çalışma anında eklenir); analiz kodunda değişiklik gerekmez.

Eşleştirme kuralı (güvenilir ve tutarlı):
  1. Tam ICD kodu `icd_kodlari` içindeyse eşleşir.
  2. Noktalı bir alt kod (E11.9) ancak, ana kodu (E11) `ana_kodlar` içinde AÇIKÇA listelenmişse eşleşir.
  3. ICD kodunun ilk harfine/rakamına ASLA bakılmaz; eşleşmeyen kod "sınıflandırılmadı" kalır (sonuç uydurulmaz).
Eşikler, başlangıç yaşları ve izlem tanımları DEMO değerleridir; klinik olarak doğrulanmamıştır.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class Izlem:
    test: str            # app/testler.py kısa kodu
    yon: int             # -1: değerin DÜŞMESİ istenen yön
    esik: float          # anlamlı değişim eşiği (DEMO)
    gurultu: float = 0.0  # yalnızca sentetik üretim: ölçüm gürültüsü
    taban: float = 0.0    # yalnızca sentetik üretim: tipik taban değer
    ondalik: int = 0      # yalnızca sentetik üretim


@dataclass(frozen=True)
class HastalikTanimi:
    anahtar: str
    ad: str
    icd_kodlari: tuple            # tam kodlar
    ana_kodlar: tuple = ()        # alt kodları kabul edilen ana kodlar (açık liste)
    seyir: str = "belirsiz"       # kronik / akut / belirsiz  (katalog sınıflaması; klinik doğrulanmamış)
    baslangic_yasi: tuple = (20, 60)
    birim: str = "Aile Hekimliği"
    izlem: Izlem | None = None
    ilaclar: tuple = ()           # bu hastalık için kullanılan ilaçlar (endikasyon eşleşmesi)


KATALOG: list[HastalikTanimi] = [
    HastalikTanimi("hipertansiyon", "Hipertansiyon", ("I10",), ("I11", "I12", "I13", "I15"), "kronik", (35, 60), "Dahiliye/Kardiyoloji",
                   Izlem("sbp", -1, 5, 4.0, 128, 0), ("Ramipril", "Amlodipin", "Valsartan")),
    HastalikTanimi("diyabet", "Tip 2 diyabet", ("E11",), ("E11",), "kronik", (40, 62), "Endokrinoloji/Dahiliye",
                   Izlem("hba1c", -1, 0.5, 0.2, 6.2, 2), ("Metformin",)),
    HastalikTanimi("hiperlipidemi", "Hiperlipidemi (LDL izlenen)", ("E78.0", "E78.2", "E78.4", "E78.5"), (), "kronik", (30, 58), "Dahiliye",
                   Izlem("ldl", -1, 15, 8.0, 130, 0), ("Atorvastatin", "Rosuvastatin")),
    HastalikTanimi("hipertrigliseridemi", "Hipertrigliseridemi (izlem tanımsız)", ("E78.1", "E78.3"), (), "kronik", (30, 58), "Dahiliye"),
    HastalikTanimi("hipotiroidi", "Hipotiroidi", ("E03.9",), ("E03",), "kronik", (25, 58), "Endokrinoloji",
                   Izlem("tsh", -1, 1.0, 0.4, 3.0, 2), ("Levotiroksin",)),
    HastalikTanimi("astim", "Astım", ("J45.9",), ("J45",), "kronik", (4, 40), "Göğüs Hastalıkları", None, ("Salbutamol inhaler",)),
    HastalikTanimi("kolon", "Kolorektal kanser", ("C18", "C19", "C20"), ("C18", "C19", "C20"), "kronik", (50, 72), "Genel Cerrahi/Onkoloji"),
    HastalikTanimi("mi", "Eski miyokard enfarktüsü", ("I25.2",), (), "kronik", (48, 70), "Kardiyoloji", None, ("Asetilsalisilik asit",)),
    HastalikTanimi("osteoporoz", "Osteoporoz", ("M81",), ("M80", "M81"), "kronik", (55, 78), "Fizik Tedavi/Endokrinoloji", None, ("Alendronat",)),
    HastalikTanimi("alerjik_rinit", "Alerjik rinit", ("J30.1",), ("J30",), "kronik", (8, 35), "Kulak Burun Boğaz/Alerji", None, ("Setirizin",)),
    HastalikTanimi("usye", "Akut üst solunum yolu enfeksiyonu", ("J06.9",), (), "akut", (0, 120), "Aile Hekimliği"),
    HastalikTanimi("dvit_eksikligi", "D vitamini eksikliği", ("E55.9",), (), "belirsiz", (18, 70), "Aile Hekimliği", None,
                   ("Kolekalsiferol (D3 vitamini)",)),
]


def kaydet(tanim: HastalikTanimi) -> None:
    """Kataloğa çalışma anında hastalık ekler (analiz ve üretici kodunda değişiklik gerekmez)."""
    KATALOG.append(tanim)


def kaldir(anahtar: str) -> None:
    KATALOG[:] = [t for t in KATALOG if t.anahtar != anahtar]


def bul(icd: str | None) -> HastalikTanimi | None:
    if not icd:
        return None
    ana, nokta, _ = icd.partition(".")
    for t in KATALOG:
        if icd in t.icd_kodlari:
            return t
    for t in KATALOG:
        if nokta and ana in t.ana_kodlar:
            return t
    return None


def izlem_bul(icd: str | None) -> Izlem | None:
    t = bul(icd)
    return t.izlem if t else None


def ilac_uygun(ilac_ad: str, icd: str | None) -> bool:
    t = bul(icd)
    return bool(t and ilac_ad in t.ilaclar)


def desteklenen_hastaliklar() -> list[dict]:
    """Ekran/dokümantasyon için: katalogdaki hastalıklar ve izlem durumları."""
    return [{"anahtar": t.anahtar, "ad": t.ad, "icd": list(t.icd_kodlari), "ana_kodlar": list(t.ana_kodlar), "seyir": t.seyir,
             "izlem_testi": t.izlem.test if t.izlem else None, "ilaclar": list(t.ilaclar)} for t in KATALOG]
