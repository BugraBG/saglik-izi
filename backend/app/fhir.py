"""Veritabanı satırlarını HL7 FHIR R4 JSON'a çevirir.

Alan adları frontend/API-SOZLESMESI.md ile uyumludur. Kodlama sistemleri: ICD-10 (tanı),
LOINC (tahlil), UCUM (birim), HL7 terminology (durum kodları).
"""
import uuid

from .gecmis_modeller import AlerjiKaydi, IlacDonemi, TaniKaydi
from .modeller import Alerji, Ilac, Kisi, Tahlil, Tani
from .testler import TESTLER, UCUM

ICD10 = "http://hl7.org/fhir/sid/icd-10"
SENTETIK_ETIKET = {"meta": {"tag": [{"system": "https://saglikizi.demo/etiket", "code": "sentetik",
                                     "display": "Uydurma (sentetik) kayıt"}]}}


FHIR_SURUMU = "4.0.1"
_AD_ALANI = uuid.uuid5(uuid.NAMESPACE_URL, "https://saglikizi.demo/fhir")


def tam_url(kaynak: dict, taban_url: str | None = None) -> str:
    """Bundle.entry.fullUrl. YALNIZCA Patient için gerçekten çözümlenebilir bir adres vardır (GET .../Patient/{id});
    diğer kaynaklar için id ile okuma uç noktası YOKTUR, bu yüzden çözümlenebilirmiş gibi bir adres UYDURULMAZ:
    kararlı (uuid5) `urn:uuid:` kullanılır. Aynı kaynak her yanıtta aynı fullUrl'i alır."""
    tur, kid = kaynak["resourceType"], kaynak["id"]
    if tur == "Patient" and taban_url:
        return f"{taban_url.rstrip('/')}/Patient/{kid}"
    return f"urn:uuid:{uuid.uuid5(_AD_ALANI, f'{tur}/{kid}')}"


def bundle(kaynaklar: list[dict], taban_url: str | None = None, self_url: str | None = None) -> dict:
    """searchset Bundle. Her girişe fullUrl ve search.mode='match' eklenir; `meta` taşımayan kaynaklara 'sentetik' etiketi
    konur (tüm veriler sentetiktir). Boş sonuçta `entry` hiç yazılmaz (FHIR JSON'da boş dizi geçersizdir).
    meta.profile EKLENMEZ: kaynaklar resmî bir doğrulayıcıyla bir profile karşı doğrulanmadı (TR Core uyumu iddia edilmez)."""
    girisler = []
    for k in kaynaklar:
        if "meta" not in k:
            k = {**k, **SENTETIK_ETIKET}
        girisler.append({"fullUrl": tam_url(k, taban_url), "resource": k, "search": {"mode": "match"}})
    paket = {"resourceType": "Bundle", "type": "searchset", "total": len(girisler)}
    if self_url:
        paket["link"] = [{"relation": "self", "url": self_url}]
    if girisler:
        paket["entry"] = girisler
    return paket


def hasta(k: Kisi) -> dict:
    return {
        "resourceType": "Patient",
        "id": k.id,
        **SENTETIK_ETIKET,
        "identifier": [{"system": "https://saglikizi.demo/sentetik-kimlik", "value": k.tc}],
        "name": [{"text": f"{k.ad} {k.soyad}", "given": [k.ad], "family": k.soyad}],
        "gender": k.cinsiyet,
        "birthDate": k.dogum_tarihi.isoformat(),
        "deceasedBoolean": bool(k.vefat),
    }


VER_STATUS_SISTEM = "http://terminology.hl7.org/CodeSystem/condition-ver-status"
# condition-ver-status değer kümesi (FHIR R4): bunun dışında kod ÜRETİLMEZ
VER_STATUS_KODLARI = ("unconfirmed", "provisional", "differential", "confirmed", "refuted", "entered-in-error")
KAYIT_TURU_URL = "https://saglikizi.demo/tani-kayit-turu"
KAYIT_KURUMU_URL = "https://saglikizi.demo/kayit-kurumu"
DONEM_SAYISI_URL = "https://saglikizi.demo/ilac-donem-sayisi"
DONEM_URL = "https://saglikizi.demo/ilac-kullanim-donemi"
ALERJI_KANIT_URL = "https://saglikizi.demo/alerji-dogrulama-kaniti"
ALERJI_KLINIK_URL = "http://terminology.hl7.org/CodeSystem/allergyintolerance-clinical"


def dogrulama_kodu(t: Tani, kayit: TaniKaydi | None = None) -> str:
    """Condition.verificationStatus kodu. Temel: Tani.dogrulama (değişmedi). Muhafazakâr düzeltme: tanı kaydı 'on_tani'
    (ön tanı) diyorsa, Tani.dogrulama 'confirmed' olsa bile 'provisional' döner — ön tanı kesin tanı gibi GÖSTERİLMEZ.
    Hiçbir koşulda 'confirmed'e yükseltme yapılmaz; 'differential' (ayırıcı tanı) yalnızca kaynakta ayırıcı tanı olarak
    işaretlenmiş kayıtlar için kullanılabilir (şu anda veri modelinde böyle bir alan YOKTUR → üretilmez)."""
    kod = t.dogrulama if t.dogrulama in VER_STATUS_KODLARI else "unconfirmed"
    if kayit is not None and kayit.kesinlik == "on_tani" and kod == "confirmed":
        return "provisional"
    return kod


def tani(t: Tani, kayit: TaniKaydi | None = None) -> dict:
    """Condition. `kayit` (tani_kaydi satırı) verilirse ek alanlar eklenir; yoksa çıktı eskisiyle BİREBİR aynıdır.

    Eklenenler (yalnızca veri VARSA): recordedDate ← ilk_kayit_tarihi; recorder ← kaydeden (yalnızca `display`; gerçek bir
    Practitioner kimliği UYDURULMAZ, sentetik birim adıdır); extension: kayıt türü ve kurumu.
    EKLENMEYENLER (veri yok): onsetDateTime — ilk kayıt tarihi hastalığın BAŞLANGIÇ tarihi değildir, onun yerine kullanılmaz;
    category — kaynakta karşılığı yok. Doğrulama durumu için dogrulama_kodu()."""
    kaynak = {
        "resourceType": "Condition",
        "id": f"tani-{t.id}",
        "clinicalStatus": {"coding": [{
            "system": "http://terminology.hl7.org/CodeSystem/condition-clinical", "code": t.klinik_durum}]},
        "verificationStatus": {"coding": [{"system": VER_STATUS_SISTEM, "code": dogrulama_kodu(t, kayit)}]},
        "code": {"coding": [{"system": ICD10, "code": t.icd_kodu, "display": t.ad}], "text": t.ad},
        "subject": {"reference": f"Patient/{t.kisi_id}"},
    }
    if kayit is not None:
        if kayit.ilk_kayit_tarihi:
            kaynak["recordedDate"] = kayit.ilk_kayit_tarihi.isoformat()
        if kayit.kaydeden:
            kaynak["recorder"] = {"display": kayit.kaydeden}       # Reference(display) geçerlidir; kimlik uydurulmaz
        uzantilar = []
        if kayit.kayit_turu:
            uzantilar.append({"url": KAYIT_TURU_URL, "valueString": kayit.kayit_turu})
        if kayit.kayit_kurumu:
            uzantilar.append({"url": KAYIT_KURUMU_URL, "valueString": kayit.kayit_kurumu})
        if uzantilar:
            kaynak["extension"] = uzantilar
    return kaynak


MED_DURUMLARI = ("active", "completed", "entered-in-error", "intended", "stopped", "on-hold", "unknown", "not-taken")


def gecerli_donemler(donemler) -> list:
    """Tarihi çelişkili dönemler (bitiş < başlangıç) atılır: böyle bir dönem için tarih uydurulmaz ve durum türetilmez."""
    return [d for d in (donemler or []) if d.bitis is None or d.bitis >= d.baslangic]


def ilac_durumu(durum: str | None, donemler=None) -> str:
    """MedicationStatement.status. Dönem kaydı varsa durum DÖNEMDEN türetilir: en az bir dönem sürüyorsa (bitis boş)
    'active'; tüm dönemler kapanmışsa 'completed'. Dönem kaydı yoksa kayıtlı `ilac.durum` korunur (geçersizse 'unknown')."""
    gecerli = gecerli_donemler(donemler)
    if gecerli:
        return "active" if any(d.bitis is None for d in gecerli) else "completed"
    return durum if durum in MED_DURUMLARI else "unknown"


def _donem_alanlari(kaynak: dict, donemler) -> None:
    """effectivePeriod, dönem sayısı/ayrıntısı, endikasyon ve (kapanmışsa) bitiş nedeni — yalnızca veri VARSA eklenir."""
    gecerli = sorted(gecerli_donemler(donemler), key=lambda d: (d.baslangic, d.id or 0))
    if not gecerli:
        return
    donem = {"start": gecerli[0].baslangic.isoformat()}
    if all(d.bitis is not None for d in gecerli):
        donem["end"] = max(d.bitis for d in gecerli).isoformat()       # sürüyorsa end YOK = devam ediyor
    kaynak["effectivePeriod"] = donem
    if len(gecerli) > 1:
        uzantilar = [{"url": DONEM_SAYISI_URL, "valueInteger": len(gecerli)}]
        for d in gecerli:                                               # her dönem ayrı: aralar/doz değişiklikleri görünür
            p = {"start": d.baslangic.isoformat()}
            if d.bitis is not None:
                p["end"] = d.bitis.isoformat()
            uzantilar.append({"url": DONEM_URL, "valuePeriod": p})
        kaynak["extension"] = uzantilar
    son = gecerli[-1]
    if son.endikasyon_icd:
        kaynak["reasonCode"] = [{"coding": [{"system": ICD10, "code": son.endikasyon_icd}]}]
    if son.bitis is not None and son.bitis_nedeni and all(d.bitis is not None for d in gecerli):
        kaynak["note"] = [{"text": f"Kullanım bitiş nedeni: {son.bitis_nedeni}"}]


def ilac(i: Ilac, donemler: list[IlacDonemi] | None = None) -> dict:
    """MedicationStatement (şu an kayıtlı ilaç satırı). `donemler`: aynı kişi ve aynı ilaç adının ilac_donemi satırları.

    status: dönem varsa dönemden (ilac_durumu), yoksa kayıtlı durumdan. effectivePeriod: start = en erken başlangıç;
    end = en geç bitiş, YALNIZCA tüm dönemler kapanmışsa (herhangi biri sürüyorsa end YOKTUR = devam ediyor).
    Birden fazla dönem (doz/ilaç değişikliği) varsa her dönem ayrıca uzantıda verilir. Eşleşen dönem yoksa
    effectivePeriod EKLENMEZ (tarih uydurulmaz)."""
    kaynak = {
        "resourceType": "MedicationStatement",
        "id": f"ilac-{i.id}",
        "status": ilac_durumu(i.durum, donemler),
        "medicationCodeableConcept": {"text": i.ad},
        "subject": {"reference": f"Patient/{i.kisi_id}"},
    }
    if i.doz:
        kaynak["dosage"] = [{"text": i.doz}]
    _donem_alanlari(kaynak, donemler)
    return kaynak


def gecmis_ilac(donemler: list[IlacDonemi]) -> dict:
    """MedicationStatement (şu an kayıtlı ilaç satırı OLMAYAN, yalnızca `ilac_donemi`nde bulunan ilaç; çoğunlukla geçmiş ilaç).
    id: ilac-gecmis-<en küçük dönem id>. Durum dönemden türetilir (kapanmışsa 'completed', sürüyorsa 'active')."""
    gecerli = sorted(gecerli_donemler(donemler), key=lambda d: (d.baslangic, d.id or 0))
    ilk = donemler[0]
    kaynak = {
        "resourceType": "MedicationStatement",
        "id": f"ilac-gecmis-{min(d.id for d in donemler)}",
        "status": ilac_durumu(None, donemler),
        "medicationCodeableConcept": {"text": ilk.ilac_ad},
        "subject": {"reference": f"Patient/{ilk.kisi_id}"},
    }
    if gecerli and gecerli[-1].doz:
        kaynak["dosage"] = [{"text": gecerli[-1].doz}]
    _donem_alanlari(kaynak, donemler)
    return kaynak


def alerji_dogrulama_kodu(kayit: AlerjiKaydi | None) -> str:
    """AllergyIntolerance.verificationStatus. `confirmed` YALNIZCA doğrulama kaydı 'confirmed' ve dolu kanıt metni varsa;
    kayıt yoksa, kanıt boşsa ya da değer tanınmıyorsa 'unconfirmed'. Otomatik 'confirmed' üretilmez."""
    if kayit is not None and kayit.dogrulama == "confirmed" and (kayit.kanit or "").strip():
        return "confirmed"
    return "unconfirmed"


def alerji(a: Alerji, kayit: AlerjiKaydi | None = None) -> dict:
    """clinicalStatus her zaman 'active': alerji tablosunda geçmişe dönük durum yok, kayıtlı alerji güncel sayılır.
    R4 ait-1: verificationStatus 'entered-in-error' değilse clinicalStatus bulunmak ZORUNDADIR."""
    kod = alerji_dogrulama_kodu(kayit)
    kaynak = {
        "resourceType": "AllergyIntolerance",
        "id": f"alerji-{a.id}",
        "clinicalStatus": {"coding": [{"system": ALERJI_KLINIK_URL, "code": "active"}]},
        "verificationStatus": {"coding": [{
            "system": "http://terminology.hl7.org/CodeSystem/allergyintolerance-verification",
            "code": kod}]},
        "code": {"text": a.ad},
        "patient": {"reference": f"Patient/{a.kisi_id}"},
    }
    if kod == "confirmed":
        kaynak["extension"] = [{"url": ALERJI_KANIT_URL, "valueString": kayit.kanit.strip()}]
    return kaynak


def tahlil(t: Tahlil) -> dict:
    """Observation: bir ölçüm sonucu. LOINC kodunun yanında frontend'in kullandığı kısa kod da var."""
    loinc, ad, birim, alt, ust, kategori = TESTLER[t.test]
    kaynak = {
        "resourceType": "Observation",
        "id": f"tahlil-{t.id}",
        "status": "final",
        "category": [{"coding": [{
            "system": "http://terminology.hl7.org/CodeSystem/observation-category", "code": kategori}]}],
        "code": {"coding": [{"system": "http://loinc.org", "code": loinc, "display": ad},
                            {"system": "https://saglikizi.demo/test", "code": t.test}],
                 "text": ad},
        "subject": {"reference": f"Patient/{t.kisi_id}"},
        "effectiveDateTime": t.tarih.isoformat(),
        "valueQuantity": {"value": t.deger, "unit": birim, "system": "http://unitsofmeasure.org", "code": UCUM[birim]},
    }
    aralik = {}
    if alt is not None:
        aralik["low"] = {"value": alt, "unit": birim, "system": "http://unitsofmeasure.org", "code": UCUM[birim]}
    if ust is not None:
        aralik["high"] = {"value": ust, "unit": birim, "system": "http://unitsofmeasure.org", "code": UCUM[birim]}
    if aralik:
        kaynak["referenceRange"] = [aralik]
        if (alt is not None and t.deger < alt) or (ust is not None and t.deger > ust):
            kaynak["interpretation"] = [{"coding": [{
                "system": "http://terminology.hl7.org/CodeSystem/v3-ObservationInterpretation",
                "code": "H" if ust is not None and t.deger > ust else "L"}]}]
    return kaynak


def aile_oykusu(hasta_id: str, derece: int, onayli: bool, icd_kodlari: list[str], sira: int | None = None) -> dict:
    """Akrabanın ADI ve YAKINLIK ADI (anne, amca...) bilerek gönderilmez: yalnızca derece.
    Akraba aile analizine katılmıyorsa tanıları da gönderilmez (withheld)."""
    kaynak = {
        "resourceType": "FamilyMemberHistory",
        **({"id": f"aile-{hasta_id}-{sira}"} if sira is not None else {}),     # yalnızca konum; akraba kimliği DEĞİL
        "status": "completed",
        "patient": {"reference": f"Patient/{hasta_id}"},
        "relationship": {"coding": [{
            "system": "http://terminology.hl7.org/CodeSystem/v3-RoleCode", "code": "FAMMEMB"}]},
        "extension": [{"url": "https://saglikizi.demo/akrabalik-derecesi", "valueInteger": derece}],
    }
    if onayli:
        kaynak["condition"] = [{"code": {"coding": [{"system": ICD10, "code": k}]}} for k in icd_kodlari]
    else:
        # "withheld" FamilyMemberHistory'ye özgü history-absent-reason sistemindedir (data-absent-reason'da yok)
        kaynak["dataAbsentReason"] = {"coding": [{
            "system": "http://terminology.hl7.org/CodeSystem/history-absent-reason", "code": "withheld",
            "display": "Information Withheld"}]}
    return kaynak


# ------------------------------------------------------------------ #
# CapabilityStatement: yalnızca GERÇEKTEN sunulanlar. Test, bu tabloyu uygulamanın yollarıyla karşılaştırır.
# ------------------------------------------------------------------ #
# ------------------------------------------------------------------ #
# RiskAssessment: ml/tahmin.py analizinin hastalık riskleri (her hastalık için bir kaynak)
# ------------------------------------------------------------------ #
RISK_OLASILIK_URL = "http://terminology.hl7.org/CodeSystem/risk-probability"
RISK_NITEL = {"Düşük": "low", "Orta": "moderate", "Yüksek": "high"}
RISK_YONTEMI_URL = "https://saglikizi.demo/risk-yontemi"
RISK_YONTEMLERI = {"xgboost": "XGBoost sınıflandırıcı (sentetik veriyle eğitildi, kalibre edilmedi)",
                   "kural": "Kural tabanlı gösterge (ML modeli yok: yetersiz örnek)"}


def risk_degerlendirmesi(kisi_id: str, h: dict, referans_tarihi: str, icd_kodlari=()) -> dict:
    """h: analizdeki hastalik_riskleri öğesi. probabilityDecimal yüzde olarak verilir (R4: "Decimal values are expressed
    as percentages as well (max = 100)", ras-2). Sentetik sınıflandırma çıktısıdır: zaman ufku yoktur (when[x] yazılmaz),
    olasılık kalibre değildir; bu yüzden status 'preliminary' (doğrulanmamış)."""
    notlar = ["Sentetik veriyle çalışan akademik prototipin çıktısıdır; olasılık kalibre edilmemiştir; tanı değildir."]
    if h.get("tani_kaydi_var"):
        notlar.append("Kişinin bu hastalık için kayıtlı tanısı var; model hedefin kendi tanısını girdi olarak görmez.")
    kanit = h.get("degerlendirme_kanit") or {}
    if kanit.get("olasilik_bilgisi_kanitlanmadi"):
        notlar.append("Ek değerlendirmede Brier skoru katların tamamında referanstan iyi değil; olasılık bilgisi kanıtlanmadı.")
    yontem = h.get("yontem", "kural")
    kaynak = {
        "resourceType": "RiskAssessment",
        "id": f"risk-{kisi_id}-{h['anahtar']}",
        **SENTETIK_ETIKET,
        "status": "preliminary",
        "subject": {"reference": f"Patient/{kisi_id}"},
        "occurrenceDateTime": referans_tarihi,
        "method": {"coding": [{"system": RISK_YONTEMI_URL, "code": yontem, "display": RISK_YONTEMLERI.get(yontem, yontem)}],
                   "text": RISK_YONTEMLERI.get(yontem, yontem)},
        "prediction": [{
            "outcome": {"coding": [{"system": ICD10, "code": k} for k in icd_kodlari], "text": h["ad"]} if icd_kodlari
            else {"text": h["ad"]},
            "probabilityDecimal": min(100.0, max(0.0, round(float(h["risk_ondalik"]), 1))),
            "qualitativeRisk": {"coding": [{"system": RISK_OLASILIK_URL, "code": RISK_NITEL[h["duzey"]]}], "text": h["duzey"]},
        }],
        "note": [{"text": " ".join(notlar)}],
    }
    return kaynak


DESTEKLENEN_KAYNAKLAR = {
    # tür: (etkileşimler, arama parametreleri [(ad, tür, açıklama)])
    "Patient": (("read",), ()),
    "Condition": (("search-type",), (("patient", "reference", "Hasta kimliği (zorunlu)"),)),
    "MedicationStatement": (("search-type",), (("patient", "reference", "Hasta kimliği (zorunlu)"),)),
    "AllergyIntolerance": (("search-type",), (("patient", "reference", "Hasta kimliği (zorunlu)"),)),
    "Observation": (("search-type",), (("patient", "reference", "Hasta kimliği (zorunlu)"),
                                       ("code", "token", "LOINC kodu ya da kısa kod (ör. hba1c)"))),
    "RiskAssessment": (("search-type",), (("patient", "reference", "Hasta kimliği (zorunlu)"),)),
}


def yetenek_bildirimi(taban_url: str, surum: str) -> dict:
    kaynaklar = []
    for tur, (etkilesimler, parametreler) in DESTEKLENEN_KAYNAKLAR.items():
        k = {"type": tur, "interaction": [{"code": e} for e in etkilesimler]}
        if parametreler:
            k["searchParam"] = [{"name": a, "type": t, "documentation": d} for a, t, d in parametreler]
        kaynaklar.append(k)
    return {
        "resourceType": "CapabilityStatement",
        "status": "draft",
        "experimental": True,
        "date": "2026-12-18",
        "publisher": "Sağlık İzi (akademik simülasyon prototipi)",
        "description": (
            "SİMÜLE e-Nabız servisi: gerçek e-Nabız veya hastane bağlantısı DEĞİLDİR; tüm kayıtlar sentetiktir. "
            "FHIR R4 (4.0.1) kaynak yapısına yaklaşır; bir resmî doğrulayıcıyla veya TR Core profiliyle doğrulanmamıştır. "
            "Desteklenen: aşağıda listelenen okuma/arama işlemleri. Desteklenmeyenler: oluşturma, güncelleme, silme, "
            "sürüm geçmişi, _include/_revinclude, sayfalama, transaction/batch, profil doğrulaması."),
        "kind": "instance",
        "software": {"name": "Sağlık İzi API", "version": surum},
        "implementation": {"description": "Sağlık İzi simüle e-Nabız (sentetik veri)", "url": taban_url.rstrip("/")},
        "fhirVersion": FHIR_SURUMU,
        "format": ["json"],
        "rest": [{
            "mode": "server",
            "documentation": (
                "Soy ağacı (FamilyMemberHistory) bu FHIR tabanında DEĞİL, /mock/edevlet/soyagaci altında bir searchset "
                "Bundle olarak sunulur; burada bir kaynak türü olarak desteklendiği iddia edilmez."),
            "security": {"description": (
                "Sağlık verisi uç noktaları simüle e-Devlet OAuth 2.0 akışından alınan Bearer bilet ister; gerçek "
                "kimlik doğrulaması değildir. Bu /metadata uç noktası bilet istemez ve hasta verisi içermez.")},
            "resource": kaynaklar,
        }],
    }


# R4 IssueType (http://hl7.org/fhir/issue-type) karşılıkları; listede olmayan durumlar 'processing'
SORUN_TURLERI = {400: "invalid", 401: "login", 403: "forbidden", 404: "not-found", 405: "not-supported",
                 422: "invalid", 429: "throttled", 503: "transient"}


def islem_sonucu(durum: int, metin) -> dict:
    """OperationOutcome: FHIR uçlarının hata gövdesi (R4 http.html, hata durumunda SHOULD). issue.severity ve issue.code
    zorunludur; Türkçe açıklama issue.details.text'te taşınır."""
    if not isinstance(metin, str) or not metin.strip():
        metin = "İstek işlenemedi."
    return {"resourceType": "OperationOutcome",
            "issue": [{"severity": "error", "code": SORUN_TURLERI.get(durum, "processing"), "details": {"text": metin}}]}
