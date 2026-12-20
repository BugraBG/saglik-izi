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
    (r"pril\b", "ACE_INHIBITORU"), (r"sartan\b", "ARB"), (r"potasyum|potassium", "POTASYUM"), (r"statin", "STATIN"),
    (r"salbutamol", "BETA2_AGONIST"), (r"ibuprofen|naproksen|naproxen", "NSAII"),
    (r"parasetamol|paracetamol", "PARASETAMOL"), (r"amoksisilin|amoxicillin|penisilin", "PENISILIN"),
    (r"spironolakton|spironolactone", "K_TUTUCU"), (r"propranolol", "SECICI_OLMAYAN_BETA_BLOKER"),
    (r"metformin", "METFORMIN"), (r"asetilsalisilik|aspirin", "ASA"),
    (r"tiyazid|thiazide|furosemid|furosemide|torasemid|torsemide|indapamid|indapamide|klortalidon|chlorthalidone", "DIURETIK"),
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
    {"id": "ace-k", "gruplar": ["ACE_INHIBITORU", "POTASYUM"], "duzey": "Orta",
     "risk": "Hiperkalemi (kanda potasyum yüksekliği) riski",
     "aciklama": "ACE inhibitörleri potasyum atılımını azaltabilir; potasyum takviyesiyle birlikte kullanım kan potasyumunu yükseltebilir.",
     "oneri": "Hekim değerlendirmesi ve serum potasyum / böbrek fonksiyonu takibi önerilir."},
    # valsartan prospektüsü (Novartis, 4/2021) 7.1: potasyum takviyesi serum potasyumunu artırabilir
    {"id": "arb-k", "gruplar": ["ARB", "POTASYUM"], "duzey": "Orta",
     "risk": "Hiperkalemi (kanda potasyum yüksekliği) riski",
     "aciklama": "ARB'ler (sartanlar) potasyum atılımını azaltabilir; potasyum takviyesiyle birlikte kullanım kan potasyumunu yükseltebilir.",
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


# ------------------------------------------------------------------ #
# Böbrek işlevi: son kreatininden eGFR (CKD-EPI 2021, ırk katsayısız)
# ------------------------------------------------------------------ #
# Eşitlik: Inker ve ark., N Engl J Med 2021;385:1737 (NKF-ASN önerisi). Kategoriler: KDIGO G1–G5.
# LOINC 98979-8 (kreatinine dayalı eGFR, CKD-EPI 2021); birim mL/dk/1,73 m².
GFR_KATEGORILERI = ((90, "G1"), (60, "G2"), (45, "G3a"), (30, "G3b"), (15, "G4"), (0, "G5"))


def egfr_ckd_epi_2021(kreatinin: float, yas: int, kadin: bool) -> float:
    """Kreatinin mg/dL. Erişkin (18 yaş ve üstü) içindir."""
    k, a = (0.7, -0.241) if kadin else (0.9, -0.302)
    oran = kreatinin / k
    return 142 * min(oran, 1.0) ** a * max(oran, 1.0) ** -1.200 * 0.9938 ** yas * (1.012 if kadin else 1.0)


def gfr_kategorisi(egfr: float) -> str:
    return next(ad for alt, ad in GFR_KATEGORILERI if egfr >= alt)


def bobrek_islevi(tahlil_durumlari, yas, cinsiyet) -> dict | None:
    """Son kreatininden eGFR; kreatinin, yaş ya da cinsiyet yoksa veya kişi 18 yaşından küçükse None.
    Yaş analiz tarihindeki yaştır; bir yıllık fark eGFR'yi yaklaşık %0,6 değiştirir. Kategori yuvarlanmış değerden verilir."""
    kre = (tahlil_durumlari or {}).get("kre")
    if not kre or yas is None or yas < 18 or cinsiyet not in ("male", "female") or not kre["son"] or kre["son"] <= 0:
        return None
    egfr = int(round(egfr_ckd_epi_2021(kre["son"], yas, cinsiyet == "female")))
    return {"egfr": egfr, "kategori": gfr_kategorisi(egfr), "kreatinin": kre["son"], "tarih": kre["tarih"],
            "yontem": "CKD-EPI 2021 (ırk katsayısız)", "loinc": "98979-8", "birim": "mL/dk/1,73 m²"}


def _doz_mg(doz) -> float | None:
    m = re.search(r"(\d+(?:[.,]\d+)?)\s*mg", doz or "", re.IGNORECASE)
    return float(m.group(1).replace(",", ".")) if m else None


def ilac_uyarilari(ilaclar: list[dict], icd_kodlari, alerjiler, tahlil_durumlari=None, *, yas=None, cinsiyet=None,
                   referans: date | None = None) -> list[dict]:
    """ilaclar: ilac_listesi() çıktısı. Dönüş: [{id, duzey, baslik, metin, klinikBaslik, klinikMetin}] (Yüksek → Orta → Düşük).
    tahlil_durumlari (isteğe bağlı): {test: tahlil_degerlendir() satırı}; potasyum referans üstündeyse klinik metne eklenir.
    yas ve cinsiyet ("male"/"female") verilirse son kreatininden eGFR hesaplanır; metformin ve spironolakton kuralları
    buna bakar. referans verilirse metformin kullanan kişide son kreatininin 12 aydan eski olup olmadığına bakılır."""
    tahlil_durumlari = tahlil_durumlari or {}
    grupta = lambda g: [i for i in ilaclar if i["grup"] == g]
    var = lambda g: bool(grupta(g))
    adlar = lambda g: ", ".join(i["ad"] for i in grupta(g))
    tani = lambda *kodlar: any(_on_ek(k, *kodlar) for k in icd_kodlari)
    bobrek = bobrek_islevi(tahlil_durumlari, yas, cinsiyet)
    egfr_metni = (f" Son eGFR {bobrek['egfr']} mL/dk/1,73 m² ({bobrek['kategori']}; kreatinin {bobrek['kreatinin']} mg/dL, "
                  f"{bobrek['tarih']}; CKD-EPI 2021)." if bobrek else "")
    ras = grupta("ACE_INHIBITORU") + grupta("ARB")
    ras_adlar = ", ".join(i["ad"] for i in ras)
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
        ekle(kural["id"], kural["duzey"], f"Birlikte dikkat: {adlari}",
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

    if var("ACE_INHIBITORU") and var("ARB"):
        ekle("cift-ras", "Yüksek", f"İki tansiyon ilacı aynı yolu etkiliyor: {ras_adlar}",
             "Bu iki ilacın birlikte kullanılması tansiyon düşmesi, kanda potasyum yükselmesi ve böbrek sorunu riskini artırır. "
             "İlaçlarınızı kendiniz bırakmayın; doktorunuzla konuşun.",
             f"Çift RAS blokajı (ACE inhibitörü + ARB): {ras_adlar}",
             "Tek ilaca göre hipotansiyon, hiperkalemi ve böbrek işlevinde bozulma (akut böbrek yetmezliği dahil) riski artar; "
             "genel olarak birlikte kullanımdan kaçınılmalı (valsartan prospektüsü, 7.3)." + egfr_metni)

    if ras:
        ekle("bobrek", "Orta", f"Böbrek kontrolü gerekli: {ras_adlar}",
             ("Bu ilaçları" if len(ras) > 1 else "Bu ilacı") + " kullanırken böbrekleriniz kan testiyle düzenli kontrol edilmeli.",
             f"Renal izlem: {ras_adlar}", "Kreatinin, eGFR ve serum K+ takibi önerilir." + egfr_metni)

    if var("NSAII"):
        if ras or tani("I10"):
            ekle("nsaii-tansiyon", "Yüksek", f"Tansiyon ve böbrek uyarısı: {adlar('NSAII')}",
                 "Bu ağrı kesici tansiyonunuzu yükseltebilir, tansiyon ilacınızın etkisini azaltabilir ve böbreklerinizi yorabilir. "
                 "Almadan önce doktorunuza sorun.",
                 f"NSAİİ + hipertansiyon / ACE inhibitörü-ARB: {adlar('NSAII')}",
                 "Kan basıncında yükselme, antihipertansif etkide azalma ve akut böbrek hasarı riski. Alternatif analjezik değerlendirilmeli.")
        if tani("J45"):
            ekle("nsaii-astim", "Orta", f"Astım uyarısı: {adlar('NSAII')}",
                 "Bazı astım hastalarında bu ilaç nefes darlığı atağı başlatabilir.",
                 f"NSAİİ ve astım: {adlar('NSAII')}", "NSAİİ ile alevlenen solunum yolu hastalığı öyküsü sorgulanmalı.")
        diuretik = grupta("DIURETIK") + grupta("K_TUTUCU")
        if ras and diuretik:
            uclu = " + ".join(i["ad"] for i in diuretik + ras + grupta("NSAII"))
            klinik = ("Diüretik, ACE inhibitörü/ARB ve NSAİİ birlikteliği akut böbrek hasarı riskini artırır (Lapi ve ark., "
                      "BMJ 2013;346:e8525: hız oranı 1,31 [%95 GA 1,12–1,53]; birlikte kullanımın ilk 30 gününde 1,82 [1,35–2,46]; "
                      "ikili birlikteliklerde artış gösterilmedi). NSAİİ'den kaçınılmalı ya da kreatinin/eGFR izlenmeli.")
            if not var("DIURETIK"):
                klinik += " Çalışma diüretikleri alt sınıflara ayırmaz; spironolakton bu kurala varsayımla alındı."
            ekle("uclu-bobrek", "Yüksek", f"Üç ilaç birlikte böbreği zorlayabilir: {adlar('NSAII')}",
                 "İdrar söktürücü, tansiyon ilacı ve bu ağrı kesici birlikte kullanıldığında böbrekleriniz ani zarar görebilir; "
                 "risk ilk haftalarda daha yüksektir. Ağrı kesiciyi almadan önce doktorunuza sorun, diğer ilaçlarınızı kendiniz bırakmayın.",
                 f"Üçlü kombinasyon (diüretik + ACE inhibitörü/ARB + NSAİİ): {uclu}", klinik + egfr_metni)
        if var("ASA"):
            dozlar = [_doz_mg(i["doz"]) for i in grupta("ASA")]
            dusuk_doz = all(d is not None and d <= 325 for d in dozlar)
            ibuprofen = any(re.search(r"ibuprofen", i["ad"], re.IGNORECASE) for i in grupta("NSAII"))
            klinik = "NSAİİ ile aspirin birlikteliği gastrointestinal kanama riskini artırır."
            if ibuprofen and dusuk_doz:
                klinik = ("İbuprofen düşük doz aspirinin antiplatelet etkisini azaltabilir; birlikte gerekiyorsa ibuprofen hızlı "
                          "salımlı aspirinden en az 30 dakika sonra ya da 8 saat önce alınmalı (FDA). " + klinik)
            ekle("asa-nsaii", "Orta", f"Aspirinle birlikte dikkat: {adlar('NSAII')}",
                 ("Bu ağrı kesici, kalp ve damar koruması için kullandığınız düşük doz aspirinin etkisini azaltabilir ve mide "
                  "kanaması riskini artırabilir. " if dusuk_doz else "Bu ağrı kesici aspirinle birlikte mide kanaması riskini artırabilir. ")
                 + "Nasıl kullanacağınızı doktorunuza ya da eczacınıza sorun.",
                 f"NSAİİ + asetilsalisilik asit: {adlar('NSAII')}, {adlar('ASA')}", klinik)

    if var("PENISILIN"):
        ekle("antibiyotik", "Orta", f"Antibiyotik hatırlatması: {adlar('PENISILIN')}",
             "Antibiyotik virüs kaynaklı enfeksiyonlarda işe yaramaz. Yalnızca doktor yazdıysa, söylediği doz ve sürede kullanın.",
             f"Antibiyotik yönetimi: {adlar('PENISILIN')}", "Bakteriyel enfeksiyon endikasyonu doğrulanmalı.")

    if var("K_TUTUCU"):
        ilac_nedeni = [ad for g, ad in (("ACE_INHIBITORU", "ACE inhibitörü"), ("ARB", "ARB"), ("POTASYUM", "K+ takviyesi"),
                                        ("NSAII", "NSAİİ")) if var(g)]
        bobrek_nedeni = bool(bobrek and bobrek["egfr"] <= 50)
        if ilac_nedeni or bobrek_nedeni:
            nedenler = ilac_nedeni + ([f"eGFR {bobrek['egfr']}"] if bobrek_nedeni else [])
            ekle("k-tutucu", "Yüksek" if ilac_nedeni else "Orta", f"Potasyum uyarısı: {adlar('K_TUTUCU')}",
                 ("Diğer ilaçlarınızla birlikte kanınızdaki potasyumu tehlikeli düzeye çıkarabilir." if ilac_nedeni
                  else "Böbrek süzme hızınız azaldığı için bu ilaç kanınızdaki potasyumu yükseltebilir.")
                 + " Doktor onayı ve kan testi gerekir.",
                 f"Hiperkalemi riski: {adlar('K_TUTUCU')}",
                 f"Hiperkalemi riskini artıran durum: {', '.join(nedenler)} (spironolakton prospektüsü; eGFR 30–50'de 25 mg gün "
                 "aşırı başlamak düşünülmeli). Serum K+ ve kreatinin izlenmeli." + egfr_metni)

    if var("SECICI_OLMAYAN_BETA_BLOKER") and tani("J45"):
        ekle("beta-astim", "Yüksek", f"Astımınız için uygun değil: {adlar('SECICI_OLMAYAN_BETA_BLOKER')}",
             "Bu ilaç nefes yollarınızı daraltabilir ve nefes açıcınızın etkisini azaltabilir. Doktorunuza sorun.",
             f"Astımda kontrendike: {adlar('SECICI_OLMAYAN_BETA_BLOKER')}",
             "Seçici olmayan beta blokaj bronkospazma yol açabilir ve salbutamol yanıtını azaltır.")

    if var("METFORMIN"):
        met = adlar("METFORMIN")
        izlem = None
        if "kre" not in tahlil_durumlari:
            izlem = "kayıtlarınızda bu test yok"
        elif referans and bobrek and (referans - date.fromisoformat(bobrek["tarih"])).days > 365:
            izlem = f"son test {bobrek['tarih']} tarihli, 12 aydan eski"
        if izlem:
            ekle("metformin-egfr-izlem", "Düşük", f"Böbrek testi hatırlatması: {met}",
                 f"Bu ilacı kullanırken en az yılda bir böbrek kan testi (kreatinin) yapılması önerilir; {izlem}.",
                 f"Metformin, güncel eGFR yok: {met}",
                 "Metformin kullananlarda eGFR en az yılda bir ölçülmeli; eGFR 60'ın altındaysa 3–6 ayda bir (ADA–KDIGO 2022)."
                 + egfr_metni)
        if bobrek and bobrek["egfr"] < 60:
            e = bobrek["egfr"]
            if e < 30:
                ekle("metformin-bobrek", "Yüksek", f"Böbrek değeriniz bu ilaç için çok düşük: {met}",
                     f"Son kan testinize göre böbrek süzme hızınız (eGFR {e}) bu ilacın kullanılmaması önerilen düzeyde. "
                     "İlacı kendiniz bırakmayın; doktorunuzla en kısa sürede konuşun.",
                     f"Metformin kontrendike (eGFR <30): {met}",
                     "eGFR 30'un altında metformin kontrendikedir (FDA 2016; ADA–KDIGO 2022). Kesilmesi ve başka tedavi değerlendirilmeli."
                     + egfr_metni)
            elif e < 45:
                ekle("metformin-bobrek", "Orta", f"İlaç dozunuz gözden geçirilmeli: {met}",
                     f"Son kan testinize göre böbrek süzme hızınız (eGFR {e}) azalmış; bu ilacın dozunun azaltılması gerekebilir. "
                     "İlacı kendiniz bırakmayın; doktorunuza danışın.",
                     f"Metformin, eGFR 30–44: {met}",
                     "Günlük doz en çok 1000 mg (ADA–KDIGO 2022; KDIGO uygulama noktası 4.1.3). Bu aralıkta yeni başlanması önerilmez; "
                     "kullanımda yarar/risk değerlendirilmeli (FDA 2016). eGFR 3–6 ayda bir izlenmeli." + egfr_metni)
            else:
                ekle("metformin-bobrek", "Düşük", f"Böbrek testi daha sık: {met}",
                     f"Böbrek süzme hızınız (eGFR {e}) biraz azalmış görünüyor. Bu ilacı kullanırken böbrek kan testinin "
                     "3–6 ayda bir yapılması önerilir.",
                     f"Metformin, eGFR 45–59: {met}",
                     "eGFR 3–6 ayda bir izlenmeli; doz genellikle değişmez, hipoperfüzyon/hipoksemi riski olanlarda azaltılması "
                     "düşünülmeli (ADA–KDIGO 2022)." + egfr_metni)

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
# Kişisel tarama takvimi
# ------------------------------------------------------------------ #
# Aralıklar ve yaş sınırları kaynaklıdır (docs/karar-destek-kurallari.md); kişiye uyarlama (planlama ayı, BKİ ve
# menopoz yerine yaş vekili) doğrulanmamış prototip varsayımıdır. Belirtisiz erişkinde rutin TSH hatırlatıcısı YOKTUR
# (USPSTF: kanıt yetersiz, I).
# kapsam: hepsi sağlanmalı. tetikleyici: tanımlıysa en az biri sağlanmalı.
# takvim: {"ay_ofseti": n} (kayıt yoksa referanstan n ay sonra planlanır) ya da {"sezon_aylari": [..]}.
# olcum: son tarihi "son tarama" sayılan tahliller; aralik_ay ile bir sonraki tarih buradan hesaplanır.
KAYNAK_KANSER = "Sağlık Bakanlığı ulusal kanser tarama programı"
TARAMA_KURALLARI = [
    {"ad": "Grip aşısı", "kapsam": {"yas_en_az": 18},
     "tetikleyici": {"yas_en_az": 65, "tani_herhangi": ["astim", "diyabet", "kalp_krizi", "hipertansiyon"]},
     "takvim": {"sezon_aylari": [10, 11, 12, 1, 2, 3]}, "gerekce": "65 yaş ve üstü ya da kronik hastalık",
     "aralik": "her yıl; Ekim–Kasım önerilir, yapılmadıysa Mart sonuna kadar", "kaynak": "Sağlık Bakanlığı (grip.saglik.gov.tr)"},
    {"ad": "Pnömokok aşısı", "kapsam": {"yas_en_az": 18},
     "tetikleyici": {"yas_en_az": 65, "tani_herhangi": ["diyabet", "kalp_krizi", "astim"]},
     "takvim": {"ay_ofseti": 1}, "gerekce": "65 yaş ve üstü ya da kronik hastalık (diyabet, kalp, akciğer); aşı kaydı tutulmadığından "
                                            "daha önce yapılıp yapılmadığı bilinmiyor",
     "aralik": "aşı türüne göre tek ya da iki doz", "kaynak": "Klimik erişkin bağışıklama önerileri"},
    {"ad": "Kardiyoloji kontrolü", "kapsam": {"yas_en_az": 18},
     "tetikleyici": {"risk_en_az": {"kardiyovaskuler": 30}, "tani_herhangi": ["kalp_krizi"]},
     "takvim": {"ay_ofseti": 1}, "gerekce": "Yüksek kardiyovasküler risk göstergesi veya kalp krizi öyküsü",
     "aralik": "hekimin belirlediği aralıkta", "kaynak": "Prototip kuralı (model risk göstergesi)"},
    {"ad": "Tansiyon ölçümü", "kapsam": {"yas_en_az": 18, "tani_yok": ["hipertansiyon"]},
     "takvim": {"ay_ofseti": 2}, "olcum": ["sbp", "dbp"], "aralik_kurali": "tansiyon",
     "gerekce": "40 yaş altında ve tansiyon yükselmemişse 3 yılda bir; 40 yaş ve üstünde ya da son ölçüm 120/70 ve üstündeyse yılda bir",
     "kaynak": "ESC 2024 hipertansiyon kılavuzu"},
    {"ad": "HbA1c testi", "kapsam": {"yas_en_az": 18, "tani_yok": ["diyabet"]},
     "tetikleyici": {"yas_en_az": 35, "risk_en_az": {"diyabet": 30},
                     "kilo_ve_risk": {"bki_en_az": 25, "tani_herhangi": ["hipertansiyon", "hiperlipidemi", "kalp_krizi"],
                                      "aile_oykusu_herhangi": ["diyabet"]}},
     "takvim": {"ay_ofseti": 3}, "olcum": ["hba1c", "glukoz"], "aralik_kurali": "prediyabet",
     "gerekce": "35 yaş ve üstü ya da fazla kilo (BKİ ≥25) ile ek risk etkeni; sonuç normalse 3 yılda bir, prediyabette yılda bir",
     "kaynak": "ADA 2026 bakım standartları; TEMD 2026 (prediyabet HbA1c %5,7–6,4)"},
    {"ad": "Gaitada gizli kan testi", "kapsam": {"yas_en_az": 50, "yas_en_cok": 70, "tani_yok": ["kolon"]},
     "takvim": {"ay_ofseti": 6}, "aralik_ay": 24, "gerekce": "50–70 yaş, 2 yılda bir", "kaynak": KAYNAK_KANSER},
    {"ad": "Kolonoskopi", "kapsam": {"yas_en_az": 40, "yas_en_cok": 70},
     "tetikleyici": {"yas_en_az": 50, "aile_oykusu_herhangi": ["kolon"]},
     "takvim": {"ay_ofseti": 6}, "aralik_ay": 120,
     "gerekce": "50–70 yaş, 10 yılda bir; onaylı akrabada kolorektal kanser öyküsü varsa 40 yaşından (akrabanın tanı yaşı "
                "kayıtlı olmadığından '10 yıl önce' kuralı uygulanamıyor)", "kaynak": KAYNAK_KANSER},
    {"ad": "Servikal kanser taraması", "kapsam": {"cinsiyet": "female", "yas_en_az": 30, "yas_en_cok": 65},
     "takvim": {"ay_ofseti": 4}, "aralik_ay": 60, "gerekce": "30–65 yaş kadın, 5 yılda bir HPV testi", "kaynak": KAYNAK_KANSER},
    {"ad": "Mamografi", "kapsam": {"cinsiyet": "female", "yas_en_az": 40, "yas_en_cok": 69},
     "takvim": {"ay_ofseti": 5}, "aralik_ay": 24, "gerekce": "40–69 yaş kadın, 2 yılda bir", "kaynak": KAYNAK_KANSER},
    {"ad": "Kemik yoğunluğu ölçümü", "kapsam": {"tani_yok": ["osteoporoz"]},
     "tetikleyici": {"kadin_yas_en_az": 65, "erkek_yas_en_az": 70, "risk_etkeniyle_yas_en_az": 50},
     "takvim": {"ay_ofseti": 8}, "aralik_ay": 24,
     "gerekce": "65 yaş ve üstü kadın, 70 yaş ve üstü erkek; 50 yaşından itibaren sigara ya da düşük kilo (BKİ <20) varsa",
     "kaynak": "TEMD osteoporoz kılavuzu"},
    {"ad": "D vitamini kontrol testi", "kapsam": {}, "tetikleyici": {"icd_oneki_herhangi": ["E55"]},
     "takvim": {"ay_ofseti": 2}, "gerekce": "D vitamini eksikliği tanısı", "aralik": "hekimin belirlediği aralıkta",
     "kaynak": "Prototip kuralı"},
    {"ad": "Yıllık genel kontrol", "kapsam": {"yas_en_az": 18},
     "takvim": {"ay_ofseti": 9}, "aralik_ay": 12, "gerekce": "Yaş", "kaynak": "Prototip kuralı"},
]
ARALIK_METNI = {12: "yılda bir", 24: "2 yılda bir", 36: "3 yılda bir", 60: "5 yılda bir", 120: "10 yılda bir"}


def _aralik_ay(kural, yas, tahliller) -> int | None:
    """Kişiye göre aralık: tansiyonda ESC 2024, HbA1c'de ADA 2026 (prediyabette yılda bir)."""
    if kural.get("aralik_kurali") == "tansiyon":
        sbp, dbp = tahliller.get("sbp"), tahliller.get("dbp")
        yukselmis = bool((sbp and sbp["son"] >= 120) or (dbp and dbp["son"] >= 70))
        return 12 if yas >= 40 or yukselmis else 36
    if kural.get("aralik_kurali") == "prediyabet":
        a1c, aks = tahliller.get("hba1c"), tahliller.get("glukoz")
        prediyabet = bool((a1c and 5.7 <= a1c["son"] <= 6.4) or (aks and 100 <= aks["son"] <= 125))
        return 12 if prediyabet else 36
    return kural.get("aralik_ay")


def _ay_ekle(referans: date, n: int) -> str:
    ay = referans.year * 12 + referans.month - 1 + n
    return f"{ay // 12}-{ay % 12 + 1:02d}"


def tarama_takvimi(yas: int, cinsiyet: str, tanilar, icd_kodlari, bki, aile_hastaliklari, riskler: dict,
                   referans: date, *, tahliller=None, sigara=None) -> list[dict]:
    """riskler: {hedef: risk yüzdesi}. aile_hastaliklari: YALNIZCA çift taraflı onaylı akrabaların hastalık adları.
    tahliller: tahlil_degerlendir() çıktısı; verilirse HbA1c ve tansiyonun bir sonraki tarihi son ölçümden hesaplanır.
    Dönüş öğesi: {ad, tarih (YYYY-AA), gerekce, aralik, kaynak, durum, son_olcum, etiket}; durum: planli (son ölçüm +
    aralık), zamani_geldi (aralık dolmuş: bu ay) ya da kayit_yok (planlama ayı)."""
    tahliller = tahliller or {}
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
            kr = t.get("kilo_ve_risk", {})
            risk_etkeni = bool(sigara) or (bki is not None and bki < 20)
            kosullar = [
                "yas_en_az" in t and yas >= t["yas_en_az"],
                "kadin_yas_en_az" in t and cinsiyet == "female" and yas >= t["kadin_yas_en_az"],
                "erkek_yas_en_az" in t and cinsiyet == "male" and yas >= t["erkek_yas_en_az"],
                "risk_etkeniyle_yas_en_az" in t and yas >= t["risk_etkeniyle_yas_en_az"] and risk_etkeni,
                "tani_herhangi" in t and any(h in tanilar for h in t["tani_herhangi"]),
                "icd_oneki_herhangi" in t and any(_on_ek(c, *t["icd_oneki_herhangi"]) for c in icd_kodlari),
                "aile_oykusu_herhangi" in t and any(h in aile_hastaliklari for h in t["aile_oykusu_herhangi"]),
                "bki_en_az" in t and bki is not None and bki >= t["bki_en_az"],
                "risk_en_az" in t and any(riskler.get(h, 0) >= e for h, e in t["risk_en_az"].items()),
                bool(kr) and bki is not None and bki >= kr["bki_en_az"]
                and (any(h in tanilar for h in kr.get("tani_herhangi", []))
                     or any(h in aile_hastaliklari for h in kr.get("aile_oykusu_herhangi", []))),
            ]
            if not any(kosullar):
                continue
        aralik_ay = _aralik_ay(k, yas, tahliller)
        olcumler = [tahliller[o]["tarih"] for o in k.get("olcum", []) if o in tahliller]
        son_olcum = max(olcumler) if olcumler else None
        tk = k["takvim"]
        if "sezon_aylari" in tk:
            durum = "planli"
            ofset = 0 if referans.month in tk["sezon_aylari"] else (tk["sezon_aylari"][0] - referans.month) % 12
            tarih = _ay_ekle(referans, ofset)
        elif son_olcum and aralik_ay:
            vade = _ay_ekle(date.fromisoformat(son_olcum), aralik_ay)
            durum, tarih = ("planli", vade) if vade > _ay_ekle(referans, 0) else ("zamani_geldi", _ay_ekle(referans, 0))
        else:
            durum, tarih = "kayit_yok", _ay_ekle(referans, tk["ay_ofseti"])
        sonuc.append({"ad": k["ad"], "tarih": tarih, "gerekce": k["gerekce"],
                      "aralik": k.get("aralik") or ARALIK_METNI.get(aralik_ay, f"{aralik_ay} ayda bir"),
                      "kaynak": k["kaynak"], "durum": durum, "son_olcum": son_olcum, "etiket": cfg.VARSAYIM_ETIKETI})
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
