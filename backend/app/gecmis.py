"""Sağlık geçmişi, tedavi geçmişi analizi ve aile tedavi karşılaştırması.

ÖNEMLİ SINIRLAR (kod ve arayüz bunları gösterir):
  * Sistem kesin tanı koymaz ve tedavi seçmez. Hekimin girdiği (sentetik) tanı ile sistemin risk tahmini AYRI kavramlardır.
  * Tedavi sonuçları "gözlenen değişim"dir; ilacın bu değişime NEDEN OLDUĞU kanıtlanmış gibi sunulmaz.
  * Eşikler (esik) DEMO değerleridir, klinik olarak doğrulanmamıştır.
  * Eksik/yetersiz kayıttan sonuç ÇIKARILMAZ: "Değerlendirme için yeterli veri bulunmuyor" gösterilir.
  * Akraba verisi yalnızca (hasta aile analizine katılıyor) VE (akraba aile analizine katılıyor) VE (akraba tedavi paylaşımına ayrıca
    onay vermiş) ise kullanılır; kimlik/ad/tarih-doğum bilgisi yanıta konmaz, yalnızca yakınlık derecesi ve sıra numarası.
Tüm veriler sentetiktir (bkz. app/gecmis_modeller.py).
"""
import hashlib
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from .akrabalik import derece as akrabalik_derecesi
from .gecmis_modeller import (KAYNAK_SENTETIK, AileTedaviOnayi, Ameliyat, Basvuru, GoruntulemeRaporu, IlacDonemi,
                              TahlilGecmisi, TaniKaydi)
from .modeller import Kisi, Tahlil, Tani
from . import hastalik_katalogu as hk
from .testler import TESTLER

BUGUN = date(2026, 12, 14)          # veri/demo_kisiler.BUGUN ile aynı (sentetik "bugün")

# İzlenen ölçüm, kronik/akut sınıfı ve ilaç endikasyonu merkezi katalogdan gelir (app/hastalik_katalogu.py). Eşikler DEMO değerleridir.
IZLEM = {k: {"test": t.izlem.test, "yon": t.izlem.yon, "esik": t.izlem.esik}          # geriye dönük uyumluluk: tam kod → izlem
         for t in hk.KATALOG if t.izlem for k in t.icd_kodlari}


def izlem_bul(icd: str | None) -> dict | None:
    """Tam ICD koduna göre izlem testi (alt kodlar yalnızca katalogda açıkça listelenmişse); yoksa None."""
    iz = hk.izlem_bul(icd)
    return {"test": iz.test, "yon": iz.yon, "esik": iz.esik} if iz else None


MIN_TAKIP_GUN = 28        # tedavi başladıktan en az bu kadar gün sonraki ölçüm "tedavi sonrası" sayılır (DEMO)
ONCE_ARALIGI_GUN = 730    # başlangıçtan önceki en fazla bu kadar günlük ölçüm "öncesi" sayılır (DEMO)

ETIKETLER = {
    "olumlu": "Olumlu değişim",
    "olumsuz": "Olumsuz değişim",
    "yok": "Belirgin değişim yok",
    "yetersiz": "Değerlendirme için yeterli veri bulunmuyor",
}
SEYIR_ETIKETLERI = {"kronik": "Kronik (katalog sınıflaması)", "akut": "Akut (katalog sınıflaması)", "belirsiz": "Sınıflandırılmadı"}
NEDENSELLIK_NOTU = ("Gözlenen değişimdir; ilacın bu değişime neden olduğunu kanıtlamaz (diğer ilaçlar, yaşam tarzı, ölçüm değişkenliği "
                    "ve doğal seyir etkili olabilir).")
SENTETIK_NOTU = "Tüm kayıtlar sentetiktir; gerçek hasta, hekim veya tedavi sonucu değildir."
ESIK_NOTU = "Değişim eşikleri demo değerleridir, klinik olarak doğrulanmamıştır."


# ------------------------------------------------------------------ #
# Saf kurallar (veritabanına dokunmaz; birim testi kolay)
# ------------------------------------------------------------------ #
def degisim_sinifi(once: float, son: float, yon: int, esik: float) -> str:
    """Δ = son − önce.  yön·Δ ≥ eşik → olumlu; yön·Δ ≤ −eşik → olumsuz; aksi halde belirgin değişim yok."""
    delta = son - once
    if yon * delta >= esik:
        return "olumlu"
    if yon * delta <= -esik:
        return "olumsuz"
    return "yok"


def donem_degerlendir(baslangic: date, bitis: date | None, olcumler: list[tuple[date, float]], yon: int, esik: float,
                      bugun: date = BUGUN) -> dict:
    """Bir tedavi dönemini ölçümlerle değerlendirir. Yeterli veri yoksa sonuç UYDURULMAZ.
    önce = başlangıçtan önceki (≤) son ölçüm (en fazla ONCE_ARALIGI_GUN eski); son = dönem içinde, başlangıçtan en az MIN_TAKIP_GUN sonraki son ölçüm."""
    sirali = sorted(olcumler)
    once = [o for o in sirali if o[0] <= baslangic and (baslangic - o[0]).days <= ONCE_ARALIGI_GUN]
    son = [o for o in sirali if (o[0] - baslangic).days >= MIN_TAKIP_GUN and (bitis is None or o[0] <= bitis) and o[0] <= bugun]
    if not once:
        return {"sonuc": "yetersiz", "neden": "Tedavi başlangıcından önce yakın tarihli ölçüm yok."}
    if not son:
        gecen = ((bitis or bugun) - baslangic).days
        return {"sonuc": "yetersiz", "once": {"tarih": once[-1][0].isoformat(), "deger": once[-1][1]},
                "neden": ("Tedavi yeni başlamış; sonuç için yeterli süre/ölçüm yok." if gecen < MIN_TAKIP_GUN * 2
                          else "Tedavi sonrasında yeterli süreli ölçüm kaydı yok.")}
    o, s = once[-1], son[-1]
    delta = round(s[1] - o[1], 2)
    return {"sonuc": degisim_sinifi(o[1], s[1], yon, esik), "once": {"tarih": o[0].isoformat(), "deger": o[1]},
            "son": {"tarih": s[0].isoformat(), "deger": s[1]}, "delta": delta, "gun": (s[0] - o[0]).days}


def seyir_ozeti(olcumler: list[tuple[date, float]], yon: int, esik: float) -> dict:
    """Hastalığın (izlenen ölçüm üzerinden) genel seyri: ilk ve son ölçüm; en az 2 ölçüm ve 90 gün gerekir."""
    sirali = sorted(olcumler)
    if len(sirali) < 2 or (sirali[-1][0] - sirali[0][0]).days < 90:
        return {"durum": "yetersiz", "etiket": "Seyir için yeterli ölçüm yok", "olcum_sayisi": len(sirali)}
    sinif = degisim_sinifi(sirali[0][1], sirali[-1][1], yon, esik)
    etiket = {"olumlu": "Düzelme eğilimi (ilk ve son ölçüm karşılaştırması)", "olumsuz": "Kötüleşme eğilimi (ilk ve son ölçüm karşılaştırması)",
              "yok": "Belirgin değişim yok"}[sinif]
    return {"durum": sinif, "etiket": etiket, "olcum_sayisi": len(sirali), "ilk": {"tarih": sirali[0][0].isoformat(), "deger": sirali[0][1]},
            "son": {"tarih": sirali[-1][0].isoformat(), "deger": sirali[-1][1]}, "sure_yil": round((sirali[-1][0] - sirali[0][0]).days / 365.25, 1)}


# ------------------------------------------------------------------ #
# Veri toplama
# ------------------------------------------------------------------ #
def _olcumler(db: Session, kisi_id: str, testler: set[str]) -> dict[str, list[tuple[date, float]]]:
    """`tahlil` + `tahlil_gecmisi` birleşik (tarih sıralı)."""
    sonuc: dict[str, list] = {t: [] for t in testler}
    for model in (Tahlil, TahlilGecmisi):
        for test, deger, tarih in db.execute(select(model.test, model.deger, model.tarih)
                                             .where(model.kisi_id == kisi_id, model.test.in_(testler))):
            sonuc[test].append((tarih, float(deger)))
    return {t: sorted(v) for t, v in sonuc.items()}


def _test_bilgisi(kod: str) -> dict:
    t = TESTLER[kod]
    return {"kod": kod, "ad": t[1], "birim": t[2]}


def _tedavi_blogu(db: Session, kisi_id: str, bugun: date = BUGUN) -> list[dict]:
    """Kişinin hastalık bazında tedavi dönemleri ve sonuç değerlendirmesi (sunucu tarafı tek hesap)."""
    tanilar = db.execute(select(Tani, TaniKaydi).outerjoin(TaniKaydi, TaniKaydi.tani_id == Tani.id)
                         .where(Tani.kisi_id == kisi_id).order_by(Tani.id)).all()
    donemler = list(db.scalars(select(IlacDonemi).where(IlacDonemi.kisi_id == kisi_id).order_by(IlacDonemi.baslangic)))
    olc = _olcumler(db, kisi_id, {t.izlem.test for t in hk.KATALOG if t.izlem})
    bloklar = []
    for tani, kayit in tanilar:
        izlem = izlem_bul(tani.icd_kodu)
        bu = [d for d in donemler if d.endikasyon_icd == tani.icd_kodu]
        if not izlem and not bu:
            continue
        olcum = olc.get(izlem["test"], []) if izlem else []
        satirlar = []
        for d in bu:
            if izlem:
                sonuc = donem_degerlendir(d.baslangic, d.bitis, olcum, izlem["yon"], izlem["esik"], bugun)
            else:
                sonuc = {"sonuc": "yetersiz", "neden": "Bu hastalık için izlenen bir ölçüm tanımlı değil."}
            uyarilar = [NEDENSELLIK_NOTU]
            baska = [x for x in bu if x.id != d.id and x.baslangic < (d.bitis or bugun) and (x.bitis or bugun) > d.baslangic]
            if baska:
                uyarilar.append("Aynı dönemde başka ilaç/doz kaydı var (" + ", ".join(sorted({f"{x.ilac_ad} {x.doz or ''}".strip() for x in baska}))
                                + "); değişim tek ilaca bağlanamaz.")
            satirlar.append({
                "ilac": d.ilac_ad, "doz": d.doz, "baslangic": d.baslangic.isoformat(), "bitis": d.bitis.isoformat() if d.bitis else None,
                "durum": "devam ediyor" if d.bitis is None else "sonlandırıldı", "bitis_nedeni": d.bitis_nedeni,
                "sure_gun": ((d.bitis or bugun) - d.baslangic).days, "sonuc": sonuc["sonuc"], "sonuc_etiketi": ETIKETLER[sonuc["sonuc"]],
                "neden": sonuc.get("neden"), "once": sonuc.get("once"), "son": sonuc.get("son"), "delta": sonuc.get("delta"),
                "uyarilar": uyarilar, "kaynak": d.kaynak})
        bloklar.append({
            "icd": tani.icd_kodu, "ad": tani.ad, "ilk_kayit_tarihi": kayit.ilk_kayit_tarihi.isoformat() if kayit else None,
            "seyir_sinifi": kayit.seyir if kayit else "belirsiz",
            "izlem_testi": ({**_test_bilgisi(izlem["test"]), "yon": izlem["yon"], "esik": izlem["esik"], "esik_notu": ESIK_NOTU} if izlem else None),
            "donemler": satirlar,
            "seyir": seyir_ozeti(olcum, izlem["yon"], izlem["esik"]) if izlem else {"durum": "yetersiz", "etiket": "Bu hastalık için izlenen ölçüm tanımlı değil", "olcum_sayisi": 0},
            "olcumler": [{"tarih": t.isoformat(), "deger": v} for t, v in olcum],
        })
    return bloklar


KAYIT_TURU_ETIKET = {"hekim_tanisi": "Hekim tanısı (sentetik kayıt)", "hastane_tanisi": "Hastane tanısı (sentetik kayıt)",
                     "aile_hekimi_tanisi": "Aile hekimi tanısı (sentetik kayıt)"}


def kisi_gecmisi(db: Session, kisi_id: str, bugun: date = BUGUN) -> dict:
    """Bir kişinin bütünleşik sağlık geçmişi: tanılar (kaynak/kesinlik/durum/seyir ayrı), zaman çizelgesi, tedavi analizi, eksik veriler."""
    tanilar_ham = db.execute(select(Tani, TaniKaydi).outerjoin(TaniKaydi, TaniKaydi.tani_id == Tani.id)
                             .where(Tani.kisi_id == kisi_id).order_by(Tani.id)).all()
    tanilar, eksik = [], []
    for tani, kayit in tanilar_ham:
        d = {
            "icd": tani.icd_kodu, "ad": tani.ad,
            "durum": ({"aktif": "Aktif hastalık", "cozuldu": "Çözülen hastalık"}[kayit.durum] if kayit
                      else ("Aktif hastalık" if tani.klinik_durum == "active" else "Çözülen hastalık")),
            "kayit_durumu": tani.klinik_durum, "dogrulama": tani.dogrulama,
            "kayit_turu": KAYIT_TURU_ETIKET.get(kayit.kayit_turu, "Hekim tanısı (sentetik kayıt)") if kayit else "Kayıt (kaynak bilgisi yok)",
            "kaydeden": (kayit.kaydeden or "Belirtilmemiş") if kayit else "Belirtilmemiş",
            "kayit_kurumu": (kayit.kayit_kurumu or "Belirtilmemiş") if kayit else "Belirtilmemiş",
            "kesinlik_kodu": kayit.kesinlik if kayit else "belirtilmemis",
            "kesinlik": {"kesin": "Kesin tanı", "on_tani": "Ön tanı"}[kayit.kesinlik] if kayit else "Belirtilmemiş",
            "ilk_kayit_tarihi": kayit.ilk_kayit_tarihi.isoformat() if kayit else None,
            "seyir_sinifi": kayit.seyir if kayit else "belirsiz",
            "seyir_etiketi": SEYIR_ETIKETLERI[kayit.seyir] if kayit else SEYIR_ETIKETLERI["belirsiz"],
            "seyir_kaynagi": kayit.seyir_kaynagi if kayit else "Kaynak yok: kronik/akut sınıflaması yapılmadı (ICD kodunun harfinden çıkarım yapılmaz).",
            "kaynak": kayit.kaynak if kayit else "Simüle e-Nabız Condition kaydı (tarih bilgisi yok)",
        }
        tanilar.append(d)
        if not kayit:
            eksik.append(f"{tani.ad}: ilk kayıt tarihi ve kaynak bilgisi yok.")

    donemler = list(db.scalars(select(IlacDonemi).where(IlacDonemi.kisi_id == kisi_id).order_by(IlacDonemi.baslangic)))
    tedavi = _tedavi_blogu(db, kisi_id, bugun)

    olaylar = []
    for d in tanilar:
        if d["ilk_kayit_tarihi"]:
            olaylar.append({"tarih": d["ilk_kayit_tarihi"], "tur": "tani", "baslik": f"Tanı kaydı: {d['ad']}",
                            "ayrinti": f"{d['icd']} · {d['kesinlik']} · {d['kayit_turu']}", "icd": d["icd"]})
    for d in donemler:
        ad = f"{d.ilac_ad} {d.doz or ''}".strip()
        olaylar.append({"tarih": d.baslangic.isoformat(), "tur": "ilac_basladi", "baslik": f"İlaç başladı: {ad}",
                        "ayrinti": "Önceki ilacın yerine/üstüne" if any(x.bitis == d.baslangic for x in donemler) else "Tedavi başlangıcı", "icd": d.endikasyon_icd})
        if d.bitis:
            olaylar.append({"tarih": d.bitis.isoformat(), "tur": "ilac_bitti", "baslik": f"İlaç sonlandı: {ad}",
                            "ayrinti": d.bitis_nedeni or "Neden kayıtlı değil", "icd": d.endikasyon_icd})
    basvurular = list(db.scalars(select(Basvuru).where(Basvuru.kisi_id == kisi_id).order_by(Basvuru.tarih)))
    for b in basvurular:
        olaylar.append({"tarih": b.tarih.isoformat(), "tur": "basvuru", "baslik": {"poliklinik": "Poliklinik muayenesi", "acil": "Acil servis başvurusu",
                        "kontrol": "Kontrol muayenesi", "yatis": "Yatış"}.get(b.tur, b.tur), "ayrinti": b.birim, "icd": b.tani_icd})
    ameliyatlar = list(db.scalars(select(Ameliyat).where(Ameliyat.kisi_id == kisi_id).order_by(Ameliyat.tarih)))
    for a in ameliyatlar:
        olaylar.append({"tarih": a.tarih.isoformat(), "tur": "ameliyat", "baslik": f"Ameliyat/girişim: {a.ad}", "ayrinti": "", "icd": a.tani_icd})
    raporlar = list(db.scalars(select(GoruntulemeRaporu).where(GoruntulemeRaporu.kisi_id == kisi_id).order_by(GoruntulemeRaporu.tarih)))
    for r in raporlar:
        olaylar.append({"tarih": r.tarih.isoformat(), "tur": "rapor", "baslik": r.tur, "ayrinti": r.ozet, "icd": r.tani_icd})
    for blok in tedavi:
        if not blok["izlem_testi"]:
            continue
        t = blok["izlem_testi"]
        for o in blok["olcumler"]:
            olaylar.append({"tarih": o["tarih"], "tur": "olcum", "baslik": f"{t['ad']}: {o['deger']} {t['birim']}", "ayrinti": "", "icd": blok["icd"], "test": t["kod"]})
    olaylar.sort(key=lambda x: (x["tarih"], x["tur"]))

    # Eksik veri: aktif ilaç satırı var ama dönemi yok; izlenen tanı ama ölçüm yok
    from .modeller import Ilac
    aktif_ilaclar = [i.ad for i in db.scalars(select(Ilac).where(Ilac.kisi_id == kisi_id, Ilac.durum == "active"))]
    donem_adlari = {d.ilac_ad for d in donemler}
    for ad in aktif_ilaclar:
        if ad not in donem_adlari:
            eksik.append(f"{ad}: kullanım dönemi (başlangıç tarihi) kayıtlı değil.")
    for blok in tedavi:
        if blok["izlem_testi"] and not blok["olcumler"]:
            eksik.append(f"{blok['ad']}: izlem ölçümü ({blok['izlem_testi']['ad']}) kaydı yok.")
        for d in blok["donemler"]:
            if d["sonuc"] == "yetersiz":
                eksik.append(f"{blok['ad']} / {d['ilac']}: {d['neden']}")

    return {
        "kisi_id": kisi_id, "referans_tarihi": bugun.isoformat(), "sentetik": True,
        "kaynak_notu": SENTETIK_NOTU + " Gerçek e-Nabız entegrasyonu yoktur.",
        "ayrim_notu": "Hekim tanısı (kayıt), sistemin risk tahmini ve klinik önerilerden ayrıdır; risk tahminleri /api/analiz çıktısındadır ve tanı değildir.",
        "tanilar": tanilar, "zaman_cizelgesi": olaylar,
        "ilac_gecmisi": [{"ilac": d.ilac_ad, "doz": d.doz, "baslangic": d.baslangic.isoformat(), "bitis": d.bitis.isoformat() if d.bitis else None,
                          "durum": "devam ediyor" if d.bitis is None else "sonlandırıldı", "bitis_nedeni": d.bitis_nedeni, "icd": d.endikasyon_icd,
                          "kaynak": d.kaynak} for d in donemler],
        "basvurular": [{"tarih": b.tarih.isoformat(), "tur": b.tur, "birim": b.birim, "icd": b.tani_icd} for b in basvurular],
        "ameliyatlar": [{"tarih": a.tarih.isoformat(), "ad": a.ad, "icd": a.tani_icd, "kaynak": a.kaynak} for a in ameliyatlar],
        "raporlar": [{"tarih": r.tarih.isoformat(), "tur": r.tur, "ozet": r.ozet, "icd": r.tani_icd, "kaynak": r.kaynak} for r in raporlar],
        "tedavi_analizi": tedavi,
        "eksik_veriler": eksik,
        "tedavi_notu": NEDENSELLIK_NOTU + " " + ESIK_NOTU,
    }


# ------------------------------------------------------------------ #
# Aile sağlık geçmişi ve ailevi tedavi karşılaştırması
# ------------------------------------------------------------------ #
KARSILASTIRMA_UYARISI = (
    "Bir akrabada gözlenen tedavi sonucu, bu hastada da aynı sonucun alınacağı anlamına GELMEZ. Yaş, eşlik eden hastalıklar, tedavi süresi ve "
    "klinik farklılıklar karşılaştırmayı sınırlar. Bilgiler yalnızca klinik değerlendirmeye yardımcı geçmiş gözlemlerdir; sistem ilaç veya tedavi seçmez.")


def tedavi_onayi(db: Session, kisi_id: str) -> bool:
    k = db.get(AileTedaviOnayi, kisi_id)
    return bool(k and k.onay)


def _sira_anahtari(hasta_id: str, akraba_id: str) -> str:
    """Akraba sıra numarası kimlik sırasını ele vermesin diye karma ile belirlenir."""
    return hashlib.sha256(f"{hasta_id}|{akraba_id}".encode()).hexdigest()


def _yas(k: Kisi, bugun: date) -> int:
    return bugun.year - k.dogum_tarihi.year - ((bugun.month, bugun.day) < (k.dogum_tarihi.month, k.dogum_tarihi.day))


KUCUK_AILE_ESIGI = 3   # bir hastalık grubunda bu sayıdan az akraba varsa daha geniş aralıklar kullanılır


def _yil(t):
    return t[:4] if t else None


def _genelle(a: dict, kucuk: bool) -> None:
    """Yeniden tanımlanabilirliği azaltır: akrabaya ait TAM tarihler yıla indirilir, süre 30 güne yuvarlanır;
    küçük gruplarda yaş aralığı 20 yıla, tanı yaşı 10 yıla genişletilir ve eşlik eden hastalık sayısı '0' / '1+' olur."""
    a["ilk_kayit_tarihi"] = _yil(a["ilk_kayit_tarihi"])
    a["kayit_tarihleri"] = {k: _yil(v) for k, v in a["kayit_tarihleri"].items()}
    a["olcumler"] = [{**o, "tarih": _yil(o["tarih"])} for o in a["olcumler"]]
    yeni = []
    for t in a["tedaviler"]:
        t = dict(t)
        t["baslangic"], t["bitis"] = _yil(t["baslangic"]), _yil(t["bitis"])
        t["sure_gun"] = round(t["sure_gun"] / 30) * 30
        for anahtar in ("once", "son"):
            if t.get(anahtar):
                t[anahtar] = {**t[anahtar], "tarih": _yil(t[anahtar]["tarih"])}
        yeni.append(t)
    a["tedaviler"] = yeni
    if a.get("seyir") and a["seyir"].get("ilk"):
        a["seyir"] = {**a["seyir"], "ilk": {**a["seyir"]["ilk"], "tarih": _yil(a["seyir"]["ilk"]["tarih"])},
                      "son": {**a["seyir"]["son"], "tarih": _yil(a["seyir"]["son"]["tarih"])}}
    if kucuk:
        alt = int(a["yas_araligi"].split("-")[0]) // 20 * 20
        a["yas_araligi"] = f"{alt}-{alt + 19}"
        ty = a["tani_yasi"] // 10 * 10
        a["tani_yasi"] = f"{ty}-{ty + 9}"
        a["eslik_eden_kronik_hastalik_sayisi"] = "1+" if a["eslik_eden_kronik_hastalik_sayisi"] else "0"
        a["genellestirildi"] = True


def aile_gecmisi(db: Session, hasta_id: str, bugun: date = BUGUN, _onaylari_yoksay: bool = False) -> dict:
    """Hekim ekranı için ailevi hastalık ve tedavi geçmişi analizi. KİMLİK/AD YOKTUR: yalnızca derece ve sıra numarası.
    _onaylari_yoksay: YALNIZCA simülasyon (mock) veri dosyasını üreten araç içindir; API'den hiçbir zaman çağrılmaz."""
    hasta = db.get(Kisi, hasta_id)
    temel = {"kisi_id": hasta_id, "referans_tarihi": bugun.isoformat(), "sentetik": True, "uyari": KARSILASTIRMA_UYARISI,
             "kaynak_notu": SENTETIK_NOTU, "nedensellik_notu": NEDENSELLIK_NOTU, "esik_notu": ESIK_NOTU}
    if not hasta.aile_katilimi and not _onaylari_yoksay:
        return {**temel, "izin": {"hasta_aile_analizine_katiliyor": False, "mesaj":
                "Hasta aile analizine katılmıyor; akraba verisi kullanılmaz (ailesel katkı G = 0)."}, "gruplar": []}

    aile = db.scalars(select(Kisi).where(Kisi.aile_no == hasta.aile_no)).all()
    agac = {a.id: (a.anne_id, a.baba_id) for a in aile}
    yakinlar = []
    for a in aile:
        if a.id == hasta_id:
            continue
        d = akrabalik_derecesi(agac, hasta_id, a.id)
        if d in (1, 2, 3):
            yakinlar.append((d, a))
    onay_tedavi = {k.kisi_id for k in db.scalars(select(AileTedaviOnayi).where(
        AileTedaviOnayi.kisi_id.in_([a.id for _, a in yakinlar]), AileTedaviOnayi.onay.is_(True)))} if yakinlar else set()
    uygun = [(d, a) for d, a in yakinlar if (_onaylari_yoksay or (a.aile_katilimi and a.id in onay_tedavi)) and not a.vefat]
    # Kimin onay vermediğini ima etmemek için "katılan/gösterilmeyen" sayıları verilmez; yalnızca gösterilen sayı
    izin = {"hasta_aile_analizine_katiliyor": True, "tedavi_paylasimina_onay_veren": len(uygun),
            "mesaj": ("Yalnızca hem aile analizine katılan hem de tedavi geçmişinin paylaşılmasına AYRICA onay veren (ve hayatta olan) yakınların "
                      "verisi gösterilir. Aile ağacında yer almak, sağlık kayıtlarına erişim hakkı vermez.")}

    # Hastanın kendi bloğu (yan yana karşılaştırma için)
    hasta_bloklari = {b["icd"]: b for b in _tedavi_blogu(db, hasta_id, bugun)}
    hasta_tanilari = {t.icd_kodu: t for t in db.scalars(select(Tani).where(Tani.kisi_id == hasta_id, Tani.klinik_durum == "active"))}

    gruplar: dict[str, dict] = {}
    blok_onbellek: dict[str, dict] = {}
    for d, a in sorted(uygun, key=lambda x: (x[0], _sira_anahtari(hasta_id, x[1].id))):
        a_tanilar = db.execute(select(Tani, TaniKaydi).join(TaniKaydi, TaniKaydi.tani_id == Tani.id)
                               .where(Tani.kisi_id == a.id, Tani.klinik_durum == "active", Tani.dogrulama == "confirmed",
                                      TaniKaydi.kesinlik == "kesin")).all()   # aile öyküsü: aktif + onaylı + kesin tanı (risk modeli ve soy ağacıyla aynı kural)
        kronik = [(t, k) for t, k in a_tanilar if k.seyir == "kronik"]
        for tani, kayit in kronik:
            if a.id not in blok_onbellek:
                blok_onbellek[a.id] = {b["icd"]: b for b in _tedavi_blogu(db, a.id, bugun)}
            blok = blok_onbellek[a.id].get(tani.icd_kodu)
            g = gruplar.setdefault(tani.icd_kodu, {"icd": tani.icd_kodu, "ad": tani.ad, "hastada_var": tani.icd_kodu in hasta_tanilari,
                                                    "hasta": hasta_bloklari.get(tani.icd_kodu), "akrabalar": []})
            tani_yasi = kayit.ilk_kayit_tarihi.year - a.dogum_tarihi.year
            yas = _yas(a, bugun)
            tedaviler = (blok or {}).get("donemler", [])
            son_durum = ("Tedavi sürüyor" if any(x["durum"] == "devam ediyor" for x in tedaviler)
                         else "Tedavi sonlandırılmış" if tedaviler else "Kayıtlı tedavi yok")
            g["akrabalar"].append({
                "derece": d, "yas_araligi": f"{yas // 10 * 10}-{yas // 10 * 10 + 9}", "tani_yasi": tani_yasi,
                "ilk_kayit_tarihi": kayit.ilk_kayit_tarihi.isoformat(), "durum": "Aktif hastalık" if kayit.durum == "aktif" else "Çözülen hastalık",
                "seyir": (blok or {}).get("seyir"), "tedaviler": tedaviler,
                "olcumler": (blok or {}).get("olcumler", []), "izlem_testi": (blok or {}).get("izlem_testi"),
                "son_bilinen_durum": f"{'Aktif hastalık' if kayit.durum == 'aktif' else 'Çözülen hastalık'}; {son_durum}",
                "eslik_eden_kronik_hastalik_sayisi": max(len(kronik) - 1, 0),
                **({"_id": a.id, "_tedavi_onayi": a.id in onay_tedavi} if _onaylari_yoksay else {}),
                "kaynak": kayit.kaynak, "kayit_tarihleri": {"tani": kayit.ilk_kayit_tarihi.isoformat(),
                                                           "son_olcum": (blok or {}).get("olcumler", [{}])[-1].get("tarih") if blok and blok.get("olcumler") else None},
            })
    cikti = []
    for g in gruplar.values():
        kucuk = len(g["akrabalar"]) < KUCUK_AILE_ESIGI or len(uygun) < KUCUK_AILE_ESIGI
        for i, a in enumerate(g["akrabalar"], start=1):
            a["akraba_no"] = i
            _genelle(a, kucuk)
        sayac = {"olumlu": 0, "olumsuz": 0, "yok": 0, "yetersiz": 0}
        for a in g["akrabalar"]:
            for t in a["tedaviler"]:
                sayac[t["sonuc"]] += 1
        g["ozet"] = {"akraba_sayisi": len(g["akrabalar"]), "tedavi_donemi_sayisi": sum(sayac.values()),
                     **{k: v for k, v in sayac.items()}, "etiketler": ETIKETLER}
        cikti.append(g)
    cikti.sort(key=lambda g: (not g["hastada_var"], g["ad"]))
    return {**temel, "izin": izin, "gruplar": cikti}


# ------------------------------------------------------------------ #
# Yapay zekâ karar destek özeti (yapılandırılmış; şablon tabanlı, dil modeli YOK)
# ------------------------------------------------------------------ #
def karar_destek_ozeti(db: Session, kisi_id: str, analiz: dict, bugun: date = BUGUN) -> dict:
    """Model çıktısı (/api/analiz) + kayıtlı geçmiş + (izin varsa) aile tedavi gözlemleri → hekim için bölümlü özet.
    Kayıtlı tanı ile sistemin risk tahmini ayrı bölümlerdedir; hiçbir bölüm tanı koymaz veya tedavi seçmez."""
    g = kisi_gecmisi(db, kisi_id, bugun)
    aile = aile_gecmisi(db, kisi_id, bugun)

    kronik = [{"ad": r["ad"], "risk": r["risk"], "duzey": r["duzey"], "yontem": r["yontem"], "tani_kaydi_var": r["tani_kaydi_var"],
               "ailesel_katki": r["ailesel_katki"],
               "metin": f"{r['ad']}: model tahmini %{r['risk']} ({r['duzey'].lower()})"
                        + (", kayıtlı tanı mevcut" if r["tani_kaydi_var"] else "") + ". Tanı değildir."
                        + (" Bu modelin ayırt edicilik gücü zayıf (sentetik veride ROC-AUC "
                           f"{r['ayirt_edicilik']['roc_auc']}); yalnızca zayıf bir gösterge olarak değerlendirilmelidir."
                           if (r.get("ayirt_edicilik") or {}).get("duzey") == "zayif" else "")}
              for r in sorted(analiz["hastalik_riskleri"], key=lambda x: -x["risk"]) if r["duzey"] != "Düşük"]
    akut = [{"ad": t["ad"], "icd": t["icd"], "ilk_kayit_tarihi": t["ilk_kayit_tarihi"], "metin": f"{t['ad']} ({t['icd']}): akut sınıflı güncel kayıt."}
            for t in g["tanilar"] if t["seyir_sinifi"] == "akut" and t["durum"] == "Aktif hastalık"]
    akut += [{"ad": u.get("baslik", "Tahlil uyarısı"), "metin": u["mesaj"]} for u in analiz.get("tahlil_uyarilari", [])]

    bulasici = []
    ms = analiz["mevsimsel_gosterge"]
    bulasici.append({"metin": f"Mevsimsel/bulaşıcı gösterge ({ms['durum']}): {ms['aciklama']}"})
    if akut and any(a.get("icd") == "J06.9" for a in akut):
        bulasici.append({"metin": "Güncel üst solunum yolu enfeksiyonu kaydı var; bulaşıcılık ve komorbidite (astım vb.) açısından klinik değerlendirme gerekir."})
    for t in analiz.get("tarama_takvimi", []):
        if "aşı" in t["ad"].lower():
            bulasici.append({"metin": f"Planlanabilecek aşı/koruyucu uygulama: {t['ad']} ({t.get('tarih', '')})."})

    kalitsal = []
    if not analiz["aile"]["katiliyor"]:
        kalitsal.append({"metin": "Hasta aile analizine katılmıyor; ailesel katkı hesaplanmadı (G = 0)."})
    else:
        kalitsal.append({"metin": "Aile analizi açık; yalnızca onay veren yakınların verisi hesaba katıldı (kimler olduğu ve kaç yakın olduğu gösterilmez)."})
        for r in analiz["hastalik_riskleri"]:
            if r["ailesel_katki"] > 0:
                kalitsal.append({"metin": f"{r['ad']}: aile öyküsü model tahminine yaklaşık +{r['ailesel_katki']} puan katkı yapıyor (kalıtsal yatkınlık göstergesi; tanı değildir)."})
    for grp in aile["gruplar"]:
        if grp["hastada_var"]:
            kalitsal.append({"metin": f"{grp['ad']}: ailede tedavi geçmişi paylaşan {grp['ozet']['akraba_sayisi']} yakın var (ayrıntılar 'Ailevi Hastalık ve Tedavi Geçmişi Analizi' bölümünde)."})

    tedavi = []
    for b in g["tedavi_analizi"]:
        for d in b["donemler"]:
            if d["sonuc"] in ("olumlu", "olumsuz", "yok") and b["izlem_testi"]:
                t = b["izlem_testi"]
                tedavi.append({"metin": f"{b['ad']} / {d['ilac']} {d['doz'] or ''} dönemi: {t['ad']} {d['once']['deger']} → {d['son']['deger']} {t['birim']} — "
                                        f"{d['sonuc_etiketi'].lower()} (gözlem; nedensellik kanıtlanmamıştır).".replace("  ", " ")})
        if b["seyir"]["durum"] in ("olumlu", "olumsuz"):
            tedavi.append({"metin": f"{b['ad']} seyri: {b['seyir']['etiket']}."})
    if aile["gruplar"]:
        for grp in aile["gruplar"]:
            o = grp["ozet"]
            tedavi.append({"metin": f"Ailede {grp['ad']}: {o['akraba_sayisi']} yakında {o['tedavi_donemi_sayisi']} tedavi dönemi; olumlu {o['olumlu']}, olumsuz {o['olumsuz']}, "
                                    f"belirgin değişim yok {o['yok']}, yetersiz veri {o['yetersiz']}. Bu hastada aynı sonucu garanti etmez."})

    eksik = list(g["eksik_veriler"])
    if not analiz["m_ogrenildi"]:
        eksik.append("Mevsimsel/bulaşıcı bileşen eğitim verisinde değişkenlik göstermediğinden model tarafından öğrenilmedi.")
    if analiz["aile"]["g_durumu"] != "tam":
        eksik.append("Aile öyküsü eksik: tüm yakınlar onay vermedi veya aile analizi kapalı.")
    if not analiz["trend"]["yeterli_gecmis"]:
        eksik.append("Geçmiş skor kaydı yok; Sağlık İzi Skoru trendi gösterilemiyor.")

    dikkat = [{"metin": f"Ön tanı olarak kayıtlı (kesinleştirilmemiş): {t['ad']} ({t['icd']}), kaydeden: {t['kaydeden']}. Doğrulama hekim kararıdır."}
              for t in g["tanilar"] if t["kesinlik_kodu"] == "on_tani"]
    dikkat += [{"metin": u["klinikBaslik"] + ": " + u["klinikMetin"]} for u in analiz["ilac_uyarilari"]]
    dikkat += [{"metin": f"Planlanabilecek tarama/kontrol: {t['ad']} ({t.get('tarih', '')})"} for t in analiz.get("tarama_takvimi", [])[:3]]

    return {
        "kisi_id": kisi_id, "sentetik": True, "yontem": "Şablon tabanlı özet (dil modeli yok); risk tahminleri sentetik veriyle eğitilmiş XGBoost + SHAP çıktısıdır.",
        "ayrim": "Kayıtlı (sentetik) tanılar ve hekim kayıtları ile sistemin risk tahmini AYRI bölümlerdedir. Sistem kesin tanı koymaz, tedavi seçmez; klinik doğrulama değildir.",
        "ozet_metin": analiz["hekim_ozeti"],
        "bolumler": {"kronik_riskler": kronik, "akut_bulgular": akut, "bulasici_degerlendirme": bulasici, "kalitsal_riskler": kalitsal,
                     "tedavi_gecmisi_bulgulari": tedavi, "eksik_veriler": eksik, "dikkat_noktalari": dikkat},
        "kapsam_notu": analiz["kapsam_notu"],
    }
