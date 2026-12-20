"""Kural tabanlı karar destek: ilaç etkileşimi / alerji denetimi, tahlil değerlendirmesi, kişisel tarama takvimi
ve hekim paneli için şablon tabanlı Türkçe özet.

Bu modül veritabanına DOKUNMAZ (saf fonksiyonlar → birim testi kolay); ml/tahmin.py veriyi toplayıp buraya verir.
Kural kümesi frontend/js/mock-data.js'deki (ILAC_GRUPLARI, ETKILESIM_KURALLARI, ilacUyarilari) ile aynı mantıktadır
ve backend'de merkezileştirilmiştir (mevcut kural tabanlı sistem korunmuştur).

KAPSAM SINIRI: Küçük bir DEMO kural setidir. Uyarı çıkmaması ilacın güvenli olduğu anlamına GELMEZ. Kurallar, eşikler ve
tarama aralıkları klinik olarak doğrulanmamış prototip varsayımlarıdır; tanı ya da tedavi önerisi değildir.
"""
import re
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))   # app.testler için

from app.testler import TESTLER as TAHLIL_TANIMLARI
from ml import yapilandirma as cfg

# ------------------------------------------------------------------ #
# İlaç grupları ve etkileşim kuralları
# ------------------------------------------------------------------ #
ILAC_GRUPLARI = [
    (r"pril\b", "ACE_INHIBITORU"), (r"potasyum|potassium", "POTASYUM"), (r"statin", "STATIN"),
    (r"salbutamol", "BETA2_AGONIST"), (r"ibuprofen|naproksen|naproxen", "NSAII"),
    (r"parasetamol|paracetamol", "PARASETAMOL"), (r"amoksisilin|amoxicillin|penisilin", "PENISILIN"),
    (r"spironolakton|spironolactone", "K_TUTUCU"), (r"propranolol", "SECICI_OLMAYAN_BETA_BLOKER"),
]

# "İlaçlarım" sekmesinde denenebilen katalog (mock-data.js ILAC_KATALOGU ile aynı)
ILAC_KATALOGU = [
    {"id": "ibuprofen", "ad": "İbuprofen", "doz": "400 mg", "grup": "NSAII", "tur": "Ağrı kesici (NSAİİ)"},
    {"id": "naproksen", "ad": "Naproksen", "doz": "550 mg", "grup": "NSAII", "tur": "Ağrı kesici (NSAİİ)"},
    {"id": "parasetamol", "ad": "Parasetamol", "doz": "500 mg", "grup": "PARASETAMOL", "tur": "Ağrı kesici"},
    {"id": "amoksisilin", "ad": "Amoksisilin", "doz": "1 g", "grup": "PENISILIN", "tur": "Penisilin grubu antibiyotik"},
    {"id": "spironolakton", "ad": "Spironolakton", "doz": "25 mg", "grup": "K_TUTUCU", "tur": "Potasyum tutucu idrar söktürücü"},
    {"id": "propranolol", "ad": "Propranolol", "doz": "40 mg", "grup": "SECICI_OLMAYAN_BETA_BLOKER", "tur": "Beta bloker"},
]

ETKILESIM_KURALLARI = [
    {"gruplar": ["ACE_INHIBITORU", "POTASYUM"], "duzey": "Orta",
     "risk": "Hiperkalemi (kanda potasyum yüksekliği) riski",
     "aciklama": "ACE inhibitörleri potasyum atılımını azaltabilir; potasyum takviyesiyle birlikte kullanım kan potasyumunu yükseltebilir.",
     "oneri": "Hekim değerlendirmesi ve serum potasyum / böbrek fonksiyonu takibi önerilir."},
]

# Alerji adı → çakışabileceği ilaç grubu
ALERJI_KURALLARI = [
    {"alerji": r"penisilin|penicillin|amoksisilin|amoxicillin", "grup": "PENISILIN", "ad": "Penisilin grubu"},
]


def ilac_grubu(ad: str) -> str:
    for desen, grup in ILAC_GRUPLARI:
        if re.search(desen, ad, re.IGNORECASE):
            return grup
    return "DIGER"


def ilac_listesi(ilaclar, ek_ilac_idleri=()) -> list[dict]:
    """ilaclar: [(ad, doz)] → [{ad, doz, grup}] + katalogdan seçilen simüle ilaçlar (simule=True)."""
    liste = [{"ad": ad, "doz": doz, "grup": ilac_grubu(ad)} for ad, doz in ilaclar]
    katalog = {k["id"]: k for k in ILAC_KATALOGU}
    for i in ek_ilac_idleri:
        if i in katalog:
            liste.append({"ad": katalog[i]["ad"], "doz": katalog[i]["doz"], "grup": katalog[i]["grup"], "simule": True})
    return liste


def _on_ek(kod: str, *oneker) -> bool:
    return any(kod.startswith(o) for o in oneker)


def ilac_uyarilari(ilaclar: list[dict], icd_kodlari, alerjiler, tahlil_durumlari=None) -> list[dict]:
    """ilaclar: ilac_listesi() çıktısı. Dönüş: [{id, duzey, baslik, metin, klinikBaslik, klinikMetin}] (Yüksek → Orta → Düşük).
    tahlil_durumlari (isteğe bağlı): {test: tahlil_degerlendir() satırı}; potasyum referans üstündeyse klinik metne eklenir."""
    tahlil_durumlari = tahlil_durumlari or {}
    grupta = lambda g: [i for i in ilaclar if i["grup"] == g]
    var = lambda g: bool(grupta(g))
    adlar = lambda g: ", ".join(i["ad"] for i in grupta(g))
    tani = lambda *kodlar: any(_on_ek(k, *kodlar) for k in icd_kodlari)
    u = []

    def ekle(id_, duzey, baslik, metin, klinik_baslik, klinik_metin, **ek):
        u.append({"id": id_, "duzey": duzey, "baslik": baslik, "metin": metin,
                  "klinikBaslik": klinik_baslik, "klinikMetin": klinik_metin, **ek})

    for kural in ETKILESIM_KURALLARI:
        eslesen = [next((i for i in ilaclar if i["grup"] == g), None) for g in kural["gruplar"]]
        if any(e is None for e in eslesen):
            continue
        adlari = " + ".join(e["ad"] for e in eslesen)
        klinik = f"{kural['risk']}. {kural['aciklama']} {kural['oneri']}"
        k = tahlil_durumlari.get("k")
        if k and k["durum"] == "yuksek":      # tahlil: yalnızca kural tabanlı uyarı metnini zenginleştirir
            klinik += f" Kayıtlı son serum potasyum {k['son']} {k['birim']} ({k['tarih']}) referans aralığının üzerindedir."
        ekle("ace-k", kural["duzey"], f"Birlikte dikkat: {adlari}",
             "Bu ikisi birlikte kanınızdaki potasyumu yükseltebilir. Doktorunuz kan testiyle takip etmeli; ilacı kendiniz bırakmayın.",
             f"Etkileşim: {adlari}", klinik,
             etkilesim={"ilaclar": [e["ad"] for e in eslesen], "risk": kural["risk"], "aciklama": kural["aciklama"],
                        "oneri": kural["oneri"]})

    for kural in ALERJI_KURALLARI:
        if not any(re.search(kural["alerji"], a, re.IGNORECASE) for a in alerjiler):
            continue
        if var(kural["grup"]):
            ekle("alerji-cakisma", "Yüksek", f"Alerjiniz var: {adlar(kural['grup'])}",
                 "Kayıtlarınızda penisilin alerjisi var. Bu ilacı almadan önce doktorunuza veya eczacınıza sorun. "
                 "Nefes darlığı ya da yüzde şişme olursa 112’yi arayın.",
                 f"Alerji kontrendikasyonu: {adlar(kural['grup'])}",
                 "Kayıtlı penisilin grubu alerjisi. İlaç uygulanmamalı; reaksiyon öyküsü sorgulanmalı ve alternatif değerlendirilmeli.")
        else:
            ekle("alerji", "Yüksek", "Penisilin alerjiniz var",
                 "Size antibiyotik yazılırken doktorunuza ve eczacınıza bu alerjiyi söyleyin.",
                 "İlaç alerjisi: Penisilin grubu", "Antibiyotik seçiminde dikkate alınmalıdır.")

    if var("ACE_INHIBITORU"):
        ekle("bobrek", "Orta", f"Böbrek kontrolü gerekli: {adlar('ACE_INHIBITORU')}",
             "Bu ilacı kullanırken böbrekleriniz kan testiyle düzenli kontrol edilmeli.",
             f"Renal doz kontrolü: {adlar('ACE_INHIBITORU')}", "Kreatinin, eGFR ve serum K+ takibi önerilir.")

    if var("NSAII"):
        if var("ACE_INHIBITORU") or tani("I10"):
            ekle("nsaii-tansiyon", "Yüksek", f"Tansiyon ve böbrek uyarısı: {adlar('NSAII')}",
                 "Bu ağrı kesici tansiyonunuzu yükseltebilir, tansiyon ilacınızın etkisini azaltabilir ve böbreklerinizi yorabilir. "
                 "Almadan önce doktorunuza sorun.",
                 f"NSAİİ + hipertansiyon / ACE inhibitörü: {adlar('NSAII')}",
                 "Kan basıncında yükselme, antihipertansif etkide azalma ve akut böbrek hasarı riski. Alternatif analjezik değerlendirilmeli.")
        if tani("J45"):
            ekle("nsaii-astim", "Orta", f"Astım uyarısı: {adlar('NSAII')}",
                 "Bazı astım hastalarında bu ilaç nefes darlığı atağı başlatabilir.",
                 f"NSAİİ ve astım: {adlar('NSAII')}", "NSAİİ ile alevlenen solunum yolu hastalığı öyküsü sorgulanmalı.")

    if var("PENISILIN"):
        ekle("antibiyotik", "Orta", f"Antibiyotik hatırlatması: {adlar('PENISILIN')}",
             "Antibiyotik virüs kaynaklı enfeksiyonlarda işe yaramaz. Yalnızca doktor yazdıysa, söylediği doz ve sürede kullanın.",
             f"Antibiyotik yönetimi: {adlar('PENISILIN')}", "Bakteriyel enfeksiyon endikasyonu doğrulanmalı.")

    if var("K_TUTUCU") and (var("ACE_INHIBITORU") or var("POTASYUM")):
        ekle("k-tutucu", "Yüksek", f"Potasyum uyarısı: {adlar('K_TUTUCU')}",
             "Diğer ilaçlarınızla birlikte kanınızdaki potasyumu tehlikeli düzeye çıkarabilir. Doktor onayı ve kan testi gerekir.",
             f"Hiperkalemi riski: {adlar('K_TUTUCU')}",
             "ACE inhibitörü / K+ takviyesi ile birlikte ciddi hiperkalemi riski; serum K+ izlenmeli.")

    if var("SECICI_OLMAYAN_BETA_BLOKER") and tani("J45"):
        ekle("beta-astim", "Yüksek", f"Astımınız için uygun değil: {adlar('SECICI_OLMAYAN_BETA_BLOKER')}",
             "Bu ilaç nefes yollarınızı daraltabilir ve nefes açıcınızın etkisini azaltabilir. Doktorunuza sorun.",
             f"Astımda kontrendike: {adlar('SECICI_OLMAYAN_BETA_BLOKER')}",
             "Seçici olmayan beta blokaj bronkospazma yol açabilir ve salbutamol yanıtını azaltır.")

    sira = {"Yüksek": 0, "Orta": 1, "Düşük": 2}
    return sorted(u, key=lambda x: sira[x["duzey"]])


# ------------------------------------------------------------------ #
# Tahlil değerlendirmesi (yalnızca KURAL TABANLI uyarı/özet için; ML girdisi DEĞİLDİR)
# ------------------------------------------------------------------ #
# Referans dışı ölçümün hangi hastalığı düşündürdüğü (tanı kaydı yoksa hekime "değerlendirme" notu düşülür)
TAHLIL_HASTALIK = {"sbp": "hipertansiyon", "dbp": "hipertansiyon", "hba1c": "diyabet", "glukoz": "diyabet",
                   "tk": "hiperlipidemi", "ldl": "hiperlipidemi", "tg": "hiperlipidemi", "tsh": "hipotiroidi"}
HASTALIK_ADI = {"hipertansiyon": "hipertansiyon", "diyabet": "diyabet", "hiperlipidemi": "hiperlipidemi", "hipotiroidi": "hipotiroidi"}


def tahlil_degerlendir(satirlar) -> dict[str, dict]:
    """satirlar: [(test, deger, tarih)] → {test: {kod, ad, birim, son, tarih, onceki, durum(normal/yuksek/dusuk), alt, ust}}.
    Referans aralıkları app/testler.py'den (FHIR Observation ile aynı)."""
    gruplu: dict[str, list] = {}
    for test, deger, tarih in satirlar:
        if test in TAHLIL_TANIMLARI:
            gruplu.setdefault(test, []).append((tarih, deger))
    sonuc = {}
    for test, olcumler in gruplu.items():
        olcumler.sort(key=lambda x: x[0])
        loinc, ad, birim, alt, ust, _ = TAHLIL_TANIMLARI[test]
        tarih, son = olcumler[-1]
        durum = "yuksek" if ust is not None and son > ust else "dusuk" if alt is not None and son < alt else "normal"
        sonuc[test] = {"kod": test, "ad": ad, "birim": birim, "son": son, "tarih": tarih.isoformat() if hasattr(tarih, "isoformat") else str(tarih),
                       "onceki": olcumler[-2][1] if len(olcumler) > 1 else None, "durum": durum, "alt": alt, "ust": ust,
                       "olcum_sayisi": len(olcumler)}
    return sonuc


def tahlil_uyarilari(durumlar: dict, tanilar) -> list[dict]:
    """Referans dışı ölçüm + ilgili tanı kaydı YOK → hekime değerlendirme notu. Kesin tanı DEĞİLDİR."""
    uyarilar = []
    for test, d in durumlar.items():
        h = TAHLIL_HASTALIK.get(test)
        if d["durum"] == "normal" or not h or h in tanilar:
            continue
        yon = "üzerinde" if d["durum"] == "yuksek" else "altında"
        uyarilar.append({
            "kod": test, "ad": d["ad"], "deger": d["son"], "birim": d["birim"], "tarih": d["tarih"],
            "mesaj": f"{d['ad']} {d['son']} {d['birim']}: referans aralığının {yon}; kayıtlı {HASTALIK_ADI[h]} tanısı yok. "
                     "Hekim değerlendirmesi önerilir (bu bir tanı değildir)."})
    return uyarilar


# ------------------------------------------------------------------ #
# Kişisel tarama takvimi (doğrulanmamış prototip varsayımları)
# ------------------------------------------------------------------ #
# kapsam: hepsi sağlanmalı. tetikleyici: tanımlıysa en az biri sağlanmalı.
# takvim: {"ay_ofseti": n} (referanstan n ay sonra) ya da {"sezon_aylari": [..]} (sezon içindeyse bu ay, değilse sonraki sezon başı)
TARAMA_KURALLARI = [
    {"ad": "Grip aşısı", "kapsam": {"yas_en_az": 18},
     "tetikleyici": {"yas_en_az": 65, "tani_herhangi": ["astim", "diyabet", "kalp_krizi", "hipertansiyon"]},
     "takvim": {"sezon_aylari": [10, 11, 12]}, "gerekce": "Yaş veya kronik hastalık"},
    {"ad": "Kardiyoloji kontrolü", "kapsam": {"yas_en_az": 18},
     "tetikleyici": {"risk_en_az": {"kardiyovaskuler": 30}, "tani_herhangi": ["kalp_krizi"]},
     "takvim": {"ay_ofseti": 1}, "gerekce": "Yüksek kardiyovasküler risk göstergesi veya kalp krizi öyküsü"},
    {"ad": "HbA1c testi", "kapsam": {"yas_en_az": 35, "tani_yok": ["diyabet"]},
     "tetikleyici": {"yas_en_az": 45, "risk_en_az": {"diyabet": 30}, "bki_en_az": 30},
     "takvim": {"ay_ofseti": 3}, "gerekce": "Yaş, diyabet risk göstergesi veya obezite"},
    {"ad": "Kolonoskopi", "kapsam": {"yas_en_az": 40},
     "tetikleyici": {"yas_en_az": 50, "aile_oykusu_herhangi": ["kolon"]},
     "takvim": {"ay_ofseti": 6}, "gerekce": "Yaş veya onaylı akrabada kolorektal kanser öyküsü"},
    {"ad": "Servikal kanser taraması", "kapsam": {"cinsiyet": "female", "yas_en_az": 30, "yas_en_cok": 65},
     "takvim": {"ay_ofseti": 4}, "gerekce": "Yaş ve cinsiyet"},
    {"ad": "Mamografi", "kapsam": {"cinsiyet": "female", "yas_en_az": 40, "yas_en_cok": 69},
     "takvim": {"ay_ofseti": 5}, "gerekce": "Yaş ve cinsiyet"},
    {"ad": "D vitamini kontrol testi", "kapsam": {}, "tetikleyici": {"icd_oneki_herhangi": ["E55"]},
     "takvim": {"ay_ofseti": 2}, "gerekce": "D vitamini eksikliği tanısı"},
    {"ad": "Yıllık genel kontrol", "kapsam": {"yas_en_az": 18},
     "takvim": {"ay_ofseti": 9}, "gerekce": "Yaş"},
]


def _ay_ekle(referans: date, n: int) -> str:
    ay = referans.year * 12 + referans.month - 1 + n
    return f"{ay // 12}-{ay % 12 + 1:02d}"


def tarama_takvimi(yas: int, cinsiyet: str, tanilar, icd_kodlari, bki, aile_hastaliklari, riskler: dict,
                   referans: date) -> list[dict]:
    """riskler: {hedef: risk yüzdesi}. aile_hastaliklari: YALNIZCA çift taraflı onaylı akrabaların hastalık adları."""
    sonuc = []
    for k in TARAMA_KURALLARI:
        kap = k["kapsam"]
        if yas < kap.get("yas_en_az", 0) or yas > kap.get("yas_en_cok", 200):
            continue
        if "cinsiyet" in kap and cinsiyet != kap["cinsiyet"]:
            continue
        if any(h in tanilar for h in kap.get("tani_yok", [])):
            continue
        t = k.get("tetikleyici")
        if t:
            kosullar = [
                "yas_en_az" in t and yas >= t["yas_en_az"],
                "tani_herhangi" in t and any(h in tanilar for h in t["tani_herhangi"]),
                "icd_oneki_herhangi" in t and any(_on_ek(c, *t["icd_oneki_herhangi"]) for c in icd_kodlari),
                "aile_oykusu_herhangi" in t and any(h in aile_hastaliklari for h in t["aile_oykusu_herhangi"]),
                "bki_en_az" in t and bki is not None and bki >= t["bki_en_az"],
                "risk_en_az" in t and any(riskler.get(h, 0) >= e for h, e in t["risk_en_az"].items()),
            ]
            if not any(kosullar):
                continue
        tk = k["takvim"]
        if "sezon_aylari" in tk:
            if referans.month in tk["sezon_aylari"]:
                tarih = _ay_ekle(referans, 0)
            else:
                ofset = (tk["sezon_aylari"][0] - referans.month) % 12
                tarih = _ay_ekle(referans, ofset)
        else:
            tarih = _ay_ekle(referans, tk["ay_ofseti"])
        sonuc.append({"ad": k["ad"], "tarih": tarih, "gerekce": k["gerekce"], "etiket": cfg.VARSAYIM_ETIKETI})
    return sorted(sonuc, key=lambda x: (x["tarih"], x["ad"]))


# ------------------------------------------------------------------ #
# Hekim paneli: şablon tabanlı Türkçe özet (yapay zekâ metin üretmez; yalnızca verilen gerçekleri cümleler)
# ------------------------------------------------------------------ #
HASTALIK_GRUBU = {"diyabet": "Metabolik hastalık", "kalp_krizi": "Kalp-damar hastalığı", "hipertansiyon": "Kalp-damar hastalığı",
                  "kolon": "Sindirim sistemi kanseri", "hipotiroidi": "Tiroid hastalığı", "hiperlipidemi": "Kan yağı bozukluğu",
                  "osteoporoz": "Kemik hastalığı", "astim": "Solunum hastalığı"}


def aile_oykusu_ozeti(akrabalar) -> list[dict]:
    """Onaylı akrabalar → [{derece, grup, sayi}] (kimliksiz; yalnızca hastalık grubu ve yakınlık derecesi)."""
    sayac: dict[tuple, int] = {}
    for derece, hastaliklar in akrabalar:
        for grup in {HASTALIK_GRUBU[h] for h in hastaliklar if h in HASTALIK_GRUBU}:
            sayac[(derece, grup)] = sayac.get((derece, grup), 0) + 1
    return [{"derece": d, "grup": g, "sayi": n} for (d, g), n in sorted(sayac.items(), key=lambda x: (x[0][0], x[0][1]))]


def hekim_ozeti(*, yas, cinsiyet, tanilar, aile_katiliyor, aile_ozeti, uyarilar, tahlil_notlari, sistemler,
                faktorler, m_ogrenildi, taramalar) -> str:
    """tanilar: [(kod, ad)]. sistemler: [{ad, risk, yontem}]. faktorler: [{ad_klinik, oran}] (model katkı dağılımı)."""
    c = []
    cins = "erkek" if cinsiyet == "male" else "kadın"
    if tanilar:
        c.append(f"{yas} yaşında {cins} hastanın aktif tanıları: " + ", ".join(f"{ad} ({kod})" for kod, ad in tanilar) + ".")
    else:
        c.append(f"{yas} yaşında {cins} hastanın kayıtlı aktif tanısı yok.")
    if not aile_katiliyor:
        c.append("Hasta aile analizine katılmıyor; riskler yalnızca kendi bilgileriyle hesaplandı (ailesel katkı G = 0).")
    elif aile_ozeti:
        c.append("Onaylı aile öyküsü: " + "; ".join(
            f"{a['derece']}. derecede {a['grup'].lower()}" + (f" ({a['sayi']} kişi)" if a["sayi"] > 1 else "") for a in aile_ozeti) + ".")
    else:
        c.append("Aile analizine katılıyor; onaylı akrabalarda kayıtlı ilgili öykü yok.")
    if uyarilar:
        c.append("İlaç/alerji uyarıları: " + "; ".join(u["klinikBaslik"] for u in uyarilar) + ".")
    for n in tahlil_notlari:
        c.append(n)
    ilk = sorted(sistemler, key=lambda s: -s["risk"])[:2]
    if ilk:
        def sistem_metni(s):
            hedef = f"{s['belirleyen_ad']} " if s.get("belirleyen_ad") else ""
            return f"{s['ad']} ({hedef}%{s['risk']}{', kural tabanlı' if s['yontem'] == 'kural' else ''})"
        c.append("Model çıktısına göre en yüksek göreli riskli sistemler: " + ", ".join(sistem_metni(s) for s in ilk) + ".")
    onemli = [f for f in sorted(faktorler, key=lambda f: -f["oran"]) if f["oran"] > 0][:2]
    if onemli:
        c.append("Modelin önemli bulduğu faktör grupları (model katkı dağılımı, nedensel risk değildir): " +
                 ", ".join(f"{f['ad_klinik']} %{f['oran']}" for f in onemli) + ".")
    if not m_ogrenildi:
        c.append("Mevsimsel/bulaşıcı bileşen eğitim verisinde değişkenlik göstermediğinden model tarafından öğrenilmemiştir.")
    if taramalar:
        c.append("Planlanabilecek taramalar: " + ", ".join(t["ad"] for t in taramalar[:4]) + ".")
    c.append("Bu özet sentetik veriyle çalışan bir karar destek prototipinin şablon çıktısıdır; tanı veya tedavi önerisi değildir.")
    return " ".join(c)
