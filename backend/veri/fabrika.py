"""Veri fabrikası: tabloları sıfırdan kurar, demo kişileri ve ~10.000 kişilik sentetik kohortu yazar.

Çalıştırma (backend klasöründe):  python -m veri.fabrika
Sabit tohum (seed) kullanılır: her çalıştırmada AYNI sahte insanlar çıkar.

İki aşama:
  1) İnsanlar ve aileler üretilir (yaş, cinsiyet, isim, soy ağacı, kilo, sigara).
  2) Hastalıklar dağıtılır. Hastalık ihtimali; yaşa, cinsiyete, anne-babada aynı hastalığın
     olmasına, obeziteye ve sigaraya bağlıdır. Bu çarpanlar oranları kaydırdığı için yinelemeli
     oransal kalibrasyon yapılır: dağıt → her yaş/cinsiyet grubunda ölç → taban olasılığı
     hedef/ölçülen oranıyla çarp → tekrar dağıt. Hedefler: veri/hedefler.py
     (kaynaklar: docs/veri-kaynaklari.md).
  3) Yaşayan 15+ yaş herkes için hastalık ve ilaçlarla tutarlı tahliller üretilir (veri/tahliller.py).
Gerçek kişi verisi KULLANILMAZ.
"""
import math
import os
import random
from datetime import date, timedelta

from sqlalchemy import func, insert, select

from app import gecmis_modeller  # noqa: F401  (geçmiş tabloları drop_all/create_all kapsamına girsin)
from app.modeller import Alerji, GizliHastalik, Ilac, Kisi, Tahlil, Tani
from app.veritabani import Base, SessionLocal, engine
from veri.demo_kisiler import BUGUN, demo_kayitlari
from veri.hedefler import BANTLAR, COCUK_ASTIM, HEDEFLER, TESHIS_ORANI, bant, hedefleri_coz
from veri.isimler import ad_sec, soyad_sec
from veri.tahliller import demo_tahlilleri, tahlil_uret

TOHUM = 2026
HEDEF_KISI = 10_000
ILK_NO = 10_000          # kohort kimlikleri SNT-10000'den başlar (demo kişiler 0001–0999 arası)
TUR_SAYISI = 12          # kalibrasyon yineleme sayısı

# İnsanlar ve hastalıklar AYRI zar kullanır: hastalıkları yeniden dağıtmak insanları değiştirmesin
rnd = random.Random(TOHUM)

# (anahtar → ICD-10 kodu, ad). Sıra önemli: diyabet/tansiyon/kolesterol, kalp krizinden önce gelir.
HASTALIKLAR = {
    "hipertansiyon": ("I10", "Hipertansiyon"),
    "diyabet": ("E11", "Tip 2 diyabet"),
    "hiperlipidemi": ("E78.5", "Hiperlipidemi"),
    "astim": ("J45.9", "Astım"),
    "hipotiroidi": ("E03.9", "Hipotiroidi"),
    "kolon": ("C18", "Kolon kanseri"),
    "mi": ("I25.2", "Miyokard enfarktüsü"),
    "osteoporoz": ("M81", "Osteoporoz"),
}

# Aile etkisi: anne veya babada aynı hastalık varsa ihtimal çarpanı
AILE_CARPANI = {"hipertansiyon": 1.6, "diyabet": 2.0, "hiperlipidemi": 1.5, "astim": 2.0,
                "hipotiroidi": 2.0, "kolon": 2.2, "mi": 1.8, "osteoporoz": 1.8}

# Hastalığa göre ilaç: (ad, doz) seçeneklerinden biri
ILACLAR = {
    "hipertansiyon": [("Ramipril", "5 mg"), ("Amlodipin", "5 mg"), ("Valsartan", "80 mg")],
    "diyabet": [("Metformin", "1000 mg")],
    "hiperlipidemi": [("Atorvastatin", "20 mg"), ("Rosuvastatin", "10 mg")],
    "astim": [("Salbutamol inhaler", None)],
    "hipotiroidi": [("Levotiroksin", "50 mcg")],
    "mi": [("Asetilsalisilik asit", "100 mg")],
    "osteoporoz": [("Alendronat", "70 mg")],
}
ILAC_KULLANIM = .8  # tanılı kişilerin ilaç kullanma olasılığı

# Hayatta kalma: Gompertz ölüm yasası  S(x) = exp(-a/b · (e^(b·x) − 1)).
# a, b değerleri TÜİK Hayat Tabloları 2022-2024'teki kalan ömürleri BİREBİR verecek şekilde
# bulundu: 30 yaşında E 47,5 / K 52,3 yıl; 65 yaşında E 16,3 / K 19,6 yıl.
# Yalnızca 30 yaş üstüne uygulanır (formül bebek/genç ölümlerini kapsamaz).
GOMPERTZ = {"male": (2.525e-05, 0.0998), "female": (8.188e-06, 0.1085)}
olum_zari = random.Random(TOHUM + 3)


def hayatta_kalma(cinsiyet: str, yas: int) -> float:
    """30 yaşına ulaşmış birinin bu yaşa kadar hayatta kalma olasılığı."""
    a, b = GOMPERTZ[cinsiyet]
    S = lambda x: math.exp(-a / b * (math.exp(b * x) - 1))
    return S(yas) / S(30) if yas > 30 else 1.0


# TÜİK 2025: her gün tütün kullanımı (15+) E %42,9 / K %17,5 ; obezite (15+) E %18,7 / K %24,8
SIGARA = {"male": .429, "female": .175}
OBEZITE = {"male": .187, "female": .248}


def yas_hesapla(dogum: date) -> int:
    return BUGUN.year - dogum.year - ((BUGUN.month, BUGUN.day) < (dogum.month, dogum.day))


def dogum_tarihi(yas: int) -> date:
    return BUGUN - timedelta(days=yas * 365 + rnd.randint(0, 364))


# ------------------------------------------------------------------ #
# 1) İnsanlar ve aileler
# ------------------------------------------------------------------ #
class Uretici:
    def __init__(self):
        self.no = ILK_NO
        self.kisiler = []      # veritabanı satırları
        self.ozellik = []      # hastalık dağıtımı için: (id, cinsiyet, yaş, obez, sigara, anne, baba)

    def kisi(self, aile_no, cinsiyet, yas, soyad, anne=None, baba=None) -> str:
        kid = f"SNT-{self.no}"
        self.no += 1
        dogum = dogum_tarihi(max(yas, 0))
        ad = ad_sec(rnd, cinsiyet, dogum.year)   # isim doğum dönemine göre
        yas = yas_hesapla(dogum)

        yetiskin = yas >= 15
        obez = yetiskin and rnd.random() < OBEZITE[cinsiyet]
        bki = round(rnd.uniform(30, 40) if obez else rnd.uniform(18.5, 29.9), 1) if yetiskin \
            else round(rnd.uniform(14, 24), 1)
        sigara = yetiskin and rnd.random() < SIGARA[cinsiyet]
        vefat = olum_zari.random() > hayatta_kalma(cinsiyet, yas)

        self.kisiler.append({
            "id": kid, "tc": str(self.no - 1).zfill(11), "ad": ad, "soyad": soyad, "cinsiyet": cinsiyet,
            "dogum_tarihi": dogum, "anne_id": anne, "baba_id": baba, "aile_no": aile_no,
            "aile_katilimi": rnd.random() < .7, "bki": bki, "sigara": sigara, "demo": False, "vefat": vefat,
        })
        self.ozellik.append((kid, cinsiyet, yas, obez, sigara, anne, baba, vefat))
        return kid

    def aile(self, aile_no):
        """3 kuşaklık bir aile: 4 büyükanne/büyükbaba, anne-baba, onların kardeşleri,
        kuzenler ve 1-4 çocuk. Kuşaklar eskiden yeniye üretilir ki aile etkisi işlesin."""
        baba_soyad, anne_soyad = soyad_sec(rnd), soyad_sec(rnd)
        anne_yas = rnd.randint(25, 53)
        baba_yas = anne_yas + rnd.randint(0, 6)

        bd = self.kisi(aile_no, "male", baba_yas + rnd.randint(22, 34), baba_soyad)           # babanın babası
        bn = self.kisi(aile_no, "female", baba_yas + rnd.randint(20, 30), baba_soyad)         # babanın annesi
        ad_ = self.kisi(aile_no, "male", anne_yas + rnd.randint(22, 34), anne_soyad)          # annenin babası
        an = self.kisi(aile_no, "female", anne_yas + rnd.randint(20, 30), anne_soyad)         # annenin annesi

        baba = self.kisi(aile_no, "male", baba_yas, baba_soyad, anne=bn, baba=bd)
        anne = self.kisi(aile_no, "female", anne_yas, baba_soyad, anne=an, baba=ad_)

        # Amca/hala ve dayı/teyzeler + onların çocukları (kuzenlerin diğer ebeveyni kayıtlı değil)
        for ust_anne, ust_baba, soyad, yas in ((bn, bd, baba_soyad, baba_yas), (an, ad_, anne_soyad, anne_yas)):
            for _ in range(rnd.choice([0, 1, 1, 2, 2, 3])):
                c = rnd.choice(["male", "female"])
                # Evli hala/teyze eşinin soyadını taşır; çocukları da aynı soyadı alır.
                # (Eşin kendisi kayıtlı değil: bu ailenin kan bağı dışında kalır.)
                aile_soyadi = soyad if c == "male" else soyad_sec(rnd)
                k = self.kisi(aile_no, c, max(yas + rnd.randint(-8, 8), 18), aile_soyadi,
                              anne=ust_anne, baba=ust_baba)
                ebeveyn_yas = yas_hesapla(self.kisiler[-1]["dogum_tarihi"])  # az önce eklenen amca/teyze
                for _ in range(rnd.choice([0, 1, 1, 2])):
                    cy = max(ebeveyn_yas - rnd.randint(20, 36), 0)
                    cc = rnd.choice(["male", "female"])
                    if c == "male":
                        self.kisi(aile_no, cc, cy, aile_soyadi, baba=k)
                    else:
                        self.kisi(aile_no, cc, cy, aile_soyadi, anne=k)

        for _ in range(rnd.choice([1, 1, 2, 2, 2, 3])):
            cy = max(anne_yas - rnd.randint(20, 36), 0)
            self.kisi(aile_no, rnd.choice(["male", "female"]), cy, baba_soyad, anne=anne, baba=baba)


# ------------------------------------------------------------------ #
# 2) Hastalıklar
# ------------------------------------------------------------------ #
def hastalik_dagit(ozellik, taban) -> dict[str, set[str]]:
    """Herkese hastalık dağıtır. taban[(hastalık, cinsiyet, yaş grubu)] = çarpanlardan önceki ihtimal.
    Her çağrıda aynı zarla başlar: aynı taban → aynı sonuç."""
    zar = random.Random(TOHUM + 1)
    hastaliklari: dict[str, set[str]] = {}
    for kid, cinsiyet, yas, obez, sigara, anne, baba, _vefat in ozellik:   # ebeveynler çocuklardan önce gelir
        b = bant(yas)
        ebeveyn_h = hastaliklari.get(anne, set()) | hastaliklari.get(baba, set())
        var = set()
        for anahtar in HASTALIKLAR:
            if b is None:  # 15 yaş altı
                p = COCUK_ASTIM if anahtar == "astim" else 0
            else:
                p = taban[(anahtar, cinsiyet, b)]
            if anahtar in ebeveyn_h:
                p *= AILE_CARPANI[anahtar]
            if obez and anahtar in ("diyabet", "hipertansiyon"):
                p *= 2.0
            if obez and anahtar == "hiperlipidemi":
                p *= 1.3
            if anahtar == "mi":
                p *= (2.0 if sigara else 1) * (1.5 ** len(var & {"diyabet", "hipertansiyon", "hiperlipidemi"}))
            if zar.random() < min(p, .95):
                var.add(anahtar)
        hastaliklari[kid] = var
    return hastaliklari


def olc(ozellik, hastaliklari) -> dict:
    """(hastalık, cinsiyet, yaş grubu) → gerçekleşen oran (yalnızca YAŞAYANLAR; hedefler yaşayan nüfusu ölçer)."""
    sayi, hasta = {}, {}
    for kid, cinsiyet, yas, *_, vefat in ozellik:
        b = bant(yas)
        if b is None or vefat:
            continue
        for anahtar in HASTALIKLAR:
            k = (anahtar, cinsiyet, b)
            sayi[k] = sayi.get(k, 0) + 1
            hasta[k] = hasta.get(k, 0) + (anahtar in hastaliklari[kid])
    return {k: hasta[k] / sayi[k] for k in sayi}


def kalibre_et(ozellik, hedef) -> tuple[dict, dict]:
    """Yinelemeli oransal kalibrasyon: her turda taban = taban × (hedef / gerçekleşen)."""
    taban = {(a, c, b): hedef[a][(c, b)] for a in HASTALIKLAR for c in ("male", "female")
             for b in range(len(BANTLAR))}
    for tur in range(TUR_SAYISI):
        hastaliklari = hastalik_dagit(ozellik, taban)
        olculen = olc(ozellik, hastaliklari)
        for k, p in taban.items():
            h, o = hedef[k[0]][(k[1], k[2])], olculen.get(k, 0)
            if h == 0:
                taban[k] = 0
            elif o > 0:
                taban[k] = min(p * h / o, .95)
            else:
                taban[k] = min(p * 2, .95)   # hiç vaka çıkmadıysa ihtimali ikiye katla
    return taban, hastalik_dagit(ozellik, taban)


def teshis_ayir(ozellik, hastaliklari) -> dict[str, set[str]]:
    """Gerçekte hipertansiyonu/diyabeti olanların bir kısmı teşhis edilmemiştir (STEPS oranları:
    hedefler.TESHIS_ORANI). Dönüş: kişi → teşhis EDİLMEMİŞ hastalıklar."""
    zar = random.Random(TOHUM + 4)
    gizli: dict[str, set[str]] = {}
    for kid, cinsiyet, *_ in ozellik:
        for anahtar, oran in TESHIS_ORANI.items():
            if anahtar in hastaliklari[kid] and zar.random() >= oran[cinsiyet]:
                gizli.setdefault(kid, set()).add(anahtar)
    return gizli


def kayitlari_yaz(ozellik, hastaliklari, gizli):
    """Tanı, ilaç ve alerji satırları (kendi zarıyla) + kişi → ilaç adları (tahliller için).
    Teşhis edilmemiş hastalığın tanı kaydı ve ilacı yazılmaz."""
    zar = random.Random(TOHUM + 2)
    tanilar, ilaclar, alerjiler = [], [], []
    ilac_adlari: dict[str, set[str]] = {}
    for kid, *_ in ozellik:
        for anahtar in HASTALIKLAR:            # sabit sıra → tekrar üretilebilir
            if anahtar not in hastaliklari[kid] or anahtar in gizli.get(kid, ()):
                continue
            kod, ad = HASTALIKLAR[anahtar]
            tanilar.append({"kisi_id": kid, "icd_kodu": kod, "ad": ad})
            if anahtar in ILACLAR and zar.random() < ILAC_KULLANIM:
                iad, doz = zar.choice(ILACLAR[anahtar])
                ilaclar.append({"kisi_id": kid, "ad": iad, "doz": doz})
                ilac_adlari.setdefault(kid, set()).add(iad)
        if zar.random() < .06:
            alerjiler.append({"kisi_id": kid, "ad": "Penisilin grubu antibiyotikler"})
        if zar.random() < .10:
            alerjiler.append({"kisi_id": kid, "ad": "Polen"})
    return tanilar, ilaclar, alerjiler, ilac_adlari


# ------------------------------------------------------------------ #
# Rapor
# ------------------------------------------------------------------ #
def kalibrasyon_raporu(ozellik, hastaliklari, hedef, kisiler):
    olculen = olc(ozellik, hastaliklari)
    basliklar = [f"{a}-{b}" if b < 200 else f"{a}+" for a, b in BANTLAR]
    print("\nKalibrasyon: bizim / hedef (%)  — E = erkek, K = kadın")
    print(f"{'':16}" + "".join(f"{x:>15}" for x in basliklar))
    for anahtar in HASTALIKLAR:
        for c, ck in (("male", "E"), ("female", "K")):
            satir = f"{anahtar[:13]:<13} {ck} "
            for b in range(len(BANTLAR)):
                satir += f"{olculen[(anahtar, c, b)] * 100:7.2f}/{hedef[anahtar][(c, b)] * 100:<6.2f} "
            print(satir)
    print("Kaynaklar:", "; ".join(f"{a}: {h['kaynak']}" for a, h in HEDEFLER.items()))

    yasayan = [k for k in kisiler if not k["vefat"]]
    yaslar = sorted(yas_hesapla(k["dogum_tarihi"]) for k in yasayan)
    yetiskin = [k for k in yasayan if yas_hesapla(k["dogum_tarihi"]) >= 15]
    n = len(yaslar)
    print(f"\nYaşayan nüfus ({n} kişi, {len(kisiler) - n} vefat soy ağacında): "
          f"0-14 %{sum(y < 15 for y in yaslar) / n * 100:.1f} (TÜİK 20,4) · "
          f"15-64 %{sum(15 <= y < 65 for y in yaslar) / n * 100:.1f} (TÜİK 68,5) · "
          f"65+ %{sum(y >= 65 for y in yaslar) / n * 100:.1f} (TÜİK 11,1) · "
          f"ortanca yaş {yaslar[n // 2]} (TÜİK 34,9)")
    print(f"Yetişkin (15+): "
          f"sigara 15+ %{sum(bool(k['sigara']) for k in yetiskin) / len(yetiskin) * 100:.1f} (TÜİK %30,1) · "
          f"obezite 15+ %{sum((k['bki'] or 0) >= 30 for k in yetiskin) / len(yetiskin) * 100:.1f} (TÜİK %21,8)")


def _sifirlama_korumasi():
    """drop_all TÜM tabloları siler. Yanlışlıkla ana/demo veritabanında çalışmasın diye yalnızca adı
    '_dev' ile biten geliştirme veritabanında çalışır (ör. saglik_izi_dev). Ana veritabanını bilerek
    sıfırlamak için ortam değişkeni: SAGLIK_IZI_SIFIRLA_ONAYI=evet"""
    ad = engine.url.database or ""
    if ad.endswith("_dev") or os.environ.get("SAGLIK_IZI_SIFIRLA_ONAYI") == "evet":
        return
    raise SystemExit(
        f"DURDURULDU: '{ad}' veritabanı bir geliştirme veritabanı değil (adı _dev ile bitmiyor). "
        "fabrika.py tüm tabloları siler; yalnızca saglik_izi_dev gibi ayrı bir veritabanında çalıştırın "
        "(backend/.env içindeki DATABASE_URL'i değiştirin).")


def calistir():
    _sifirlama_korumasi()   # veri üretmeye başlamadan önce: yanlış veritabanında hiç çalışmasın
    u = Uretici()
    aile_no = 100  # demo aileler 1 ve 2
    while sum(not k["vefat"] for k in u.kisiler) < HEDEF_KISI:   # hedef: 10.000 YAŞAYAN kişi
        u.aile(aile_no)
        aile_no += 1

    hedef = hedefleri_coz([(c, y) for _, c, y, *_, vefat in u.ozellik if not vefat])
    print(f"Kalibrasyon: {TUR_SAYISI} yineleme...")
    _, hastaliklari = kalibre_et(u.ozellik, hedef)       # GERÇEK hastalıklar (ölçüm veya ilaç)
    gizli = teshis_ayir(u.ozellik, hastaliklari)          # bunların teşhis edilmemiş olanları
    tanilar, ilaclar, alerjiler, ilac_adlari = kayitlari_yaz(u.ozellik, hastaliklari, gizli)
    # Tahliller gerçek hastalığa göre üretilir: teşhis edilmemiş kişinin ilacı yoktur → değerleri yüksek kalır
    tahliller = tahlil_uret(u.ozellik, hastaliklari, ilac_adlari)
    gizli_satirlar = [{"kisi_id": kid, "hastalik": h} for kid, hs in gizli.items() for h in sorted(hs)]

    print("Tablolar sıfırdan kuruluyor...")
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    d_kisi, d_tani, d_ilac, d_alerji = demo_kayitlari()
    with SessionLocal() as db, db.begin():
        db.execute(insert(Kisi), d_kisi + u.kisiler)
        db.execute(insert(Tani), d_tani + tanilar)
        db.execute(insert(Ilac), d_ilac + ilaclar)
        db.execute(insert(Alerji), d_alerji + alerjiler)
        db.execute(insert(Tahlil), demo_tahlilleri() + tahliller)
        db.execute(insert(GizliHastalik), gizli_satirlar)

    with SessionLocal() as db:
        from veri.gecmis_uret import tum_veri_yaz      # sağlık geçmişi (tanı tarihleri, ilaç dönemleri, geçmiş ölçümler...)
        print("Sağlık geçmişi üretildi:", tum_veri_yaz(db))

    with SessionLocal() as db:
        say = lambda m: db.scalar(select(func.count()).select_from(m))
        print(f"Yazıldı: {say(Kisi)} kişi ({len(d_kisi)} demo + {len(u.kisiler)} kohort, "
              f"{aile_no - 100} aile), {say(Tani)} tanı, {say(Ilac)} ilaç, {say(Alerji)} alerji, "
              f"{say(Tahlil)} tahlil sonucu, {say(GizliHastalik)} teşhis edilmemiş hastalık")
    kalibrasyon_raporu(u.ozellik, hastaliklari, hedef, u.kisiler)
    teshis_raporu(u.ozellik, hastaliklari, gizli)


def teshis_raporu(ozellik, hastaliklari, gizli):
    print("\nTeşhis oranı (yaşayan 15+; gerçekte hastalığı olanlardan tanı almış olanlar):")
    for anahtar, oran in TESHIS_ORANI.items():
        for c, ck in (("male", "E"), ("female", "K")):
            hasta = [kid for kid, cc, yas, *_, vefat in ozellik
                     if cc == c and yas >= 15 and not vefat and anahtar in hastaliklari[kid]]
            tanili = sum(anahtar not in gizli.get(kid, ()) for kid in hasta)
            print(f"  {anahtar:<14} {ck}: %{tanili / len(hasta) * 100:4.1f}  (STEPS %{oran[c] * 100:.1f})")


if __name__ == "__main__":
    calistir()
