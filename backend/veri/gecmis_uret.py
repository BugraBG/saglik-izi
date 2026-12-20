"""Sentetik SAĞLIK GEÇMİŞİ üreticisi: tanı tarihleri, ilaç kullanım dönemleri, geçmiş ölçümler, başvurular, ameliyatlar, raporlar.

Çalıştırma (backend klasöründe):  python -m veri.gecmis_uret
  * Yalnızca YENİ geçmiş tablolarını yazar (app/gecmis_modeller.py). `kisi`, `tani`, `ilac`, `tahlil` vb. mevcut tablolara
    DOKUNMAZ; yalnızca onlardan okur. Çalıştırma, kendi tablolarını silip aynı sabit tohumla yeniden yazar (tekrarlanabilir).
  * Ana (demo) veritabanında da güvenle çalışır, ancak yine de önce yedek almanız önerilir (yalnızca bu tablolar değişir).
Her satırın `kaynak` alanı "Sentetik veri" der; GERÇEK kişi, hekim veya tedavi sonucu YOKTUR.

Üretim kuralları (tümü uydurma, klinik olarak doğrulanmamış demo varsayımları):
  * Tanı tarihi: hastalığa özgü tipik başlangıç yaşı aralığından (TANI_PROFIL), bugünden önce.
  * İzlenen hastalıklarda (hipertansiyon, diyabet, hiperlipidemi, hipotiroidi) mevcut `tahlil` değerleriyle TUTARLI geçmiş:
      - Bu kişilerde 2026'daki İLK ölçüm mevcut üreticide tedavi-öncesi düzeyi, SON ölçüm tedavi-sonrası düzeyi temsil eder.
        Bu yüzden güncel ilaç, ilk ve ikinci 2026 ölçümü ARASINDA başlar (tek ölçümü olanlarda ölçümden sonra başlar → "yeterli
        veri yok" çıkar; sonuç uydurulmaz).
      - %40 olasılıkla daha önce başka bir ilaç/doz kullanılmıştır (önceki dönem); dönemin etkisi (olumlu / belirgin değişim yok /
        olumsuz) rastgele seçilir, sınıflandırma ise kuralla (app/gecmis.py) ölçümlerden sonradan hesaplanır, saklanmaz.
  * Vefat edenlerin yalnızca tanı kaydı üretilir (ölçüm/tedavi dönemi üretilmez).
"""
import os
import random
from datetime import date, timedelta

from sqlalchemy import delete, insert, select

from app.gecmis_modeller import (GECMIS_TABLOLARI, KAYNAK_SENTETIK, AileTedaviOnayi, Ameliyat, Basvuru,
                                 GoruntulemeRaporu, IlacDonemi, TahlilGecmisi, TaniKaydi, tablolari_olustur)
from app.modeller import Ilac, Kisi, Tahlil, Tani
from app.veritabani import SessionLocal, engine
from veri.demo_kisiler import BUGUN
from veri.iliski_uret import tohumla as iliski_tohumla

TOHUM = 4242
SEYIR_KAYNAGI = "Sağlık İzi sentetik tanı kataloğu (tam ICD kodu eşlemesi; klinik doğrulanmamış demo sınıflaması)"

# Hastalık profilleri, ilaç endikasyonları ve ICD eşleştirmesi MERKEZİ katalogdan gelir (app/hastalik_katalogu.py);
# yeni hastalık eklemek için yalnızca katalog güncellenir. seyir YALNIZCA kataloğun tam ICD kodu eşlemesinden gelir (ilk harfe bakılmaz).
from app import hastalik_katalogu as hk  # noqa: E402


def _profil(t):
    iz = t.izlem
    return {"seyir": t.seyir, "baslangic_yasi": t.baslangic_yasi, "birim": t.birim,
            "izlem": (iz.test, iz.esik, iz.gurultu, iz.taban, iz.ondalik) if iz else None}


TANI_PROFIL = {kod: _profil(t) for t in hk.KATALOG for kod in t.icd_kodlari}   # yalnızca tam kodlar (test/uyumluluk)


def profil_bul(icd: str):
    t = hk.bul(icd)
    return _profil(t) if t else None


def ilac_uygun(ilac_ad: str, icd: str) -> bool:
    return hk.ilac_uygun(ilac_ad, icd)


KURUMLAR = ("Sentetik Devlet Hastanesi", "Sentetik Üniversite Hastanesi", "Sentetik Şehir Hastanesi")
ASM = "Sentetik Aile Sağlığı Merkezi"


def _kayit_alanlari(zar, profil, t0, tani_icd):
    """Tanıyı kimin/hangi kurumun girdiği, kayıt türü ve kesinlik (sentetik; çeşitlilik için sabit tohumlu).
    Sistemin risk tahmini ASLA tani_kaydi'na yazılmaz."""
    birim = profil["birim"]
    aile_hek = birim == "Aile Hekimliği"
    hastane = tani_icd in ("I25.2", "C18")
    tur = "aile_hekimi_tanisi" if aile_hek else "hastane_tanisi" if hastane else "hekim_tanisi"
    kurum = ASM if aile_hek else zar.choice(KURUMLAR)
    # Ön tanı YALNIZCA kronik olmayan (akut/belirsiz) yeni kayıtlarda üretilir: kronik hastalıklar akrabanın "aile öyküsü" sayıldığı için
    # (risk modeli G skoru, soy ağacı, aile tedavi analizi) hepsi AYNI kural — aktif + onaylı tanı — ile sayılmalıdır.
    kesinlik = "on_tani" if profil["seyir"] != "kronik" and (BUGUN - t0).days < 365 and zar.random() < 0.5 else "kesin"
    return dict(kayit_turu=tur, kesinlik=kesinlik, kaydeden=f"{birim} hekimi (sentetik)", kayit_kurumu=kurum)


# Önceki dönemde kullanılmış olabilecek alternatifler: (ad, doz, bitiş nedeni)
ALTERNATIF = {
    "Ramipril": [("Amlodipin", "5 mg", "ilaç değişikliği"), ("Valsartan", "80 mg", "yetersiz yanıt")],
    "Amlodipin": [("Ramipril", "5 mg", "ilaç değişikliği"), ("Valsartan", "80 mg", "yan etki")],
    "Valsartan": [("Ramipril", "5 mg", "yan etki"), ("Amlodipin", "5 mg", "yetersiz yanıt")],
    "Metformin": [("Metformin", "500 mg", "doz artırıldı")],
    "Atorvastatin": [("Rosuvastatin", "10 mg", "ilaç değişikliği"), ("Atorvastatin", "10 mg", "doz artırıldı")],
    "Rosuvastatin": [("Atorvastatin", "20 mg", "ilaç değişikliği")],
    "Levotiroksin": [("Levotiroksin", "25 mcg", "doz artırıldı")],
}


def _yil_ekle(d: date, yil: int) -> date:
    try:
        return d.replace(year=d.year + yil)
    except ValueError:                      # 29 Şubat
        return d.replace(year=d.year + yil, day=28)


def _araya(zar, a: date, b: date) -> date:
    """a ile b arasında (b hariç) rastgele gün; b <= a ise a."""
    gun = (b - a).days
    return a if gun <= 1 else a + timedelta(days=zar.randint(0, gun - 1))


class Cikti:
    def __init__(self):
        self.tani_kaydi, self.ilac_donemi, self.basvuru = [], [], []
        self.ameliyat, self.rapor, self.tahlil = [], [], []


def _olc(v, ondalik):
    return round(v, ondalik) if ondalik else int(round(v))


def _seri(zar, test, ondalik, gurultu, taban, t_bas: date, v_bas: float, t_son: date, v_son: float, kisi_id, cikti):
    """t_bas'tan t_son'a (t_son hariç) yaklaşık yıllık aralıkla, v_bas→v_son doğrusal + gürültü. İlk nokta t_bas'ta v_bas."""
    toplam = max((t_son - t_bas).days, 1)
    n = max(int(toplam / 330), 1)
    for i in range(n):
        oran = i / n
        tarih = t_bas + timedelta(days=int(toplam * oran) + (zar.randint(0, 25) if i else 0))
        if tarih >= t_son:
            break
        v = v_bas + (v_son - v_bas) * oran + (zar.gauss(0, gurultu) if i else 0)
        cikti.tahlil.append({"kisi_id": kisi_id, "test": test, "deger": _olc(max(v, taban * 0.5), ondalik), "tarih": tarih})


def _ziyaretler_uret(zar):
    """2026'da 1-4 ölçüm günü (tahliller.py ile aynı mantık)."""
    n = zar.choice([1, 2, 2, 3, 4])
    aylar = sorted(zar.sample(range(1, BUGUN.month + 1), n))
    return [date(BUGUN.year, ay, zar.randint(1, 28 if ay < BUGUN.month else BUGUN.day)) for ay in aylar]


def _izlemli(zar, kisi, tani, profil, ilaclar_bu, goruntuler, cikti, kendi_2026):
    """İzlenen bir hastalık için ölçüm geçmişi + ilaç dönemleri üretir. Döner: tanı tarihi."""
    test, esik, gurultu, taban, ond = profil["izlem"]
    dogum = kisi.dogum_tarihi
    mevcut = ilaclar_bu[0] if ilaclar_bu else None

    # 2026 ölçümleri (mevcut tahlil tablosundan); yoksa (demo akrabalar) burada üretilir
    gor = sorted(goruntuler)
    if not gor:
        gunler = _ziyaretler_uret(zar)
        u0 = {"sbp": zar.gauss(152, 8), "hba1c": zar.gauss(8.0, 0.8), "ldl": zar.gauss(150, 18), "tsh": zar.gauss(8, 2)}[test]
        t1 = {"sbp": zar.gauss(132, 6), "hba1c": zar.gauss(7.0, 0.5), "ldl": zar.gauss(105, 12), "tsh": zar.gauss(2.4, 0.7)}[test]
        n = len(gunler)
        if not mevcut:
            t1 = u0
        for i, g in enumerate(gunler):
            v = u0 + (t1 - u0) * (i / (n - 1) if n > 1 else 0) + zar.gauss(0, gurultu * .4)
            gor.append((g, float(_olc(v, ond))))
            cikti.tahlil.append({"kisi_id": kisi.id, "test": test, "deger": _olc(v, ond), "tarih": g})
    v1_tarih, v1 = gor[0]

    donemler = []
    t0 = None
    if mevcut:
        # Güncel ilacın başlangıcı
        if len(gor) >= 2:
            s = v1_tarih + timedelta(days=max(1, int((gor[1][0] - v1_tarih).days * zar.uniform(.25, .6))))
        else:
            s = min(v1_tarih + timedelta(days=zar.randint(3, 45)), BUGUN)
        alt = ALTERNATIF.get(mevcut.ad, [])
        gerek = _yil_ekle(dogum, 25)
        onceki = None
        if alt and zar.random() < .4:
            yil_geri = zar.randint(2, 8)
            aday = v1_tarih - timedelta(days=yil_geri * 365 + zar.randint(0, 200))
            if aday >= gerek:
                t0, onceki = aday, zar.choice(alt)
        if onceki:
            ad, doz, neden = onceki
            p1_bas = t0 + timedelta(days=zar.randint(14, 60))
            tip = zar.choices(["olumlu", "yok", "olumsuz"], [.4, .4, .2])[0]
            b0 = {"olumlu": v1 + esik * zar.uniform(1.3, 3.0), "yok": v1 + esik * zar.uniform(-.4, .4),
                  "olumsuz": v1 - esik * zar.uniform(1.3, 2.5)}[tip]
            cikti.tahlil.append({"kisi_id": kisi.id, "test": test, "deger": _olc(b0, ond), "tarih": p1_bas - timedelta(days=zar.randint(1, 14))})
            _seri(zar, test, ond, gurultu * .5, taban, p1_bas + timedelta(days=200), b0 + (v1 - b0) * .25, v1_tarih, v1, kisi.id, cikti)
            donemler.append(dict(ilac_ad=ad, doz=doz, baslangic=p1_bas, bitis=s, endikasyon_icd=tani.icd_kodu, bitis_nedeni=neden))
        else:
            t0 = max(gerek, v1_tarih - timedelta(days=zar.randint(1, 6) * 365 + zar.randint(0, 200)))
            if t0 >= v1_tarih - timedelta(days=30):
                t0 = v1_tarih - timedelta(days=30)
            b0 = max(v1 - esik * zar.uniform(.5, 2.5), taban)
            _seri(zar, test, ond, gurultu * .5, taban, t0, b0, v1_tarih, v1, kisi.id, cikti)
        donemler.append(dict(ilac_ad=mevcut.ad, doz=mevcut.doz, baslangic=s, bitis=None, endikasyon_icd=tani.icd_kodu, bitis_nedeni=None))
    else:
        # İlaçsız izlenen hastalık: yalnızca seyir
        gerek = _yil_ekle(dogum, 25)
        t0 = max(gerek, v1_tarih - timedelta(days=zar.randint(1, 5) * 365 + zar.randint(0, 200)))
        if t0 >= v1_tarih - timedelta(days=30):
            t0 = v1_tarih - timedelta(days=30)
        b0 = max(v1 - esik * zar.uniform(.3, 1.8), taban)
        _seri(zar, test, ond, gurultu * .5, taban, t0, b0, v1_tarih, v1, kisi.id, cikti)

    for d in donemler:
        cikti.ilac_donemi.append(dict(kisi_id=kisi.id, kaynak=KAYNAK_SENTETIK, **d))
    return t0, [g for g, _ in gor], [d["baslangic"] for d in donemler]


def _basvurular(zar, kisi, tani, profil, t0, kontrol_gunleri, ilac_baslangiclari, cikti):
    birim = profil["birim"]
    cikti.basvuru.append(dict(kisi_id=kisi.id, tarih=t0, tur="poliklinik", birim=birim, tani_icd=tani.icd_kodu, kaynak=KAYNAK_SENTETIK))
    for g in ilac_baslangiclari:
        if g > t0:
            cikti.basvuru.append(dict(kisi_id=kisi.id, tarih=g, tur="kontrol", birim=birim, tani_icd=tani.icd_kodu, kaynak=KAYNAK_SENTETIK))
    for g in kontrol_gunleri:
        if g > t0:
            cikti.basvuru.append(dict(kisi_id=kisi.id, tarih=g, tur="kontrol", birim="Aile Hekimliği", tani_icd=tani.icd_kodu, kaynak=KAYNAK_SENTETIK))


def _olaylar(zar, kisi, tani, t0, cikti):
    """Ameliyat ve rapor örnekleri (yalnızca ilgili tanılarda)."""
    kod = tani.icd_kodu
    r = lambda tarih, tur, ozet: cikti.rapor.append(dict(kisi_id=kisi.id, tarih=tarih, tur=tur, ozet=ozet, tani_icd=kod, kaynak=KAYNAK_SENTETIK))
    if kod == "I25.2":
        cikti.basvuru.append(dict(kisi_id=kisi.id, tarih=t0, tur="acil", birim="Acil Servis", tani_icd=kod, kaynak=KAYNAK_SENTETIK))
        cikti.basvuru.append(dict(kisi_id=kisi.id, tarih=t0, tur="yatis", birim="Kardiyoloji Servisi", tani_icd=kod, kaynak=KAYNAK_SENTETIK))
        cikti.ameliyat.append(dict(kisi_id=kisi.id, tarih=t0 + timedelta(days=1), ad="Perkütan koroner girişim (sentetik kayıt)", tani_icd=kod, kaynak=KAYNAK_SENTETIK))
        r(t0 + timedelta(days=1), "Koroner anjiyografi raporu", "Sentetik özet: koroner darlık saptanmış ve girişim uygulanmış varsayılmıştır.")
    elif kod == "C18":
        cikti.ameliyat.append(dict(kisi_id=kisi.id, tarih=t0 + timedelta(days=zar.randint(30, 90)), ad="Kolon rezeksiyonu (sentetik kayıt)", tani_icd=kod, kaynak=KAYNAK_SENTETIK))
        r(t0 - timedelta(days=zar.randint(5, 20)), "Kolonoskopi ve patoloji raporu", "Sentetik özet: kolon lezyonu biyopsisi; ayrıntılı patoloji içeriği üretilmemiştir.")
    elif kod == "M81":
        r(t0, "Kemik mineral yoğunluğu (DEXA)", "Sentetik özet: kemik yoğunluğu düşüklüğü ile uyumlu; sayısal değer üretilmemiştir.")
    elif kod == "J45.9":
        r(t0, "Solunum fonksiyon testi", "Sentetik özet: hava yolu daralması ile uyumlu; sayısal değer üretilmemiştir.")
    elif kod == "I10" and zar.random() < .5:
        r(t0 + timedelta(days=zar.randint(7, 40)), "Elektrokardiyografi (EKG)", "Sentetik özet: belirgin ritim bozukluğu yok.")


# Demo akrabaların `ilac` tablosunda satırı yok (yalnızca tanı var). Karşılaştırma gösterilebilsin diye YALNIZCA ilaç dönemi tablosuna
# hastalığa uygun varsayılan ilaçlar yazılır (`ilac` tablosuna dokunulmaz). Uydurmadır.
VARSAYILAN_ILAC = {
    "I10": [("Ramipril", "5 mg"), ("Amlodipin", "5 mg"), ("Valsartan", "80 mg")], "E11": [("Metformin", "1000 mg")],
    "E78.5": [("Atorvastatin", "20 mg")], "E03.9": [("Levotiroksin", "50 mcg")], "I25.2": [("Asetilsalisilik asit", "100 mg")],
    "M81": [("Alendronat", "70 mg")], "J45.9": [("Salbutamol inhaler", None)],
}


class _SanalIlac:
    def __init__(self, i, ad, doz):
        self.id, self.ad, self.doz, self.durum = f"sanal-{i}", ad, doz, "active"


def kisi_icin_uret(zar, kisi, tanilar, ilaclar, tahlil_2026, cikti):
    """tanilar: Tani satırları; ilaclar: Ilac satırları; tahlil_2026: {test: [(tarih, değer)]}"""
    if kisi.demo and not ilaclar and not kisi.vefat:
        ilaclar = [_SanalIlac(i, *zar.choice(VARSAYILAN_ILAC[t.icd_kodu])) for i, t in enumerate(tanilar)
                   if t.icd_kodu in VARSAYILAN_ILAC and t.klinik_durum == "active"]
    kisi_ilac_kullanilan = set()
    yas_gun = lambda: (BUGUN - kisi.dogum_tarihi).days
    for tani in tanilar:
        profil = profil_bul(tani.icd_kodu)
        durum = "aktif" if tani.klinik_durum == "active" else "cozuldu"
        if profil is None:                       # katalogda yok: seyir "belirsiz", tarih rastgele (bilinmeyen kod)
            profil = {"seyir": "belirsiz", "baslangic_yasi": (20, 60), "birim": "Aile Hekimliği", "izlem": None}
        t0 = None
        kontrol, baslangiclar = [], []
        if kisi.vefat:                           # vefat edenlerde yalnızca tanı tarihi
            lo, hi = profil["baslangic_yasi"]
            yas_t = zar.randint(lo, hi)
            t0 = min(_yil_ekle(kisi.dogum_tarihi, yas_t) + timedelta(days=zar.randint(0, 300)), BUGUN - timedelta(days=400))
        elif profil["seyir"] == "akut":
            t0 = max(BUGUN - timedelta(days=zar.randint(3, 9)), kisi.dogum_tarihi)
        elif profil["izlem"]:
            ilaclar_bu = [i for i in ilaclar if ilac_uygun(i.ad, tani.icd_kodu)]
            test = profil["izlem"][0]
            t0, kontrol, baslangiclar = _izlemli(zar, kisi, tani, profil, ilaclar_bu, tahlil_2026.get(test, []), cikti, tahlil_2026)
            kisi_ilac_kullanilan.update(i.id for i in ilaclar_bu)
        else:
            lo, hi = profil["baslangic_yasi"]
            yas_t = min(zar.randint(lo, hi), max(int(yas_gun() / 365.25) - 1, 0))
            t0 = min(_yil_ekle(kisi.dogum_tarihi, yas_t) + timedelta(days=zar.randint(0, 300)), BUGUN - timedelta(days=60))
            t0 = min(max(t0, kisi.dogum_tarihi), BUGUN - timedelta(days=1))   # ilaçlar t0'a göre türetildiği için doğumdan ÖNCE kıstırılır
            for i in [i for i in ilaclar if ilac_uygun(i.ad, tani.icd_kodu)]:
                bas = min(t0 + timedelta(days=zar.randint(7, 60)), BUGUN - timedelta(days=1))
                cikti.ilac_donemi.append(dict(kisi_id=kisi.id, ilac_ad=i.ad, doz=i.doz, baslangic=bas, bitis=None,
                                              endikasyon_icd=tani.icd_kodu, bitis_nedeni=None, kaynak=KAYNAK_SENTETIK))
                baslangiclar.append(bas)
                kisi_ilac_kullanilan.add(i.id)
        t0 = min(max(t0, kisi.dogum_tarihi), BUGUN)     # tanı doğumdan önce / gelecekte olamaz (yeni doğanlar için kıstırılır)
        cikti.tani_kaydi.append(dict(
            tani_id=tani.id, kisi_id=kisi.id, ilk_kayit_tarihi=t0, durum=durum,
            seyir=profil["seyir"], seyir_kaynagi=SEYIR_KAYNAGI, kaynak=KAYNAK_SENTETIK,
            **_kayit_alanlari(zar, profil, t0, tani.icd_kodu)))
        if not kisi.vefat:
            _basvurular(zar, kisi, tani, profil, t0, kontrol, baslangiclar, cikti)
            _olaylar(zar, kisi, tani, t0, cikti)

    # Hiçbir tanıyla eşleşmeyen ilaçlar (ör. potasyum takviyesi): ilgili ilacın başlangıcından sonra
    if not kisi.vefat:
        sonra = max([d["baslangic"] for d in cikti.ilac_donemi if d["kisi_id"] == kisi.id] or [BUGUN - timedelta(days=200)])
        for i in ilaclar:
            if i.id in kisi_ilac_kullanilan or i.durum != "active":
                continue
            bas = min(sonra + timedelta(days=zar.randint(10, 90)), BUGUN - timedelta(days=1))
            cikti.ilac_donemi.append(dict(kisi_id=kisi.id, ilac_ad=i.ad, doz=i.doz, baslangic=bas, bitis=None,
                                          endikasyon_icd=None, bitis_nedeni=None, kaynak=KAYNAK_SENTETIK))


# ------------------------------------------------------------------ #
# Elle yazılan demo hasta geçmişleri (frontend/js/mock-data.js ile uyumlu: aynı 2026 ölçümleri ve ilaç başlangıçları)
# ------------------------------------------------------------------ #
D = date


def demo_elle(cikti, tani_idleri):
    """SNT-0045 (Aytaç Demir) ve SNT-0082 (Zeynep Kaya)."""
    S = KAYNAK_SENTETIK
    tk = lambda kisi, kod, t0, seyir, durum="aktif", kesinlik="kesin", tur="hekim_tanisi", kaydeden=None, kurum=None: cikti.tani_kaydi.append(dict(
        tani_id=tani_idleri[(kisi, kod)], kisi_id=kisi, ilk_kayit_tarihi=t0, kayit_turu=tur, kesinlik=kesinlik,
        durum=durum, seyir=seyir, seyir_kaynagi=SEYIR_KAYNAGI, kaynak=S,
        kaydeden=kaydeden or f"{TANI_PROFIL[kod]['birim']} hekimi (sentetik)", kayit_kurumu=kurum or KURUMLAR[0]))
    il = lambda kisi, ad, doz, bas, bit, icd, neden=None: cikti.ilac_donemi.append(dict(
        kisi_id=kisi, ilac_ad=ad, doz=doz, baslangic=bas, bitis=bit, endikasyon_icd=icd, bitis_nedeni=neden, kaynak=S))
    ba = lambda kisi, tarih, tur, birim, icd=None: cikti.basvuru.append(dict(kisi_id=kisi, tarih=tarih, tur=tur, birim=birim, tani_icd=icd, kaynak=S))
    ra = lambda kisi, tarih, tur, ozet, icd=None: cikti.rapor.append(dict(kisi_id=kisi, tarih=tarih, tur=tur, ozet=ozet, tani_icd=icd, kaynak=S))
    ol = lambda kisi, tarih, test, deger: cikti.tahlil.append(dict(kisi_id=kisi, test=test, deger=deger, tarih=tarih))

    k = "SNT-0045"
    tk(k, "I10", D(2019, 3, 12), "kronik"); tk(k, "J45.9", D(2011, 5, 20), "kronik")
    tk(k, "E78.0", D(2026, 2, 12), "kronik"); tk(k, "J06.9", D(2026, 12, 10), "akut", kesinlik="on_tani", tur="aile_hekimi_tanisi", kurum=ASM)
    il(k, "Amlodipin", "5 mg", D(2019, 4, 2), D(2026, 3, 5), "I10", "ilaç değişikliği")
    il(k, "Ramipril", "5 mg", D(2026, 3, 5), None, "I10")
    il(k, "Potasyum takviyesi", None, D(2026, 7, 10), None, None)
    il(k, "Atorvastatin", "20 mg", D(2026, 4, 8), None, "E78.0")
    il(k, "Salbutamol inhaler", None, D(2011, 6, 1), None, "J45.9")
    for tarih, v in [(D(2019, 3, 12), 155), (D(2020, 3, 20), 150), (D(2021, 4, 2), 148), (D(2022, 3, 15), 146),
                     (D(2023, 5, 9), 149), (D(2024, 4, 22), 150), (D(2025, 3, 11), 153)]:
        ol(k, tarih, "sbp", v)
    ba(k, D(2011, 5, 20), "poliklinik", "Göğüs Hastalıkları", "J45.9"); ba(k, D(2019, 3, 12), "poliklinik", "Dahiliye/Kardiyoloji", "I10")
    ba(k, D(2019, 4, 2), "kontrol", "Dahiliye/Kardiyoloji", "I10"); ba(k, D(2026, 2, 12), "poliklinik", "Dahiliye", "E78.0")
    ba(k, D(2026, 3, 5), "kontrol", "Dahiliye/Kardiyoloji", "I10"); ba(k, D(2026, 4, 8), "kontrol", "Dahiliye", "E78.0")
    ba(k, D(2026, 12, 10), "poliklinik", "Aile Hekimliği", "J06.9")
    ra(k, D(2011, 5, 25), "Solunum fonksiyon testi", "Sentetik özet: hava yolu daralması ile uyumlu; sayısal değer üretilmemiştir.", "J45.9")
    ra(k, D(2019, 3, 30), "Elektrokardiyografi (EKG)", "Sentetik özet: belirgin ritim bozukluğu yok.", "I10")

    z = "SNT-0082"
    tk(z, "J30.1", D(2018, 4, 10), "kronik"); tk(z, "E55.9", D(2026, 5, 6), "belirsiz")
    il(z, "Setirizin", "10 mg", D(2024, 4, 10), D(2024, 6, 15), "J30.1", "mevsimsel kullanım sona erdi")
    il(z, "Setirizin", "10 mg", D(2025, 4, 8), D(2025, 6, 20), "J30.1", "mevsimsel kullanım sona erdi")
    il(z, "Setirizin", "10 mg", D(2026, 4, 12), None, "J30.1")
    il(z, "Kolekalsiferol (D3 vitamini)", "1000 IU", D(2026, 6, 5), None, "E55.9")
    ba(z, D(2018, 4, 10), "poliklinik", "Kulak Burun Boğaz/Alerji", "J30.1"); ba(z, D(2026, 5, 6), "poliklinik", "Aile Hekimliği", "E55.9")
    ba(z, D(2026, 6, 5), "kontrol", "Aile Hekimliği", "E55.9")


def tum_veri_yaz(db) -> dict:
    """Geçmiş tablolarını yeniden üretir. Döner: yazılan satır sayıları."""
    tablolari_olustur(engine)
    for tablo in GECMIS_TABLOLARI:
        if tablo.name != "aile_tedavi_onayi":      # onaylar kullanıcı tercihidir: üretici onları silmez
            db.execute(delete(tablo))
    db.commit()

    kisiler = {k.id: k for k in db.scalars(select(Kisi))}
    tanilar, ilaclar = {}, {}
    for t in db.scalars(select(Tani).order_by(Tani.id)):
        tanilar.setdefault(t.kisi_id, []).append(t)
    for i in db.scalars(select(Ilac).order_by(Ilac.id)):
        ilaclar.setdefault(i.kisi_id, []).append(i)
    tahlil = {}
    for kid, test, deger, tarih in db.execute(select(Tahlil.kisi_id, Tahlil.test, Tahlil.deger, Tahlil.tarih)
                                              .where(Tahlil.test.in_(["sbp", "hba1c", "ldl", "tsh"]))):
        tahlil.setdefault(kid, {}).setdefault(test, []).append((tarih, deger))

    cikti = Cikti()
    tani_idleri = {(t.kisi_id, t.icd_kodu): t.id for kt in tanilar.values() for t in kt}
    demo_elle(cikti, tani_idleri)
    elle = {"SNT-0045", "SNT-0082"}
    for kid, kisi in kisiler.items():
        if kid in elle or kid not in tanilar:
            continue
        zar = random.Random(f"{TOHUM}-{kid}")
        kisi_icin_uret(zar, kisi, tanilar[kid], ilaclar.get(kid, []), tahlil.get(kid, {}), cikti)

    for model, satirlar in [(TaniKaydi, cikti.tani_kaydi), (IlacDonemi, cikti.ilac_donemi), (Basvuru, cikti.basvuru),
                            (Ameliyat, cikti.ameliyat), (GoruntulemeRaporu, cikti.rapor), (TahlilGecmisi, cikti.tahlil)]:
        for i in range(0, len(satirlar), 5000):
            db.execute(insert(model), satirlar[i:i + 5000])
    db.commit()

    # Aile tedavi paylaşımı onayı: yalnızca kayıt YOKSA, aile analizine katılanların bir kısmı için sentetik başlangıç değeri
    mevcut = set(db.scalars(select(AileTedaviOnayi.kisi_id)))
    zar = random.Random(TOHUM + 7)
    yeni = [dict(kisi_id=k.id, onay=bool(k.aile_katilimi and zar.random() < .75), zaman=None)
            for k in kisiler.values() if k.id not in mevcut]
    for i in range(0, len(yeni), 5000):
        db.execute(insert(AileTedaviOnayi), yeni[i:i + 5000])
    db.commit()
    iliski_yeni = iliski_tohumla(db)        # sentetik hekim–hasta ilişkileri (yalnızca eksikler; P5-01)
    return {"tani_kaydi": len(cikti.tani_kaydi), "ilac_donemi": len(cikti.ilac_donemi), "basvuru": len(cikti.basvuru),
            "ameliyat": len(cikti.ameliyat), "rapor": len(cikti.rapor), "tahlil_gecmisi": len(cikti.tahlil),
            "aile_tedavi_onayi_yeni": len(yeni), "tedavi_iliskisi_yeni": iliski_yeni}


def eksikse_uret(db) -> bool:
    """Geçmiş verisi hiç yoksa üretir (testler ve sunucu için). Döner: üretildi mi."""
    tablolari_olustur(engine)
    if db.scalar(select(TaniKaydi.tani_id).limit(1)) is not None:
        iliski_tohumla(db)          # geçmiş verisi var ama ilişki tablosu yeni/eksik olabilir: yalnızca eksik ilişkiler eklenir
        return False
    tum_veri_yaz(db)
    return True


if __name__ == "__main__":
    ad = engine.url.database or ""
    if os.environ.get("SAGLIK_IZI_GECMIS_ONAYI") != "evet" and not ad.endswith("_dev"):
        raise SystemExit(f"'{ad}' geliştirme veritabanı değil. Yalnızca YENİ geçmiş tablolarını yazar (mevcut tablolara dokunmaz); "
                         "ana veritabanında çalıştırmak için SAGLIK_IZI_GECMIS_ONAYI=evet ayarlayın (önce yedek önerilir).")
    with SessionLocal() as db:
        print(tum_veri_yaz(db))
